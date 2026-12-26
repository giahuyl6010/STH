"""Liquid Glass desktop launcher & local API server for Study Helper.

Core architecture:
- Python-owned monotonic clock thread drives session countdown, history saving,
  and auto-unlock independently of JavaScript (so UI freezes never trap the user).
- Lock-free overlay snapshot keeps FloatingOverlay responsive with zero deadlocks.
- Both Jail and Parent modes use full focus lock (fullscreen primary display,
  secondary monitor curtains, WH_KEYBOARD_LL keyboard blocker,
  0.5s focus reclaim); Parent additionally supports password unlock.
- Local music library backend serves local audio files with HTTP Range streaming.
- Frameless pywebview window with sharp clean edges, native Win32 Maximize /
  Restore Down, and edge/corner resizing.
"""
import argparse
import http.server
import json
import mimetypes
import os
import re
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

from session import StudySession
from storage import read_data, write_data, valid_history, totals
import parent
import lock_guard
import single_instance
from floating_island import FloatingIslandWindow
from music_library import (
    AUDIO_EXTENSIONS,
    MUSIC_DOWNLOAD_LINKS,
    MusicLibrary,
    _sanitize_filename,
    _unique_dest_path,
    default_music_folder,
    guess_audio_mime,
    open_download_link,
    open_folder_in_explorer,
)
from desktop_shell import (
    DesktopShell,
    apply_window_icon,
    find_window_by_title,
    get_cursor_pos,
    get_window_rect,
    get_work_area,
    is_window_maximized,
    is_window_visible,
    set_app_user_model_id,
    set_window_bounds,
    start_window_resize,
    toggle_maximize_hwnd,
)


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


