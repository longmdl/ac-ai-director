"""Local bridge between the CSP Lua app (in-game) and any controller (CLI now, MCP server in Phase 3).

Topology
    CSP Lua app  --(WebSocket ws://127.0.0.1:9787/game, or HTTP poll fallback)-->  this server
    controller   --(HTTP POST http://127.0.0.1:9787/command)-->                     this server

CSP Lua cannot open a listening socket, so the game always dials out to us.

Security: binds to 127.0.0.1 only (hard-coded, refuses anything else), rejects non-loopback peers,
validates the Host header (DNS-rebinding guard) and rejects browser-originated requests on
/command (CSRF guard), so a web page cannot drive the camera.
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import itertools
import json
import logging
import time
from typing import Any

from aiohttp import WSMsgType, web

HOST = "127.0.0.1"
DEFAULT_PORT = 9787
COMMAND_TIMEOUT = 5.0
POLL_STALE_AFTER = 3.0  # seconds without a poll before an HTTP-mode game counts as gone

log = logging.getLogger("ai_director_bridge")


def _is_loopback(peer: str | None) -> bool:
    if not peer:
        return False
    try:
        return ipaddress.ip_address(peer).is_loopback
    except ValueError:
        return False


class GameLink:
    """Tracks the single in-game client and correlates command results by id."""

    def __init__(self) -> None:
        self.ws: web.WebSocketResponse | None = None
        self.http_queue: list[dict[str, Any]] = []
        self.http_last_poll = 0.0
        self.pending: dict[str, asyncio.Future] = {}
        self.ids = itertools.count(1)
        self.last_state: dict[str, Any] | None = None
        self.hello: dict[str, Any] | None = None
        self.events: list[dict[str, Any]] = []
        self.telemetry_path = "telemetry.jsonl"
        self.telemetry_rows = 0

    @property
    def transport(self) -> str | None:
        if self.ws is not None and not self.ws.closed:
            return "websocket"
        if time.monotonic() - self.http_last_poll < POLL_STALE_AFTER:
            return "http"
        return None

    @property
    def connected(self) -> bool:
        return self.transport is not None

    async def send_command(self, cmd: str, params: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
        transport = self.transport
        if transport is None:
            raise ConnectionError("game is not connected (is AC running with the AI Director app?)")
        cmd_id = f"c{next(self.ids)}"
        msg = {"id": cmd_id, "cmd": cmd, "params": params or {}}
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self.pending[cmd_id] = fut
        try:
            if transport == "websocket":
                assert self.ws is not None
                await self.ws.send_str(json.dumps(msg))
            else:
                self.http_queue.append(msg)
            return await asyncio.wait_for(fut, timeout)
        finally:
            self.pending.pop(cmd_id, None)

    def on_game_message(self, msg: dict[str, Any]) -> None:
        kind = msg.get("type")
        if kind == "result":
            fut = self.pending.get(str(msg.get("id")))
            if fut is not None and not fut.done():
                fut.set_result(msg)
        elif kind == "state":
            self.last_state = msg.get("data")
        elif kind == "event":
            self.on_event(msg)
        elif kind == "hello":
            self.hello = msg
            log.info("game hello: app=%s version=%s protocol=%s", msg.get("app"), msg.get("version"), msg.get("protocol"))
        else:
            log.debug("unhandled game message: %s", msg)

    def on_event(self, msg: dict[str, Any]) -> None:
        kind = msg.get("kind")
        data = msg.get("data")
        if kind == "telemetry":
            # stream to disk; only a counter goes into the event log
            with open(self.telemetry_path, "a", encoding="utf8") as f:
                for row in (data or {}).get("rows", []):
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
            self.telemetry_rows += len((data or {}).get("rows", []))
            return
        self.events.append({"seq": len(self.events), "kind": kind, "data": data, "at": time.time()})
        log.info("event %s", kind)

    def fail_pending(self, reason: str) -> None:
        for fut in self.pending.values():
            if not fut.done():
                fut.set_exception(ConnectionError(reason))


@web.middleware
async def guard(request: web.Request, handler):
    if not _is_loopback(request.remote):
        log.warning("rejected non-loopback peer %s", request.remote)
        raise web.HTTPForbidden(text="loopback only")
    port = request.app["port"]
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if request.host not in allowed_hosts:
        raise web.HTTPForbidden(text="bad Host header")
    return await handler(request)


async def game_ws(request: web.Request) -> web.WebSocketResponse:
    link: GameLink = request.app["link"]
    ws = web.WebSocketResponse(heartbeat=10.0, max_msg_size=4 * 1024 * 1024)
    await ws.prepare(request)
    if link.ws is not None and not link.ws.closed:
        log.info("new game connection replaces the previous one")
        await link.ws.close()
    link.ws = ws
    log.info("game connected (websocket)")
    await ws.send_str(json.dumps({"type": "hello_ack", "server": "ai_director_bridge"}))
    try:
        async for frame in ws:
            if frame.type == WSMsgType.TEXT:
                try:
                    msg = json.loads(frame.data)
                except json.JSONDecodeError:
                    log.warning("bad JSON from game: %.200s", frame.data)
                    continue
                if isinstance(msg, dict):
                    link.on_game_message(msg)
            elif frame.type == WSMsgType.ERROR:
                log.warning("game websocket error: %s", ws.exception())
    finally:
        if link.ws is ws:
            link.ws = None
            link.fail_pending("game disconnected")
        log.info("game disconnected")
    return ws


async def game_poll(request: web.Request) -> web.Response:
    """HTTP fallback: game POSTs its outbound messages, receives queued commands."""
    link: GameLink = request.app["link"]
    was_connected = link.transport == "http"
    link.http_last_poll = time.monotonic()
    if not was_connected:
        log.info("game connected (http poll)")
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        body = {}
    for msg in (body or {}).get("messages", []) or []:
        if isinstance(msg, dict):
            link.on_game_message(msg)
    commands, link.http_queue = link.http_queue, []
    if not was_connected:
        commands.insert(0, {"type": "hello_ack", "server": "ai_director_bridge"})
    return web.json_response({"commands": commands})


async def command(request: web.Request) -> web.Response:
    """Controller endpoint: {"cmd": "...", "params": {...}, "timeout": 5} -> game's result."""
    if request.headers.get("Origin") or request.headers.get("Sec-Fetch-Site") not in (None, "none"):
        raise web.HTTPForbidden(text="browser requests are not allowed")
    if request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType(text="send application/json")
    try:
        body = await request.json()
    except json.JSONDecodeError:
        raise web.HTTPBadRequest(text="invalid JSON")
    if not isinstance(body, dict) or not isinstance(body.get("cmd"), str):
        raise web.HTTPBadRequest(text='expected {"cmd": str, "params": object}')
    params = body.get("params")
    if params is not None and not isinstance(params, dict):
        raise web.HTTPBadRequest(text="params must be an object")
    timeout = float(body.get("timeout", COMMAND_TIMEOUT))
    link: GameLink = request.app["link"]
    try:
        result = await link.send_command(body["cmd"], params, min(max(timeout, 0.1), 60.0))
    except ConnectionError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)
    except asyncio.TimeoutError:
        return web.json_response({"ok": False, "error": "timed out waiting for game"}, status=504)
    return web.json_response({"ok": bool(result.get("ok")), "data": result.get("data"), "error": result.get("error")})


