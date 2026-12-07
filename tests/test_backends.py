from types import SimpleNamespace
import unittest
from unittest.mock import patch

from home_remote_poc.backends import UInputBackend, _write_only_class
from home_remote_poc.codes import BUTTONS, CAPABILITIES, DEVICE_NAMES, KEYS


class FakeUInput:
    instances = []
    fail_keyboard = False

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.events = []
        self.closed = False
        if self.fail_keyboard and kwargs["name"] == "Home Remote Keyboard":
            raise OSError("keyboard setup failed")
        # Simulate the actual evdev constructor's optional event discovery.
        self.device = self._find_device(123)
        self.instances.append(self)

    def _find_device(self, fd):
        raise AssertionError("must never discover/open /dev/input")

    def write(self, *event):
        self.events.append(event)

    def syn(self):
        self.events.append((0, 0, 0))

    def close(self):
        self.closed = True


class BackendTests(unittest.TestCase):
    def setUp(self):
        FakeUInput.instances = []
        FakeUInput.fail_keyboard = False
        constants = dict(KEYS)
        constants.update(BTN_LEFT=272, BTN_RIGHT=273, BTN_MIDDLE=274, REL_X=0, REL_Y=1, REL_WHEEL=8, REL_HWHEEL=6)
        self.module = SimpleNamespace(UInput=FakeUInput, ecodes=SimpleNamespace(**constants))

    def create(self, version="2.0.0"):
        with patch("home_remote_poc.backends.sys.platform", "linux"), \
                patch("home_remote_poc.backends.os.getuid", return_value=10001, create=True), \
                patch("home_remote_poc.backends.os.geteuid", return_value=10001, create=True), \
                patch("home_remote_poc.backends.os.stat", return_value=SimpleNamespace(st_mode=0o020660)), \
                patch("home_remote_poc.backends.metadata.version", return_value=version), \
                patch.dict("sys.modules", {"evdev": self.module}):
            return UInputBackend()

    def test_optional_discovery_is_disabled_by_override(self):
        device = _write_only_class(FakeUInput)(name="example")
        self.assertIsNone(device.device)

    def test_two_separate_devices_and_only_uinput_devnode(self):
        backend = self.create()
        self.assertEqual([ui.kwargs["name"] for ui in FakeUInput.instances], list(DEVICE_NAMES.values()))
        for kind, ui in zip(DEVICE_NAMES, FakeUInput.instances):
            self.assertEqual(ui.kwargs["devnode"], "/dev/uinput")
            self.assertEqual(ui.kwargs["events"], CAPABILITIES[kind])
            self.assertIsNone(ui.device)
        backend.frame("mouse", [(2, 0, 3), (2, 1, -2)])
        self.assertEqual(FakeUInput.instances[0].events, [(2, 0, 3), (2, 1, -2), (0, 0, 0)])
        self.assertEqual(FakeUInput.instances[1].events, [])
        backend.close()
        backend.close()
        self.assertTrue(all(ui.closed for ui in FakeUInput.instances))

    def test_partial_device_creation_closes_first_device(self):
        FakeUInput.fail_keyboard = True
        with self.assertRaises(OSError):
            self.create()
        self.assertEqual(len(FakeUInput.instances), 1)
        self.assertTrue(FakeUInput.instances[0].closed)

    def test_real_backend_rejects_wrong_uid_before_open(self):
        with patch("home_remote_poc.backends.sys.platform", "linux"), \
                patch("home_remote_poc.backends.os.getuid", return_value=0, create=True), \
                patch("home_remote_poc.backends.os.stat") as node:
            with self.assertRaisesRegex(RuntimeError, "UID 10001"):
                UInputBackend()
            node.assert_not_called()

    def test_abi_mismatch_fails_before_creating_devices(self):
        self.module.ecodes.KEY_B = 31
        with self.assertRaisesRegex(RuntimeError, "ABI mismatch"):
            self.create()
        self.assertEqual(FakeUInput.instances, [])

    def test_wrong_effective_uid_fails_before_any_device_access(self):
        with patch("home_remote_poc.backends.sys.platform", "linux"), \
                patch("home_remote_poc.backends.os.getuid", return_value=10001, create=True), \
                patch("home_remote_poc.backends.os.geteuid", return_value=0, create=True), \
                patch("home_remote_poc.backends.os.stat") as node:
            with self.assertRaisesRegex(RuntimeError, "UID 10001"):
                UInputBackend()
            node.assert_not_called()

    def test_wrong_evdev_version_rejects_private_hook_before_creation(self):
        with self.assertRaisesRegex(RuntimeError, "evdev==2.0.0"):
            self.create(version="1.9.3")
        self.assertEqual(FakeUInput.instances, [])

    def test_all_devices_close_even_if_one_close_fails(self):
        backend = self.create()

        def fail():
            raise OSError("close failed")

        FakeUInput.instances[0].close = fail
        with self.assertRaises(RuntimeError):
            backend.close()
        self.assertTrue(FakeUInput.instances[1].closed)
