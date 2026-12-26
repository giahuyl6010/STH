/* Desktop Overlay adapter for Neko Tick's shared Dynamic Island markup.
 * Uses the exact same #dynamicIsland DOM, style.css, design tokens, and
 * animations as the In-app Island (Single Source of Truth).
 */
const $ = (id) => document.getElementById(id);
const pyApi = (name, ...args) => window.pywebview?.api?.[name]?.(...args);

const I_PLAY = '<svg class="i-fill" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>';
const I_PAUSE = '<svg class="i-fill" viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg>';
const I_DOCK_IN = '<svg class="i" viewBox="0 0 24 24"><path d="M9 15l-6 6M3 15v6h6M21 12v7a2 2 0 01-2 2h-7M3 9V5a2 2 0 012-2h14a2 2 0 012 2v3"/></svg>';

const pad2 = (n) => String(n).padStart(2, '0');
function fmtMmss(sec) {
  if (!sec || !Number.isFinite(sec)) return '0:00';
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${pad2(s % 60)}`;
}
function paintRange(el) {
  if (!el) return;
  el.style.setProperty('--v', `${Number(el.value || 0)}%`);
}
function setCover(el, src) {
  if (!el) return;
  if (src) {
    el.style.backgroundImage = `url("${src}")`;
    el.classList.add('has-cover');
  } else {
    el.style.backgroundImage = '';
    el.classList.remove('has-cover');
  }
}

async function sendCmd(payload) {
  try {
    await fetch('/api/island/command', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  } catch (_) {}
}

const island = $('dynamicIsland');
const eqEl = island?.querySelector('.eq');

// Swap the detach button into a "pin back into app" button inside overlay mode
const dockBtn = $('islandDetach');
if (dockBtn) {
  dockBtn.innerHTML = I_DOCK_IN;
  dockBtn.title = 'Ghim lại vào ứng dụng';
  dockBtn.setAttribute('aria-label', 'Ghim lại vào ứng dụng');
  dockBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    sendCmd({ type: 'reattach' });
  });
}

let currentDuration = 0;
let currentPlaying = false;
let currentCoverKey = '';
let islandHovered = false;
let collapseTimer = null;
let dragging = false;
let dragged = false;

function reportHitRect() {
  if (!island || !window.pywebview) return;
  const r = island.getBoundingClientRect();
  pyApi('set_hit_rect', r.left, r.top, r.width, r.height, window.devicePixelRatio || 1);
}

let rectWatchTimer = null;
function watchHitRectDuringTransition(ms = 480) {
  reportHitRect();
  if (rectWatchTimer) clearInterval(rectWatchTimer);
  const start = performance.now();
  rectWatchTimer = setInterval(() => {
    reportHitRect();
    if (performance.now() - start >= ms) {
      clearInterval(rectWatchTimer);
      rectWatchTimer = null;
      reportHitRect();
    }
  }, 32);
}

function setExpanded(expanded) {
  if (!island) return;
  island.classList.remove('hidden');
  island.classList.toggle('expanded', expanded);
  island.classList.toggle('compact', !expanded);
  watchHitRectDuringTransition(480);
}

function scheduleCollapse() {
  clearTimeout(collapseTimer);
  if (!currentPlaying) return;
  collapseTimer = setTimeout(() => {
    if (!islandHovered && currentPlaying && !dragging) {
      setExpanded(false);
    }
  }, 3000);
}

island?.addEventListener('mouseenter', () => {
  islandHovered = true;
  clearTimeout(collapseTimer);
  setExpanded(true);
});
island?.addEventListener('mouseleave', () => {
  islandHovered = false;
  if (!dragging) scheduleCollapse();
});
island?.addEventListener('click', (e) => {
  if (dragged) {
    dragged = false;
    return;
  }
  if (island.classList.contains('compact')) {
    e.stopPropagation();
    setExpanded(true);
  }
});

// Controls wired directly to Neko Tick playback engine (with instant optimistic UI)
let optimisticPlayUntil = 0;
let optimisticShuffleUntil = 0;
let optimisticFavUntil = 0;

function applyPlayUI(playing) {
  currentPlaying = Boolean(playing);
  $('islandPlay').innerHTML = currentPlaying ? I_PAUSE : I_PLAY;
  $('islandDisc').classList.toggle('paused', !currentPlaying);
  eqEl?.classList.toggle('paused', !currentPlaying);
}

$('islandPlay')?.addEventListener('click', (e) => {
  e.stopPropagation();
  const next = !currentPlaying;
  optimisticPlayUntil = performance.now() + 450;
  applyPlayUI(next);
  if (!next) clearTimeout(collapseTimer);
  else if (!islandHovered) scheduleCollapse();
  sendCmd({ type: 'play_pause' });
});
$('islandPrev')?.addEventListener('click', (e) => { e.stopPropagation(); sendCmd({ type: 'prev' }); });
$('islandNext')?.addEventListener('click', (e) => { e.stopPropagation(); sendCmd({ type: 'next' }); });
$('islandShuffle')?.addEventListener('click', (e) => {
  e.stopPropagation();
  optimisticShuffleUntil = performance.now() + 450;
  $('islandShuffle').classList.toggle('active');
  sendCmd({ type: 'shuffle' });
});
$('islandFav')?.addEventListener('click', (e) => {
  e.stopPropagation();
  optimisticFavUntil = performance.now() + 450;
  $('islandFav').classList.toggle('active');
  sendCmd({ type: 'favorite' });
});

$('islandSeek')?.addEventListener('input', (e) => {
  const frac = Math.max(0, Math.min(1, Number(e.target.value || 0) / 100));
  paintRange(e.target);
  if (currentDuration > 0) $('islandCur').textContent = fmtMmss(frac * currentDuration);
  sendCmd({ type: 'seek', fraction: frac });
});
$('islandVol')?.addEventListener('input', (e) => {
  const v = Math.max(0, Math.min(100, Number(e.target.value || 0)));
  $('islandVolPct').textContent = `${v}%`;
  paintRange(e.target);
  sendCmd({ type: 'volume', value: v });
});

// Native window drag using screen coordinates (works seamlessly across monitors)
let startX = 0;
let startY = 0;
let dragRaf = 0;

island?.addEventListener('pointerdown', (e) => {
  if (e.button !== 0 || !window.pywebview) return;
  if (e.target.closest('button, input')) return;
  dragging = true;
  dragged = false;
  startX = e.screenX;
  startY = e.screenY;
  island.setPointerCapture?.(e.pointerId);
  pyApi('begin_drag');
});

window.addEventListener('pointermove', (e) => {
  if (!dragging) return;
  if (!dragged && Math.hypot(e.screenX - startX, e.screenY - startY) >= 4) {
    dragged = true;
  }
  if (!dragged || dragRaf) return;
  dragRaf = requestAnimationFrame(async () => {
    dragRaf = 0;
    await pyApi('move_drag');
  });
});

window.addEventListener('pointerup', async () => {
  if (!dragging) return;
  dragging = false;
  await pyApi('end_drag');
  if (!islandHovered) scheduleCollapse();
});

// Sync state from Neko Tick server
let pollTimer = null;
async function pollSnapshot() {
  let nextDelay = 300;
  try {
    const qs = currentCoverKey ? `?coverKey=${encodeURIComponent(currentCoverKey)}` : '';
    const res = await fetch(`/api/island/snapshot${qs}`, { cache: 'no-store' });
    if (res.ok) {
      const s = await res.json();
      const lang = s.lang === 'en' ? 'en' : 'vi';
      if (dockBtn) {
        const lbl = lang === 'en' ? 'Dock back into app' : 'Ghim lại vào ứng dụng';
        dockBtn.title = lbl;
        dockBtn.setAttribute('aria-label', lbl);
      }

      document.documentElement.dataset.accent = s.accent || 'ocean';
      document.documentElement.dataset.motion = s.motion === false ? 'off' : 'on';
      document.documentElement.dataset.theme = s.dark === false ? 'light' : 'dark';

      const fallbackTitle = lang === 'en' ? 'Nothing playing' : 'Chưa phát bài nào';
      const fallbackArtist = lang === 'en' ? 'Local music' : 'Nhạc trên máy';
      const title = s.title || fallbackTitle;
      const artist = (s.artist && s.artist !== 'Nhạc trên máy') ? s.artist : fallbackArtist;

      $('islandMiniText').textContent = title;
      $('islandTitle').textContent = title;
      $('islandArtist').textContent = artist;

      if (s.coverChanged) {
        currentCoverKey = s.coverKey || '';
        setCover($('islandCover'), s.cover || '');
        setCover($('islandDisc'), s.cover || '');
      }

      if (performance.now() >= optimisticPlayUntil) {
        applyPlayUI(Boolean(s.playing));
      }
      currentDuration = Number(s.duration || 0);
      const cur = Number(s.currentTime || 0);
      const pct = currentDuration > 0 ? Math.min(100, Math.max(0, (cur / currentDuration) * 100)) : 0;

      $('islandCur').textContent = fmtMmss(cur);
      $('islandDur').textContent = fmtMmss(currentDuration);
      if (document.activeElement !== $('islandSeek')) {
        $('islandSeek').value = pct;
        paintRange($('islandSeek'));
      }
      $('islandMiniProg').style.width = `${pct}%`;

      if (document.activeElement !== $('islandVol')) {
        const v = Math.max(0, Math.min(100, Number(s.volume ?? 80)));
        $('islandVol').value = v;
        $('islandVolPct').textContent = `${v}%`;
        paintRange($('islandVol'));
      }

      if (performance.now() >= optimisticShuffleUntil) {
        $('islandShuffle').classList.toggle('active', Boolean(s.shuffle));
      }
      if (performance.now() >= optimisticFavUntil) {
        $('islandFav').classList.toggle('active', Boolean(s.favorite));
      }

      if (s.detached) {
        island.classList.remove('hidden');
      }
      nextDelay = currentPlaying ? 150 : 320;
    }
  } catch (_) {
    nextDelay = 500;
  }
  pollTimer = setTimeout(pollSnapshot, nextDelay);
}

window.addEventListener('DOMContentLoaded', () => {
  island?.classList.remove('hidden');
  island?.classList.add('compact');
  window.addEventListener('pywebviewready', () => {
    reportHitRect();
    setTimeout(reportHitRect, 200);
  });
  window.addEventListener('resize', reportHitRect);
  pollSnapshot();
});
