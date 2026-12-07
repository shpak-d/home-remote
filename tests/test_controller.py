import unittest

from home_remote_poc.backends import DryRunBackend
from home_remote_poc.codes import BUTTONS, EV_KEY, EV_REL, EV_SYN, KEYS, REL_HWHEEL, REL_WHEEL
from home_remote_poc.controller import Controller


def key_events(backend):
    return [(device, code, value) for device, frame in backend.frames
            for kind, code, value in frame if kind == EV_KEY]


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.backend = DryRunBackend()
        self.control = Controller(self.backend)

    def tearDown(self):
        self.control.close()

    def test_motion_uses_one_mouse_frame_and_syn(self):
        self.control.move(-12, 7)
        self.assertEqual(self.backend.frames, [("mouse", ((EV_REL, 0, -12), (EV_REL, 1, 7), (EV_SYN, 0, 0)))])

    def test_both_scroll_axes_preserve_signed_detents(self):
        self.control.scroll(-2, 3)
        self.assertEqual(self.backend.frames[0][1], ((EV_REL, REL_HWHEEL, -2), (EV_REL, REL_WHEEL, 3), (0, 0, 0)))

    def test_tap_is_balanced_on_each_mouse_button(self):
        for code in BUTTONS.values():
            self.control.tap("mouse", code)
        self.assertEqual(key_events(self.backend), [event for code in BUTTONS.values()
                                                  for event in (("mouse", code, 1), ("mouse", code, 0))])
        self.assertEqual(self.control.held, ())

    def test_physical_key_b_is_not_alphabet_arithmetic(self):
        self.control.tap("keyboard", KEYS["KEY_B"])
        self.assertEqual(key_events(self.backend), [("keyboard", 48, 1), ("keyboard", 48, 0)])

    def test_duplicate_down_and_up_are_idempotent(self):
        for _ in range(3):
            self.control.down("keyboard", 42)
        self.control.up("keyboard", 42)
        self.control.up("keyboard", 42)
        self.assertEqual(key_events(self.backend), [("keyboard", 42, 1), ("keyboard", 42, 0)])

    def test_chord_releases_in_reverse_order(self):
        self.control.chord([29, 42, 30])
        self.assertEqual(key_events(self.backend), [("keyboard", code, value)
                                                  for code, value in ((29, 1), (42, 1), (30, 1), (30, 0), (42, 0), (29, 0))])

    def test_chord_preserves_preexisting_modifier(self):
        self.control.down("keyboard", 29)
        self.control.chord([29, 30])
        self.assertEqual(self.control.held, (("keyboard", 29),))
        self.assertEqual(key_events(self.backend), [("keyboard", 29, 1), ("keyboard", 30, 1), ("keyboard", 30, 0)])

    def test_tap_of_held_key_is_rejected_without_changing_state(self):
        self.control.down("mouse", 272)
        with self.assertRaises(ValueError):
            self.control.tap("mouse", 272)
        self.assertEqual(self.control.held, (("mouse", 272),))

    def test_invalid_chord_is_atomic(self):
        for codes in ([29], [29, 29], [30, 29], [29, 42], [29, 999], [29, 30, 31]):
            with self.subTest(codes=codes), self.assertRaises(ValueError):
                self.control.chord(codes)
        self.assertEqual(self.backend.frames, [])

    def test_invalid_inputs_never_emit_events(self):
        for value in (True, 1.5, "1", 1001, -1001):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.control.move(value, 0)
        for value in (11, -11, False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.control.scroll(0, value)
        for device, code in (("mouse", 30), ("keyboard", 272), ("other", 30), ("keyboard", True)):
            with self.assertRaises(ValueError):
                self.control.down(device, code)
        self.assertEqual(self.backend.frames, [])

    def test_release_all_crosses_devices_in_reverse_press_order(self):
        self.control.down("keyboard", 29)
        self.control.down("mouse", 272)
        self.control.down("keyboard", 42)
        self.control.release_all()
        self.control.release_all()
        self.assertEqual(key_events(self.backend)[-3:], [("keyboard", 42, 0), ("mouse", 272, 0), ("keyboard", 29, 0)])
        self.assertFalse(self.control.held)

    def test_exception_during_hold_releases_only_added_keys(self):
        self.control.down("keyboard", 29)
        with self.assertRaisesRegex(RuntimeError, "experiment"):
            with self.control.holding([29, 42], [272]):
                raise RuntimeError("experiment")
        self.assertEqual(self.control.held, (("keyboard", 29),))
        self.assertEqual(key_events(self.backend)[-2:], [("mouse", 272, 0), ("keyboard", 42, 0)])

    def test_duplicate_hold_validates_before_any_press(self):
        with self.assertRaises(ValueError):
            with self.control.holding([29, 29], []):
                self.fail("must reject before entering")
        self.assertEqual(self.backend.frames, [])

    def test_context_closes_on_keyboard_interrupt(self):
        with self.assertRaises(KeyboardInterrupt):
            with self.control:
                self.control.down("keyboard", 42)
                raise KeyboardInterrupt
        self.assertTrue(self.backend.closed)
        self.assertEqual(key_events(self.backend)[-1], ("keyboard", 42, 0))

    def test_close_is_idempotent_and_forbids_further_actions(self):
        self.control.close()
        self.control.close()
        with self.assertRaises(RuntimeError):
            self.control.move(1, 2)


class FailureTests(unittest.TestCase):
    def test_partial_down_failure_is_tracked_and_released(self):
        class FailOnce(DryRunBackend):
            failed = False

            def frame(self, device, events):
                super().frame(device, events)
                if events[0][2] == 1 and not self.failed:
                    self.failed = True
                    raise OSError("partial write")

        backend = FailOnce()
        control = Controller(backend)
        with self.assertRaises(OSError):
            control.down("keyboard", 42)
        self.assertTrue(control.held)
        control.close()
        self.assertEqual(key_events(backend), [("keyboard", 42, 1), ("keyboard", 42, 0)])
        self.assertTrue(backend.closed)

    def test_one_failed_release_does_not_skip_other_keys_or_device_close(self):
        class FailUp(DryRunBackend):
            def frame(self, device, events):
                if events == [(EV_KEY, 42, 0)]:
                    raise OSError("release failed")
                super().frame(device, events)

        backend = FailUp()
        control = Controller(backend)
        control.down("keyboard", 29)
        control.down("keyboard", 42)
        with self.assertRaises(RuntimeError):
            control.close()
        self.assertTrue(backend.closed)
        self.assertIn(("keyboard", 29, 0), key_events(backend))
        self.assertEqual(control.held, (("keyboard", 42),))

    def test_chord_failure_unwinds_all_new_modifiers(self):
        class FailMain(DryRunBackend):
            def frame(self, device, events):
                super().frame(device, events)
                if events == [(EV_KEY, 30, 1)]:
                    raise OSError("main key failed after write")

        backend = FailMain()
        control = Controller(backend)
        with self.assertRaises(OSError):
            control.chord([29, 42, 30])
        self.assertEqual(control.held, ())
        self.assertEqual(key_events(backend)[-3:], [("keyboard", 30, 0), ("keyboard", 42, 0), ("keyboard", 29, 0)])
        control.close()