ALLOWED_WALLPAPERS = ('aurora', 'waves', 'stardust', 'pulse', 'static')
ALLOWED_ACCENTS = ('ocean', 'sakura', 'emerald', 'sunset', 'violet', 'gold')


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
        self.music_lib = MusicLibrary()
        self.started_iso = None
        self.last_status = None
        self.last_completed_at = 0.0
        self.current_tab = 'session'
        self.window_hidden = False
        self.shell = None
        self._stop_clock = threading.Event()

        # Lock-free snapshot read by FloatingOverlay on the Tk thread
        self._overlay_snapshot = {
            'active': False,
            'paused': False,
            'mode': 'normal',
            'duration': 0,
            'remaining': 0,
            'dark': bool(self.data.get('dark', True)),
            'lang': self.data.get('lang', 'vi') if self.data.get('lang') in ('vi', 'en') else 'vi',
            'showOverlay': False,
        }

        if not self.data.get('music_folder'):
            default_dir = default_music_folder()
            if default_dir:
                self.data['music_folder'] = default_dir

        # Detached native Dynamic Island state & command queue
        self._island_lock = threading.Lock()
        self._island_cmds = []
        self._island_state = {
            'detached': False,  # Always start docked in-app; user detaches when playing music
            'title': '',
            'artist': '',
            'cover': '',
            'url': '',
            'playing': False,
            'currentTime': 0.0,
            'duration': 0.0,
            'volume': 80,
            'shuffle': False,
            'favorite': False,
            'accent': self.data.get('accent', 'ocean'),
            'lang': self.data.get('lang', 'vi'),
            'motion': bool(self.data.get('motion', True)),
        }

        self._clock_thread = threading.Thread(target=self._clock_loop, daemon=True)
        self._clock_thread.start()

    def get_island_snapshot(self):
        with self._island_lock:
            return dict(self._island_state)

    def update_island_state(self, body):
        with self._island_lock:
            for key in ('title', 'artist', 'url'):
                if key in body and isinstance(body[key], str):
                    self._island_state[key] = body[key]
            if 'cover' in body and isinstance(body['cover'], str):
                self._island_state['cover'] = body['cover']
            if 'playing' in body:
                self._island_state['playing'] = bool(body['playing'])
            if 'currentTime' in body:
                try:
                    self._island_state['currentTime'] = float(body['currentTime'] or 0.0)
                except (TypeError, ValueError):
                    pass
            if 'duration' in body:
                try:
                    self._island_state['duration'] = float(body['duration'] or 0.0)
                except (TypeError, ValueError):
                    pass
            if 'volume' in body:
                try:
                    self._island_state['volume'] = max(0, min(100, int(body['volume'])))
                except (TypeError, ValueError):
                    pass
            if 'shuffle' in body:
                self._island_state['shuffle'] = bool(body['shuffle'])
            if 'favorite' in body:
                self._island_state['favorite'] = bool(body['favorite'])
            self._island_state['accent'] = self.data.get('accent', 'ocean')
            self._island_state['lang'] = self.data.get('lang', 'vi')
            self._island_state['dark'] = bool(self.data.get('dark', True))
            self._island_state['motion'] = bool(self.data.get('motion', True))
            detached = self._island_state['detached']
            cmds = self._island_cmds
            self._island_cmds = []
        return {'detached': detached, 'cmds': cmds}

    def get_island_snapshot_payload(self, client_cover_key=''):
        with self._island_lock:
            snap = dict(self._island_state)
        cover = snap.pop('cover', '') or ''
        cover_key = (cover[:64] + ':' + str(len(cover))) if cover else ''
        cover_changed = cover_key != (client_cover_key or '')
        snap['coverKey'] = cover_key
        snap['coverChanged'] = cover_changed
        if cover_changed:
            snap['cover'] = cover
        return snap

    def set_island_detached(self, detached):
        flag = bool(detached)
        with self._island_lock:
            self._island_state['detached'] = flag
        with self.lock:
            self.data['island_detached'] = flag
            self.save()
        return {'detached': flag}

    def save_island_pos(self, x, y):
        with self.lock:
            self.data['island_x'] = int(x)
            self.data['island_y'] = int(y)
            self.save()

    def queue_island_cmd(self, cmd):
        if not isinstance(cmd, dict):
            return
        ctype = cmd.get('type')
        if ctype == 'reattach':
            self.set_island_detached(False)
            return
        with self._island_lock:
            self._island_cmds.append(cmd)
            if len(self._island_cmds) > 40:
                self._island_cmds = self._island_cmds[-40:]

    def stop_background(self):
        self._stop_clock.set()

    def get_overlay_snapshot(self):
        """Lock-free snapshot read for Tkinter overlay thread."""
        return self._overlay_snapshot

    def _refresh_snapshot_locked(self):
        active = self.engine.active
        show_overlay = active and (self.window_hidden or self.current_tab != 'session')
        self._overlay_snapshot = {
            'active': active,
            'paused': self.engine.state == 'paused',
            'mode': self.engine.mode,
            'duration': self.engine.duration,
            'remaining': self.engine.remaining,
            'dark': bool(self.data.get('dark', True)),
            'lang': self.data.get('lang', 'vi') if self.data.get('lang') in ('vi', 'en') else 'vi',
            'showOverlay': show_overlay,
        }

    def _clock_loop(self):
        """Authoritative Python-owned timer loop (independent of JS)."""
        while not self._stop_clock.is_set():
            unlock_mode = None
            with self.lock:
                if self.engine.state == 'running':
                    self.engine.update()
                    if self.engine.state == 'completed':
                        finished_mode = self.engine.mode
                        self._record_history('completed', self.engine.duration)
                        unlock_mode = finished_mode
                self._refresh_snapshot_locked()
            if unlock_mode and self.shell:
                if unlock_mode in ('jail', 'parent'):
                    self.shell.exit_lock_mode()
                else:
                    self.shell.show_main_window()
            time.sleep(0.20)

    def save(self):
        if self.read_failed:
            return
        try:
            write_data(self.data_path, self.data)
        except OSError as exc:
            self.read_error = str(exc)

    def _record_history(self, status, elapsed_seconds):
        secs = max(0, min(86400, int(round(elapsed_seconds))))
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
                finished_mode = self.engine.mode
                self._record_history('completed', self.engine.duration)
                if self.shell:
                    if finished_mode in ('jail', 'parent'):
                        threading.Timer(0.05, self.shell.exit_lock_mode).start()
                    else:
                        threading.Timer(0.15, self.shell.show_main_window).start()
        self._refresh_snapshot_locked()

    def set_current_tab(self, tab):
        with self.lock:
            if isinstance(tab, str) and tab:
                self.current_tab = tab
                self._refresh_snapshot_locked()

    def set_window_hidden(self, hidden):
        with self.lock:
            self.window_hidden = bool(hidden)
            self._refresh_snapshot_locked()

    def get_state(self):
        with self.lock:
            self._check_completion_locked()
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
                    'canPause': self.engine.can_pause and self.engine.mode == 'normal',
                    'lastStatus': self.last_status,
                    'lastCompletedAt': self.last_completed_at,
                },
                'preferences': {
                    'dark': bool(self.data.get('dark', True)),
                    'lang': self.data.get('lang', 'vi') if self.data.get('lang') in ('vi', 'en') else 'vi',
                    'motion': bool(self.data.get('motion', True)),
                    'wallpaper': self.data.get('wallpaper', 'aurora') if self.data.get('wallpaper', 'aurora') in ALLOWED_WALLPAPERS else 'aurora',
                    'accent': self.data.get('accent', 'ocean') if self.data.get('accent', 'ocean') in ALLOWED_ACCENTS else 'ocean',
                    'sound': bool(self.data.get('sound', True)),
                    'volume': int(self.data.get('volume', 70)),
                    'musicFolder': self.data.get('music_folder', ''),
                    'hasParentPassword': parent.has_record(self.data.get('parent_password')),
                    'downloadLinks': {
                        str(k): v['label'] for k, v in MUSIC_DOWNLOAD_LINKS.items()
                    },
                },
                'history': {
                    'items': list(reversed(history[-150:])),
                    'totalCount': len(history),
                    'todaySeconds': day_sec,
                    'weekSeconds': week_sec,
                },
                'storage': {
                    'path': str(self.data_path),
                    'readFailed': self.read_failed,
                    'error': self.read_error,
                },
            }

    def start_session(self, body):
        mode = body.get('mode', 'normal')
        warnings = body.get('warnings', [])
        if 'seconds' in body and body['seconds'] is not None:
            seconds = int(body['seconds'])
        else:
            seconds = int(body.get('minutes', 25)) * 60
        with self.lock:
            self._check_completion_locked()
            if mode == 'parent' and not parent.has_record(self.data.get('parent_password')):
                raise PermissionError('Hãy thiết lập mật khẩu Parent trong Cài đặt trước khi bắt đầu.')
            self.engine.start_seconds(seconds, mode=mode, warnings=warnings)
            self.started_iso = datetime.now().isoformat(timespec='seconds')
            self.last_status = None
            self._refresh_snapshot_locked()
        if self.shell:
            if mode in ('jail', 'parent'):
                threading.Timer(0.12, lambda: self.shell.enter_lock_mode(mode)).start()
            else:
                # Normal mode keeps window open (overlay shows when user switches tab or closes to tray)
                pass
        return self.get_state()

    def pause_toggle(self):
        with self.lock:
            self._check_completion_locked()
            if self.engine.state == 'running':
                if self.engine.mode != 'normal':
                    raise PermissionError('Chế độ này không cho phép tạm dừng.')
                self.engine.pause()
            elif self.engine.state == 'paused':
                self.engine.resume()
            self._refresh_snapshot_locked()
        return self.get_state()

    def stop_session(self, body):
        password = body.get('password', '')
        was_locked = False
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
                was_locked = True
                elapsed = self.engine.stop(verified=True)
            elif self.engine.mode == 'jail':
                raise PermissionError('Chế độ Jail không có nút dừng thông thường.')
            else:
                elapsed = self.engine.stop(verified=False)
            self._record_history('stopped', elapsed)
            self._refresh_snapshot_locked()
        if self.shell:
            if was_locked:
                threading.Timer(0.08, self.shell.exit_lock_mode).start()
            else:
                threading.Timer(0.08, self.shell.show_main_window).start()
        return self.get_state()

    def emergency_exit(self):
        was_locked = False
        with self.lock:
            self._check_completion_locked()
            if self.engine.active:
                was_locked = self.engine.mode in ('jail', 'parent')
                elapsed = self.engine.emergency_exit()
                self._record_history('emergency', elapsed)
            self._refresh_snapshot_locked()
        if self.shell:
            if was_locked:
                threading.Timer(0.05, self.shell.exit_lock_mode).start()
            else:
                threading.Timer(0.08, self.shell.show_main_window).start()
        return self.get_state()

    def update_preferences(self, body):
        with self.lock:
            if not self.engine.can_edit_settings:
                raise PermissionError('Không thể sửa cài đặt trong chế độ Jail.')
            for key, store_key in (
                ('dark', 'dark'),
                ('motion', 'motion'),
                ('sound', 'sound'),
                ('bell', 'sound'),
            ):
                if key in body:
                    self.data[store_key] = bool(body[key])
            if 'lang' in body and body['lang'] in ('vi', 'en'):
                self.data['lang'] = body['lang']
            if 'wallpaper' in body and body['wallpaper'] in ALLOWED_WALLPAPERS:
                self.data['wallpaper'] = body['wallpaper']
            if 'accent' in body and body['accent'] in ALLOWED_ACCENTS:
                self.data['accent'] = body['accent']
            if 'volume' in body:
                try:
                    vol = max(0, min(100, int(body['volume'])))
                    self.data['volume'] = vol
                except (TypeError, ValueError):
                    pass
            if 'musicFolder' in body and isinstance(body['musicFolder'], str):
                self.data['music_folder'] = body['musicFolder'].strip()
            self.save()
            dark_now = bool(self.data.get('dark', True))
            self._refresh_snapshot_locked()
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
            self.data['parent_password'] = parent.make_record(new_pw)
            self.save()
        return self.get_state()

    def clear_history(self):
        with self.lock:
            self.data['history'] = []
            self.save()
        return self.get_state()

    def scan_music(self, folder_path):
        if folder_path:
            with self.lock:
                self.data['music_folder'] = folder_path
                self.save()
        return self.music_lib.scan(folder_path)

    def ensure_music_folder(self):
        with self.lock:
            folder = (self.data.get('music_folder') or '').strip()
            if not folder:
                folder = default_music_folder() or str(Path.home() / 'Music')
                self.data['music_folder'] = folder
                self.save()
        target = Path(folder)
        target.mkdir(parents=True, exist_ok=True)
        return target


