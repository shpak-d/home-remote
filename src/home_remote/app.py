import asyncio
import secrets
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import __version__
from .config import Config
from .guard import Bucket, Guard
from .protocol import COMMAND, Login, Name, Pair, Settings, Strict, TvCommand, decode
from .storage import Store, check_csrf, csrf
from .usb_ir import IrError, UsbIr
from .writer import InputWriter

COOKIE = "hr_session"
STATIC = Path(__file__).parent / "static"


def create_app(config=None, store=None, writer=None, usb_ir=None):
    config = config or Config.from_env()
    store = store or Store(config.database)
    writer = writer or InputWriter(config)
    usb_ir = usb_ir or UsbIr(config)
    connections = {}
    http_limits = {}
    auth_executor = ThreadPoolExecutor(
        max_workers=1, thread_name_prefix="authentication"
    )
    auth_busy = False

    async def expensive(fn, *args):
        nonlocal auth_busy
        if auth_busy:
            raise HTTPException(429, "authentication_busy")
        auth_busy = True
        future = asyncio.get_running_loop().run_in_executor(auth_executor, fn, *args)
        # Keep the slot occupied even if the HTTP request is cancelled.
        future.add_done_callback(lambda _: unlock())
        return await asyncio.shield(future)

    def unlock():
        nonlocal auth_busy
        auth_busy = False

    async def remove(device=None, token=None):
        targets = [
            (key, entry)
            for key, entry in tuple(connections.items())
            if (device and entry["device"] == device)
            or (token and entry["token"] == token)
        ]
        for key, entry in targets:
            writer.disconnect(key)
            try:
                await entry["ws"].close(code=1008)
            except RuntimeError:
                pass  # It may have disconnected while another connection was closing.

    @asynccontextmanager
    async def lifespan(app):
        await asyncio.to_thread(writer.start)
        yield
        for key, entry in tuple(connections.items()):
            writer.disconnect(key)
            await entry["ws"].close(code=1001)
        await asyncio.to_thread(writer.close)
        await usb_ir.close()
        await asyncio.to_thread(auth_executor.shutdown, True)
        store.close()

    app = FastAPI(
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
            "auto_configure": False,
        },
    )
    app.add_middleware(Guard, config=config)
    app.state.store, app.state.writer = store, writer
    app.state.connections = connections
    app.state.usb_ir = usb_ir

    def authenticated(request, admin=False, write=False):
        token = request.cookies.get(COOKIE, "")
        session = store.session(token)
        if not session:
            raise HTTPException(401, "authentication_required")
        device = session["id"]
        if device not in http_limits:
            if len(http_limits) >= 128:
                http_limits.pop(next(iter(http_limits)))
            http_limits[device] = Bucket(rate=15, burst=30)
        if not http_limits[device].allow():
            raise HTTPException(429, "request_limit")
        if admin and session["role"] != "admin":
            raise HTTPException(403, "administrator_required")
        if write and not check_csrf(request.headers.get("x-csrf-token", ""), token):
            raise HTTPException(403, "csrf")
        return session, token

    async def body(request, model):
        try:
            return model.model_validate(decode((await request.body()).decode("utf-8")))
        except (ValueError, UnicodeError, ValidationError):
            raise HTTPException(400, "invalid_request") from None

    def session_response(token):
        response = JSONResponse({"ok": True})
        response.set_cookie(
            COOKIE,
            token,
            max_age=config.session_seconds,
            httponly=True,
            samesite="strict",
            secure=False,
            path="/api",
        )
        return response

    @app.get("/health/live")
    async def live():
        return {"live": True, "version": __version__}

    @app.get("/health/ready")
    async def ready():
        try:
            ok = writer.ready and store.healthy()
        except sqlite3.Error:
            ok = False
        return JSONResponse(
            {"ready": ok, "backend": config.backend}, status_code=200 if ok else 503
        )

    @app.post("/api/login")
    async def login(request: Request):
        data = await body(request, Login)
        if not store.allowed_attempt(request.client.host):
            raise HTTPException(429, "attempt_limit")
        if not await expensive(store.check_admin, data.password):
            raise HTTPException(401, "authentication_failed")
        try:
            return session_response(
                store.issue(data.name, "admin", config.session_seconds)
            )
        except ValueError:
            raise HTTPException(409, "device_limit") from None

    @app.post("/api/pair")
    async def pair(request: Request):
        data = await body(request, Pair)
        if not store.allowed_attempt(request.client.host):
            raise HTTPException(429, "attempt_limit")
        try:
            token = await expensive(
                store.consume_pin, data.pin, data.name, config.session_seconds
            )
        except ValueError:
            raise HTTPException(409, "device_limit") from None
        if not token:
            raise HTTPException(401, "authentication_failed")
        return session_response(token)

    @app.get("/api/session")
    async def session(request: Request):
        row, token = authenticated(request)
        return {
            "device": row["id"],
            "role": row["role"],
            "csrf": csrf(token),
            "ready": writer.ready,
            "backend": config.backend,
            **store.settings(row["id"]),
        }

    @app.put("/api/settings")
    async def settings(request: Request):
        row, _ = authenticated(request, write=True)
        data = await body(request, Settings)
        return store.settings(row["id"], settings=data)

    @app.get("/api/tv/status")
    async def tv_status(request: Request):
        authenticated(request)
        return await usb_ir.status()

    @app.post("/api/tv/command")
    async def tv_command(request: Request):
        authenticated(request, write=True)
        data = await body(request, TvCommand)
        try:
            return await usb_ir.run(data.command)
        except IrError as exc:
            return JSONResponse(
                {"error": exc.code, "transmitted": None, "tv_state": "unknown"},
                status_code=exc.status,
            )

    @app.put("/api/name")
    async def name(request: Request):
        row, _ = authenticated(request, write=True)
        data = await body(request, Name)
        return store.settings(row["id"], name=data.name)

    @app.post("/api/logout")
    async def logout(request: Request):
        _, token = authenticated(request, write=True)
        await body(request, Strict)
        store.logout(token)
        await remove(token=token)
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict")
        return response

    @app.post("/api/pins")
    async def pin(request: Request):
        authenticated(request, admin=True, write=True)
        await body(request, Strict)
        return {"pin": await expensive(store.new_pin), "expires_in": 120}

    @app.get("/api/devices")
    async def devices(request: Request):
        authenticated(request, admin=True)
        return {"devices": store.devices()}

    @app.delete("/api/devices/{device}")
    async def revoke(device: str, request: Request):
        authenticated(request, admin=True, write=True)
        await body(request, Strict)
        if len(device) != 32 or any(c not in "0123456789abcdef" for c in device):
            raise HTTPException(400, "invalid_device")
        store.revoke(device)
        await remove(device=device)
        return {"ok": True}

    @app.websocket("/api/ws")
    async def websocket(ws: WebSocket):
        token = ws.cookies.get(COOKIE, "")
        row = store.session(token)
        if not row or not writer.ready or len(connections) >= config.max_connections:
            await ws.close(code=1008)
            return
        if sum(entry["device"] == row["id"] for entry in connections.values()) >= 2:
            await ws.close(code=1008)
            return
        connection = secrets.token_hex(16)
        # Reserve the slot before the first await to bound uncompleted handshakes too.
        connections[connection] = {"ws": ws, "device": row["id"], "token": token}
        registered = False
        try:
            await ws.accept()
            raw = await asyncio.wait_for(ws.receive_text(), 3)
            if len(raw.encode("utf-8")) > 512:
                raise ValueError("size")
            hello = decode(raw)
            if (
                not isinstance(hello, dict)
                or set(hello) != {"type", "csrf", "now"}
                or hello["type"] != "hello"
                or type(hello["csrf"]) is not str
                or not check_csrf(hello["csrf"], token)
                or type(hello["now"]) not in {float, int}
                or not 0 <= hello["now"] <= 1e15
                or not store.session(token)
            ):
                raise ValueError("handshake")
            epoch = secrets.token_hex(16)
            base, client_base = time.monotonic(), hello["now"]
            last_heartbeat, last_sequence = base, 0
            limiter = Bucket()
            writer.register(connection)
            registered = True
            await ws.send_json(
                {"type": "welcome", "epoch": epoch, "ready": writer.ready}
            )
            while True:
                if not writer.ready or not store.session(token):
                    break
                remaining = config.heartbeat_timeout - (
                    time.monotonic() - last_heartbeat
                )
                if remaining <= 0:
                    break
                raw = await asyncio.wait_for(ws.receive_text(), remaining)
                if len(raw.encode("utf-8")) > 4096 or not limiter.allow():
                    break
                command = COMMAND.validate_python(decode(raw)).model_dump()
                if command["epoch"] != epoch or command["seq"] <= last_sequence:
                    break
                last_sequence = command["seq"]
                now = time.monotonic()
                age = now - base - (command["sent_ms"] - client_base) / 1000
                if age < -0.25:
                    break
                if command["type"] == "heartbeat":
                    if age > 1.5:
                        break
                    last_heartbeat = now
                    await ws.send_json({"type": "heartbeat"})
                    continue
                if age > 3 and command["type"] not in {"move", "scroll", "release"}:
                    break
                result = await asyncio.wait_for(
                    asyncio.shield(
                        asyncio.wrap_future(writer.submit(connection, command, age))
                    ),
                    max(
                        0,
                        config.heartbeat_timeout - (time.monotonic() - last_heartbeat),
                    ),
                )
                if result == "overflow":
                    break
                if result != "ok":
                    await ws.send_json({"type": "rejected", "reason": result})
        except TimeoutError:
            pass
        except (WebSocketDisconnect, ValueError, ValidationError, RuntimeError):
            pass
        finally:
            if registered:
                writer.disconnect(connection)
            connections.pop(connection, None)
            try:
                await ws.close(code=1008)
            except RuntimeError:
                pass

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
