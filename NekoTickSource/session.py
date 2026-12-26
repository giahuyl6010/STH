"""Clock-based study session state, independent of the UI."""
import time

MODES = ('normal', 'parent', 'jail')
ACTIVE = ('running', 'paused')
JAIL_WARNINGS = frozenset({'select', 'start'})


class StudySession:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.state = 'idle'
        self.mode = 'normal'
        self.duration = 0
        self.remaining = 0
        self.deadline = None

    def start(self, minutes, mode='normal', warnings=()):
        """Start a session. Jail mode needs both warnings acknowledged."""
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= 180:
            raise ValueError('Duration must be 1–180 minutes')
        return self.start_seconds(minutes * 60, mode=mode, warnings=warnings)

    def start_seconds(self, seconds, mode='normal', warnings=()):
        """Start a session with second precision (1–86400 seconds / 24 hours)."""
        if self.state in ACTIVE:
            raise ValueError('A session is already active')
        if not isinstance(seconds, int) or isinstance(seconds, bool) or not 1 <= seconds <= 86400:
            raise ValueError('Duration must be 1–86400 seconds')
        if mode not in MODES:
            raise ValueError('Unknown mode')
        if mode == 'jail' and not JAIL_WARNINGS <= set(warnings):
            raise ValueError('Jail mode needs both warnings acknowledged')
        self.mode = mode
        self.duration = seconds
        self.remaining = self.duration
        self.deadline = self.clock() + self.duration
        self.state = 'running'

    @property
    def active(self):
        return self.state in ACTIVE

    @property
    def can_edit_settings(self):
        return not (self.mode == 'jail' and self.active)

    @property
    def can_pause(self):
        return not (self.mode == 'jail' and self.active)

    def update(self):
        if self.state == 'running':
            self.remaining = max(0, self.deadline - self.clock())
            if self.remaining == 0:
                self.state = 'completed'
                self.deadline = None
        return self.remaining

    def pause(self):
        self.update()
        if self.state == 'running':
            if not self.can_pause:
                raise PermissionError('Jail mode does not allow pausing')
            self.state = 'paused'
            self.deadline = None

    def resume(self):
        if self.state == 'paused':
            self.deadline = self.clock() + self.remaining
            self.state = 'running'

    def stop(self, verified=False):
        """Regular early stop. Parent needs verified=True; jail never allows it."""
        self.update()
        if self.active:
            if self.mode == 'jail' or (self.mode == 'parent' and not verified):
                raise PermissionError('Early stop is not allowed in this mode')
            self.state = 'stopped'
            self.deadline = None
        return self.elapsed

    def emergency_exit(self):
        """Always available. A session that already completed stays completed."""
        self.update()
        if self.active:
            self.state = 'emergency'
            self.deadline = None
        return self.elapsed

    @property
    def elapsed(self):
        return max(0, self.duration - self.remaining)
