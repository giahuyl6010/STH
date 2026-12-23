"""Control-flow smoke test with a fake Tk (real Tk unavailable here). Not a GUI test."""
import sys, types, os, tempfile
from unittest.mock import MagicMock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

class Var:
    def __init__(self, value="", **k): self.v = value
    def get(self): return self.v
    def set(self, v): self.v = v
    def trace_add(self, *a): pass

class W(MagicMock):
    pass

tk = types.ModuleType('tkinter'); tk.StringVar = tk.IntVar = tk.BooleanVar = Var
tk.TclError = type('TclError', (Exception,), {}); tk.Tk = tk.Frame = tk.Listbox = tk.Label = (lambda *a, **k: MagicMock())
ttk = types.ModuleType('tkinter.ttk')
for n in ('Style','Notebook','Frame','Label','Checkbutton','Spinbox','Radiobutton','Button','Entry'):
    setattr(ttk, n, lambda *a, **k: MagicMock())
mb = types.ModuleType('tkinter.messagebox')
fd = types.ModuleType('tkinter.filedialog'); fd.askopenfilename = lambda **k: ''
sd = types.ModuleType('tkinter.simpledialog')
tk.ttk, tk.messagebox, tk.filedialog, tk.simpledialog = ttk, mb, fd, sd
sys.modules.update({'tkinter': tk, 'tkinter.ttk': ttk, 'tkinter.messagebox': mb, 'tkinter.filedialog': fd, 'tkinter.simpledialog': sd})

log = []
answers = {'askokcancel': [], 'askyesno': [], 'askstring': []}
def mk(name, default):
    def f(*a, **k):
        log.append((name, a[0] if a else ''))
        q = answers[name]
        return q.pop(0) if q else default
    return f
mb.askokcancel = mk('askokcancel', True); mb.askyesno = mk('askyesno', True)
for n in ('showwarning','showerror','showinfo'):
    setattr(mb, n, (lambda n: lambda *a, **k: log.append((n, a[0] if a else '')))(n))
sd.askstring = mk('askstring', None)

import study_helper as sh
sh.DATA = sh.Path(tempfile.mkdtemp()) / 'data.json'
now = [1000.0]
import session
def fresh():
    app = sh.StudyHelper(MagicMock())
    app.engine = session.StudySession(lambda: now[0])
    app.minutes = Var(5)
    return app
def check(c, msg):
    print(('PASS ' if c else 'FAIL ') + msg)
    if not c: sys.exit(1)

# --- Parent: create password, wrong, cancel, right
app = fresh()
answers['askstring'] += ['abcd1', 'abcd1']
app.mode.set('parent'); app.change_mode()
check(app.mode.get() == 'parent' and 'parent' in app.data and 'abcd1' not in str(app.data), 'parent password created, stored hashed')
app.begin(); now[0] += 60
answers['askstring'] += ['wrong']; app.request_stop()
check(app.started is not None and app.engine.state == 'running', 'wrong password keeps session running')
answers['askstring'] += [None]; app.request_stop()
check(app.started is not None, 'cancelled password prompt keeps session running')
answers['askstring'] += ['abcd1']; app.request_stop()
check(app.started is None and app.data['history'][-1]['status'] == 'stopped' and app.data['history'][-1]['seconds'] == 60, 'right password stops, history recorded')

# --- Parent password mismatch
app = fresh(); app.data.pop('parent', None)
answers['askstring'] += ['abcd1', 'different']
app.mode.set('parent'); app.change_mode()
check(app.mode.get() == 'normal', 'mismatched confirm reverts to normal mode')

# --- Jail: cancel at first warning
app = fresh(); answers['askokcancel'] += [False]
app.mode.set('jail'); app.change_mode()
check(app.mode.get() == 'normal' and not app.jail_warned, 'cancel jail warning 1 -> back to normal')
# cancel at second warning
answers['askokcancel'] += [True, False]
app.mode.set('jail'); app.change_mode(); app.begin()
check(app.started is None and app.engine.state == 'idle', 'cancel jail warning 2 -> no session')
# full jail
answers['askokcancel'] += [True]; app.begin()
check(app.started is not None and app.engine.mode == 'jail', 'jail starts after both warnings')
check(app.settings_locked() and str(app.stop.config.call_args) .find('disabled') > 0, 'jail locks settings, stop disabled')
n = len(app.data['history']) if 'history' in app.data else 0
app.request_stop(); app.toggle()
check(app.started is not None and app.engine.state == 'running', 'jail refuses stop and pause')
answers['askyesno'] += [False]; app.emergency_exit()
check(app.started is not None, 'cancelling emergency confirm keeps session')
answers['askyesno'] += [True]; app.emergency_exit()
check(app.started is None and app.data['history'][-1]['status'] == 'emergency', 'emergency exit works, recorded')
check(app.mode.get() == 'normal' and not app.jail_warned, 'mode resets after jail')

# --- Jail auto finish
answers['askokcancel'] += [True, True]
app.mode.set('jail'); app.change_mode(); app.begin()
now[0] += 5 * 60 + 1; app.tick()
check(app.started is None and app.data['history'][-1]['status'] == 'completed' and app.data['history'][-1]['seconds'] == 300, 'jail auto-completes at time up')

# --- Jail started without select warning is refused
app = fresh(); app.mode.set('jail'); answers['askokcancel'] += [True]
app.begin()
check(app.started is None, 'jail without first warning refused by engine')

# --- App blocking (all modes) + focus screen
import blocker
sent = []
blocker.running_processes = lambda runner=None: {'chrome.exe', 'unikey.exe'}
blocker.request_close = lambda exes, runner=None: sent.extend(exes) or list(exes)
blocker.still_open = lambda exes, runner=None: []
app = fresh()
app.selected_apps = {'C:/x/Chrome.lnk', 'C:/x/UniKey.lnk'}
app.targets = {'C:/x/Chrome.lnk': 'chrome.exe', 'C:/x/UniKey.lnk': 'unikey.exe'}
answers['askyesno'] += [False]
app.begin()
check(sent == [] and 'C:/x/Chrome.lnk' in app.declined, 'declining the close prompt closes nothing and is remembered')
app.offer_close()
check(sent == [], 'declined app not asked again this session')
app.engine.emergency_exit(); app.finish()
answers['askyesno'] += [True]
app.begin()
check(sent == ['chrome.exe'], 'confirmed close only asks chrome (UniKey protected, never closed)')
app.engine.emergency_exit(); app.finish()

app = fresh(); app.selected_apps = {'C:/x/Chrome.lnk'}; app.targets = {'C:/x/Chrome.lnk': 'chrome.exe'}
sent.clear(); app.mode.set('jail'); app.jail_warned = True
answers['askokcancel'] += [True]; answers['askyesno'] += [True]
app.begin()
check(app.focus_screen and sent == ['chrome.exe'], 'jail: focus screen on, close prompt works in jail too')
app.root.attributes.assert_any_call('-fullscreen', True)
answers['askyesno'] += [True]; app.emergency_exit()
check(not app.focus_screen, 'emergency exit leaves focus screen')
app.root.attributes.assert_any_call('-fullscreen', False)
app.mode.set('normal'); answers['askyesno'] += [True]; sent.clear(); app.begin()
check(not app.focus_screen, 'normal mode never goes fullscreen')
print('ALL OK')
