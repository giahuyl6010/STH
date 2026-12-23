"""Native Windows desktop integration for Study Helper Liquid Glass.

Provides:
- Native Windows titlebar color sync via DWM (DWMWA_USE_IMMERSIVE_DARK_MODE,
  DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR) keeping real Windows min/max/close.
- Windows System Tray icon (pystray) with right-click menu: Open / Exit.
- Detached, always-on-top, frameless, draggable Mini Overlay positioned at the
  top-right corner of the screen (no close button), visible only during an
  active session.
"""
import ctypes
from ctypes import wintypes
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
SW_RESTORE = 9
SW_SHOW = 5

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

_user32 = getattr(ctypes, 'windll', None) and ctypes.windll.user32
_dwmapi = getattr(ctypes, 'windll', None) and ctypes.windll.dwmapi

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if _user32 else None


def _colorref(hex_color):
    """Convert #RRGGBB to Win32 COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


def find_window_by_title(title_exact='Study Helper'):
    if not _user32:
        return None
    found = []

    def _cb(hwnd, _lparam):
        length = _user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        if buf.value == title_exact:
            # Prefer Edge app window class
            cls = ctypes.create_unicode_buffer(256)
            _user32.GetClassNameW(hwnd, cls, 256)
            if 'Chrome_WidgetWin' in cls.value or not found:
                found.append(hwnd)
        return True

    _user32.EnumWindows(EnumWindowsProc(_cb), 0)
    return found[0] if found else None


def round_window_corners(hwnd, radius=22):
    """Apply smooth rounded corners via Win32 region (no TransparencyKey click-through bugs)."""
    if not hwnd or not _user32:
        return
    try:
        # Remove rounding when maximized so window fills screen edge-to-edge
        if _user32.IsZoomed(hwnd):
            _user32.SetWindowRgn(hwnd, 0, True)
            return
        gdi32 = ctypes.windll.gdi32
        rect = wintypes.RECT()
        if _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            rgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, radius * 2, radius * 2)
            _user32.SetWindowRgn(hwnd, rgn, True)
    except Exception:
        pass


def style_titlebar(hwnd, dark=True):
    """Apply matching dark/light Liquid Glass caption color to native Windows chrome."""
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


def make_tray_image():
    """Draw a sleek hourglass icon matching the Study Helper Liquid Glass brand."""
    size = 64
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Soft rounded glass badge background
    d.rounded_rectangle([4, 4, 60, 60], radius=16, fill=(14, 24, 42, 240), outline=(125, 211, 252, 220), width=3)
    # Hourglass glyph
    d.line([(20, 16), (44, 16)], fill=(125, 211, 252, 255), width=4)
    d.line([(20, 48), (44, 48)], fill=(125, 211, 252, 255), width=4)
    d.polygon([(22, 18), (42, 18), (32, 32)], fill=(129, 140, 248, 220))
    d.polygon([(32, 32), (42, 46), (22, 46)], fill=(94, 234, 212, 220))
    return img


class FloatingOverlay:
    """Detached, draggable, always-on-top mini timer overlay with no close button."""

    def __init__(self, get_state_fn):
        self.get_state_fn = get_state_fn
        self.thread = None
        self._stop_evt = threading.Event()
        self._root = None
        self._visible = False
        self._drag_x = 0
        self._drag_y = 0
        self._last_dark = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self._stop_evt.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self._stop_evt.set()
        if self._root:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass

    def _round_rect(self, canvas, x1, y1, x2, y2, r, **kwargs):
        pts = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return canvas.create_polygon(pts, smooth=True, **kwargs)

    def _run(self):
        root = tk.Tk()
        self._root = root
        w, h = 196, 86
        screen_w = root.winfo_screenwidth()
        x = max(12, screen_w - w - 22)
        y = 22

        root.title('Study Helper Overlay')
        root.overrideredirect(True)
        root.attributes('-topmost', True)
        root.attributes('-alpha', 0.90)
        root.geometry(f'{w}x{h}+{x}+{y}')
        # Transparent key color for rounded corners on Windows
        key_color = '#010203'
        root.configure(bg=key_color)
        try:
            root.wm_attributes('-transparentcolor', key_color)
        except tk.TclError:
            pass

        canvas = tk.Canvas(root, width=w, height=h, bg=key_color, highlightthickness=0, bd=0)
        canvas.pack(fill='both', expand=True)

        bg_rect = self._round_rect(canvas, 2, 2, w - 2, h - 2, 18, fill='#111a2c', outline='#3c536e', width=1.5)
        dot_id = canvas.create_oval(16, 17, 24, 25, fill='#7dd3fc', outline='')
        label_id = canvas.create_text(32, 21, anchor='w', text='ĐANG HỌC', fill='#9cb3cc', font=('Segoe UI Semibold', 8))
        time_id = canvas.create_text(w // 2, 48, anchor='center', text='25:00', fill='#f3f7ff', font=('Segoe UI Light', 26))
        track_id = canvas.create_line(18, 72, w - 18, 72, fill='#2b3c54', width=3, capstyle='round')
        bar_id = canvas.create_line(18, 72, w - 18, 72, fill='#7dd3fc', width=3, capstyle='round')

        def on_down(event):
            self._drag_x = event.x_root - root.winfo_x()
            self._drag_y = event.y_root - root.winfo_y()

        def on_move(event):
            nx = event.x_root - self._drag_x
            ny = event.y_root - self._drag_y
            root.geometry(f'+{nx}+{ny}')

        canvas.bind('<ButtonPress-1>', on_down)
        canvas.bind('<B1-Motion>', on_move)

        root.withdraw()

        def tick():
            if self._stop_evt.is_set():
                root.destroy()
                return
            try:
                state = self.get_state_fn()
                sess = state.get('session', {})
                prefs = state.get('preferences', {})
                active = bool(sess.get('active'))
                dark = bool(prefs.get('dark', True))

                if dark != self._last_dark:
                    self._last_dark = dark
                    if dark:
                        canvas.itemconfig(bg_rect, fill='#111a2c', outline='#3f5672')
                        canvas.itemconfig(label_id, fill='#a0b7d1')
                        canvas.itemconfig(time_id, fill='#f3f7ff')
                        canvas.itemconfig(track_id, fill='#2a3b52')
                    else:
                        canvas.itemconfig(bg_rect, fill='#eef4fc', outline='#b7cae3')
                        canvas.itemconfig(label_id, fill='#4c607a')
                        canvas.itemconfig(time_id, fill='#0f172a')
                        canvas.itemconfig(track_id, fill='#cbd9ec')

                if active:
                    if not self._visible:
                        sw = root.winfo_screenwidth()
                        root.geometry(f'{w}x{h}+{max(12, sw - w - 22)}+22')
                        root.deiconify()
                        root.attributes('-topmost', True)
                        self._visible = True
                    rem = max(0, int(sess.get('remaining', 0) + 0.999))
                    dur = max(1, sess.get('duration', 1))
                    mins, secs = divmod(rem, 60)
                    canvas.itemconfig(time_id, text=f'{mins:02d}:{secs:02d}')
                    paused = sess.get('state') == 'paused'
                    mode_txt = {'normal': 'THƯỜNG', 'parent': 'PARENT', 'jail': 'JAIL'}.get(sess.get('mode'), 'HỌC')
                    canvas.itemconfig(label_id, text=('TẠM DỪNG' if paused else f'ĐANG HỌC • {mode_txt}'))
                    color = '#fcd34d' if paused else ('#7dd3fc' if dark else '#0284c7')
                    canvas.itemconfig(dot_id, fill=color)
                    canvas.itemconfig(bar_id, fill=color)
                    frac = max(0.0, min(1.0, sess.get('remaining', 0) / dur))
                    end_x = 18 + (w - 36) * frac
                    canvas.coords(bar_id, 18, 72, max(18, end_x), 72)
                else:
                    if self._visible:
                        root.withdraw()
                        self._visible = False
            except Exception:
                pass
            root.after(250, tick)

        root.after(250, tick)
        try:
            root.mainloop()
        except Exception:
            pass


class DesktopShell:
    """Coordinates main Edge window visibility, DWM caption styling, tray icon, and overlay."""

    def __init__(self, get_state_fn, on_quit, on_reopen=None):
        self.get_state_fn = get_state_fn
        self.on_quit = on_quit
        self.on_reopen = on_reopen
        self.hwnd = None
        self.had_window = False
        self.hidden_by_app = False
        self.tray = None
        self.overlay = FloatingOverlay(get_state_fn)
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
        if self.hwnd and _user32:
            if _user32.IsWindow(self.hwnd):
                return self.hwnd
            self.hwnd = None
            self.had_window = False
        hwnd = find_window_by_title('Study Helper')
        if hwnd:
            self.hwnd = hwnd
            self.had_window = True
        return self.hwnd

    def window_closed_by_user(self):
        if not self.had_window or not _user32:
            return False
        return not bool(_user32.IsWindow(self.hwnd))

    def _watch_window(self):
        for _ in range(40):
            if self._stop_evt.is_set():
                return
            if self._ensure_hwnd():
                break
            time.sleep(0.25)
        while not self._stop_evt.is_set():
            hwnd = self._ensure_hwnd()
            if hwnd:
                dark = bool(self.get_state_fn().get('preferences', {}).get('dark', True))
                if dark != self._last_dark:
                    self._last_dark = dark
                    style_titlebar(hwnd, dark=dark)
                    round_window_corners(hwnd)
            time.sleep(0.6)

    def apply_theme(self, dark):
        self._last_dark = bool(dark)
        hwnd = self._ensure_hwnd()
        if hwnd:
            style_titlebar(hwnd, dark=bool(dark))

    def hide_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            self.hidden_by_app = True
            _user32.ShowWindow(hwnd, SW_HIDE)

    def show_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            self.hidden_by_app = False
            _user32.ShowWindow(hwnd, SW_RESTORE)
            _user32.ShowWindow(hwnd, SW_SHOW)
            _user32.SetForegroundWindow(hwnd)
        elif self.on_reopen:
            self.hidden_by_app = False
            self._last_dark = None
            self.on_reopen()

    def close_main_window(self):
        hwnd = self._ensure_hwnd()
        if hwnd and _user32:
            WM_CLOSE = 0x0010
            _user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    def enter_jail_focus(self):
        self.show_main_window()

    def exit_jail_focus(self):
        self.show_main_window()

    def _run_tray(self):
        def on_open(icon, item):
            self.show_main_window()

        def on_exit(icon, item):
            self.on_quit()

        menu = pystray.Menu(
            pystray.MenuItem('Mở Study Helper', on_open, default=True),
            pystray.MenuItem('Thoát', on_exit),
        )
        self.tray = pystray.Icon('StudyHelper', make_tray_image(), 'Study Helper', menu)
        try:
            self.tray.run()
        except Exception:
            pass
