import json
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from datetime import datetime, timedelta
from session import StudySession
import parent
import blocker
import threading
from storage import read_data, write_data, valid_history, totals
from catalog import build_catalog, filter_catalog
from session_display import SessionDisplay

DATA = Path(os.environ.get('LOCALAPPDATA', '.')) / 'study_helper.json'
MUSIC = ('Spotify', 'YouTube Music', 'SoundCloud')
MODE_NAMES = (('normal', 'Thường'), ('parent', 'Parent (dừng sớm cần mật khẩu)'), ('jail', 'Jail (không dừng thường)'))
STATUS_NAMES = {'completed': 'xong', 'stopped': 'dừng sớm', 'emergency': 'thoát khẩn cấp'}
JAIL_WARNING_1 = (
    'Chế độ Jail dành cho phiên tập trung tự nguyện.\n\n'
    '• Trong phiên không có nút dừng thường, không tạm dừng, không sửa cài đặt.\n'
    '• Cửa sổ này chiếm toàn màn hình và tự quay lại nếu bạn chuyển sang ứng dụng khác.\n'
    '• Phiên tự kết thúc khi hết giờ.\n'
    '• Ứng dụng không khóa Windows và không đóng ứng dụng khác.\n\nChọn chế độ Jail?')
JAIL_WARNING_2 = (
    'Sắp bắt đầu phiên Jail {minutes} phút.\n\n'
    'Bạn sẽ không dừng thường hay đổi cài đặt được cho đến khi hết giờ. '
    'Good Luck!\n\nNếu cần dừng gấp: Ctrl+Shift+E.\n\nBắt đầu ngay?')
DATA_READ_FAILED = False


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


def load_data():
    global DATA_READ_FAILED
    try:
        return read_data(DATA)
    except (OSError, ValueError) as exc:
        DATA_READ_FAILED = True
        messagebox.showwarning('Không đọc được dữ liệu', str(exc) + '\nDữ liệu hiện có sẽ được giữ nguyên.')
        return {}


