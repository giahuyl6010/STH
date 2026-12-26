"""Native Windows desktop integration for Study Helper Liquid Glass.

Provides:
- Native Windows titlebar color sync via DWM (DWMWA_USE_IMMERSIVE_DARK_MODE,
  DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR).
- Real Win32 maximize/restore state detection & frameless edge resizing.
- Windows System Tray icon (pystray) with right-click menu: Open / Exit.
- Detached, always-on-top, frameless, draggable pill FloatingOverlay matching
  the Liquid Glass design. Uses a lock-free snapshot reader so the Tk thread
  never blocks or goes "Not Responding" even during Parent/Jail focus locks.
"""
import ctypes
import os
from ctypes import wintypes
from datetime import datetime, timedelta
import math
import threading
import time
import tkinter as tk

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

SW_HIDE = 0
SW_MAXIMIZE = 3
SW_SHOW = 5
SW_RESTORE = 9

WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2
HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17

RESIZE_EDGE_MAP = {
    'left': HTLEFT,
    'right': HTRIGHT,
    'top': HTTOP,
    'top-left': HTTOPLEFT,
    'top-right': HTTOPRIGHT,
    'bottom': HTBOTTOM,
    'bottom-left': HTBOTTOMLEFT,
    'bottom-right': HTBOTTOMRIGHT,
}

MONITOR_DEFAULTTONEAREST = 2

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

_user32 = getattr(ctypes, 'windll', None) and ctypes.windll.user32
_dwmapi = getattr(ctypes, 'windll', None) and ctypes.windll.dwmapi

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if _user32 else None


def _colorref(hex_color):
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


def find_window_by_title(title_exact='Neko Tick'):
    if not _user32:
        return None
    found = []

    def _cb(hwnd, _lparam):
        # Chỉ lấy cửa sổ của chính tiến trình này, không vớ nhầm bản khác
        pid = ctypes.c_ulong()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != os.getpid():
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        if buf.value == title_exact:
            cls = ctypes.create_unicode_buffer(256)
            _user32.GetClassNameW(hwnd, cls, 256)
            if 'WindowsForms' in cls.value or 'Chrome_WidgetWin' in cls.value or not found:
                found.append(hwnd)
        return True

    _user32.EnumWindows(EnumWindowsProc(_cb), 0)
    return found[0] if found else None


def is_window_maximized(hwnd):
    if not hwnd or not _user32:
        return False
    try:
        return bool(_user32.IsZoomed(hwnd))
    except Exception:
        return False


def is_window_visible(hwnd):
    if not hwnd or not _user32:
        return False
    try:
        return bool(_user32.IsWindowVisible(hwnd)) and not bool(_user32.IsIconic(hwnd))
    except Exception:
        return False


def toggle_maximize_hwnd(hwnd):
    """Properly toggle Win32 Maximize / Restore Down (never Fullscreen)."""
    if not hwnd or not _user32:
        return False
    if is_window_maximized(hwnd):
        _user32.ShowWindow(hwnd, SW_RESTORE)
        return False
    _user32.ShowWindow(hwnd, SW_MAXIMIZE)
    return True


def start_window_resize(hwnd, edge):
    """Begin native Win32 resize drag from an edge/corner on a frameless window."""
    hit = RESIZE_EDGE_MAP.get(edge)
    if not hwnd or not _user32 or not hit:
        return
    if is_window_maximized(hwnd):
        return
    try:
        _user32.ReleaseCapture()
        _user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, hit, 0)
    except Exception:
        pass


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', wintypes.DWORD),
        ('rcMonitor', wintypes.RECT),
        ('rcWork', wintypes.RECT),
        ('dwFlags', wintypes.DWORD),
    ]


def get_cursor_pos():
    if not _user32:
        return 0, 0
    pt = wintypes.POINT()
    _user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def get_work_area(hwnd):
    """Return (left, top, width, height) of the monitor work area (excludes taskbar)."""
    if not hwnd or not _user32:
        return None
    try:
        hmon = _user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if hmon and _user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            w = mi.rcWork
            return (w.left, w.top, w.right - w.left, w.bottom - w.top)
    except Exception:
        pass
    return None


def get_window_rect(hwnd):
    if not hwnd or not _user32:
        return None
    r = wintypes.RECT()
    if _user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return (r.left, r.top, r.right - r.left, r.bottom - r.top)
    return None


