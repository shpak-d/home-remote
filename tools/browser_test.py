"""Real Chromium + Uvicorn dry-run smoke tests. No physical input is produced."""

import json
import tempfile
import threading
import time
from pathlib import Path
from typing import ClassVar

import uvicorn
from playwright.sync_api import sync_playwright

from home_remote.app import create_app
from home_remote.config import Config
from home_remote.storage import Store
from home_remote.usb_ir import UsbIr


def main():
    artifacts = Path("test-artifacts")
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        config = Config(
            database=Path(directory) / "db.sqlite3",
            backend="dry-run",
            host="127.0.0.1",
            port=8806,
            network="127.0.0.0/8",
            startup_wait=0,
            usb_ir_enabled=True,
        )
        store = Store(config.database)
        store.create_admin("browser test phrase only")

        class MockIrPort:
            failure = False
            calls: ClassVar[list] = []

            def __init__(self, path):
                pass

            def check(self):
                if self.failure:
                    raise FileNotFoundError("mock missing USB")

            def exchange(self, payload, expected):
                self.calls.append(payload)
                return expected

            def close(self):
                pass

        app = create_app(config, store, usb_ir=UsbIr(config, factory=MockIrPort))
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=config.port,
                access_log=False,
                log_level="warning",
                ws="websockets",
                ws_max_size=4096,
            )
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chrome", headless=True)
                context = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    is_mobile=True,
                    has_touch=True,
                )
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                responses = []
                page.on(
                    "response",
                    lambda response: responses.append(
                        (response.url.split("?")[0], response.status)
                    ),
                )
                requests = []
                page.on("request", lambda request: requests.append(request.url))
                page.goto(config.origin)
                page.locator("#login").screenshot(
                    path=str(artifacts / "login-mobile.png")
                )
                page.locator("#login summary").click()
                page.locator("#admin-form [name=name]").fill("Browser phone")
                page.locator("#admin-form [name=password]").fill(
                    "browser test phrase only"
                )
                page.locator("#admin-form button").click()
                try:
                    page.get_by_text("Підключено", exact=True).wait_for(timeout=10000)
                except Exception:
                    page.screenshot(path=str(artifacts / "failure.png"))
                    print(
                        {
                            "status": page.locator("#status").inner_text(),
                            "errors": errors,
                            "responses": responses,
                        }
                    )
                    raise
                page.screenshot(path=str(artifacts / "touchpad-mobile.png"))
                page.locator("#pad").tap()
                page.locator("[data-tab=keyboard]").click()
                page.locator("[data-code=KEY_S]").tap()
                page.locator("[data-code=KEY_LEFTCTRL]").tap()
                page.locator("[data-code=KEY_C]").tap()
                page.locator("[data-code=KEY_LEFTCTRL]").tap()
                page.locator("#switch-layout").tap()
                page.locator("[data-tab=media]").click()
                page.locator("[data-key=KEY_VOLUMEUP]").tap()
                page.locator("[data-tab=television]").click()
                page.get_by_text("USB ІЧ доступний", exact=True).wait_for()
                assert not MockIrPort.calls, "status must not transmit"
                for command in ["power_on", "power_off", "volume_up", "volume_down"]:
                    page.locator(f"[data-tv-command={command}]").tap()
                    page.locator("#tv-result").filter(
                        has_text="передавання підтверджено"
                    ).wait_for()
                assert MockIrPort.calls == [b"1", b"0", b"+", b"-"]
                assert (
                    "Стан телевізора невідомий"
                    in page.locator("#tv-result").inner_text()
                )
                page.screenshot(path=str(artifacts / "television-mobile.png"))
                MockIrPort.failure = True
                page.locator("#tv-refresh").click()
                page.locator("#tv-status").filter(
                    has_text="Передавач недоступний"
                ).wait_for()
                assert page.locator("[data-tv-command=power_on]").is_disabled()
                MockIrPort.failure = False
                page.locator("#tv-refresh").click()
                page.get_by_text("USB ІЧ доступний", exact=True).wait_for()
                page.locator("[data-tab=settings]").click()
                page.locator("#device-name").fill("Persisted phone")
                page.locator("[name=frequency]").select_option("30")
                page.locator("#settings-form [type=submit]").click()
                page.get_by_text(
                    "Налаштування збережено для цього пристрою", exact=True
                ).wait_for()
                page.locator("#new-pin").click()
                page.locator("#pin-output small").wait_for()
                pin = page.locator("#pin-output").inner_text().splitlines()[0]
                other = browser.new_context(
                    viewport={"width": 1024, "height": 768}, has_touch=True
                )
                tablet = other.new_page()
                tablet.goto(config.origin)
                tablet.locator("#pair-form [name=name]").fill("Browser tablet")
                tablet.locator("#pair-form [name=pin]").fill(pin)
                tablet.locator("#pair-form button").click()
                tablet.get_by_text("Підключено", exact=True).wait_for()
                tablet.screenshot(path=str(artifacts / "touchpad-tablet.png"))
                page.reload()
                page.get_by_text("Підключено", exact=True).wait_for()
                page.locator("[data-tab=settings]").click()
                assert page.locator("#device-name").input_value() == "Persisted phone"
                assert page.locator("[name=frequency]").input_value() == "30"
                page.locator(".device-row").filter(
                    has_text="Browser tablet"
                ).get_by_role("button").click()
                tablet.locator("#status span").get_by_text(
                    "Потрібен вхід", exact=True
                ).wait_for(timeout=6000)
                page.set_viewport_size({"width": 844, "height": 390})
                page.locator("[data-tab=touchpad]").click()
                page.screenshot(path=str(artifacts / "touchpad-landscape.png"))
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth"
                )
                assert all(url.startswith(config.origin) for url in requests)
                assert all("?" not in url for url in requests), (
                    "credentials/query must not enter URLs"
                )
                assert not errors, errors
                assert app.state.writer.ready
                assert len(app.state.writer.state.controller.backend.frames) > 0
                result = {
                    "browser": "Chromium (installed Chrome), headless",
                    "viewports": ["390x844", "1024x768", "844x390"],
                    "checks": [
                        "admin login",
                        "cookie + WebSocket handshake",
                        "touch tap",
                        "physical keys + modifier",
                        "layout chord",
                        "media",
                        "TV mock USB status / four commands / removal / recovery",
                        "settings persistence",
                        "PIN pairing",
                        "two clients",
                        "live revocation",
                        "local requests only",
                        "no page errors",
                        "no horizontal page overflow",
                    ],
                    "backend": "dry-run",
                    "ios_physical_device": False,
                }
                (artifacts / "browser-results.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                print(json.dumps(result, ensure_ascii=True))
                other.close()
                context.close()
                browser.close()
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive(), "server did not shut down"


if __name__ == "__main__":
    main()
