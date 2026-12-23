"""macOS Liquid Glass desktop launcher & local API server for Study Helper.

Reuses the existing tested backend modules (session, storage, parent, catalog,
blocker) and serves a local web UI in Microsoft Edge app mode (zero extra
dependencies). The Tkinter UI in study_helper.py remains untouched as fallback.
"""
import argparse
import functools
import http.server
import json
import mimetypes
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
UI_DIR = BASE_DIR / 'liquid_ui'
DATA_FILE = Path(os.environ.get('LOCALAPPDATA', '.')) / 'study_helper.json'

MUSIC_APPS = ('Spotify', 'YouTube Music', 'SoundCloud')
MUSIC_URLS = {
    'Spotify': 'https://open.spotify.com',
    'YouTube Music': 'https://music.youtube.com',
    'SoundCloud': 'https://soundcloud.com',
}

from session import StudySession
from storage import read_data, write_data, valid_history, totals
from catalog import build_catalog
import parent
import blocker
from desktop_shell import DesktopShell


def detect_music():
    local = Path(os.environ.get('LOCALAPPDATA', '.'))
    roaming = Path(os.environ.get('APPDATA', '.'))
    programs = Path(os.environ.get('ProgramFiles', 'C:/Program Files'))
    candidates = {
        'Spotify': [roaming / 'Spotify/Spotify.exe', local / 'Microsoft/WindowsApps/Spotify.exe'],
        'YouTube Music': [local / 'Programs/YouTube Music/YouTube Music.exe'],
        'SoundCloud': [local / 'Programs/SoundCloud/SoundCloud.exe', programs / 'SoundCloud/SoundCloud.exe'],
    }
    return {name: next((str(p) for p in paths if p.is_file()), '') for name, paths in candidates.items()}


def shortcut_folders():
    folders = []
    for env_key, rel in (
        ('USERPROFILE', 'Desktop'),
        ('PUBLIC', 'Desktop'),
        ('APPDATA', 'Microsoft/Windows/Start Menu/Programs'),
        ('ProgramData', 'Microsoft/Windows/Start Menu/Programs'),
    ):
        base = os.environ.get(env_key)
        if base:
            p = Path(base) / rel
            if p.is_dir():
                folders.append(p)
    return folders