def set_window_bounds(hwnd, x, y, w, h):
    if not hwnd or not _user32:
        return
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    _user32.SetWindowPos(hwnd, 0, int(x), int(y), int(w), int(h), SWP_NOZORDER | SWP_NOACTIVATE)


def style_titlebar(hwnd, dark=True):
    if not hwnd or not _dwmapi:
        return
    try:
        dark_val = ctypes.c_int(1 if dark else 0)
        _dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
        )
        caption = ctypes.c_uint32(_colorref('#0d1626' if dark else '#e8eff9'))
        text = ctypes.c_uint32(_colorref('#eef4ff' if dark else '#0f172a'))
        _dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(caption), ctypes.sizeof(caption)
        )
        _dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_TEXT_COLOR, ctypes.byref(text), ctypes.sizeof(text)
        )
    except Exception:
        pass


def set_app_user_model_id(app_id='NekoTick.Desktop.1'):
    """Tell Windows taskbar to treat this process as Neko Tick (not python.exe)."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_window_icon(hwnd, ico_path):
    """Apply .ico directly via Win32 WM_SETICON so taskbar & Alt+Tab show Neko Tick."""
    if not hwnd or not _user32 or not ico_path:
        return
    try:
        from pathlib import Path
        p = str(Path(ico_path).resolve())
        if not Path(p).is_file():
            return
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        h_small = _user32.LoadImageW(None, p, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        h_big = _user32.LoadImageW(None, p, IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
        if not h_big:
            h_big = _user32.LoadImageW(None, p, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        if h_small:
            _user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
        if h_big:
            _user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
    except Exception:
        pass


def make_tray_image():
    from pathlib import Path
    import sys
    base_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    icon_png = base_dir / 'liquid_ui' / 'neko-tick.png'
    if icon_png.is_file():
        try:
            img = Image.open(icon_png).convert('RGBA')
            return img.resize((64, 64), Image.LANCZOS)
        except Exception:
            pass
    size = 64
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, 60, 60], radius=16, fill=(14, 24, 42, 240), outline=(125, 211, 252, 220), width=3)
    d.line([(20, 16), (44, 16)], fill=(125, 211, 252, 255), width=4)
    d.line([(20, 48), (44, 48)], fill=(125, 211, 252, 255), width=4)
    d.polygon([(22, 18), (42, 18), (32, 32)], fill=(129, 140, 248, 220))
    d.polygon([(32, 32), (42, 46), (22, 46)], fill=(94, 234, 212, 220))
    return img


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    r = int(c1[0] + (c2[0] - c1[0]) * t)
    g = int(c1[1] + (c2[1] - c1[1]) * t)
    b = int(c1[2] + (c2[2] - c1[2]) * t)
    return f'#{r:02x}{g:02x}{b:02x}'


def format_overlay_time(seconds):
    s = max(0, int(math.ceil(seconds)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h > 0:
        return f'{h}:{m:02d}:{sec:02d}', True
    return f'{m:02d}:{sec:02d}', False


class FloatingOverlay:
    """Detached, draggable, always-on-top pill timer overlay (no close button).

    Visibility rule:
      Shown when session is active AND (main window hidden/minimized OR active tab != 'session').
      Hidden when session is inactive OR (main window visible AND active tab == 'session').

    Reads a lock-free snapshot dict so it never deadlocks or stalls the Tk thread.
    """

    def __init__(self, get_snapshot_fn):
        self.get_snapshot_fn = get_snapshot_fn
        self.thread = None
        self._stop_evt = threading.Event()
        self._root = None
        self._visible = False
        self._drag_x = 0
        self._drag_y = 0
        self._last_dark = None
        self._user_moved = False

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self._stop_evt.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self._stop_evt.set()
        root = self._root
        if root:
            try:
                root.after(0, root.destroy)
            except Exception:
                pass

    def _pill_poly(self, x1, y1, x2, y2, r, steps=20):
        pts = []
        centers = [
            (x2 - r, y1 + r, -90, 0),
            (x2 - r, y2 - r, 0, 90),
            (x1 + r, y2 - r, 90, 180),
            (x1 + r, y1 + r, 180, 270),
        ]
        for cx, cy, start, end in centers:
            for i in range(steps + 1):
                ang = math.radians(start + (end - start) * (i / steps))
                pts.append(cx + r * math.cos(ang))
                pts.append(cy + r * math.sin(ang))
        return pts

    def _run(self):
        try:
            root = tk.Tk()
        except Exception:
            return
        self._root = root
        w, h = 264, 92
        sw = root.winfo_screenwidth()
        x = max(12, sw - w - 24)
        y = 24

        root.title('Neko Tick Overlay')
        root.overrideredirect(True)
        root.attributes('-topmost', True)
        root.attributes('-alpha', 0.94)
        root.geometry(f'{w}x{h}+{x}+{y}')

        key_color = '#010203'
        root.configure(bg=key_color)
        try:
            root.wm_attributes('-transparentcolor', key_color)
        except tk.TclError:
            pass

        canvas = tk.Canvas(root, width=w, height=h, bg=key_color, highlightthickness=0, bd=0)
        canvas.pack(fill='both', expand=True)

        # Outer pill body
        bg_id = canvas.create_polygon(
            self._pill_poly(1, 1, w - 2, h - 2, 44),
            fill='#0e1422', outline='#364155', width=1.2, smooth=False,
        )
        # Inner subtle highlight ring
        hi_id = canvas.create_polygon(
            self._pill_poly(3, 3, w - 4, h - 4, 42),
            fill='', outline='#253044', width=1, smooth=False,
        )

        # Circular progress ring (center at 46, 46, radius 30)
        cx, cy, r = 46, 46, 30
        ring_bg = canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline='#232e42', width=4.5)

        # Draw 60 tiny arc segments for smooth gradient progress ring
        arc_segs = []
        c_start = (114, 208, 224)  # #72d0e0
        c_end = (139, 140, 255)    # #8b8cff
        n_segs = 48
        step_deg = 360.0 / n_segs
        for i in range(n_segs):
            # Start at 12 o'clock (90 deg in Tk) and sweep clockwise (negative)
            a1 = 90.0 - i * step_deg
            seg_color = _lerp_color(c_start, c_end, i / max(1, n_segs - 1))
            seg = canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=a1, extent=-(step_deg + 1.2),
                style='arc', outline=seg_color, width=4.5,
            )
            arc_segs.append(seg)

        time_id = canvas.create_text(
            94, 38, anchor='w', text='25:00',
            fill='#eef4ff', font=('Segoe UI Variable Display Light', 27),
        )
        sub_id = canvas.create_text(
            95, 65, anchor='w', text='Thường',
            fill='#93a1b8', font=('Segoe UI', 9),
        )

        def on_down(event):
            self._drag_x = event.x_root - root.winfo_x()
            self._drag_y = event.y_root - root.winfo_y()

        def on_move(event):
            self._user_moved = True
            nx = event.x_root - self._drag_x
            ny = event.y_root - self._drag_y
            root.geometry(f'+{nx}+{ny}')

        canvas.bind('<ButtonPress-1>', on_down)
        canvas.bind('<B1-Motion>', on_move)

        root.withdraw()

        def tick():
            if self._stop_evt.is_set():
                try:
                    root.destroy()
                except Exception:
                    pass
                return
            try:
                snap = self.get_snapshot_fn()
                active = bool(snap.get('active'))
                dark = bool(snap.get('dark', True))
                should_show = bool(snap.get('showOverlay', False)) and active

                if dark != self._last_dark:
                    self._last_dark = dark
                    if dark:
                        canvas.itemconfig(bg_id, fill='#0e1422', outline='#3c4a63')
                        canvas.itemconfig(hi_id, outline='#243045')
                        canvas.itemconfig(ring_bg, outline='#202a3d')
                        canvas.itemconfig(time_id, fill='#eef4ff')
                        canvas.itemconfig(sub_id, fill='#93a1b8')
                    else:
                        canvas.itemconfig(bg_id, fill='#edf3fb', outline='#b7cae3')
                        canvas.itemconfig(hi_id, outline='#ffffff')
                        canvas.itemconfig(ring_bg, outline='#d1dff0')
                        canvas.itemconfig(time_id, fill='#0f172a')
                        canvas.itemconfig(sub_id, fill='#4c607a')

                if should_show:
                    if not self._visible:
                        if not self._user_moved:
                            cur_sw = root.winfo_screenwidth()
                            root.geometry(f'{w}x{h}+{max(12, cur_sw - w - 24)}+24')
                        root.deiconify()
                        root.attributes('-topmost', True)
                        root.lift()
                        self._visible = True
                    else:
                        root.attributes('-topmost', True)

                    rem = max(0.0, float(snap.get('remaining', 0.0)))
                    dur = max(1.0, float(snap.get('duration', 1.0)))
                    paused = bool(snap.get('paused', False))
                    lang = snap.get('lang', 'vi')
                    if lang == 'en':
                        mode_txt = {'normal': 'Normal', 'parent': 'Parent', 'jail': 'Jail'}.get(snap.get('mode'), 'Study')
                    else:
                        mode_txt = {'normal': 'Thường', 'parent': 'Parent', 'jail': 'Jail'}.get(snap.get('mode'), 'Học')

                    t_str, has_hours = format_overlay_time(rem)
                    canvas.itemconfig(
                        time_id,
                        text=t_str,
                        font=('Segoe UI Variable Display Light', 21 if has_hours else 27),
                    )
                    if paused:
                        sub_txt = f'{mode_txt} · {"Paused" if lang == "en" else "Tạm dừng"}'
                    else:
                        end_dt = datetime.now() + timedelta(seconds=math.ceil(rem))
                        sub_txt = (
                            f'{mode_txt}, ends at {end_dt.strftime("%H:%M")}'
                            if lang == 'en'
                            else f'{mode_txt}, xong lúc {end_dt.strftime("%H:%M")}'
                        )
                    canvas.itemconfig(sub_id, text=sub_txt)

                    frac = max(0.0, min(1.0, rem / dur))
                    lit = int(round(frac * n_segs))
                    for idx, seg in enumerate(arc_segs):
                        canvas.itemconfig(seg, state='normal' if idx < lit else 'hidden')
                else:
                    if self._visible:
                        root.withdraw()
                        self._visible = False
            except Exception:
                pass
            root.after(200, tick)

        root.after(200, tick)
        try:
            root.mainloop()
        except Exception:
            pass


class DesktopShell:
    """Fallback shell for Edge --app mode."""

    def __init__(self, get_snapshot_fn, on_quit, on_reopen=None):
        self.get_snapshot_fn = get_snapshot_fn
        self.on_quit = on_quit
        self.on_reopen = on_reopen
        self.hwnd = None
        self.tray = None
        self.overlay = FloatingOverlay(get_snapshot_fn)
        self._stop_evt = threading.Event()
        self._last_dark = None

    def start(self):
        self.overlay.start()
        threading.Thread(target=self._watch_window, daemon=True).start()
        if HAS_TRAY:
            threading.Thread(target=self._run_tray, daemon=True).start()

    def stop(self):
        self._stop_evt.set()
        self.overlay.stop()
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass

    def _ensure_hwnd(self):
        if self.hwnd and _user32 and _user32.IsWindow(self.hwnd):
            return self.hwnd
        self.hwnd = find_window_by_title('Neko Tick')
        return self.hwnd

    def _watch_window(self):
        while not self._stop_evt.is_set():
            hwnd = self._ensure_hwnd()
            if hwnd:
                dark = bool(self.get_snapshot_fn().get('dark', True))
                if dark != self._last_dark:
                    self._last_dark = dark
                    style_titlebar(hwnd, dark=dark)
            time.sleep(0.6)

    def apply_theme(self, dark):
        self._last_dark = bool(dark)
        hwnd = self._ensure_hwnd()
        if hwnd:
            style_titlebar(hwnd, dark=bool(dark))

    def hide_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            _user32.ShowWindow(hwnd, SW_HIDE)

    def show_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            _user32.ShowWindow(hwnd, SW_RESTORE)
            _user32.ShowWindow(hwnd, SW_SHOW)
            _user32.SetForegroundWindow(hwnd)
        elif self.on_reopen:
            self.on_reopen()

    def close_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            _user32.PostMessageW(hwnd, 0x0010, 0, 0)

    def enter_lock_mode(self, mode='jail'):
        self.show_main_window()

    def exit_lock_mode(self):
        self.show_main_window()

    def _run_tray(self):
        def on_open(icon, item):
            self.show_main_window()

        def on_exit(icon, item):
            self.on_quit()

        menu = pystray.Menu(
            pystray.MenuItem('Mở Neko Tick', on_open, default=True),
            pystray.MenuItem('Thoát', on_exit),
        )
        self.tray = pystray.Icon('NekoTick', make_tray_image(), 'Neko Tick', menu)
        try:
            self.tray.run()
        except Exception:
            pass
