import unittest
from session import StudySession
import parent

BOTH = ('select', 'start')


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.s = StudySession(lambda: self.now)

    def test_unknown_mode_rejected_without_state_change(self):
        with self.assertRaises(ValueError):
            self.s.start(5, 'weird')
        self.assertEqual(self.s.state, 'idle')

    def test_jail_needs_both_warnings(self):
        for given in ((), ('select',), ('start',)):
            with self.assertRaises(ValueError):
                self.s.start(5, 'jail', given)
            self.assertEqual(self.s.state, 'idle')
        self.s.start(5, 'jail', BOTH)
        self.assertEqual(self.s.state, 'running')

    def test_parent_stop_needs_verification(self):
        self.s.start(10, 'parent')
        self.now += 60
        with self.assertRaises(PermissionError):
            self.s.stop()
        self.assertEqual(self.s.state, 'running')
        self.assertEqual(self.s.stop(verified=True), 60)
        self.assertEqual(self.s.state, 'stopped')

    def test_parent_can_pause(self):
        self.s.start(10, 'parent')
        self.s.pause()
        self.assertEqual(self.s.state, 'paused')

    def test_jail_blocks_stop_pause_and_settings(self):
        self.s.start(10, 'jail', BOTH)
        self.assertFalse(self.s.can_edit_settings)
        for action in (self.s.stop, lambda: self.s.stop(verified=True), self.s.pause):
            with self.assertRaises(PermissionError):
                action()
        self.assertEqual(self.s.state, 'running')

    def test_jail_auto_completes_and_unlocks(self):
        self.s.start(1, 'jail', BOTH)
        self.now += 61
        self.s.update()
        self.assertEqual(self.s.state, 'completed')
        self.assertEqual(self.s.elapsed, 60)
        self.assertTrue(self.s.can_edit_settings)
        self.assertEqual(self.s.stop(), 60)  # nothing to block anymore
        self.assertEqual(self.s.state, 'completed')

    def test_emergency_exit_works_in_every_mode(self):
        for mode, warns in (('normal', ()), ('parent', ()), ('jail', BOTH)):
            s = StudySession(lambda: self.now)
            s.start(10, mode, warns)
            self.now += 30
            self.assertEqual(s.emergency_exit(), 30)
            self.assertEqual(s.state, 'emergency')
            self.assertTrue(s.can_edit_settings)

    def test_emergency_exit_while_paused(self):
        self.s.start(10, 'parent')
        self.now += 20
        self.s.pause()
        self.now += 999
        self.assertEqual(self.s.emergency_exit(), 20)

    def test_emergency_after_completion_keeps_completed(self):
        self.s.start(1, 'jail', BOTH)
        self.now += 100
        self.s.emergency_exit()
        self.assertEqual(self.s.state, 'completed')

    def test_can_start_again_after_emergency_and_mode_resets(self):
        self.s.start(5, 'jail', BOTH)
        self.s.emergency_exit()
        self.s.start(5)
        self.assertEqual(self.s.mode, 'normal')
        self.assertTrue(self.s.can_pause)

    def test_cancel_before_start_leaves_idle(self):
        # UI cancels a warning -> start() is never called; session stays usable.
        self.assertEqual(self.s.state, 'idle')
        self.s.start(5)
        self.assertEqual(self.s.state, 'running')


class PasswordTests(unittest.TestCase):
    def test_roundtrip_and_wrong_password(self):
        rec = parent.make_record('abcd1')
        self.assertTrue(parent.verify('abcd1', rec))
        self.assertFalse(parent.verify('abcd2', rec))
        self.assertFalse(parent.verify('', rec))

    def test_not_stored_in_plain_text_and_salted(self):
        a, b = parent.make_record('same-pass'), parent.make_record('same-pass')
        self.assertNotIn('same-pass', str(a))
        self.assertNotEqual(a['hash'], b['hash'])

    def test_short_password_rejected(self):
        with self.assertRaises(ValueError):
            parent.make_record('abc')

    def test_corrupt_record_never_verifies(self):
        for bad in (None, {}, {'salt': 'zz', 'hash': 'zz', 'iterations': 1}, {'salt': '00', 'hash': '00', 'iterations': 10**9}):
            self.assertFalse(parent.verify('abcd', bad))
            self.assertFalse(parent.has_record(bad))


if __name__ == '__main__':
    unittest.main()