def find_edge():
    found = shutil.which('msedge')
    if found:
        return found
    for candidate in (
        Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'),
        Path(r'C:\Program Files\Microsoft\Edge\Application\msedge.exe'),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


class AppState:
    def __init__(self, data_path=DATA_FILE):
        self.lock = threading.Lock()
        self.data_path = Path(data_path)
        self.read_failed = False
        self.read_error = ''
        self.data = {}
        try:
            self.data = read_data(self.data_path)
        except (OSError, ValueError) as exc:
            self.read_failed = True
            self.read_error = str(exc)

        self.engine = StudySession()
        self.started_iso = None
        self.last_status = None
        self.last_completed_at = 0
        self.music_paths = detect_music()
        for name, path in (self.data.get('music_paths') or {}).items():
            if name in MUSIC_APPS and isinstance(path, str) and Path(path).is_file():
                self.music_paths[name] = path

        self.selected = [p for p in (self.data.get('selected') or []) if isinstance(p, str)]
        self.extra_apps = [p for p in (self.data.get('extra_apps') or []) if isinstance(p, str)]
        self.targets = {}
        self.declined = set()
        self.pending_close = []
        self.close_report = None
        self.scan_busy = False
        self.last_scan_ts = 0.0
        self.catalog_cache = None
        self.running_cache = set()
        self.shell = None

    def save(self):
        if self.read_failed:
            return
        self.data['selected'] = self.selected
        self.data['extra_apps'] = self.extra_apps
        self.data['music_paths'] = self.music_paths
        try:
            write_data(self.data_path, self.data)
        except OSError as exc:
            self.read_error = str(exc)

    def protected_set(self):
        return blocker.protected_names(music_paths=list(self.music_paths.values()))

    def _record_history(self, status, elapsed_seconds):
        secs = max(0, min(10800, int(round(elapsed_seconds))))
        items = valid_history(self.data.get('history', []))
        items.append({
            'date': self.started_iso or datetime.now().isoformat(timespec='seconds'),
            'seconds': secs,
            'mode': self.engine.mode,
            'status': status,
        })
        self.data['history'] = items
        self.started_iso = None
        self.last_status = status
        if status == 'completed':
            self.last_completed_at = time.time()
        self.save()

    def _check_completion_locked(self):
        if self.engine.state == 'running':
            self.engine.update()
            if self.engine.state == 'completed':
                self._record_history('completed', self.engine.duration)
                self.declined.clear()
                self.pending_close = []
                if self.shell:
                    if self.engine.mode == 'jail':
                        threading.Timer(0.1, self.shell.exit_jail_focus).start()
                    else:
                        threading.Timer(0.2, self.shell.show_main_window).start()

    def _maybe_trigger_scan_locked(self, force=False):
        if not self.engine.active or not self.selected:
            return
        now = time.monotonic()
        if self.scan_busy or (not force and now - self.last_scan_ts < 5.0):
            return
        self.scan_busy = True
        self.last_scan_ts = now
        selected_copy = list(self.selected)
        declined_copy = set(self.declined)
        protected_copy = self.protected_set()
        threading.Thread(
            target=self._run_scan_worker,
            args=(selected_copy, declined_copy, protected_copy),
            daemon=True,
        ).start()

    def _run_scan_worker(self, selected_copy, declined_copy, protected_copy):
        try:
            unknown = [p for p in selected_copy if p not in self.targets]
            new_targets = blocker.resolve_targets(unknown) if unknown else {}
            running = blocker.running_processes()
            with self.lock:
                self.targets.update(new_targets)
                self.running_cache = running
                if self.engine.active:
                    plan = blocker.make_plan(selected_copy, self.targets, running, protected_copy, declined_copy)
                    if plan.to_close and not self.pending_close:
                        self.pending_close = [
                            {'path': path, 'name': blocker.label(path), 'exe': exe}
                            for path, exe in plan.to_close
                        ]
        finally:
            with self.lock:
                self.scan_busy = False

    def _launch_music(self, maximize_once=False):
        if not self.data.get('auto_open_music', True):
            return
        choice = self.data.get('music', 'Không mở')
        if choice == 'Không mở' or not choice:
            return
        if choice == 'Liên kết tùy chỉnh':
            url = (self.data.get('music_url') or '').strip()
            if url.startswith(('http://', 'https://')):
                webbrowser.open(url)
            return
        exe = self.music_paths.get(choice, '')
        if exe and Path(exe).is_file():
            try:
                kwargs = {'creationflags': getattr(subprocess, 'CREATE_NO_WINDOW', 0)}
                if maximize_once and os.name == 'nt':
                    si = subprocess.STARTUPINFO()
                    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    si.wShowWindow = 3  # SW_MAXIMIZE (once on launch)
                    kwargs['startupinfo'] = si
                subprocess.Popen([exe], **kwargs)
                return
            except OSError:
                pass
        url = MUSIC_URLS.get(choice)
        if url:
            webbrowser.open(url)

    def get_state(self):
        with self.lock:
            self._check_completion_locked()
            self._maybe_trigger_scan_locked(force=False)
            history = valid_history(self.data.get('history', []))
            day_sec, week_sec = totals(history, datetime.now().date())
            return {
                'session': {
                    'state': self.engine.state,
                    'active': self.engine.active,
                    'mode': self.engine.mode,
                    'duration': self.engine.duration,
                    'remaining': self.engine.remaining,
                    'elapsed': self.engine.elapsed,
                    'canEditSettings': self.engine.can_edit_settings,
                    'canPause': self.engine.can_pause,
                    'lastStatus': self.last_status,
                    'lastCompletedAt': self.last_completed_at,
                },
                'preferences': {
                    'dark': bool(self.data.get('dark', True)),
                    'sound': bool(self.data.get('sound', True)),
                    'music': self.data.get('music', 'Không mở'),
                    'musicUrl': self.data.get('music_url', ''),
                    'autoOpenMusic': bool(self.data.get('auto_open_music', True)),
                    'musicDetected': {k: bool(v) for k, v in self.music_paths.items()},
                    'hasParentPassword': parent.has_record(self.data.get('parent_password')),
                },
                'history': {
                    'items': list(reversed(history[-100:])),
                    'totalCount': len(history),
                    'todaySeconds': day_sec,
                    'weekSeconds': week_sec,
                },
                'catalog': {
                    'selectedCount': len(self.selected),
                },
                'blocker': {
                    'pending': list(self.pending_close),
                    'report': self.close_report,
                },
                'storage': {
                    'path': str(self.data_path),
                    'readFailed': self.read_failed,
                    'error': self.read_error,
                },
            }

    def start_session(self, body):
        minutes = int(body.get('minutes', 25))
        mode = body.get('mode', 'normal')
        warnings = body.get('warnings', [])
        with self.lock:
            self._check_completion_locked()
            self.engine.start(minutes, mode=mode, warnings=warnings)
            self.started_iso = datetime.now().isoformat(timespec='seconds')
            self.last_status = None
            self.declined.clear()
            self.pending_close = []
            self.close_report = None
            self._maybe_trigger_scan_locked(force=True)
        threading.Thread(target=self._launch_music, kwargs={'maximize_once': (mode == 'parent')}, daemon=True).start()
        if self.shell:
            if mode == 'jail':
                threading.Timer(0.15, self.shell.enter_jail_focus).start()
            else:
                threading.Timer(0.25, self.shell.hide_main_window).start()
        return self.get_state()

    def pause_toggle(self):
        with self.lock:
            self._check_completion_locked()
            if self.engine.state == 'running':
                self.engine.pause()
            elif self.engine.state == 'paused':
                self.engine.resume()
        return self.get_state()

    def stop_session(self, body):
        password = body.get('password', '')
        with self.lock:
            self._check_completion_locked()
            if not self.engine.active:
                return self.get_state()
            if self.engine.mode == 'parent':
                record = self.data.get('parent_password')
                if not parent.has_record(record):
                    raise PermissionError('Chưa thiết lập mật khẩu Parent.')
                if not parent.verify(password, record):
                    raise PermissionError('Mật khẩu Parent chưa đúng.')
                elapsed = self.engine.stop(verified=True)
            else:
                elapsed = self.engine.stop(verified=False)
            self._record_history('stopped', elapsed)
            self.declined.clear()
            self.pending_close = []
        if self.shell:
            threading.Timer(0.15, self.shell.show_main_window).start()
        return self.get_state()

    def emergency_exit(self):
        was_jail = False
        with self.lock:
            self._check_completion_locked()
            if self.engine.active:
                was_jail = self.engine.mode == 'jail'
                elapsed = self.engine.emergency_exit()
                self._record_history('emergency', elapsed)
            self.declined.clear()
            self.pending_close = []
        if self.shell:
            if was_jail:
                threading.Timer(0.1, self.shell.exit_jail_focus).start()
            else:
                threading.Timer(0.15, self.shell.show_main_window).start()
        return self.get_state()

    def update_preferences(self, body):
        with self.lock:
            if not self.engine.can_edit_settings:
                raise PermissionError('Không thể sửa cài đặt trong chế độ Jail.')
            for key, store_key in (
                ('dark', 'dark'),
                ('sound', 'sound'),
                ('autoOpenMusic', 'auto_open_music'),
            ):
                if key in body:
                    self.data[store_key] = bool(body[key])
            if 'music' in body:
                allowed = ('Không mở',) + MUSIC_APPS + ('Liên kết tùy chỉnh',)
                if body['music'] in allowed:
                    self.data['music'] = body['music']
            if 'musicUrl' in body and isinstance(body['musicUrl'], str):
                self.data['music_url'] = body['musicUrl'].strip()
            self.save()
            dark_now = bool(self.data.get('dark', True))
        if self.shell and 'dark' in body:
            self.shell.apply_theme(dark_now)
        return self.get_state()

    def set_parent_password(self, body):
        new_pw = body.get('password', '')
        old_pw = body.get('currentPassword', '')
        with self.lock:
            existing = self.data.get('parent_password')
            if parent.has_record(existing):
                if not parent.verify(old_pw, existing):
                    raise PermissionError('Mật khẩu hiện tại chưa đúng.')
            record = parent.make_record(new_pw)
            self.data['parent_password'] = record
            self.save()
            dark_now = bool(self.data.get('dark', True))
        if self.shell and 'dark' in body:
            self.shell.apply_theme(dark_now)
        return self.get_state()

    def clear_history(self):
        with self.lock:
            self.data['history'] = []
            self.save()
            dark_now = bool(self.data.get('dark', True))
        if self.shell and 'dark' in body:
            self.shell.apply_theme(dark_now)
        return self.get_state()

    def get_catalog(self, refresh=False):
        with self.lock:
            need_scan = refresh or self.catalog_cache is None
            extras = list(self.extra_apps)
        if need_scan:
            paths = build_catalog(shortcut_folders(), extra=extras)
            running = blocker.running_processes()
            targets = blocker.resolve_targets(paths)
            with self.lock:
                self.catalog_cache = paths
                self.running_cache = running
                self.targets.update(targets)
        with self.lock:
            paths = list(self.catalog_cache or [])
            running = set(self.running_cache)
            protected = self.protected_set()
            selected_set = {p.casefold() for p in self.selected}
            seen_exe = set()
            items = []
            for p in paths:
                exe = self.targets.get(p) or (blocker.label(p).casefold() + '.exe')
                # Merge duplicate entries pointing to the same executable unless explicitly selected
                key = exe.casefold()
                if key in seen_exe and p.casefold() not in selected_set:
                    continue
                seen_exe.add(key)
                items.append({
                    'path': p,
                    'name': blocker.label(p),
                    'exe': exe,
                    'selected': p.casefold() in selected_set,
                    'running': exe in running,
                    'protected': exe in protected,
                })
            items.sort(key=lambda x: (not x['selected'], not x['running'], x['name'].casefold()))
            return {'items': items, 'selectedCount': len(self.selected)}

    def update_selection(self, body):
        paths = body.get('selected', [])
        if not isinstance(paths, list):
            raise ValueError('Danh sách chọn không hợp lệ.')
        with self.lock:
            self.selected = [p for p in paths if isinstance(p, str)]
            self.save()
            dark_now = bool(self.data.get('dark', True))
        if self.shell and 'dark' in body:
            self.shell.apply_theme(dark_now)
        return self.get_state()

    def add_manual_app(self, body):
        raw = (body.get('path') or '').strip().strip('"')
        if not raw or not Path(raw).is_file():
            raise ValueError('Không tìm thấy tệp ứng dụng. Vui lòng nhập đường dẫn .exe hoặc .lnk hợp lệ.')
        if Path(raw).suffix.lower() not in ('.exe', '.lnk'):
            raise ValueError('Chỉ hỗ trợ tệp .exe hoặc .lnk.')
        with self.lock:
            if raw.casefold() not in {p.casefold() for p in self.extra_apps}:
                self.extra_apps.append(raw)
            if raw.casefold() not in {p.casefold() for p in self.selected}:
                self.selected.append(raw)
            self.catalog_cache = None
            self.save()
        return self.get_catalog(refresh=True)

    def respond_blocker(self, body):
        action = body.get('action', 'decline')
        paths = body.get('paths', [])
        with self.lock:
            pending_map = {item['path']: item['exe'] for item in self.pending_close}
            chosen = [p for p in paths if p in pending_map] if paths else list(pending_map.keys())
            self.pending_close = []
            if action != 'close':
                self.declined.update(chosen)
                self.close_report = None
                return self.get_state()
            protected = self.protected_set()
            exes = sorted({pending_map[p] for p in chosen if pending_map[p] not in protected})
        if exes:
            blocker.request_close(exes)
            still = blocker.still_open(exes)
            with self.lock:
                self.close_report = {
                    'requested': exes,
                    'stillOpen': still,
                    'at': time.time(),
                }
        return self.get_state()


class Handler(http.server.BaseHTTPRequestHandler):
    app_state: AppState = None
    shutdown_event: threading.Event = None

    def log_message(self, format, *args):
        return  # Keep console clean

    def _send_json(self, payload, status=200):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        length = int(self.headers.get('Content-Length', '0') or '0')
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 1024 * 1024))
        return json.loads(raw.decode('utf-8'))

    def _serve_static(self, rel_path):
        target = (UI_DIR / rel_path).resolve()
        if not str(target).startswith(str(UI_DIR.resolve())) or not target.is_file():
            self.send_error(404)
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ('/', '/index.html'):
            return self._serve_static('index.html')
        if path.startswith('/assets/'):
            return self._serve_static(path[len('/assets/'):])
        if path == '/api/state':
            return self._send_json(self.app_state.get_state())
        if path == '/api/catalog':
            qs = urllib.parse.parse_qs(parsed.query)
            refresh = qs.get('refresh', ['0'])[0] == '1'
            return self._send_json(self.app_state.get_catalog(refresh=refresh))
        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            if path == '/api/session/start':
                return self._send_json(self.app_state.start_session(body))
            if path == '/api/session/pause':
                return self._send_json(self.app_state.pause_toggle())
            if path == '/api/session/stop':
                return self._send_json(self.app_state.stop_session(body))
            if path == '/api/session/emergency':
                return self._send_json(self.app_state.emergency_exit())
            if path == '/api/preferences':
                return self._send_json(self.app_state.update_preferences(body))
            if path == '/api/parent-password':
                return self._send_json(self.app_state.set_parent_password(body))
            if path == '/api/history/clear':
                return self._send_json(self.app_state.clear_history())
            if path == '/api/catalog/select':
                return self._send_json(self.app_state.update_selection(body))
            if path == '/api/catalog/add':
                return self._send_json(self.app_state.add_manual_app(body))
            if path == '/api/blocker/respond':
                return self._send_json(self.app_state.respond_blocker(body))
            if path == '/api/shutdown':
                self._send_json({'ok': True})
                if self.shutdown_event:
                    self.shutdown_event.set()
                return
            self.send_error(404)
        except PermissionError as exc:
            self._send_json({'error': str(exc)}, status=403)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self._send_json({'error': str(exc)}, status=400)
        except Exception as exc:
            self._send_json({'error': f'Lỗi máy chủ: {exc}'}, status=500)


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server(port=0, data_path=DATA_FILE, with_shell=False):
    state = AppState(data_path=data_path)
    shutdown_event = threading.Event()
    if with_shell:
        state.shell = DesktopShell(state.get_state, on_quit=shutdown_event.set)
    handler = type('BoundHandler', (Handler,), {'app_state': state, 'shutdown_event': shutdown_event})
    server = ThreadedHTTPServer(('127.0.0.1', port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port, shutdown_event, state


def open_app_window(url):
    edge = find_edge()
    if edge:
        try:
            return subprocess.Popen([
                edge,
                f'--app={url}',
                '--window-size=1040,780',
            ])
        except OSError:
            pass
    webbrowser.open(url)
    return None


class WindowAPI:
    """JS bridge exposed to window.pywebview.api for frameless Liquid Glass chrome."""

    def __init__(self, get_window):
        self._get_window = get_window
        self._maximized = False

    def minimize(self):
        win = self._get_window()
        if win:
            win.minimize()

    def toggle_maximize(self):
        win = self._get_window()
        if not win:
            return
        if self._maximized:
            win.restore()
            self._maximized = False
        else:
            win.maximize()
            self._maximized = True

    def hide_to_tray(self):
        win = self._get_window()
        if win:
            win.hide()


class WebviewShell:
    """Coordinates a frameless pywebview window with pystray + detached FloatingOverlay."""

    def __init__(self, get_state_fn, on_quit):
        import desktop_shell
        self._ds = desktop_shell
        self.get_state_fn = get_state_fn
        self.on_quit = on_quit
        self.window = None
        self.tray = None
        self.overlay = desktop_shell.FloatingOverlay(get_state_fn)
        self._quitting = False
        self._jail_focus = False

    def start(self):
        self.overlay.start()
        threading.Thread(target=self._apply_rounded_corners, daemon=True).start()
        threading.Thread(target=self._jail_focus_loop, daemon=True).start()
        if self._ds.HAS_TRAY:
            threading.Thread(target=self._run_tray, daemon=True).start()

    def _jail_focus_loop(self):
        """Gently keep Study Helper focused while a voluntary Jail session is active."""
        while not self._quitting:
            if self._jail_focus and self.window:
                try:
                    sess = self.get_state_fn().get('session', {})
                    if not (sess.get('active') and sess.get('mode') == 'jail'):
                        self.exit_jail_focus()
                    else:
                        hwnd = self._ds.find_window_by_title('Study Helper')
                        u32 = self._ds._user32
                        if hwnd and u32:
                            fg = u32.GetForegroundWindow()
                            if fg and fg != hwnd:
                                u32.ShowWindow(hwnd, self._ds.SW_SHOW)
                                u32.SetForegroundWindow(hwnd)
                except Exception:
                    pass
            time.sleep(0.8)

    def enter_jail_focus(self):
        self._jail_focus = True
        if self.window:
            try:
                self.window.show()
                self.window.on_top = True
                self.window.toggle_fullscreen()
            except Exception:
                pass

    def exit_jail_focus(self):
        if not self._jail_focus:
            return
        self._jail_focus = False
        if self.window:
            try:
                self.window.on_top = False
                self.window.toggle_fullscreen()
            except Exception:
                pass

    def _apply_rounded_corners(self):
        """Clip outer 4 corners with SetWindowRgn so clicks inside the window NEVER pass through."""
        last_size = None
        hwnd = None
        while not self._quitting:
            if not hwnd:
                hwnd = self._ds.find_window_by_title('Study Helper')
                if hwnd:
                    self._ds.style_titlebar(hwnd, dark=bool(self.get_state_fn().get('preferences', {}).get('dark', True)))
            if hwnd and self._ds._user32 and self._ds._user32.IsWindow(hwnd):
                rect = self._ds.wintypes.RECT()
                if self._ds._user32.GetWindowRect(hwnd, self._ds.ctypes.byref(rect)):
                    size = (rect.right - rect.left, rect.bottom - rect.top, bool(self._ds._user32.IsZoomed(hwnd)))
                    if size != last_size:
                        last_size = size
                        self._ds.round_window_corners(hwnd, radius=22)
            else:
                hwnd = None
            time.sleep(0.25)

    def stop(self):
        self._quitting = True
        self.overlay.stop()
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass

    def apply_theme(self, _dark):
        pass  # Frameless header is rendered natively in HTML/CSS

    def hide_main_window(self):
        if self.window:
            try:
                self.window.hide()
            except Exception:
                pass

    def show_main_window(self):
        if self.window:
            try:
                self.window.show()
                self.window.restore()
            except Exception:
                pass

    def close_main_window(self):
        self._quitting = True
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass

    def _run_tray(self):
        import pystray

        def on_open(icon, item):
            self.show_main_window()

        def on_exit(icon, item):
            self.on_quit()

        menu = pystray.Menu(
            pystray.MenuItem('Mở Study Helper', on_open, default=True),
            pystray.MenuItem('Thoát', on_exit),
        )
        self.tray = pystray.Icon('StudyHelper', self._ds.make_tray_image(), 'Study Helper', menu)
        try:
            self.tray.run()
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description='Study Helper — Liquid Glass UI')
    parser.add_argument('--port', type=int, default=0, help='Local port (0 = auto)')
    parser.add_argument('--no-open', action='store_true', help='Do not launch a window automatically')
    parser.add_argument('--browser', action='store_true', help='Fallback to Edge app window instead of pywebview')
    args = parser.parse_args()

    use_webview = False
    if not args.no_open and not args.browser:
        try:
            import webview
            use_webview = True
        except ImportError:
            use_webview = False

    server, port, shutdown_event, state = start_server(port=args.port, with_shell=False)
    url = f'http://127.0.0.1:{port}/'
    print(f'Study Helper Liquid Glass đang chạy tại {url}')

    if use_webview:
        import webview

        shell = WebviewShell(state.get_state, on_quit=shutdown_event.set)
        state.shell = shell
        api = WindowAPI(lambda: shell.window)
        window = webview.create_window(
            'Study Helper',
            url,
            js_api=api,
            width=1040,
            height=740,
            min_size=(760, 560),
            frameless=True,
            transparent=False,
            easy_drag=False,
            background_color='#070b14',
        )
        shell.window = window

        def on_closing():
            if shell._jail_focus and not shell._quitting:
                return False
            if not shell._quitting:
                window.hide()
                return False
            return True

        window.events.closing += on_closing
        shell.start()

        def watch_quit():
            while not shutdown_event.is_set():
                time.sleep(0.25)
            shell.close_main_window()

        threading.Thread(target=watch_quit, daemon=True).start()
        try:
            webview.start(gui='edgechromium')
        finally:
            shell.stop()
            server.shutdown()
            server.server_close()
        return

    # Fallback: Edge --app mode
    edge_procs = []

    def reopen_window():
        proc = open_app_window(url)
        if proc:
            edge_procs.append(proc)

    if not args.no_open:
        shell = DesktopShell(state.get_state, on_quit=shutdown_event.set, on_reopen=reopen_window)
        state.shell = shell
        reopen_window()
        shell.start()

    try:
        while not shutdown_event.is_set():
            time.sleep(0.35)
    except KeyboardInterrupt:
        pass
    finally:
        if state.shell:
            state.shell.close_main_window()
            state.shell.stop()
        for proc in edge_procs:
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
