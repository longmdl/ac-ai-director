"""Controller helpers for the AI Director bridge (127.0.0.1:9787)."""
import json, time, urllib.request, urllib.error, sys

BASE = "http://127.0.0.1:9787"


def call(cmd, params=None, timeout=10.0):
    body = json.dumps({"cmd": cmd, "params": params or {}, "timeout": timeout}).encode()
    req = urllib.request.Request(f"{BASE}/command", data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout + 3) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        res = json.loads(e.read())
    if not res.get("ok"):
        raise RuntimeError(f"{cmd} failed: {res.get('error')}")
    return res["data"]


def events_since(n):
    with urllib.request.urlopen(f"{BASE}/events?since={n}", timeout=10) as r:
        return json.loads(r.read())


def mark():
    return events_since(0)["next"]


def wait_event(kind, since, timeout=600, pred=None):
    t0 = time.time()
    while time.time() - t0 < timeout:
        ev = events_since(since)
        for e in ev["events"]:
            if e["kind"] == kind and (pred is None or pred(e["data"])):
                return e["data"]
        time.sleep(0.2)
    raise TimeoutError(kind)


def status():
    with urllib.request.urlopen(f"{BASE}/status", timeout=5) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    cmd = sys.argv[1]
    params = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    print(json.dumps(call(cmd, params), indent=1)[:4000])
