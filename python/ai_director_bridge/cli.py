"""Tiny test client for the bridge. Uses only the standard library.

Examples
    python -m ai_director_bridge.cli ping
    python -m ai_director_bridge.cli state
    python -m ai_director_bridge.cli cars
    python -m ai_director_bridge.cli chase distance=8 height=2.5 velocityAlign=0.8 dof=true
    python -m ai_director_bridge.cli tweak lateral=2
    python -m ai_director_bridge.cli release
    python -m ai_director_bridge.cli raw '{"cmd": "get_shot_defaults", "params": {"shot_type": "fpv_chase"}}'

  Shot library (any shot, values may be JSON: offset=[2,1.5,-6]):
    python -m ai_director_bridge.cli shot orbit radius=8 rate=30
    python -m ai_director_bridge.cli shot drone_follow heading=world offset=[0,30,-5] --transition dip_black
    python -m ai_director_bridge.cli shot tripod zoom=lock frameHeight=3 dollyRate=-6
    python -m ai_director_bridge.cli defaults tripod
  Takes / replay / fx:
    python -m ai_director_bridge.cli record my_move        (fly the camera, then)  stop-take
    python -m ai_director_bridge.cli import-dcp 3          (DroneCamPro AutoMove slot 3 -> take dcp_3)
    python -m ai_director_bridge.cli shot take_playback take=dcp_3 attach=rigid mirror=true
    python -m ai_director_bridge.cli fx shake=1.5 shakeFrequency=0.8
    python -m ai_director_bridge.cli focus 3 --transition dip_black
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

from .server import DEFAULT_PORT, HOST


def _coerce(value: str):
    if value[:1] in "[{":
        return json.loads(value)
    low = value.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _kv(pairs: list[str]) -> dict:
    out = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"expected key=value, got {pair!r}")
        k, v = pair.split("=", 1)
        out[k] = _coerce(v)
    return out


def call(port: int, cmd: str, params: dict | None = None, timeout: float = 5.0) -> dict:
    body = json.dumps({"cmd": cmd, "params": params or {}, "timeout": timeout}).encode()
    req = urllib.request.Request(
        f"http://{HOST}:{port}/command", data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 2) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read())
        except Exception:
            return {"ok": False, "error": f"HTTP {exc.code}"}
    except urllib.error.URLError as exc:
        return {"ok": False, "error": f"bridge not reachable: {exc.reason} (is the server running?)"}


def main() -> None:
    p = argparse.ArgumentParser(description="AI Director bridge test client")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("ping")
    sub.add_parser("state")
    sub.add_parser("cars")
    chase = sub.add_parser("chase", help="start fpv_chase with key=value params")
    chase.add_argument("--blend", type=float, default=0.8)
    chase.add_argument("params", nargs="*")
    tweak = sub.add_parser("tweak", help="live-update params of the running shot")
    tweak.add_argument("params", nargs="*")
    rel = sub.add_parser("release")
    rel.add_argument("--blend", type=float, default=0.8)
    shot = sub.add_parser("shot", help="start any shot: shot <type> key=value ...")
    shot.add_argument("shot_type")
    shot.add_argument("params", nargs="*")
    shot.add_argument("--blend", type=float, default=0.8)
    shot.add_argument("--transition", choices=["blend", "cut", "dip_black", "dip_white"], default="blend")
    shot.add_argument("--transition-time", type=float, default=0.6)
    defaults = sub.add_parser("defaults", help="show a shot's params and their ranges")
    defaults.add_argument("shot_type")
    record = sub.add_parser("record", help="start recording a take of whatever camera is live")
    record.add_argument("name")
    record.add_argument("--car", type=int, default=-1)
    record.add_argument("--max-seconds", type=float, default=120)
    sub.add_parser("stop-take")
    sub.add_parser("takes")
    imp = sub.add_parser("import-dcp", help="import a DroneCamPro AutoMove slot (0-9) as take dcp_<slot>")
    imp.add_argument("slot", type=int)
    fx = sub.add_parser("fx", help="camera fx: shake=, shakeFrequency=, shakePosition=, punch=")
    fx.add_argument("params", nargs="*")
    focus = sub.add_parser("focus", help="focus another car")
    focus.add_argument("car", type=int)
    focus.add_argument("--transition", choices=["cut", "dip_black", "dip_white"], default="cut")
    raw = sub.add_parser("raw", help='send a raw {"cmd":..., "params":...} JSON object')
    raw.add_argument("json")
    sub.add_parser("presets", help="list the camera presets; use one with: shot preset preset=<name> key=value ...")
    save = sub.add_parser("save-preset", help="save the running shot as a preset")
    save.add_argument("name")
    save.add_argument("--overwrite", action="store_true")
    hold = sub.add_parser("hold", help="freeze the camera (world: stays where it is, car: stays on the car, off: ease back)")
    hold.add_argument("mode", choices=["world", "car", "off"])
    hold.add_argument("--blend", type=float, default=1.0)
    a = p.parse_args()

    if a.action == "ping":
        res = call(a.port, "ping")
    elif a.action == "state":
        res = call(a.port, "get_state")
    elif a.action == "cars":
        res = call(a.port, "list_cars")
    elif a.action == "chase":
        res = call(a.port, "set_camera_shot", {"shot_type": "fpv_chase", "params": _kv(a.params), "blend_in": a.blend})
    elif a.action == "tweak":
        res = call(a.port, "update_shot_params", {"params": _kv(a.params)})
    elif a.action == "shot":
        res = call(a.port, "set_camera_shot", {
            "shot_type": a.shot_type, "params": _kv(a.params), "blend_in": a.blend,
            "transition": a.transition, "transition_time": a.transition_time})
    elif a.action == "defaults":
        res = call(a.port, "get_shot_defaults", {"shot_type": a.shot_type})
    elif a.action == "record":
        res = call(a.port, "record_take", {"name": a.name, "car": a.car, "max_seconds": a.max_seconds})
    elif a.action == "stop-take":
        res = call(a.port, "stop_take")
    elif a.action == "takes":
        res = call(a.port, "list_takes")
    elif a.action == "import-dcp":
        res = call(a.port, "import_dronecampro", {"slot": a.slot})
    elif a.action == "fx":
        res = call(a.port, "set_camera_fx", _kv(a.params))
    elif a.action == "focus":
        res = call(a.port, "focus", {"car": a.car, "transition": a.transition})
    elif a.action == "presets":
        res = call(a.port, "list_presets")
    elif a.action == "save-preset":
        res = call(a.port, "save_preset", {"name": a.name, "overwrite": a.overwrite})
    elif a.action == "hold":
        res = call(a.port, "hold_camera", {"hold": False, "blend": a.blend} if a.mode == "off" else {"hold": True, "mode": a.mode})
    elif a.action == "release":
        res = call(a.port, "release_camera", {"blend_out": a.blend})
    else:
        msg = json.loads(a.json)
        res = call(a.port, msg["cmd"], msg.get("params"))

    print(json.dumps(res, indent=2))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
