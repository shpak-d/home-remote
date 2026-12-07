"""Exact host/origin and network checks, request bounds, response headers."""

import asyncio
import ipaddress
import time


class Bucket:
    def __init__(self, rate=180, burst=240, clock=time.monotonic):
        self.rate, self.burst, self.clock = rate, burst, clock
        self.tokens, self.last = float(burst), clock()

    def allow(self):
        now = self.clock()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True


class Guard:
    def __init__(self, app, config):
        self.app, self.config = app, config

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        headers = scope["headers"]

        def values(name):
            return [v.decode("latin1") for k, v in headers if k.lower() == name]

        hosts, origins = values(b"host"), values(b"origin")
        address = scope.get("client", ("", 0))[0]
        try:
            allowed_ip = (
                ipaddress.ip_address(address)
                in ipaddress.ip_network(self.config.network)
                or address == "127.0.0.1"
            )
        except ValueError:
            allowed_ip = False
        ws = scope["type"] == "websocket"
        write = ws or scope.get("method") not in {"GET", "HEAD"}
        valid = allowed_ip and hosts == [self.config.authority]
        if origins and origins != [self.config.origin]:
            valid = False
        if write and origins != [self.config.origin]:
            valid = False
        if ws and scope.get("query_string"):
            valid = False
        if not valid:
            if ws:
                return await send({"type": "websocket.close", "code": 1008})
            await send({"type": "http.response.start", "status": 403, "headers": []})
            return await send(
                {"type": "http.response.body", "body": b'{"error":"forbidden"}'}
            )
        if not ws and write:
            lengths = values(b"content-length")
            types = values(b"content-type")
            try:
                valid = len(lengths) <= 1 and (
                    not lengths or 0 <= int(lengths[0]) <= 8192
                )
            except ValueError:
                valid = False
            if types != ["application/json"]:
                valid = False
            body = bytearray()
            if valid:
                while True:
                    try:
                        message = await asyncio.wait_for(receive(), 5)
                    except TimeoutError:
                        valid = False
                        break
                    if message["type"] == "http.disconnect":
                        return
                    body.extend(message.get("body", b""))
                    if len(body) > 8192:
                        valid = False
                        break
                    if not message.get("more_body"):
                        break
            if not valid:
                await send(
                    {"type": "http.response.start", "status": 413, "headers": []}
                )
                return await send(
                    {
                        "type": "http.response.body",
                        "body": b'{"error":"request_size_or_type"}',
                    }
                )
            delivered = False
            original_receive = receive

            async def bounded_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {
                        "type": "http.request",
                        "body": bytes(body),
                        "more_body": False,
                    }
                return await original_receive()

            receive = bounded_receive

        async def protected_send(message):
            if message["type"] == "http.response.start":
                extra = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"cache-control", b"no-store"),
                    (
                        b"permissions-policy",
                        b"camera=(), microphone=(), geolocation=()",
                    ),
                    (
                        b"content-security-policy",
                        (
                            "default-src 'self'; script-src 'self'; style-src 'self'; "
                            "img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
                            f"frame-ancestors 'none'; form-action 'self'; connect-src 'self' ws://{self.config.authority}"
                        ).encode(),
                    ),
                ]
                message["headers"] = list(message.get("headers", [])) + extra
            await send(message)

        await self.app(scope, receive, protected_send)
