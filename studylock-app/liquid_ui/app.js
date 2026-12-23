(() => {
  const $ = id => document.getElementById(id);

  const MODE_LABELS = {
    normal: 'Thường',
    parent: 'Parent',
    jail: 'Jail',
  };
  const STATUS_LABELS = {
    idle: 'Sẵn sàng',
    running: 'Đang học',
    paused: 'Tạm dừng',
    completed: 'Hoàn thành',
    stopped: 'Đã dừng sớm',
    emergency: 'Thoát khẩn cấp',
  };
  const HISTORY_STATUS_LABELS = {
    completed: { text: 'Xong', cls: 'badge-ok' },
    stopped: { text: 'Dừng sớm', cls: 'badge-warn' },
    emergency: { text: 'Khẩn cấp', cls: 'badge-danger' },
  };

  let appState = null;
  let draftMinutes = 25;
  let draftMode = 'normal';
  let jailWarnedSelect = false;
  let catalogItems = [];
  let catalogLoaded = false;
  let catalogFilter = 'all';
  let lastCompletedSeen = 0;
  let lastBlockerKey = '';
  let lastReportAt = 0;
  let toastTimer = null;
  let parentDialogMode = 'verify'; // 'verify' | 'setup'
  let confirmResolver = null;
  const DEFAULT_SPOTIFY_URL = 'https://open.spotify.com/playlist/37i9dQZF1DWWQRwui0ExPn';
  let currentSpotifyUrl = DEFAULT_SPOTIFY_URL;
  let lastSpotifyEmbedSrc = '';

  function toSpotifyEmbedUrl(raw, dark) {
    const val = (raw || '').trim();
    const theme = dark ? '0' : '1';
    if (!val) return '';
    // Support spotify:playlist:ID URI format
    const uriMatch = val.match(/^spotify:(playlist|album|track|episode|show|artist):([A-Za-z0-9]+)/i);
    if (uriMatch) {
      return `https://open.spotify.com/embed/${uriMatch[1].toLowerCase()}/${uriMatch[2]}?utm_source=generator&theme=${theme}`;
    }
    try {
      const u = new URL(val);
      if (!u.hostname.includes('spotify.com')) return '';
      const cleanPath = u.pathname.replace(/^\/embed\//, '/').replace(/^\/intl-[a-z-]+\//, '/');
      const pathMatch = cleanPath.match(/^\/(playlist|album|track|episode|show|artist)\/([A-Za-z0-9]+)/i);
      if (!pathMatch) return '';
      return `https://open.spotify.com/embed/${pathMatch[1].toLowerCase()}/${pathMatch[2]}?utm_source=generator&theme=${theme}`;
    } catch (_) {
      return '';
    }
  }

  function loadSpotifyEmbed(url, force = false) {
    const dark = document.documentElement.dataset.theme !== 'light';
    const embed = toSpotifyEmbedUrl(url, dark);
    if (!embed) return false;
    currentSpotifyUrl = url.trim();
    $('spotifyInput').value = currentSpotifyUrl;
    document.querySelectorAll('.music-presets .chip').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.spotify === currentSpotifyUrl);
    });
    if (force || embed !== lastSpotifyEmbedSrc) {
      lastSpotifyEmbedSrc = embed;
      $('spotifyFrame').src = embed;
    }
    return true;
  }

  async function api(url, method = 'GET', body = null) {
    const opts = { method, headers: {} };
    if (body !== null) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Lỗi ${res.status}`);
    return data;
  }

  function showToast(msg, ms = 3200) {
    const el = $('toast');
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, ms);
  }

  function formatTime(sec) {
    const n = Math.max(0, Math.ceil(sec));
    return `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
  }

  function formatMinutes(sec) {
    const mins = Math.round(sec / 60);
    if (mins < 60) return `${mins} phút`;
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return m ? `${h}g ${m}p` : `${h} giờ`;
  }

  function playChime() {
    if (!appState?.preferences?.sound) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      [523.25, 659.25, 783.99].forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.001, ctx.currentTime + i * 0.14);
        gain.gain.exponentialRampToValueAtTime(0.11, ctx.currentTime + i * 0.14 + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + i * 0.14 + 0.7);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + i * 0.14);
        osc.stop(ctx.currentTime + i * 0.14 + 0.72);
      });
    } catch (_) {}
  }

  function applyTheme(dark) {
    const prev = document.documentElement.dataset.theme;
    const next = dark ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    $('themeIconMoon').hidden = !dark;
    $('themeIconSun').hidden = dark;
    $('prefDark').checked = Boolean(dark);
    if (prev && prev !== next && lastSpotifyEmbedSrc) {
      loadSpotifyEmbed(currentSpotifyUrl, true);
    }
  }

  function moveTabIndicator() {
    const active = document.querySelector('.tab[aria-selected="true"]');
    const indicator = $('tabIndicator');
    if (!active || !indicator) return;
    indicator.style.width = `${active.offsetWidth}px`;
    indicator.style.transform = `translateX(${active.offsetLeft - 4}px)`;
  }

  function selectTab(tab) {
    const tabs = [...document.querySelectorAll('.tab')];
    tabs.forEach(t => {
      const sel = t === tab;
      t.setAttribute('aria-selected', String(sel));
      t.tabIndex = sel ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !sel;
    });
    moveTabIndicator();
    if (tab.id === 'tab-catalog' && !catalogLoaded) loadCatalog(false);
    if (tab.id === 'tab-music' && !lastSpotifyEmbedSrc) {
      const saved = appState?.preferences?.musicUrl;
      loadSpotifyEmbed(saved && saved.includes('spotify.com') ? saved : DEFAULT_SPOTIFY_URL, true);
    }
  }

  function askConfirm(title, body, okText = 'Đồng ý', cancelText = 'Hủy') {
    $('confirmTitle').textContent = title;
    $('confirmBody').textContent = body;
    $('confirmOkBtn').textContent = okText;
    $('confirmCancelBtn').textContent = cancelText;
    $('confirmDialog').showModal();
    return new Promise(resolve => { confirmResolver = resolve; });
  }

  $('confirmOkBtn').onclick = () => {
    $('confirmDialog').close();
    if (confirmResolver) { confirmResolver(true); confirmResolver = null; }
  };
  $('confirmCancelBtn').onclick = () => {
    $('confirmDialog').close();
    if (confirmResolver) { confirmResolver(false); confirmResolver = null; }
  };
  $('confirmDialog').addEventListener('cancel', () => {
    if (confirmResolver) { confirmResolver(false); confirmResolver = null; }
  });

  function openParentDialog(mode) {
    parentDialogMode = mode;
    const isSetup = mode === 'setup';
    const hasPw = Boolean(appState?.preferences?.hasParentPassword);
    $('parentDialogTitle').textContent = isSetup
      ? (hasPw ? 'Đổi mật khẩu Parent' : 'Thiết lập mật khẩu Parent')
      : 'Dừng phiên Parent';
    $('parentDialogDesc').textContent = isSetup
      ? 'Mật khẩu tối thiểu 4 ký tự, lưu dạng băm PBKDF2 có muối.'
      : 'Nhập mật khẩu Parent để kết thúc phiên sớm.';
    $('currentPwWrap').hidden = !(isSetup && hasPw);
    $('confirmPwWrap').hidden = !isSetup;
    $('parentPwLabel').textContent = isSetup ? 'Mật khẩu mới' : 'Mật khẩu';
    $('currentPwInput').value = '';
    $('parentPwInput').value = '';
    $('confirmPwInput').value = '';
    $('parentDialogError').textContent = '';
    $('parentDialog').showModal();
    setTimeout(() => (isSetup && hasPw ? $('currentPwInput') : $('parentPwInput')).focus(), 40);
  }

  $('parentCancelBtn').onclick = () => $('parentDialog').close();
  $('parentForm').onsubmit = async e => {
    e.preventDefault();
    const errEl = $('parentDialogError');
    errEl.textContent = '';
    try {
      if (parentDialogMode === 'setup') {
        const pw = $('parentPwInput').value;
        const confirmPw = $('confirmPwInput').value;
        if (pw !== confirmPw) {
          errEl.textContent = 'Mật khẩu nhập lại không khớp.';
          return;
        }
        const state = await api('/api/parent-password', 'POST', {
          currentPassword: $('currentPwInput').value,
          password: pw,
        });
        $('parentDialog').close();
        renderState(state);
        showToast('Đã lưu mật khẩu Parent.');
      } else {
        const state = await api('/api/session/stop', 'POST', { password: $('parentPwInput').value });
        $('parentDialog').close();
        renderState(state);
        showToast('Đã dừng phiên Parent.');
      }
    } catch (err) {
      errEl.textContent = err.message;
    }
  };

  function renderSession(s) {
    const active = s.active;
    const isJailActive = active && s.mode === 'jail';
    const shownSeconds = active ? s.remaining : draftMinutes * 60;
    const totalSeconds = active ? Math.max(1, s.duration) : draftMinutes * 60;
    const progress = Math.max(0, Math.min(1, shownSeconds / totalSeconds));

    $('clock').textContent = formatTime(shownSeconds);
    $('ringArc').style.strokeDashoffset = String((1 - progress) * 100);

    const modeShown = active ? s.mode : draftMode;
    $('clockSub').textContent = active
      ? `${Math.round(s.duration / 60)} phút • ${MODE_LABELS[modeShown] || modeShown}`
      : `${draftMinutes} phút • ${MODE_LABELS[modeShown] || modeShown}`;

    const pillState = active ? s.state : (s.state === 'completed' ? 'completed' : 'idle');
    $('statusPill').dataset.state = pillState;
    $('clockShell').dataset.state = pillState;
    $('statusText').textContent = STATUS_LABELS[s.state] || s.state;

    $('startBtn').disabled = active;
    $('pauseBtn').disabled = !active || !s.canPause;
    $('pauseLabel').textContent = s.state === 'paused' ? 'Tiếp tục' : 'Tạm dừng';
    $('stopBtn').disabled = !active || isJailActive;

    $('minutesInput').disabled = active;
    $('minusBtn').disabled = active;
    $('plusBtn').disabled = active;
    document.querySelectorAll('.preset-chip').forEach(btn => {
      btn.disabled = active;
      btn.classList.toggle('active', Number(btn.dataset.min) === draftMinutes);
    });
    document.querySelectorAll('.mode-btn').forEach(btn => {
      btn.disabled = active;
      const isAct = btn.dataset.mode === (active ? s.mode : draftMode);
      btn.classList.toggle('active', isAct);
      btn.setAttribute('aria-checked', String(isAct));
    });

    // Keep running Jail screen minimal (Ctrl+Shift+E is disclosed in both Jail warnings
    // before starting and remains active anytime with confirmation).
    $('jailHint').hidden = true;
    $('app').classList.toggle('jail-fullscreen', isJailActive);
    ['winMinBtn', 'winMaxBtn', 'winCloseBtn'].forEach(id => {
      const btn = $(id);
      if (btn) btn.disabled = isJailActive;
    });

    // Settings lock during Jail
    const locked = !s.canEditSettings;
    $('settingsLockNote').textContent = locked
      ? 'Cài đặt tạm khóa trong chế độ Jail.'
      : 'Tùy chỉnh giao diện, âm thanh, nhạc học và mật khẩu Parent.';
    ['prefDark', 'prefSound', 'prefAutoMusic', 'musicUrlInput', 'saveUrlBtn', 'openParentPwBtn'].forEach(id => {
      $(id).disabled = locked;
    });
    document.querySelectorAll('#musicPills .chip').forEach(btn => { btn.disabled = locked; });

    if (s.lastCompletedAt && s.lastCompletedAt !== lastCompletedSeen) {
      if (lastCompletedSeen !== 0) {
        playChime();
        showToast('Hoàn thành phiên học! Bạn đã làm rất tốt.');
        if (s.mode === 'jail') { draftMode = 'normal'; jailWarnedSelect = false; }
      }
      lastCompletedSeen = s.lastCompletedAt;
    }
  }

  function renderHistory(h) {
    $('statToday').textContent = formatMinutes(h.todaySeconds);
    $('statWeek').textContent = formatMinutes(h.weekSeconds);
    $('statCount').textContent = String(h.totalCount);
    const list = $('historyList');
    if (!h.items.length) {
      list.innerHTML = '<div class="empty-state">Chưa có phiên học nào được ghi lại.</div>';
      return;
    }
    list.replaceChildren(...h.items.map(item => {
      const row = document.createElement('div');
      row.className = 'history-item';
      const meta = document.createElement('div');
      meta.className = 'history-meta';
      const dateEl = document.createElement('span');
      dateEl.className = 'history-date';
      try {
        dateEl.textContent = new Date(item.date).toLocaleString('vi-VN');
      } catch (_) {
        dateEl.textContent = item.date;
      }
      const subEl = document.createElement('span');
      subEl.className = 'history-sub';
      subEl.textContent = `Thời lượng: ${formatMinutes(item.seconds)}`;
      meta.append(dateEl, subEl);

      const badges = document.createElement('div');
      badges.className = 'history-badges';
      const modeBadge = document.createElement('span');
      modeBadge.className = 'badge';
      modeBadge.textContent = MODE_LABELS[item.mode] || item.mode || 'Thường';
      badges.append(modeBadge);

      const st = HISTORY_STATUS_LABELS[item.status] || { text: 'Xong', cls: 'badge-ok' };
      const statusBadge = document.createElement('span');
      statusBadge.className = `badge ${st.cls}`;
      statusBadge.textContent = st.text;
      badges.append(statusBadge);

      row.append(meta, badges);
      return row;
    }));
  }

  function renderPreferences(p) {
    applyTheme(p.dark);
    $('prefSound').checked = Boolean(p.sound);
    $('prefAutoMusic').checked = Boolean(p.autoOpenMusic);
    $('musicUrlInput').value = p.musicUrl || '';
    document.querySelectorAll('#musicPills .chip').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.music === p.music);
    });
    $('customUrlRow').hidden = p.music !== 'Liên kết tùy chỉnh';
    $('parentPwStatus').textContent = p.hasParentPassword
      ? 'Đã thiết lập mật khẩu (lưu dạng băm PBKDF2 an toàn)'
      : 'Chưa thiết lập mật khẩu Parent';
    $('openParentPwBtn').textContent = p.hasParentPassword ? 'Đổi mật khẩu' : 'Thiết lập';
  }

  function renderBlocker(b) {
    if (b.report && b.report.at !== lastReportAt) {
      lastReportAt = b.report.at;
      if (b.report.stillOpen?.length) {
        showToast(`Vẫn đang mở (có thể cần lưu việc): ${b.report.stillOpen.join(', ')}`, 4800);
      } else if (b.report.requested?.length) {
        showToast(`Đã gửi yêu cầu đóng: ${b.report.requested.join(', ')}`);
      }
    }
    const pending = b.pending || [];
    const key = pending.map(x => x.path).join('|');
    if (!pending.length) {
      lastBlockerKey = '';
      if ($('blockerDialog').open) $('blockerDialog').close();
      return;
    }
    if (key === lastBlockerKey || $('blockerDialog').open) return;
    lastBlockerKey = key;
    const list = $('blockerList');
    list.replaceChildren(...pending.map(item => {
      const div = document.createElement('div');
      div.className = 'blocker-item';
      const name = document.createElement('span');
      name.textContent = item.name;
      const badge = document.createElement('span');
      badge.className = 'badge badge-run';
      badge.textContent = item.exe;
      div.append(name, badge);
      return div;
    }));
    $('blockerDialog').showModal();
  }

  function renderState(state) {
    appState = state;
    if (state.storage?.readFailed) {
      $('storageBanner').textContent = `Không đọc được tệp dữ liệu: ${state.storage.error}. Dữ liệu cũ sẽ được giữ nguyên.`;
      $('storageBanner').hidden = false;
    } else {
      $('storageBanner').hidden = true;
    }
    renderPreferences(state.preferences);
    renderSession(state.session);
    renderHistory(state.history);
    renderBlocker(state.blocker);
  }

  function renderCatalog() {
    const q = $('catalogSearch').value.trim().toLowerCase();
    const filtered = catalogItems.filter(item => {
      if (q && !item.name.toLowerCase().includes(q) && !item.path.toLowerCase().includes(q)) return false;
      if (catalogFilter === 'selected') return item.selected;
      if (catalogFilter === 'running') return item.running;
      if (catalogFilter === 'protected') return item.protected;
      return true;
    });
    const list = $('catalogList');
    if (!filtered.length) {
      list.innerHTML = '<div class="empty-state">Không tìm thấy ứng dụng phù hợp.</div>';
      return;
    }
    list.replaceChildren(...filtered.map(item => {
      const label = document.createElement('label');
      label.className = 'catalog-row';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = item.selected;
      cb.disabled = item.protected;
      cb.onchange = async () => {
        item.selected = cb.checked;
        const selected = catalogItems.filter(x => x.selected).map(x => x.path);
        try {
          await api('/api/catalog/select', 'POST', { selected });
        } catch (err) {
          showToast(err.message);
        }
      };

      const info = document.createElement('div');
      info.className = 'catalog-info';
      const name = document.createElement('div');
      name.className = 'catalog-name';
      name.textContent = item.name;
      const pathEl = document.createElement('div');
      pathEl.className = 'catalog-path';
      pathEl.textContent = item.path;
      info.append(name, pathEl);

      const badges = document.createElement('div');
      badges.className = 'history-badges';
      if (item.running) {
        const b = document.createElement('span');
        b.className = 'badge badge-run';
        b.textContent = 'đang chạy';
        badges.append(b);
      }
      if (item.protected) {
        const b = document.createElement('span');
        b.className = 'badge badge-ok';
        b.textContent = 'được bảo vệ';
        badges.append(b);
      }
      label.append(cb, info, badges);
      return label;
    }));
  }

  async function loadCatalog(refresh = false) {
    $('catalogList').innerHTML = '<div class="empty-state">Đang quét danh mục ứng dụng...</div>';
    try {
      const data = await api(`/api/catalog?refresh=${refresh ? '1' : '0'}`);
      catalogItems = data.items || [];
      catalogLoaded = true;
      renderCatalog();
    } catch (err) {
      $('catalogList').innerHTML = `<div class="empty-state">Lỗi tải danh mục: ${err.message}</div>`;
    }
  }

  // Event Wiring: Tabs
  document.querySelectorAll('.tab').forEach((tab, idx, all) => {
    tab.onclick = () => selectTab(tab);
    tab.onkeydown = e => {
      if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
      e.preventDefault();
      const next = all[(idx + (e.key === 'ArrowRight' ? 1 : -1) + all.length) % all.length];
      selectTab(next);
      next.focus();
    };
  });
  window.addEventListener('resize', moveTabIndicator);

  // Duration controls
  function setDraftMinutes(val) {
    draftMinutes = Math.min(180, Math.max(1, Math.round(Number(val) || 25)));
    $('minutesInput').value = draftMinutes;
    if (appState) renderSession(appState.session);
  }
  $('minutesInput').oninput = () => setDraftMinutes($('minutesInput').value);
  $('minusBtn').onclick = () => setDraftMinutes(draftMinutes - 1);
  $('plusBtn').onclick = () => setDraftMinutes(draftMinutes + 1);
  document.querySelectorAll('.preset-chip').forEach(btn => {
    btn.onclick = () => setDraftMinutes(btn.dataset.min);
  });

  // Mode selection
  document.querySelectorAll('.mode-btn').forEach(btn => {
    btn.onclick = async () => {
      const mode = btn.dataset.mode;
      if (mode === 'jail' && draftMode !== 'jail') {
        const ok = await askConfirm(
          'Cảnh báo chế độ Jail (1/2)',
          'Chế độ Jail dành cho phiên tập trung tự nguyện.\n\n• Trong phiên không có nút dừng thường, không tạm dừng, không sửa cài đặt.\n• Phiên tự kết thúc khi hết giờ.\n• Không khóa Windows và không ép đóng ứng dụng khác.\n• Thoát khẩn cấp bất kỳ lúc nào: Ctrl + Shift + E.\n\nChọn chế độ Jail?',
          'Chọn Jail',
          'Hủy'
        );
        if (!ok) return;
        jailWarnedSelect = true;
      }
      if (mode === 'parent' && !appState?.preferences?.hasParentPassword) {
        openParentDialog('setup');
      }
      draftMode = mode;
      if (appState) renderSession(appState.session);
    };
  });

  // Session actions
  $('startBtn').onclick = async () => {
    let warnings = [];
    if (draftMode === 'jail') {
      if (!jailWarnedSelect) {
        const ok1 = await askConfirm(
          'Cảnh báo chế độ Jail (1/2)',
          'Bạn sắp chọn chế độ Jail tập trung sâu. Thoát khẩn cấp: Ctrl + Shift + E.',
          'Tiếp tục'
        );
        if (!ok1) return;
        jailWarnedSelect = true;
      }
      const ok2 = await askConfirm(
        'Xác nhận bắt đầu Jail (2/2)',
        `Sắp bắt đầu phiên Jail ${draftMinutes} phút.\n\nBạn sẽ không dừng thường hay đổi cài đặt được cho đến khi hết giờ.\nNếu cần dừng gấp: nhấn Ctrl + Shift + E.\n\nBắt đầu ngay?`,
        'Bắt đầu ngay'
      );
      if (!ok2) return;
      warnings = ['select', 'start'];
    }
    if (draftMode === 'parent' && !appState?.preferences?.hasParentPassword) {
      showToast('Hãy thiết lập mật khẩu Parent trước khi bắt đầu.');
      openParentDialog('setup');
      return;
    }
    try {
      const state = await api('/api/session/start', 'POST', {
        minutes: draftMinutes,
        mode: draftMode,
        warnings,
      });
      renderState(state);
    } catch (err) {
      showToast(err.message);
    }
  };

  $('pauseBtn').onclick = async () => {
    try {
      renderState(await api('/api/session/pause', 'POST'));
    } catch (err) {
      showToast(err.message);
    }
  };

  $('stopBtn').onclick = async () => {
    if (!appState?.session?.active) return;
    if (appState.session.mode === 'parent') {
      openParentDialog('verify');
      return;
    }
    const ok = await askConfirm('Kết thúc phiên sớm?', 'Thời gian đã học sẽ vẫn được lưu vào lịch sử.', 'Kết thúc');
    if (!ok) return;
    try {
      renderState(await api('/api/session/stop', 'POST', {}));
    } catch (err) {
      showToast(err.message);
    }
  };

  // Emergency exit hotkey: Ctrl + Shift + E
  window.addEventListener('keydown', async e => {
    if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'e') {
      e.preventDefault();
      if (!appState?.session?.active) return;
      const ok = await askConfirm(
        'Thoát khẩn cấp',
        'Bạn có chắc muốn thoát phiên học hiện tại ngay lập tức? Thời gian đã học sẽ được ghi lại.',
        'Thoát ngay'
      );
      if (!ok) return;
      try {
        const state = await api('/api/session/emergency', 'POST');
        draftMode = 'normal';
        jailWarnedSelect = false;
        renderState(state);
        showToast('Đã thoát phiên khẩn cấp.');
      } catch (err) {
        showToast(err.message);
      }
    }
  });

  // Preferences
  async function updatePref(payload) {
    try {
      renderState(await api('/api/preferences', 'POST', payload));
    } catch (err) {
      showToast(err.message);
    }
  }
  $('themeToggle').onclick = () => updatePref({ dark: !appState?.preferences?.dark });
  $('prefDark').onchange = e => updatePref({ dark: e.target.checked });
  $('prefSound').onchange = e => updatePref({ sound: e.target.checked });
  $('prefAutoMusic').onchange = e => updatePref({ autoOpenMusic: e.target.checked });
  document.querySelectorAll('#musicPills .chip').forEach(btn => {
    btn.onclick = () => updatePref({ music: btn.dataset.music });
  });
  $('saveUrlBtn').onclick = () => {
    updatePref({ musicUrl: $('musicUrlInput').value });
    showToast('Đã lưu liên kết nhạc.');
  };
  $('openParentPwBtn').onclick = () => openParentDialog('setup');

  // History
  $('clearHistoryBtn').onclick = async () => {
    const ok = await askConfirm('Xóa toàn bộ lịch sử?', 'Hành động này không thể hoàn tác.', 'Xóa');
    if (!ok) return;
    try {
      renderState(await api('/api/history/clear', 'POST'));
      showToast('Đã xóa lịch sử.');
    } catch (err) {
      showToast(err.message);
    }
  };

  // Catalog
  $('refreshCatalogBtn').onclick = () => loadCatalog(true);
  $('catalogSearch').oninput = renderCatalog;
  document.querySelectorAll('.filter-chips .chip').forEach(chip => {
    chip.onclick = () => {
      document.querySelectorAll('.filter-chips .chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      catalogFilter = chip.dataset.filter;
      renderCatalog();
    };
  });
  $('addAppForm').onsubmit = async e => {
    e.preventDefault();
    const val = $('manualAppInput').value.trim();
    if (!val) return;
    try {
      const data = await api('/api/catalog/add', 'POST', { path: val });
      catalogItems = data.items || [];
      catalogLoaded = true;
      $('manualAppInput').value = '';
      renderCatalog();
      showToast('Đã thêm ứng dụng vào danh mục.');
    } catch (err) {
      showToast(err.message);
    }
  };

  // Blocker dialog responses
  $('blockerDeclineBtn').onclick = async () => {
    const paths = (appState?.blocker?.pending || []).map(x => x.path);
    $('blockerDialog').close();
    try {
      renderState(await api('/api/blocker/respond', 'POST', { action: 'decline', paths }));
    } catch (err) { showToast(err.message); }
  };
  $('blockerCloseBtn').onclick = async () => {
    const paths = (appState?.blocker?.pending || []).map(x => x.path);
    $('blockerDialog').close();
    try {
      renderState(await api('/api/blocker/respond', 'POST', { action: 'close', paths }));
    } catch (err) { showToast(err.message); }
  };

  // Music (Spotify Embed) tab controls
  document.querySelectorAll('.music-presets .chip').forEach(btn => {
    btn.onclick = () => {
      const url = btn.dataset.spotify;
      if (loadSpotifyEmbed(url, true)) {
        updatePref({ musicUrl: url });
      }
    };
  });
  $('spotifyForm').onsubmit = e => {
    e.preventDefault();
    const raw = $('spotifyInput').value.trim();
    if (!loadSpotifyEmbed(raw, true)) {
      showToast('Hãy dán đúng link Spotify (playlist, album, track, episode hoặc show).');
      return;
    }
    updatePref({ musicUrl: raw });
    showToast('Đã nạp trình phát Spotify.');
  };
  $('openSpotifyExternalBtn').onclick = () => {
    window.open(currentSpotifyUrl || 'https://open.spotify.com', '_blank', 'noopener');
  };

  // Custom Liquid Glass Windows-style window controls (pywebview)
  const callWinApi = async name => {
    const apiObj = window.pywebview?.api;
    if (apiObj && typeof apiObj[name] === 'function') {
      try { await apiObj[name](); } catch (_) {}
      return true;
    }
    return false;
  };
  $('winMinBtn').onclick = () => {
    if (appState?.session?.active && appState.session.mode === 'jail') return;
    callWinApi('minimize');
  };
  $('winMaxBtn').onclick = () => {
    if (appState?.session?.active && appState.session.mode === 'jail') return;
    callWinApi('toggle_maximize');
  };
  $('winCloseBtn').onclick = async () => {
    if (appState?.session?.active && appState.session.mode === 'jail') return;
    const ok = await callWinApi('hide_to_tray');
    if (!ok) window.close();
  };

  // Poll loop
  async function poll() {
    try {
      const state = await api('/api/state');
      renderState(state);
    } catch (_) {}
  }

  poll().then(() => {
    moveTabIndicator();
    setInterval(poll, 500);
  });
})();