class Handler(http.server.BaseHTTPRequestHandler):
    app_state: AppState = None
    shutdown_event: threading.Event = None

    def log_message(self, format, *args):
        return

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

    def _serve_audio(self, token):
        path = self.app_state.music_lib.resolve_token(token)
        if not path:
            self.send_error(404)
            return
        try:
            file_size = path.stat().st_size
            mime = guess_audio_mime(path)
            range_hdr = self.headers.get('Range')
            if range_hdr:
                m = re.match(r'bytes=(\d*)-(\d*)', range_hdr.strip())
                if m:
                    start = int(m.group(1)) if m.group(1) else 0
                    end = int(m.group(2)) if m.group(2) else file_size - 1
                    end = min(end, file_size - 1)
                    if start >= file_size or start > end:
                        self.send_response(416)
                        self.send_header('Content-Range', f'bytes */{file_size}')
                        self.end_headers()
                        return
                    chunk_len = end - start + 1
                    self.send_response(206)
                    self.send_header('Content-Type', mime)
                    self.send_header('Accept-Ranges', 'bytes')
                    self.send_header('Content-Range', f'bytes {start}-{end}/{file_size}')
                    self.send_header('Content-Length', str(chunk_len))
                    self.end_headers()
                    with path.open('rb') as f:
                        f.seek(start)
                        remaining = chunk_len
                        while remaining > 0:
                            buf = f.read(min(65536, remaining))
                            if not buf:
                                break
                            self.wfile.write(buf)
                            remaining -= len(buf)
                    return

            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(file_size))
            self.end_headers()
            with path.open('rb') as f:
                while True:
                    buf = f.read(65536)
                    if not buf:
                        break
                    self.wfile.write(buf)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def _serve_island_page(self):
        """Serve the EXACT SAME #dynamicIsland markup from index.html for Desktop Overlay."""
        index_file = (UI_DIR / 'index.html').resolve()
        if not index_file.is_file():
            self.send_error(404)
            return
        raw_html = index_file.read_text(encoding='utf-8')
        m = re.search(r'<aside\s+id="dynamicIsland"[\s\S]*?</aside>', raw_html)
        if not m:
            self.send_error(500)
            return
        snap = self.app_state.get_island_snapshot()
        lang = 'en' if snap.get('lang') == 'en' else 'vi'
        theme = 'light' if snap.get('dark') is False else 'dark'
        accent = snap.get('accent') or 'ocean'
        motion = 'off' if snap.get('motion') is False else 'on'
        page = (
            '<!doctype html>'
            f'<html lang="{lang}" data-island-mode="overlay" data-theme="{theme}" data-accent="{accent}" data-motion="{motion}">'
            '<head>'
            '<meta charset="utf-8" />'
            '<meta name="viewport" content="width=device-width, initial-scale=1" />'
            '<title>Neko Tick Island</title>'
            '<link rel="stylesheet" href="/assets/style.css" />'
            '</head>'
            '<body>'
            f'{m.group(0)}'
            '<script src="/assets/island_overlay.js"></script>'
            '</body></html>'
        )
        data = page.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ('/', '/index.html'):
            return self._serve_static('index.html')
        if path == '/island':
            return self._serve_island_page()
        if path.startswith('/assets/'):
            return self._serve_static(path[len('/assets/'):])
        if path == '/api/state':
            return self._send_json(self.app_state.get_state())
        if path == '/api/music/file':
            qs = urllib.parse.parse_qs(parsed.query)
            token = qs.get('token', [''])[0]
            return self._serve_audio(token)
        if path == '/api/music/list':
            qs = urllib.parse.parse_qs(parsed.query)
            folder = qs.get('folder', [''])[0] or self.app_state.data.get('music_folder', '')
            return self._send_json({'folder': folder, 'songs': self.app_state.scan_music(folder)})
        if path == '/api/island/status':
            snap = self.app_state.get_island_snapshot()
            return self._send_json({'detached': bool(snap.get('detached', False))})
        if path == '/api/island/snapshot':
            qs = urllib.parse.parse_qs(parsed.query)
            cover_key = qs.get('coverKey', [''])[0]
            return self._send_json(self.app_state.get_island_snapshot_payload(cover_key))
        self.send_error(404)

    def _handle_music_upload(self, parsed):
        qs = urllib.parse.parse_qs(parsed.query)
        raw_name = qs.get('name', [''])[0]
        clean_name = _sanitize_filename(raw_name)
        if not clean_name:
            return self._send_json({'error': 'Tên tệp không hợp lệ.'}, status=400)
        ext = Path(clean_name).suffix.lower()
        if ext not in AUDIO_EXTENSIONS:
            return self._send_json({'error': f'Định dạng không được hỗ trợ: {ext or clean_name}'}, status=400)
        length = int(self.headers.get('Content-Length', '0') or '0')
        max_bytes = 250 * 1024 * 1024  # 250 MB safety limit
        if length <= 0 or length > max_bytes:
            return self._send_json({'error': 'Kích thước tệp không hợp lệ.'}, status=400)

        folder = self.app_state.ensure_music_folder()
        dest = _unique_dest_path(folder, clean_name)
        remaining = length
        try:
            with dest.open('wb') as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
        except OSError as exc:
            try:
                if dest.exists():
                    dest.unlink()
            except OSError:
                pass
            return self._send_json({'error': f'Không lưu được tệp nhạc: {exc}'}, status=500)

        songs = self.app_state.music_lib.scan(str(folder))
        dest_resolved = str(dest.resolve())
        added_song = None
        for s in songs:
            tok = s.get('token')
            p = self.app_state.music_lib.resolve_token(tok) if tok else None
            if p and str(p.resolve()) == dest_resolved:
                added_song = s
                break
        return self._send_json({
            'ok': True,
            'folder': str(folder),
            'song': added_song,
            'songs': songs,
        })

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == '/api/music/upload':
                return self._handle_music_upload(parsed)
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
            if path == '/api/ui/tab':
                self.app_state.set_current_tab(body.get('tab', 'session'))
                return self._send_json({'ok': True})
            if path == '/api/music/open-link':
                ok = open_download_link(body.get('index', 1))
                return self._send_json({'ok': ok})
            if path == '/api/music/open-folder':
                folder = str(self.app_state.ensure_music_folder())
                ok = open_folder_in_explorer(folder)
                return self._send_json({'ok': ok, 'folder': folder})
            if path == '/api/island/state':
                return self._send_json(self.app_state.update_island_state(body))
            if path == '/api/island/detach':
                return self._send_json(self.app_state.set_island_detached(body.get('detached', False)))
            if path == '/api/island/command':
                self.app_state.queue_island_cmd(body)
                return self._send_json({'ok': True})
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
        state.shell = DesktopShell(state.get_overlay_snapshot, on_quit=shutdown_event.set)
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
                '--window-size=1080,760',
            ])
        except OSError:
            pass
    webbrowser.open(url)
    return None


