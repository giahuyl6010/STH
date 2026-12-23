import unittest
from session import StudySession


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.session = StudySession(lambda: self.now)

    def test_pause_resume(self):
        self.session.start(2)
        self.now += 30
        self.session.pause()
        self.now += 500
        self.assertEqual(self.session.update(), 90)
        self.session.resume()
        self.now += 90
        self.session.update()
        self.assertEqual(self.session.state, 'completed')
        self.assertEqual(self.session.elapsed, 120)

    def test_early_stop(self):
        self.session.start(1)
        self.now += 12
        self.assertEqual(self.session.stop(), 12)
        self.assertEqual(self.session.state, 'stopped')

    def test_invalid_duration_and_duplicate_start(self):
        for minutes in (0, 181, -1, 1.5):
            with self.assertRaises(ValueError):
                self.session.start(minutes)
        self.session.start(1)
        with self.assertRaises(ValueError):
            self.session.start(2)


if __name__ == '__main__':
    unittest.main()
