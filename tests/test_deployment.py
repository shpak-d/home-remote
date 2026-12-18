"""Static configuration contracts; Docker Engine acceptance is a separate host check."""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class DeploymentTests(unittest.TestCase):
    def test_main_container_permissions(self):
        compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
        service = compose["services"]["home-remote"]
        self.assertEqual(service["container_name"], "home-remote")
        self.assertEqual(service["user"], "10001:10001")
        self.assertEqual(service["cap_drop"], ["ALL"])
        self.assertEqual(service["security_opt"], ["no-new-privileges:true"])
        self.assertTrue(service["read_only"])
        self.assertEqual(service["devices"], ["/dev/uinput:/dev/uinput:rw"])
        self.assertEqual(service["pids_limit"], 64)
        self.assertEqual(service["mem_limit"], "256m")
        self.assertEqual(service["restart"], "unless-stopped")
        self.assertNotIn("privileged", service)
        self.assertNotIn("network_mode", service)
        self.assertEqual(service["volumes"], ["data:/data"])
        self.assertEqual(len(service["ports"]), 1)

    def test_poc_isolated_and_keeps_original_test_suite(self):
        compose = yaml.safe_load(
            (ROOT / "compose.poc.yaml").read_text(encoding="utf-8")
        )
        service = compose["services"]["poc"]
        self.assertEqual(service["network_mode"], "none")
        self.assertNotIn("ports", service)
        self.assertNotIn("devices", service)
        self.assertEqual(service["build"]["dockerfile"], "Dockerfile.poc")
        dockerfile = (ROOT / "Dockerfile.poc").read_text(encoding="utf-8")
        self.assertIn(
            "tests/test_backends.py tests/test_cli.py tests/test_controller.py",
            dockerfile,
        )

    def test_usb_ir_is_opt_in_and_maps_only_one_extra_device(self):
        base = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
        override = yaml.safe_load(
            (ROOT / "compose.usb-ir.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(list(override["services"]), ["home-remote"])
        service = override["services"]["home-remote"]
        self.assertEqual(set(service), {"devices", "group_add", "environment"})
        self.assertEqual(service["environment"]["HOME_REMOTE_USB_IR_ENABLED"], "1")
        self.assertIn("HOME_REMOTE_USB_IR_GID:?", service["group_add"][0])
        (device,) = service["devices"]
        self.assertIn(
            "/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_9C:CC:01:7B:7C:E8-if00",
            device["source"],
        )
        self.assertEqual(device["permissions"], "rw")
        self.assertIn("/dev/home-remote-ir", device["target"])
        self.assertNotIn(
            "HOME_REMOTE_USB_IR_ENABLED", base["services"]["home-remote"]["environment"]
        )

    def test_no_url_credentials_or_remote_assets(self):
        html = (ROOT / "src/home_remote/static/index.html").read_text(encoding="utf-8")
        for form in ["pair", "admin", "settings"]:
            self.assertIn(f'id="{form}-form" method="post"', html)
        self.assertNotIn("https://", html)
        self.assertNotIn("http://", html)
        for path in (ROOT / "src/home_remote/static").glob("*.js"):
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("localStorage", source)
            self.assertNotIn("sessionStorage", source)
            self.assertNotIn("serviceWorker", source)

    def test_lock_files_have_hashes_and_pins(self):
        for name in [
            "requirements.txt",
            "requirements-dev.txt",
            "requirements-build.txt",
            "requirements-test.txt",
            "requirements-poc.txt",
        ]:
            text = (ROOT / name).read_text(encoding="utf-8")
            for line in text.splitlines():
                if line and not line.startswith((" ", "#", "-r")):
                    self.assertIn("==", line)
            self.assertIn("--hash=sha256:", text)


if __name__ == "__main__":
    unittest.main()
