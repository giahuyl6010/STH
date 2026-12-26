"""Optional desktop tray and floating session clock."""
import tkinter as tk
from tkinter import ttk


class SessionDisplay:
    def __init__(self, root):
        self.root = root
        self.overlay = None
        self.label = None
        self.tray = None
        self.background = None

    def show(self, seconds):
        if self.overlay is None:
            self.overlay = tk.Toplevel(self.root)
            self.overlay.title('Đồng hồ học')
            self.overlay.attributes('-topmost', True)
            self.overlay.resizable(False, False)
            self.overlay.overrideredirect(True)
            self.overlay.configure(background='#ff00ff')
            try:
                self.overlay.attributes('-transparentcolor', '#ff00ff')
            except tk.TclError:
                pass
            canvas = tk.Canvas(self.overlay, width=272, height=152, bg='#ff00ff', highlightthickness=0)
            canvas.pack()
            self.draw_glass(canvas)
            self.label = canvas.create_text(136, 68, text='', fill='#ffffff', font=('Segoe UI', 34, 'normal'))
            canvas.create_text(136, 107, text='PHIÊN HỌC', fill='#e1f1ff', font=('Segoe UI', 9, 'bold'))
            canvas.create_text(136, 130, text='Mở StudyLock', fill='#f0f7ff', font=('Segoe UI', 9), tags='restore')
            canvas.tag_bind('restore', '<Button-1>', lambda event: self.restore())
            self.clock_canvas = canvas
            self.overlay.update_idletasks()
            x = max(0, self.overlay.winfo_screenwidth() - self.overlay.winfo_reqwidth() - 20)
            self.overlay.geometry(f'+{x}+20')
            self.overlay.protocol('WM_DELETE_WINDOW', self.restore)
        self.update(seconds)
        self.overlay.deiconify()
        self.overlay.lift()
        self.overlay.attributes('-topmost', True)

    def update(self, seconds):
        if self.label is not None:
            seconds = max(0, int(seconds + 0.999))
            self.clock_canvas.itemconfigure(self.label, text=f'{seconds // 60:02}:{seconds % 60:02}')

    def draw_glass(self, canvas):
        try:
            from PIL import Image, ImageDraw, ImageTk
            scale = 2
            size = (272 * scale, 152 * scale)
            image = Image.new('RGB', size, '#203951')
            draw = ImageDraw.Draw(image)
            for y in range(size[1]):
                t = y / size[1]
                rgb = tuple(int(a * (1-t) + b * t) for a, b in zip((101, 132, 157), (37, 66, 91)))
                draw.line((0, y, size[0], y), fill=rgb)
            draw.rounded_rectangle((2, 2, size[0]-3, size[1]-3), radius=64, outline='#b9d8ed', width=4)
            draw.arc((14, 8, size[0]-14, 130), 185, 350, fill='#d6e8f5', width=3)
            mask = Image.new('L', size)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0]-1, size[1]-1), radius=64, fill=255)
            image.putalpha(mask)
            self.background = ImageTk.PhotoImage(image.resize((272, 152), Image.Resampling.LANCZOS))
            canvas.create_image(0, 0, image=self.background, anchor='nw')
        except ImportError:
            canvas.create_polygon(20, 2, 252, 2, 270, 20, 270, 132, 252, 150, 20, 150, 2, 132, 2, 20,
                                  smooth=True, fill='#466580', outline='#b9d8ed', width=2)

    def minimize(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            image = Image.new('RGB', (64, 64), '#334155')
            draw = ImageDraw.Draw(image)
            draw.ellipse((12, 12, 52, 52), outline='white', width=4)
            draw.line((32, 18, 32, 32, 43, 38), fill='white', width=4)
            self.tray = pystray.Icon('StudyLock', image, 'StudyLock', pystray.Menu(
                pystray.MenuItem('Mở StudyLock', lambda *_: self.root.after(0, self.restore), default=True)))
            self.tray.run_detached()
            self.root.withdraw()
        except ImportError:
            self.root.iconify()

    def restore(self):
        self.root.deiconify()
        self.root.lift()
        if self.tray is not None:
            self.tray.stop()
            self.tray = None
    def close(self):
        self.restore()
        if self.overlay is not None:
            self.overlay.destroy()
            self.overlay = self.label = None
            self.background = None
