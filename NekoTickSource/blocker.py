"""Selected-app blocking: plan what to close and ask apps to close politely.

Never forces anything: no taskkill /F, no child-process kill. An app with
unsaved work shows its own "save?" prompt and may stay open; we only report it.
"""
import csv
import io
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

ALWAYS_PROTECTED = frozenset({
    'unikey.exe', 'unikeynt.exe', 'ctfmon.exe', 'explorer.exe', 'dwm.exe', 'svchost.exe',
    'csrss.exe', 'winlogon.exe', 'lsass.exe', 'services.exe', 'sihost.exe', 'taskmgr.exe',
    'searchhost.exe', 'startmenuexperiencehost.exe', 'shellexperiencehost.exe',
    'python.exe', 'pythonw.exe', 'py.exe', 'spotify.exe',
})
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

_RESOLVE_SCRIPT = r"""
param([string]$InputFile)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$paths = Get-Content -LiteralPath $InputFile -Raw -Encoding UTF8 | ConvertFrom-Json
$sh = New-Object -ComObject WScript.Shell
foreach ($p in $paths) {
  $t = ''
  try { $t = $sh.CreateShortcut($p).TargetPath } catch {}
  "$p`t$t"
}
"""


def exe_name(path):
    return PureWindowsPath(path).name.casefold()


def label(path):
    return PureWindowsPath(path).stem


def _run(args, runner=None, **kwargs):
    runner = runner or subprocess.run
    return runner(args, capture_output=True, creationflags=_NO_WINDOW, timeout=20, **kwargs)


def resolve_targets(paths, runner=None):
    """Map each selected path to the executable name it launches (or None if unknown)."""
    result, links = {}, []
    for path in paths:
        if PureWindowsPath(path).suffix.lower() == '.exe':
            result[path] = exe_name(path)
        else:
            links.append(path)
    targets = {}
    if links:
        try:
            with tempfile.TemporaryDirectory() as folder:
                data = Path(folder) / 'paths.json'
                script = Path(folder) / 'resolve.ps1'
                data.write_text(json.dumps(links), encoding='utf-8-sig')
                script.write_text(_RESOLVE_SCRIPT, encoding='utf-8-sig')
                done = _run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(script), str(data)], runner)
            for line in done.stdout.decode('utf-8', 'replace').splitlines():
                source, _, target = line.partition('\t')
                if source and target.strip().lower().endswith('.exe'):
                    targets[source] = exe_name(target.strip())
        except (OSError, subprocess.SubprocessError, AttributeError):
            pass
    for path in links:
        # Fallback for Store apps and unreadable shortcuts: guess from the shortcut name.
        result[path] = targets.get(path) or (label(path).casefold() + '.exe')
    return result


def running_processes(runner=None):
    try:
        done = _run(['tasklist', '/FO', 'CSV', '/NH'], runner)
    except (OSError, subprocess.SubprocessError, AttributeError):
        return set()
    rows = csv.reader(io.StringIO(done.stdout.decode('utf-8', 'replace')))
    return {row[0].casefold() for row in rows if row}


def protected_names(music_paths=(), extra=()):
    own = {Path(sys.executable).name.casefold()}
    music = {exe_name(p) for p in music_paths if p}
    return ALWAYS_PROTECTED | own | music | {e.casefold() for e in extra}


@dataclass
class Plan:
    to_close: list = field(default_factory=list)   # [(path, exe)]
    protected: list = field(default_factory=list)  # [path]
    not_running: list = field(default_factory=list)

    @property
    def exes(self):
        return sorted({exe for _, exe in self.to_close})


def make_plan(selected, targets, running, protected, declined=()):
    plan = Plan()
    for path in sorted(selected, key=lambda p: label(p).casefold()):
        exe = targets.get(path)
        if not exe or path in declined:
            continue
        if exe in protected:
            plan.protected.append(path)
        elif exe in running:
            plan.to_close.append((path, exe))
        else:
            plan.not_running.append(path)
    return plan


def request_close(exes, runner=None):
    """Ask each app to close (taskkill without /F). Returns exes the request was sent to."""
    sent = []
    for exe in exes:
        try:
            _run(['taskkill', '/IM', exe], runner)
            sent.append(exe)
        except (OSError, subprocess.SubprocessError):
            continue
    return sent


def still_open(exes, runner=None):
    running = running_processes(runner)
    return sorted(e for e in exes if e in running)