class StudyHelper:
    def __init__(self, root):
        self.root = root
        self.display = SessionDisplay(root)
        self.engine = StudySession()
        self.data = load_data()
        self.remaining = 0
        self.deadline = None
        self.started = None
        self.paused = False
        self.mode = tk.StringVar(value='normal')
        self.previous_mode = 'normal'
        self.jail_warned = False
        self.always_locked = []
        self.targets = {}
        self.running = set()
        self.declined = set()
        self.block_busy = False
        self.focus_screen = False
        self.ticks = 0
        self._scan_result = None
        self.jail_locked = []
        root.title('Study Helper')
        root.geometry('640x680')
        root.minsize(520, 430)
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        self.dark = tk.BooleanVar(value=bool(self.data.get('dark', False)))
        self.sound = tk.BooleanVar(value=bool(self.data.get('sound', True)))
        self.apply_theme()
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill='both', expand=True, padx=12, pady=12)
        self.session = ttk.Frame(self.tabs, padding=16)
        self.history = ttk.Frame(self.tabs, padding=16)
        self.apps = ttk.Frame(self.tabs, padding=16)
        for tab, name in [(self.session, 'Phiên học'), (self.history, 'Lịch sử'), (self.apps, 'Danh mục')]:
            self.tabs.add(tab, text=name)
        self.preferences = ttk.Frame(self.tabs, padding=16)
        self.tabs.add(self.preferences, text='Cài đặt')
        for text, var in (('Giao diện tối', self.dark), ('Âm thanh khi hoàn thành', self.sound)):
            box = ttk.Checkbutton(self.preferences, text=text, variable=var, command=self.change_preferences)
            box.pack(anchor='w', pady=8)
            self.jail_locked.append(box)
        ttk.Label(self.session, text='Không gian học tập', font=('Segoe UI', 20, 'bold')).pack(pady=8)
        self.clock = ttk.Label(self.session, text='25:00', font=('Segoe UI', 38))
        self.clock.pack(pady=12)
        self.settings = ttk.Frame(self.session)
        self.settings.pack(pady=8)
        ttk.Label(self.settings, text='Số phút').pack(side='left', padx=5)
        self.minutes = tk.IntVar(value=25)
        spin = ttk.Spinbox(self.settings, from_=1, to=180, textvariable=self.minutes, width=6)
        spin.pack(side='left')
        self.always_locked.append(spin)
        ttk.Label(self.session, text='Chế độ').pack(pady=(8, 3))
        for value, label in MODE_NAMES:
            radio = ttk.Radiobutton(self.session, text=label, variable=self.mode, value=value, command=self.change_mode)
            radio.pack(anchor='w')
            self.always_locked.append(radio)
        ttk.Label(self.preferences, text='Nhạc khi bắt đầu').pack(anchor='w', pady=(16, 3))
        self.music = tk.StringVar(value='Không mở')
        self.music_paths = detect_music()
        for name, path in self.data.get('music_paths', {}).items():
            if name in MUSIC and Path(path).is_file() and Path(path).suffix.lower() == '.exe':
                self.music_paths[name] = path
        self.music_buttons = {}
        ttk.Radiobutton(self.preferences, text='Không mở', variable=self.music, value='Không mở').pack(anchor='w')
        for name in MUSIC:
            row_music = ttk.Frame(self.preferences)
            row_music.pack(fill='x')
            button = ttk.Radiobutton(row_music, text=name, variable=self.music, value=name)
            button.pack(side='left')
            bind = ttk.Button(row_music, text='Chọn ứng dụng', command=lambda n=name: self.bind_music(n))
            bind.pack(side='right')
            self.jail_locked.append(bind)
            self.music_buttons[name] = button
        self.refresh_music()
        row = ttk.Frame(self.session)
        row.pack(pady=18)
        self.start = ttk.Button(row, text='Bắt đầu', command=self.begin)
        self.start.pack(side='left', padx=4)
        self.pause = ttk.Button(row, text='Tạm dừng / tiếp tục', command=self.toggle, state='disabled')
        self.pause.pack(side='left', padx=4)
        self.stop = ttk.Button(row, text='Kết thúc', command=self.request_stop, state='disabled')
        self.stop.pack(side='left', padx=4)
        root.bind('<FocusOut>', self.on_focus_out, add='+')
        root.bind('<Control-Shift-E>', self.emergency_exit)
        root.bind('<Control-Shift-e>', self.emergency_exit)
        self.status = ttk.Label(self.session, text='Sẵn sàng')
        self.status.pack()
        self.summary = ttk.Label(self.history)
        self.summary.pack(anchor='w')
        self.records = tk.Listbox(self.history)
        self.records.pack(fill='both', expand=True, pady=8)
        ttk.Button(self.history, text='Xóa lịch sử', command=self.clear).pack(anchor='e')
        ttk.Label(self.apps, text='Danh mục ứng dụng để tham khảo').pack(anchor='w')
        self.query = tk.StringVar()
        ttk.Entry(self.apps, textvariable=self.query).pack(fill='x', pady=8)
        self.catalog = tk.Listbox(self.apps, selectmode='multiple', exportselection=False)
        self.selected_apps = set(self.data.get('selected_apps', []))
        self.visible_apps = []
        self.catalog.bind('<<ListboxSelect>>', self.remember_selection)
        self.catalog.pack(fill='both', expand=True)
        self.query.trace_add('write', lambda *_: self.show_apps())
        ttk.Button(self.apps, text='Làm mới', command=self.scan).pack(side='left', pady=8)
        add = ttk.Button(self.apps, text='Thêm tệp', command=self.add)
        add.pack(side='left', padx=8)
        self.jail_locked.append(add)
        self.scan()
        self.refresh_history()
        root.after(200, self.tick)

    def save(self):
        if DATA_READ_FAILED:
            messagebox.showwarning('Chưa lưu', 'Hãy sao lưu và sửa tệp dữ liệu hiện có trước khi lưu lại.')
            return
        self.data['music'] = self.music.get()
        self.data['dark'] = self.dark.get()
        self.data['sound'] = self.sound.get()
        self.data['selected_apps'] = sorted(self.selected_apps)
        try:
            write_data(DATA, self.data)
        except OSError as exc:
            messagebox.showerror('Không lưu được', str(exc))

    def apply_theme(self):
        bg, fg, field = ('#242936', '#f1f5f9', '#343b4b') if self.dark.get() else ('#f0f2f5', '#202938', '#ffffff')
        self.style.configure('.', background=bg, foreground=fg)
        self.style.configure('TEntry', fieldbackground=field, foreground=fg)
        self.style.configure('TCombobox', fieldbackground=field, foreground=fg)
        self.root.configure(background=bg)
        for widget in (getattr(self, 'records', None), getattr(self, 'catalog', None)):
            if widget is not None:
                widget.configure(background=field, foreground=fg)

    def change_preferences(self):
        self.apply_theme()
        self.save()

    def refresh_music(self):
        for name, button in self.music_buttons.items():
            available = bool(self.music_paths.get(name)) and Path(self.music_paths[name]).is_file()
            button.config(state='normal' if available and not self.settings_locked() else 'disabled')
        selected = self.data.get('music', 'Không mở') if self.music.get() == 'Không mở' else self.music.get()
        if selected in MUSIC and self.music_paths.get(selected) and Path(self.music_paths[selected]).is_file():
            self.music.set(selected)
        elif self.music.get() in MUSIC:
            self.music.set('Không mở')

    def bind_music(self, name):
        path = filedialog.askopenfilename(title=f'Chọn tệp ứng dụng {name}', filetypes=[('Ứng dụng Windows', '*.exe')])
        if path and Path(path).is_file() and Path(path).suffix.lower() == '.exe':
            self.music_paths[name] = path
            self.data.setdefault('music_paths', {})[name] = path
            self.refresh_music()
            self.save()

    def begin(self):
        try:
            minutes = int(self.minutes.get())
            if not 1 <= minutes <= 180:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror('Thời lượng', 'Nhập số từ 1 đến 180.')
            return
        mode = self.mode.get()
        warnings = []
        if mode == 'jail':
            if self.jail_warned:
                warnings.append('select')
            if not messagebox.askokcancel('Cảnh báo Jail (2/2)', JAIL_WARNING_2.format(minutes=minutes)):
                return
            warnings.append('start')
        try:
            self.engine.start(minutes, mode, warnings)
        except ValueError as exc:
            messagebox.showerror('Không bắt đầu được', str(exc))
            return
        self.remaining = self.engine.remaining
        self.duration = self.remaining
        self.started = datetime.now()
        self.deadline = self.engine.deadline
        self.paused = False
        self.start.config(state='disabled')
        self.pause.config(state='normal' if self.engine.can_pause else 'disabled')
        self.stop.config(state='disabled' if mode == 'jail' else 'normal')
        self.status.config(text='Đang học' + (' — chế độ Jail' if mode == 'jail' else ''))
        self.apply_lock()
        self.declined = set()
        self.ticks = 0
        if mode == 'jail':
            self.enter_focus_screen()
        else:
            self.display.minimize()
        self.root.after(150, self.show_session_clock)
        self.save()
        import subprocess
        path = self.music_paths.get(self.music.get(), '')
        if path and Path(path).is_file():
            try:
                subprocess.Popen([path])
            except OSError as exc:
                messagebox.showwarning('Không mở được nhạc', str(exc))
        elif self.music.get() in MUSIC:
            self.refresh_music()
            messagebox.showwarning('Ứng dụng nhạc', 'Không tìm thấy ứng dụng đã chọn.')
        self.offer_close()

    def toggle(self):
        if not self.engine.active:
            return
        if self.paused:
            self.engine.resume()
            self.deadline = self.engine.deadline
            self.status.config(text='Đang học')
        else:
            try:
                self.engine.pause()
            except PermissionError:
                messagebox.showinfo('Đang khóa', 'Chế độ Jail không cho tạm dừng. Cần dừng gấp thì nhấn Ctrl+Shift+E.')
                return
            if self.engine.state == 'completed':
                self.finish()
                return
            self.remaining = self.engine.remaining
            self.status.config(text='Đã tạm dừng')
        self.paused = not self.paused

    def ask_parent_password(self):
        password = simpledialog.askstring('Parent', 'Nhập mật khẩu để dừng sớm:', show='*', parent=self.root)
        if password is None:
            return False
        if parent.verify(password, self.data.get('parent')):
            return True
        messagebox.showerror('Parent', 'Sai mật khẩu. Phiên vẫn tiếp tục.')
        return False

    def request_stop(self):
        """Regular early stop. Parent asks for the password, jail refuses."""
        if self.started is None:
            return
        self.engine.update()
        verified = False
        if self.engine.active and self.engine.mode == 'parent':
            if not self.ask_parent_password():
                return
            verified = True
        try:
            self.engine.stop(verified=verified)
        except PermissionError:
            messagebox.showinfo('Đang khóa', 'Chế độ này không cho dừng thường. Cần dừng gấp thì nhấn Ctrl+Shift+E.')
            return
        self.finish()

    def emergency_exit(self, event=None):
        if self.started is None:
            return
        if not messagebox.askyesno('Thoát khẩn cấp', 'Kết thúc phiên ngay bây giờ?'):
            return
        self.engine.emergency_exit()
        self.finish()

    def show_session_clock(self):
        if self.started is not None:
            self.display.show(self.remaining)

    def finish(self):
        self.display.close()
        """Record a session whose engine already reached a final state."""
        if self.started is None or self.engine.active:
            return
        status = self.engine.state
        completed = status == 'completed'
        self.data.setdefault('history', []).append({
            'date': self.started.isoformat(), 'seconds': int(self.engine.elapsed),
            'complete': completed, 'mode': self.engine.mode, 'status': status})
        self.started = None
        self.deadline = None
        self.paused = False
        self.start.config(state='normal')
        self.pause.config(state='disabled')
        self.stop.config(state='disabled')
        if self.engine.mode == 'jail':
            self.mode.set('normal')
            self.previous_mode = 'normal'
            self.jail_warned = False
        self.status.config(text={'completed': 'Hoàn thành', 'emergency': 'Đã thoát khẩn cấp'}.get(status, 'Đã kết thúc'))
        self.leave_focus_screen()
        self.apply_lock()
        self.save()
        self.refresh_history()
        if completed and self.sound.get():
            self.root.bell()

    def settings_locked(self):
        return self.started is not None and not self.engine.can_edit_settings

    def apply_lock(self):
        active = self.started is not None
        for widget in self.always_locked:
            widget.config(state='disabled' if active else 'normal')
        for widget in self.jail_locked:
            widget.config(state='disabled' if self.settings_locked() else 'normal')
        self.refresh_music()

    def change_mode(self):
        mode = self.mode.get()
        self.jail_warned = False
        if mode == 'jail':
            if not messagebox.askokcancel('Cảnh báo Jail (1/2)', JAIL_WARNING_1):
                self.mode.set(self.previous_mode)
                return
            self.jail_warned = True
        elif mode == 'parent' and not self.ensure_parent_password():
            self.mode.set(self.previous_mode)
            return
        self.previous_mode = mode

    def ensure_parent_password(self):
        if parent.has_record(self.data.get('parent')):
            return True
        if DATA_READ_FAILED:
            messagebox.showwarning('Parent', 'Chưa đọc được dữ liệu nên không thể lưu mật khẩu. Hãy sửa tệp dữ liệu trước.')
            return False
        first = simpledialog.askstring('Parent', 'Đặt mật khẩu Parent:', show='*', parent=self.root)
        if first is None:
            return False
        try:
            record = parent.make_record(first)
        except ValueError as exc:
            messagebox.showerror('Parent', str(exc))
            return False
        if simpledialog.askstring('Parent', 'Nhập lại mật khẩu:', show='*', parent=self.root) != first:
            messagebox.showerror('Parent', 'Hai mật khẩu không khớp.')
            return False
        self.data['parent'] = record
        self.save()
        return True

    def offer_close(self):
        """Ask before closing running apps the user selected. Never forces."""
        if self.block_busy or not self.selected_apps:
            return
        self.block_busy = True
        try:
            selected = list(self.selected_apps)
            missing = [p for p in selected if p not in self.targets]
            if missing:
                self.targets.update(blocker.resolve_targets(missing))
            self.running = blocker.running_processes()
            plan = blocker.make_plan(selected, self.targets, self.running, self.protected(), self.declined)
            if not plan.to_close:
                return
            names = '\n'.join('• ' + blocker.label(path) for path, _ in plan.to_close)
            if not messagebox.askyesno('Ứng dụng đang mở', f'Các ứng dụng bạn đã chọn đang mở:\n\n{names}\n\n'
                                       'Hãy lưu công việc trước. Ứng dụng nào còn việc chưa lưu sẽ tự hỏi lưu, '
                                       'Study Helper không ép đóng.\n\nĐóng chúng ngay?'):
                self.declined.update(path for path, _ in plan.to_close)
                return
            exes = blocker.request_close(plan.exes)
            self.root.after(6000, lambda: self.report_still_open(exes))
        finally:
            self.block_busy = False

    def report_still_open(self, exes):
        left = blocker.still_open(exes)
        if left:
            messagebox.showinfo('Chưa đóng hết', 'Vẫn còn mở: ' + ', '.join(left) +
                                '\nCó thể chúng đang hỏi lưu việc. Hãy lưu rồi tự đóng.')

    def enter_focus_screen(self):
        try:
            self.root.attributes('-fullscreen', True)
            self.root.attributes('-topmost', True)
        except tk.TclError:
            return
        for tab in (self.history, self.apps, self.preferences):
            self.tabs.tab(tab, state='hidden')
        self.tabs.select(self.session)
        self.focus_screen = True
        self.root.focus_force()

    def leave_focus_screen(self):
        if not self.focus_screen:
            return
        self.focus_screen = False
        try:
            self.root.attributes('-topmost', False)
            self.root.attributes('-fullscreen', False)
        except tk.TclError:
            pass
        for tab in (self.history, self.apps, self.preferences):
            self.tabs.tab(tab, state='normal')

    def on_focus_out(self, event=None):
        if self.focus_screen:
            self.root.after(400, self.regrab_focus)

    def regrab_focus(self):
        # Only when focus left this application; dialogs of ours keep focus.
        if self.focus_screen and self.started and self.root.focus_displayof() is None:
            self.root.lift()
            self.root.focus_force()

    def tick(self):
        if self._scan_result is not None:
            self.targets, self.running = self._scan_result
            self._scan_result = None
            self.show_apps()
        if self.started:
            self.ticks += 1
            if self.ticks % 25 == 0:
                self.offer_close()
        if self.started and not self.paused:
            self.remaining = self.engine.update()
            if self.engine.state == 'completed':
                self.finish()
        if self.started:
            seconds = int(self.remaining + 0.999)
            self.display.update(self.remaining)
            self.clock.config(text=f'{seconds // 60:02}:{seconds % 60:02}')
        self.root.after(200, self.tick)

    def refresh_history(self):
        self.records.delete(0, 'end')
        today = datetime.now().date()
        history = valid_history(self.data.get('history', []))
        day_total, week_total = totals(history, today)
        for item in reversed(history):
            date = datetime.fromisoformat(item['date'])
            seconds = item['seconds']
            note = STATUS_NAMES.get(item.get('status'), '') if item.get('status') != 'completed' else ''
            mode = {'parent': ' [Parent]', 'jail': ' [Jail]'}.get(item.get('mode'), '')
            self.records.insert('end', f'{date:%d/%m/%Y %H:%M} — {seconds // 60} phút{mode}' + (f' ({note})' if note else ''))
        self.summary.config(text=f'Hôm nay {day_total // 60} phút · Tuần này {week_total // 60} phút')

    def clear(self):
        if messagebox.askyesno('Lịch sử', 'Xóa toàn bộ lịch sử học?'):
            self.data['history'] = []
            self.save()
            self.refresh_history()

    def scan(self):
        folders = [Path.home() / 'Desktop', Path.home() / 'AppData/Roaming/Microsoft/Windows/Start Menu/Programs']
        self.names = build_catalog(folders, self.data.get('extra_apps', []))
        self.show_apps()
        names = list(self.names)

        def work():
            self._scan_result = (blocker.resolve_targets(names), blocker.running_processes())
        threading.Thread(target=work, daemon=True).start()

    def show_apps(self):
        self.catalog.delete(0, 'end')
        self.visible_apps = filter_catalog(self.names, self.query.get())
        protected = self.protected()
        for i, name in enumerate(self.visible_apps):
            self.catalog.insert('end', self.app_label(name, protected))
            if name in self.selected_apps:
                self.catalog.selection_set(i)

    def protected(self):
        return blocker.protected_names(self.music_paths.values())

    def app_label(self, path, protected):
        exe = self.targets.get(path)
        text = blocker.label(path)
        if exe in protected:
            text += '  🔒 được bảo vệ'
        elif exe in self.running:
            text += '  ● đang chạy'
        return text

    def remember_selection(self, event=None):
        if self.settings_locked():
            self.show_apps()
            return
        visible = set(self.visible_apps)
        selected = {self.visible_apps[i] for i in self.catalog.curselection() if i < len(self.visible_apps)}
        self.selected_apps.difference_update(visible)
        self.selected_apps.update(selected)
        self.save()

    def add(self):
        name = filedialog.askopenfilename()
        if name:
            self.data.setdefault('extra_apps', []).append(name)
            self.save()
            self.scan()


if __name__ == '__main__':
    root = tk.Tk()
    app = StudyHelper(root)
    root.mainloop()
