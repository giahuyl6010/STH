import subprocess
import unittest
from types import SimpleNamespace
import blocker


def fake_runner(stdout='', calls=None, fail=False):
    def run(args, **kwargs):
        if calls is not None:
            calls.append(args)
        if fail:
            raise FileNotFoundError(args[0])
        return SimpleNamespace(stdout=stdout.encode('utf-8'), returncode=0)
    return run


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.targets = {'C:/x/Chrome.lnk': 'chrome.exe', 'C:/x/Zalo.lnk': 'zalo.exe',
                        'C:/x/UniKey.lnk': 'unikey.exe', 'C:/x/Game.lnk': 'game.exe'}
        self.running = {'chrome.exe', 'unikey.exe', 'zalo.exe'}
        self.protected = blocker.protected_names(['C:/m/Spotify.exe'])

    def test_plan_splits_running_protected_and_idle(self):
        plan = blocker.make_plan(self.targets, self.targets, self.running, self.protected)
        self.assertEqual([e for _, e in plan.to_close], ['chrome.exe', 'zalo.exe'])
        self.assertEqual(plan.protected, ['C:/x/UniKey.lnk'])
        self.assertEqual(plan.not_running, ['C:/x/Game.lnk'])

    def test_music_app_is_protected_even_when_selected(self):
        plan = blocker.make_plan(['C:/m/SoundCloud.exe'], {'C:/m/SoundCloud.exe': 'soundcloud.exe'},
                                 {'soundcloud.exe'}, blocker.protected_names(['C:/m/SoundCloud.exe']))
        self.assertEqual(plan.to_close, [])
        self.assertEqual(plan.protected, ['C:/m/SoundCloud.exe'])

    def test_declined_and_unknown_targets_are_skipped(self):
        plan = blocker.make_plan(['C:/x/Chrome.lnk', 'C:/x/Mystery.lnk'], {'C:/x/Chrome.lnk': 'chrome.exe', 'C:/x/Mystery.lnk': None},
                                 {'chrome.exe'}, self.protected, declined={'C:/x/Chrome.lnk'})
        self.assertEqual(plan.to_close, [])

    def test_own_python_and_explorer_never_offered(self):
        for exe in ('python.exe', 'explorer.exe', 'unikeynt.exe'):
            self.assertIn(exe, self.protected)


class ProcessTests(unittest.TestCase):
    def test_parse_tasklist(self):
        out = '"chrome.exe","123","Console","1","100 K"\n"UniKey.exe","9","Console","1","5 K"\n'
        self.assertEqual(blocker.running_processes(fake_runner(out)), {'chrome.exe', 'unikey.exe'})

    def test_missing_tasklist_is_empty_not_crash(self):
        self.assertEqual(blocker.running_processes(fake_runner(fail=True)), set())

    def test_close_is_never_forced(self):
        calls = []
        sent = blocker.request_close(['chrome.exe', 'zalo.exe'], fake_runner(calls=calls))
        self.assertEqual(sent, ['chrome.exe', 'zalo.exe'])
        for args in calls:
            self.assertEqual(args[0], 'taskkill')
            self.assertNotIn('/F', [a.upper() for a in args])
            self.assertNotIn('/T', [a.upper() for a in args])

    def test_still_open_reports_apps_that_did_not_close(self):
        out = '"zalo.exe","1","Console","1","1 K"\n'
        self.assertEqual(blocker.still_open(['chrome.exe', 'zalo.exe'], fake_runner(out)), ['zalo.exe'])


class ResolveTests(unittest.TestCase):
    def test_exe_resolves_to_itself_without_powershell(self):
        calls = []
        self.assertEqual(blocker.resolve_targets(['C:/a/App.exe'], fake_runner(calls=calls)), {'C:/a/App.exe': 'app.exe'})
        self.assertEqual(calls, [])

    def test_lnk_uses_target_and_falls_back_to_name(self):
        out = 'C:/s/Chrome.lnk\tC:\\Program Files\\Google\\Chrome\\chrome.exe\nC:/s/Store.lnk\t\n'
        got = blocker.resolve_targets(['C:/s/Chrome.lnk', 'C:/s/Store.lnk'], fake_runner(out))
        self.assertEqual(got, {'C:/s/Chrome.lnk': 'chrome.exe', 'C:/s/Store.lnk': 'store.exe'})

    def test_powershell_failure_falls_back(self):
        got = blocker.resolve_targets(['C:/s/Zalo.lnk'], fake_runner(fail=True))
        self.assertEqual(got, {'C:/s/Zalo.lnk': 'zalo.exe'})


if __name__ == '__main__':
    unittest.main()