async def status(request: web.Request) -> web.Response:
    link: GameLink = request.app["link"]
    return web.json_response(
        {"connected": link.connected, "transport": link.transport, "hello": link.hello, "last_state": link.last_state}
    )


async def events(request: web.Request) -> web.Response:
    link: GameLink = request.app["link"]
    since = int(request.query.get("since", "0"))
    return web.json_response({"events": link.events[since:], "next": len(link.events), "telemetry_rows": link.telemetry_rows})


def make_app(port: int) -> web.Application:
    app = web.Application(middlewares=[guard], client_max_size=4 * 1024 * 1024)
    app["link"] = GameLink()
    app["port"] = port
    app.router.add_get("/game", game_ws)
    app.router.add_post("/game/poll", game_poll)
    app.router.add_post("/command", command)
    app.router.add_get("/status", status)
    app.router.add_get("/events", events)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Director local bridge (127.0.0.1 only)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log.info("listening on http://%s:%d (game: ws://%s:%d/game)", HOST, args.port, HOST, args.port)
    # HOST is a module constant on purpose: there is no flag to bind anywhere but loopback.
    # Access log is off by default: the HTTP-poll fallback would log 10 lines a second.
    web.run_app(make_app(args.port), host=HOST, port=args.port, print=None, access_log=log if args.verbose else None)


if __name__ == "__main__":
    main()