class WindowAPI:
    """JS bridge exposed as window.pywebview.api."""

    def __init__(self, get_window, state: AppState, get_hwnd):
        self._get_window = get_window
        self._state = state
        self._get_hwnd = get_hwnd
        self._custom_maximized = False
        self._snapped = False
        self._pre_max_rect = None
        self._drag_ctx = None
        self._resize_ctx = None

    def _is_locked(self):
        return bool(self._state.shell and getattr(self._state.shell, '_locked_mode', None))

    # --- Window controls ---
    def minimize(self):
        if self._is_locked():
            return
        win = self._get_window()
        if win:
            win.minimize()

    def toggle_maximize(self):
        if self._is_locked():
            return self._custom_maximized
        hwnd = self._get_hwnd()
        if not hwnd:
            return False
        if self._custom_maximized:
            if self._pre_max_rect:
                set_window_bounds(hwnd, *self._pre_max_rect)
            self._custom_maximized = False
            self._snapped = False
            return False
        work = get_work_area(hwnd)
        cur = get_window_rect(hwnd)
        if work:
            if not self._snapped and cur:
                self._pre_max_rect = cur
            set_window_bounds(hwnd, *work)
            self._custom_maximized = True
            self._snapped = False
            return True
        return toggle_maximize_hwnd(hwnd)

    def is_maximized(self):
        return bool(self._custom_maximized or is_window_maximized(self._get_hwnd()))

    def begin_drag(self):
        if self._is_locked():
            return False
        hwnd = self._get_hwnd()
        if not hwnd:
            return False
        cx, cy = get_cursor_pos()
        rect = get_window_rect(hwnd)
        if not rect:
            return False
        rx, ry, rw, rh = rect
        # Track starting offset; if currently maximized, save ratio to restore on first move
        self._drag_ctx = {
            'hwnd': hwnd,
            'start_cx': cx,
            'start_cy': cy,
            'ox': cx - rx,
            'oy': cy - ry,
            'ratio_x': (cx - rx) / max(1, rw),
            'was_max_or_snap': self._custom_maximized or self._snapped,
            'restored': False,
        }
        return True

    def move_drag(self):
        ctx = self._drag_ctx
        if not ctx or self._is_locked():
            return False
        hwnd = ctx['hwnd']
        cx, cy = get_cursor_pos()
        if ctx['was_max_or_snap'] and not ctx['restored']:
            if abs(cx - ctx['start_cx']) < 5 and abs(cy - ctx['start_cy']) < 5:
                return self._custom_maximized
            pre = self._pre_max_rect or (120, 80, 1080, 760)
            pw, ph = pre[2], pre[3]
            nx = int(cx - ctx['ratio_x'] * pw)
            ny = int(cy - 24)
            ctx['ox'] = cx - nx
            ctx['oy'] = cy - ny
            ctx['restored'] = True
            self._custom_maximized = False
            self._snapped = False
            set_window_bounds(hwnd, nx, ny, pw, ph)
            return False
        set_window_bounds(hwnd, cx - ctx['ox'], cy - ctx['oy'], *(get_window_rect(hwnd)[2:]))
        return self._custom_maximized

    def end_drag(self):
        ctx = self._drag_ctx
        self._drag_ctx = None
        if not ctx or self._is_locked():
            return self._custom_maximized
        hwnd = ctx['hwnd']
        cx, cy = get_cursor_pos()
        work = get_work_area(hwnd)
        if work:
            wx, wy, ww, wh = work
            # Aero Snap: top -> maximize, left -> left half, right -> right half
            if cy <= wy + 12:
                if not self._custom_maximized and not self._snapped:
                    self._pre_max_rect = get_window_rect(hwnd)
                set_window_bounds(hwnd, wx, wy, ww, wh)
                self._custom_maximized = True
                self._snapped = False
                return True
            if cx <= wx + 12:
                if not self._custom_maximized and not self._snapped:
                    self._pre_max_rect = get_window_rect(hwnd)
                set_window_bounds(hwnd, wx, wy, ww // 2, wh)
                self._custom_maximized = False
                self._snapped = True
                return False
            if cx >= wx + ww - 12:
                if not self._custom_maximized and not self._snapped:
                    self._pre_max_rect = get_window_rect(hwnd)
                set_window_bounds(hwnd, wx + ww // 2, wy, ww - ww // 2, wh)
                self._custom_maximized = False
                self._snapped = True
                return False
        return self._custom_maximized

    def begin_resize(self, edge):
        if self._is_locked() or self._custom_maximized:
            return False
        hwnd = self._get_hwnd()
        if not hwnd:
            return False
        rect = get_window_rect(hwnd)
        if not rect:
            return False
        cx, cy = get_cursor_pos()
        self._resize_ctx = {
            'hwnd': hwnd,
            'edge': str(edge),
            'cx': cx,
            'cy': cy,
            'rect': rect,
        }
        return True

    def move_resize(self):
        ctx = self._resize_ctx
        if not ctx or self._is_locked():
            return
        cx, cy = get_cursor_pos()
        dx = cx - ctx['cx']
        dy = cy - ctx['cy']
        x, y, w, h = ctx['rect']
        edge = ctx['edge']
        min_w, min_h = 780, 580
        nx, ny, nw, nh = x, y, w, h
        if 'right' in edge:
            nw = max(min_w, w + dx)
        if 'bottom' in edge:
            nh = max(min_h, h + dy)
        if 'left' in edge:
            nw = max(min_w, w - dx)
            nx = x + (w - nw)
        if 'top' in edge:
            nh = max(min_h, h - dy)
            ny = y + (h - nh)
        set_window_bounds(ctx['hwnd'], nx, ny, nw, nh)

    def end_resize(self):
        self._resize_ctx = None

    def hide_to_tray(self):
        win = self._get_window()
        if win:
            self._state.set_window_hidden(True)
            win.hide()
            shell = self._state.shell
            if shell:
                shell.notify_hidden()

    # --- UI & Overlay coordination ---
    def set_current_tab(self, tab):
        self._state.set_current_tab(tab)

    # --- Local music API ---
    def choose_folder(self):
        win = self._get_window()
        if not win:
            return None
        try:
            import webview
            start_dir = self._state.data.get('music_folder') or default_music_folder() or str(Path.home())
            result = win.create_file_dialog(webview.FOLDER_DIALOG, directory=start_dir)
            if result and len(result) > 0:
                chosen = str(result[0])
                with self._state.lock:
                    self._state.data['music_folder'] = chosen
                    self._state.save()
                return chosen
        except Exception:
            pass
        return None

    def list_songs(self, path=None):
        folder = path or self._state.data.get('music_folder', '')
        return self._state.scan_music(folder)

    def open_music_folder(self):
        folder = str(self._state.ensure_music_folder())
        return open_folder_in_explorer(folder)

    def open_link(self, idx):
        return open_download_link(idx)

    def set_island_detached(self, detached):
        return self._state.set_island_detached(detached)

    # --- Settings API ---
    def get_settings(self):
        s = self._state.get_state()['preferences']
        return {
            'dark': s['dark'],
            'lang': s['lang'],
            'motion': s['motion'],
            'wallpaper': s['wallpaper'],
            'accent': s['accent'],
            'bell': s['sound'],
            'volume': s['volume'],
            'musicFolder': s['musicFolder'],
            'hasParentPassword': s['hasParentPassword'],
        }

    def set_setting(self, key, value):
        try:
            self._state.update_preferences({key: value})
            return True
        except Exception:
            return False

    def change_password(self, old_pw, new_pw):
        try:
            self._state.set_parent_password({'currentPassword': old_pw, 'password': new_pw})
            return True
        except Exception:
            return False


class WebviewShell:
    """Coordinates a frameless resizable pywebview window, tray, overlay, and lock guards."""

    def __init__(self, state: AppState, on_quit, island_url=''):
        import desktop_shell
        self._ds = desktop_shell
        self.state = state
        self.on_quit = on_quit
        self.window = None
        self.tray = None
        self.overlay = desktop_shell.FloatingOverlay(state.get_overlay_snapshot)
        self.floating_island = FloatingIslandWindow(
            get_snapshot=state.get_island_snapshot,
            on_command=state.queue_island_cmd,
            on_move=state.save_island_pos,
            url=island_url,
        )
        self.floating_island.set_initial_anchor(
            state.data.get('island_x'),
            state.data.get('island_y'),
        )
        self.curtains = lock_guard.SecondaryMonitorCurtains()
        self.keyboard_locker = lock_guard.KeyboardLocker()
        self._quitting = False
        self._locked_mode = None  # None | 'jail' | 'parent'
        self._hwnd = None
        self._last_maximized = None

    def _get_hwnd(self):
        if self._hwnd and self._ds._user32 and self._ds._user32.IsWindow(self._hwnd):
            return self._hwnd
        self._hwnd = find_window_by_title('Neko Tick')
        return self._hwnd

    def start(self):
        self.overlay.start()
        self.floating_island.start()
        threading.Thread(target=self._monitor_window, daemon=True).start()
        threading.Thread(target=self._lock_focus_loop, daemon=True).start()
        if self._ds.HAS_TRAY:
            threading.Thread(target=self._run_tray, daemon=True).start()

    def _monitor_window(self):
        """Track native window visibility and apply Neko Tick taskbar/Alt+Tab icon."""
        icon_applied = False
        icon_path = UI_DIR / 'neko-tick.ico'
        while not self._quitting:
            hwnd = self._get_hwnd()
            if hwnd:
                if not icon_applied and icon_path.is_file():
                    apply_window_icon(hwnd, icon_path)
                    icon_applied = True
                visible = is_window_visible(hwnd)
                self.state.set_window_hidden(not visible)
            time.sleep(0.25)

    def _lock_focus_loop(self):
        """Every 0.5s while in Jail or Parent mode, reclaim foreground focus."""
        while not self._quitting:
            if self._locked_mode and self.window:
                try:
                    snap = self.state.get_overlay_snapshot()
                    if not (snap.get('active') and snap.get('mode') in ('jail', 'parent')):
                        self.exit_lock_mode()
                    else:
                        hwnd = self._get_hwnd()
                        if hwnd:
                            lock_guard.reclaim_focus(hwnd)
                        if self.floating_island:
                            self.floating_island.bring_to_top()
                except Exception:
                    pass
            time.sleep(0.5)

    def enter_lock_mode(self, mode='jail'):
        self._locked_mode = mode
        if self.window:
            try:
                self.state.set_window_hidden(False)
                self.window.show()
                self.window.on_top = True
                if not getattr(self, '_is_fullscreen', False):
                    self.window.toggle_fullscreen()
                    self._is_fullscreen = True
            except Exception:
                pass
        self.curtains.start()
        self.keyboard_locker.start()
        if self.floating_island:
            self.floating_island.bring_to_top()

    def exit_lock_mode(self):
        if not self._locked_mode:
            return
        self._locked_mode = None
        self.keyboard_locker.stop()
        self.curtains.stop()
        if self.window:
            try:
                self.window.on_top = False
                if getattr(self, '_is_fullscreen', False):
                    self.window.toggle_fullscreen()
                    self._is_fullscreen = False
                self.window.show()
                self.state.set_window_hidden(False)
            except Exception:
                pass

    def stop(self):
        self._quitting = True
        self.keyboard_locker.stop()
        self.curtains.stop()
        self.floating_island.stop()
        self.overlay.stop()
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass

    def apply_theme(self, dark):
        hwnd = self._get_hwnd()
        if hwnd:
            self._ds.style_titlebar(hwnd, dark=bool(dark))

    def hide_main_window(self):
        if self.window:
            try:
                self.state.set_window_hidden(True)
                self.window.hide()
            except Exception:
                pass

    def notify_hidden(self):
        """Thông báo Windows khi app thu xuống khay."""
        if not self.tray:
            return
        if self.state.data.get('lang') == 'en':
            text = 'Neko Tick is still running in the system tray. Click the icon to open it.'
        else:
            text = 'Neko Tick đã thu gọn xuống khay hệ thống. Bấm vào biểu tượng để mở lại.'
        try:
            self.tray.notify(text, 'Neko Tick')
        except Exception:
            pass

    def show_main_window(self):
        if self.window:
            try:
                self.window.show()
                self.window.restore()
                self.state.set_window_hidden(False)
            except Exception:
                pass

    def close_main_window(self):
        self._quitting = True
        self.keyboard_locker.stop()
        self.curtains.stop()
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
            if self._locked_mode:
                return  # Disallow tray exit while locked in Jail/Parent mode
            self.on_quit()

        menu = pystray.Menu(
            pystray.MenuItem('Mở Neko Tick', on_open, default=True),
            pystray.MenuItem('Thoát', on_exit),
        )
        self.tray = pystray.Icon('NekoTick', self._ds.make_tray_image(), 'Neko Tick', menu)
        try:
            self.tray.run()
        except Exception:
            pass


def main():
    set_app_user_model_id('NekoTick.Desktop.1')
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

    if not args.no_open and not single_instance.acquire():
        return

    server, port, shutdown_event, state = start_server(port=args.port, with_shell=False)
    url = f'http://127.0.0.1:{port}/'
    print(f'Neko Tick đang chạy tại {url}')

    if use_webview:
        import webview

        shell = WebviewShell(state, on_quit=shutdown_event.set, island_url=f'{url}island')
        state.shell = shell
        api = WindowAPI(lambda: shell.window, state, shell._get_hwnd)
        window = webview.create_window(
            'Neko Tick',
            url,
            js_api=api,
            width=1080,
            height=760,
            min_size=(780, 580),
            resizable=True,
            frameless=True,
            transparent=False,
            easy_drag=False,
            background_color='#070b14',
        )
        shell.window = window
        shell.floating_island.create_window(webview)

        def on_closing():
            if shell._locked_mode and not shell._quitting:
                return False
            if not shell._quitting:
                state.set_window_hidden(True)
                window.hide()
                shell.notify_hidden()
                return False
            return True

        window.events.closing += on_closing
        shell.start()
        # Đang khóa Jail/Parent thì cửa sổ đã ở trên cùng, không đụng vào
        single_instance.watch(lambda: None if shell._locked_mode else shell.show_main_window())

        def watch_quit():
            while not shutdown_event.is_set():
                time.sleep(0.25)
            shell.close_main_window()

        threading.Thread(target=watch_quit, daemon=True).start()
        icon_path = UI_DIR / 'neko-tick.ico'
        try:
            webview.start(
                gui='edgechromium',
                icon=str(icon_path) if icon_path.is_file() else None,
            )
        finally:
            single_instance.release()
            state.stop_background()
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
        shell = DesktopShell(state.get_overlay_snapshot, on_quit=shutdown_event.set, on_reopen=reopen_window)
        state.shell = shell
        reopen_window()
        shell.start()
        single_instance.watch(shell.show_main_window)

    try:
        while not shutdown_event.is_set():
            time.sleep(0.35)
    except KeyboardInterrupt:
        pass
    finally:
        state.stop_background()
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
