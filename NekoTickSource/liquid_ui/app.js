/* Study Helper / Neko Tick — Liquid Glass v2 UI & Audio Logic */
const $ = (id) => document.getElementById(id);
const pyApi = (name, ...args) => window.pywebview?.api?.[name]?.(...args);

/* ============================================================================
 * 0. I18N (Tiếng Việt - Vietnamese / Tiếng Anh - English)
 * ========================================================================== */
const I18N = {
  vi: {
    tabSession: 'Phiên học', tabMusic: 'Nghe nhạc', tabHistory: 'Lịch sử', tabSettings: 'Cài đặt',
    ready: 'Sẵn sàng', paused: 'Tạm dừng', focusing: 'Đang học',
    hour: 'Giờ', min: 'Phút', sec: 'Giây',
    modeNormal: 'Thường', modeNormalSub: 'Tự do tạm dừng',
    modeParent: 'Parent', modeParentSub: 'Dừng cần mật khẩu',
    modeJail: 'Jail', modeJailSub: 'Tập trung sâu',
    start: 'Bắt đầu', resume: 'Tiếp tục', pause: 'Tạm dừng', stop: 'Kết thúc',
    completedToast: 'Hoàn thành phiên học! Tuyệt vời.',
    musicTitle: 'Nghe nhạc', downloadHere: 'Tải nhạc tại đây', downloadSpotify: 'Tải nhạc Spotify', downloadYoutube: 'Tải nhạc YouTube',
    downloadNotePrefix: 'Sao chép liên kết từ video/bài hát bạn muốn trên', downloadNoteAnd: 'hoặc', downloadNoteAfter: 'rồi truy cập đường dẫn tương ứng bên dưới → dán link → tải xuống nhạc → thêm vào thư mục bạn chọn (VD: Music).',
    noFolder: 'Chưa chọn thư mục nhạc', openFolder: 'Mở thư mục', chooseFolder: 'Chọn thư mục',
    musicDropHint: 'Thả file bài nhạc của bạn (mp3, m4a,...) vào thư mục này để thêm vào',
    refreshMusic: '↻ Làm mới',
    dropOverlayTitle: 'Thả file nhạc vào đây để thêm vào',
    dropOverlaySub: 'Hỗ trợ .mp3, .m4a, .wav, .ogg, .flac',
    musicAddedOne: 'Đã thêm:', musicAddedMany: 'Đã thêm {n} bài nhạc. Đã chuyển đến:',
    musicUnsupported: 'Không có file nhạc hợp lệ (.mp3, .m4a, .wav, .ogg, .flac).',
    musicRefreshed: 'Đã cập nhật thư viện nhạc.',
    allTracks: 'Tất cả', tracksWord: 'bài', colTitle: 'Tiêu đề', colAlbum: 'Album', colDur: 'Thời lượng',
    nothingPlaying: 'Chưa phát bài nào', localMusic: 'Nhạc trên máy',
    emptyMusic: 'Thư mục này chưa có tệp nhạc (.mp3, .wav, .ogg, .m4a, .flac)',
    historyTitle: 'Lịch sử học tập', historySub: 'Lưu trên máy bạn, không gửi ra ngoài',
    clearHistory: 'Xóa lịch sử', statToday: 'Hôm nay', statWeek: '7 ngày qua', statTotal: 'Tổng số phiên',
    durationLabel: 'Thời lượng', emptyHistory: 'Chưa có phiên học nào được ghi lại.',
    statusCompleted: '✓ Xong', statusStopped: '‖ Dừng sớm', statusEmergency: '△ Khẩn cấp',
    days: ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'],
    settingsTitle: 'Cài đặt',
    cardAppearance: 'Giao diện', setDarkTitle: 'Giao diện tối',
    setMotionTitle: 'Hiệu ứng chuyển động',
    setLangTitle: 'Ngôn ngữ',
    setWallpaperTitle: 'Hình nền động',
    setAccentTitle: 'Màu giao diện',
    wpAurora: 'Aurora (Cực quang)', wpWaves: 'Waves (Sóng ánh sáng)', wpStardust: 'Stardust (Mưa sao)', wpPulse: 'Pulse (Nhịp thở)', wpStatic: 'Static (Tĩnh)',
    cardSound: 'Âm thanh', setBellTitle: 'Chuông hoàn thành',
    setVolumeTitle: 'Âm lượng tổng', setMusicFolderTitle: 'Thư mục nhạc',
    cardLock: 'Khóa phiên học', setParentTitle: 'Mật khẩu Parent',
    parentSet: 'Đã thiết lập · Lưu dạng băm PBKDF2', parentUnset: 'Chưa thiết lập',
    changePw: 'Đổi mật khẩu', setupPw: 'Thiết lập',
    pwDlgChange: 'Đổi mật khẩu Parent', pwDlgSetup: 'Thiết lập mật khẩu Parent',
    pwOldPh: 'Mật khẩu cũ', pwNewPh: 'Mật khẩu mới (ít nhất 4 ký tự)', pwAgainPh: 'Nhập lại mật khẩu mới',
    cancel: 'Hủy', save: 'Lưu', ok: 'Đồng ý',
    pwMinErr: 'Mật khẩu mới ít nhất 4 ký tự', pwMismatchErr: 'Nhập lại chưa khớp', pwSaved: 'Đã lưu mật khẩu Parent.',
    stopParentTitle: 'Xác nhận dừng Parent mode',
    stopParentDesc: 'Nhập mật khẩu Parent để kết thúc sớm và mở khóa màn hình.',
    stopParentConfirm: 'Xác nhận dừng',
    clearConfirmTitle: 'Xóa lịch sử', clearConfirmBody: 'Bạn có chắc muốn xóa toàn bộ lịch sử học tập đã lưu trên máy?',
    clearConfirmOk: 'Xóa tất cả', clearedToast: 'Đã xóa lịch sử.',
    jailWarn1Title: 'Cảnh báo: Jail mode',
    jailWarn1Items: [
      '🖥️ Che kín toàn bộ màn hình',
      '⌨️ Khóa Alt+Tab, Alt+F4, phím Windows',
      '⛔ Không tạm dừng, không kết thúc sớm',
    ],
    jailWarn1Cancel: 'Thôi, quay lại',
    jailWarn1Ok: 'Tôi hiểu (1/2)',
    jailWarn2Title: 'Cơ hội cuối để quay đầu',
    jailWarn2Desc: 'Bấm bắt đầu là bị nhốt đến khi hết giờ. Lưu bài đang làm trước đi.<br>Khẩn cấp: Ctrl+Alt+Del hoặc khởi động lại máy.',
    jailWarn2Cancel: 'Hủy',
    jailWarn2Ok: 'Bắt đầu (2/2)',
    jailWarn2Wait: 'Bắt đầu ({s}s)',
    unitMin: 'phút', unitHour: 'giờ', unitHrShort: 'g', unitMinShort: 'p',
  },
  en: {
    tabSession: 'Study', tabMusic: 'Music', tabHistory: 'History', tabSettings: 'Settings',
    ready: 'Ready', paused: 'Paused', focusing: 'Focusing',
    hour: 'Hour', min: 'Min', sec: 'Sec',
    modeNormal: 'Normal', modeNormalSub: 'Pause freely',
    modeParent: 'Parent', modeParentSub: 'Password to stop',
    modeJail: 'Jail', modeJailSub: 'Deep focus lock',
    start: 'Start', resume: 'Resume', pause: 'Pause', stop: 'End',
    completedToast: 'Session completed! Great job.',
    musicTitle: 'Music', downloadHere: 'Download here', downloadSpotify: 'Download Spotify', downloadYoutube: 'Download YouTube',
    downloadNotePrefix: 'Copy the link to the video/song you want from', downloadNoteAnd: 'or', downloadNoteAfter: 'Then visit the corresponding website below → paste the link → download the music → save it to your preferred folder (e.g., Music).',
    noFolder: 'No music folder selected', openFolder: 'Open folder', chooseFolder: 'Choose folder',
    musicDropHint: 'Drop your music files (mp3, m4a,...) into this folder to add them',
    refreshMusic: '↻ Refresh',
    dropOverlayTitle: 'Drop music files here to add them',
    dropOverlaySub: 'Supports .mp3, .m4a, .wav, .ogg, .flac',
    musicAddedOne: 'Added:', musicAddedMany: 'Added {n} tracks. Loaded:',
    musicUnsupported: 'No supported audio files (.mp3, .m4a, .wav, .ogg, .flac).',
    musicRefreshed: 'Music library updated.',
    allTracks: 'All', tracksWord: 'tracks', colTitle: 'Title', colAlbum: 'Album', colDur: 'Duration',
    nothingPlaying: 'Nothing playing', localMusic: 'Local music',
    emptyMusic: 'No audio files found (.mp3, .wav, .ogg, .m4a, .flac)',
    historyTitle: 'Study history', historySub: 'Stored locally on your device',
    clearHistory: 'Clear history', statToday: 'Today', statWeek: 'Last 7 days', statTotal: 'Total sessions',
    durationLabel: 'Duration', emptyHistory: 'No study sessions recorded yet.',
    statusCompleted: '✓ Done', statusStopped: '‖ Stopped', statusEmergency: '△ Emergency',
    days: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
    settingsTitle: 'Settings',
    cardAppearance: 'Appearance', setDarkTitle: 'Dark mode',
    setMotionTitle: 'Motion effects',
    setLangTitle: 'Language',
    setWallpaperTitle: 'Dynamic wallpaper',
    setAccentTitle: 'Theme color',
    wpAurora: 'Aurora', wpWaves: 'Light Waves', wpStardust: 'Stardust', wpPulse: 'Pulse', wpStatic: 'Static',
    cardSound: 'Audio', setBellTitle: 'Completion chime',
    setVolumeTitle: 'Master volume', setMusicFolderTitle: 'Music folder',
    cardLock: 'Session lock', setParentTitle: 'Parent password',
    parentSet: 'Configured · Stored with PBKDF2 hash', parentUnset: 'Not set up',
    changePw: 'Change password', setupPw: 'Set up',
    pwDlgChange: 'Change Parent password', pwDlgSetup: 'Set up Parent password',
    pwOldPh: 'Current password', pwNewPh: 'New password (min 4 characters)', pwAgainPh: 'Confirm new password',
    cancel: 'Cancel', save: 'Save', ok: 'OK',
    pwMinErr: 'New password must be at least 4 characters', pwMismatchErr: 'Passwords do not match', pwSaved: 'Parent password saved.',
    stopParentTitle: 'Stop Parent mode',
    stopParentDesc: 'Enter the Parent password to stop early and unlock the screen.',
    stopParentConfirm: 'Confirm stop',
    clearConfirmTitle: 'Clear history', clearConfirmBody: 'Are you sure you want to delete all saved study history?',
    clearConfirmOk: 'Delete all', clearedToast: 'History cleared.',
    jailWarn1Title: 'Warning: Jail mode',
    jailWarn1Items: [
      '🖥️ Covers all screens completely',
      '⌨️ Blocks Alt+Tab, Alt+F4, Windows key',
      '⛔ No pausing, no early exit',
    ],
    jailWarn1Cancel: 'Go back',
    jailWarn1Ok: 'I understand (1/2)',
    jailWarn2Title: 'Last chance to turn back',
    jailWarn2Desc: 'Once started, you are locked in until time ends. Save your work first.<br>Emergency: Ctrl+Alt+Del or restart your PC.',
    jailWarn2Cancel: 'Cancel',
    jailWarn2Ok: 'Start (2/2)',
    jailWarn2Wait: 'Start ({s}s)',
    unitMin: 'min', unitHour: 'hr', unitHrShort: 'h', unitMinShort: 'm',
  },
};

let currentLang = 'vi';
const t = (key) => (I18N[currentLang] && I18N[currentLang][key]) || I18N.vi[key] || key;

function applyLanguage(lang) {
  currentLang = lang === 'en' ? 'en' : 'vi';
  document.documentElement.lang = currentLang;

  // Tabs
  const tabMap = { session: 'tabSession', music: 'tabMusic', history: 'tabHistory', settings: 'tabSettings' };
  document.querySelectorAll('.tab-btn').forEach((b) => {
    const k = tabMap[b.dataset.tab];
    if (k) b.textContent = t(k);
  });

  // Stepper labels
  const unitLabels = { 3600: t('hour'), 60: t('min'), 1: t('sec') };
  document.querySelectorAll('#steppers .step').forEach((d) => {
    const sm = d.querySelector('small');
    if (sm && unitLabels[d.dataset.unit]) sm.textContent = unitLabels[d.dataset.unit];
  });

  // Mode cards
  const modeMap = {
    normal: [t('modeNormal'), t('modeNormalSub')],
    parent: [t('modeParent'), t('modeParentSub')],
    jail: [t('modeJail'), t('modeJailSub')],
  };
  document.querySelectorAll('#modeCards button').forEach((b) => {
    const pair = modeMap[b.dataset.mode];
    if (pair) {
      b.querySelector('b').textContent = pair[0];
      b.querySelector('small').textContent = pair[1];
    }
  });

  // Music static labels
  const mH2 = document.querySelector('.music-head h2');
  if (mH2) mH2.textContent = t('musicTitle');
  const dl1 = $('dlBtn1'); if (dl1) dl1.textContent = t('downloadSpotify');
  const dl2 = $('dlBtn2'); if (dl2) dl2.textContent = t('downloadYoutube');
  const openBtn = $('btnOpenMusicFolder'); if (openBtn) openBtn.textContent = t('openFolder');
  const dropHint = $('musicDropHint'); if (dropHint) dropHint.textContent = t('musicDropHint');
  const refBtn = $('btnRefreshMusic'); if (refBtn) refBtn.textContent = t('refreshMusic');
  const chooseBtn = $('btnChooseFolder'); if (chooseBtn) chooseBtn.textContent = t('chooseFolder');
  const setMp = $('settingsMusicPath'); if (setMp && !musicFolder) setMp.textContent = t('noFolder');
  const dt = $('dropOverlayTitle'); if (dt) dt.textContent = t('dropOverlayTitle');
  const ds = $('dropOverlaySub'); if (ds) ds.textContent = t('dropOverlaySub');
  const cols = document.querySelectorAll('.song-cols span');
  if (cols[2]) cols[2].textContent = t('colTitle');
  if (cols[3]) cols[3].textContent = t('colAlbum');
  if (cols[4]) cols[4].textContent = t('colDur');
  if (!au.getAttribute('src')) {
    $('barNow').textContent = t('nothingPlaying');
    $('islandTitle').textContent = t('nothingPlaying');
  }

  // History static labels
  const hH2 = document.querySelector('.history-head h2'); if (hH2) hH2.textContent = t('historyTitle');
  const hP = document.querySelector('.history-head p'); if (hP) hP.textContent = t('historySub');
  const clrBtn = $('btnClearHistory');
  if (clrBtn) clrBtn.innerHTML = `<svg class="i" viewBox="0 0 24 24"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>${t('clearHistory')}`;
  const statSmalls = document.querySelectorAll('.stat-card small');
  if (statSmalls[0]) statSmalls[0].lastChild.textContent = t('statToday');
  if (statSmalls[1]) statSmalls[1].lastChild.textContent = t('statWeek');
  if (statSmalls[2]) statSmalls[2].lastChild.textContent = t('statTotal');

  // Settings static labels
  const sH2 = document.querySelector('.settings-wrap h2'); if (sH2) sH2.textContent = t('settingsTitle');
  const sTitles = document.querySelectorAll('.s-title');
  if (sTitles[0]) sTitles[0].lastChild.textContent = t('cardAppearance');
  if (sTitles[1]) sTitles[1].lastChild.textContent = t('cardSound');
  if (sTitles[2]) sTitles[2].lastChild.textContent = t('cardLock');
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.dataset.i18n;
    if (key) el.textContent = t(key);
  });
  const setLangEl = $('setLang'); if (setLangEl) setLangEl.value = currentLang;
  const setWpEl = $('setWallpaper');
  if (setWpEl) {
    const wpMap = { aurora: 'wpAurora', waves: 'wpWaves', stardust: 'wpStardust', pulse: 'wpPulse', static: 'wpStatic' };
    [...setWpEl.options].forEach((opt) => {
      if (wpMap[opt.value]) opt.textContent = t(wpMap[opt.value]);
    });
  }

  // Dialog static labels
  $('pwOld').placeholder = t('pwOldPh');
  $('pwNew').placeholder = t('pwNewPh');
  $('pwAgain').placeholder = t('pwAgainPh');
  $('pwCancel').textContent = t('cancel');
  $('pwSave').textContent = t('save');
  $('stopPwCancel').textContent = t('cancel');
  $('stopPwConfirm').textContent = t('stopParentConfirm');
  $('cfCancel').textContent = t('cancel');
  document.querySelector('#stopParentDialog h3').textContent = t('stopParentTitle');
  document.querySelector('#stopParentDialog .dlg-desc').textContent = t('stopParentDesc');

  // Re-render dynamic parts
  if (typeof allSongs !== 'undefined' && Array.isArray(allSongs)) renderAlbums(allSongs, true);
  if (appState?.history) renderHistory(appState.history);
  requestAnimationFrame(moveTabIndicator);
}

const I = {
  play: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>',
  pause: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg>',
  prev: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M6 5h2v14H6zM19 5v14L9 12z"/></svg>',
  next: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M16 5h2v14h-2zM5 5v14l10-7z"/></svg>',
  shuf: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M16 3l5 4-5 4V8.5h-1.5L8 17.5H3v-3h3.5L13 5.5h3zM3 5.5h5l2 2.8-1.8 2.5L6.5 8.5H3zM16 13l5 4-5 4v-2.5h-3l-2-2.8 1.8-2.5 1.7 2.3H16z"/></svg>',
  vol: '<svg class="i-fill" viewBox="0 0 24 24"><path d="M4 9v6h4l5 5V4L8 9zM15.5 8.5v7a4 4 0 000-7z"/></svg>',
  ico: (d) => `<svg class="i" viewBox="0 0 24 24"><path d="${d}"/></svg>`,
};

async function apiFetch(path, body = null) {
  const opts = body !== null
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
    : {};
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Lỗi (${res.status})`);
  return data;
}

let toastTimer = null;
function toast(msg) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
}

function askConfirm(title, body, okLabel = 'Đồng ý') {
  return new Promise((resolve) => {
    $('cfTitle').textContent = title;
    $('cfBody').textContent = body;
    $('cfOk').textContent = okLabel;
    const dlg = $('confirmDialog');
    const done = (val) => {
      dlg.close();
      $('cfOk').onclick = null;
      $('cfCancel').onclick = null;
      resolve(val);
    };
    $('cfOk').onclick = () => done(true);
    $('cfCancel').onclick = () => done(false);
    dlg.showModal();
  });
}

function playJailAlertSound(kind = 'warn') {
  const prefs = appState?.preferences;
  if (prefs && prefs.sound === false) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const vol = Math.max(0.04, ((prefs?.volume ?? 70) / 100) * 0.22);
    const tone = (freq, start, dur, type = 'sawtooth', peak = vol) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = 1400;
      osc.type = type;
      osc.frequency.setValueAtTime(freq, ctx.currentTime + start);
      gain.gain.setValueAtTime(0.0001, ctx.currentTime + start);
      gain.gain.exponentialRampToValueAtTime(peak, ctx.currentTime + start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + dur);
      osc.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + start);
      osc.stop(ctx.currentTime + start + dur + 0.02);
    };
    if (kind === 'tick') {
      tone(660, 0, 0.08, 'triangle', vol * 0.65);
    } else if (kind === 'ready') {
      tone(523.25, 0, 0.1, 'triangle', vol * 0.7);
      tone(783.99, 0.09, 0.14, 'triangle', vol * 0.8);
    } else if (kind === 'warn2') {
      tone(330, 0, 0.14, 'sawtooth', vol * 0.75);
      tone(290, 0.18, 0.22, 'sawtooth', vol * 0.85);
    } else {
      tone(440, 0, 0.12, 'sawtooth', vol * 0.7);
      tone(392, 0.16, 0.18, 'sawtooth', vol * 0.75);
    }
    setTimeout(() => { ctx.close().catch(() => {}); }, 900);
  } catch (_) {}
}

let jailCountdownTimer = null;
function showJailWarning(step, durationSeconds = 0) {
  return new Promise((resolve) => {
    const dlg = $('jailDialog');
    const titleEl = $('jailDlgTitle');
    const bodyEl = $('jailDlgBody');
    const btnCancel = $('jailCancel');
    const btnGo = $('jailGo');

    if (jailCountdownTimer) {
      clearInterval(jailCountdownTimer);
      jailCountdownTimer = null;
    }

    const cleanup = (val) => {
      if (jailCountdownTimer) {
        clearInterval(jailCountdownTimer);
        jailCountdownTimer = null;
      }
      btnGo.disabled = false;
      btnCancel.onclick = null;
      btnGo.onclick = null;
      dlg.oncancel = null;
      dlg.close();
      resolve(val);
    };

    if (step === 1) {
      titleEl.textContent = t('jailWarn1Title');
      const items = t('jailWarn1Items');
      bodyEl.innerHTML = `<ul>${(Array.isArray(items) ? items : []).map((x) => `<li>${x}</li>`).join('')}</ul>`;
      btnCancel.textContent = t('jailWarn1Cancel');
      btnGo.textContent = t('jailWarn1Ok');
      btnGo.disabled = false;
      playJailAlertSound('warn');
    } else {
      titleEl.textContent = t('jailWarn2Title');
      bodyEl.innerHTML = `<div class="big">${fmtClock(durationSeconds)}</div><p>${t('jailWarn2Desc')}</p>`;
      btnCancel.textContent = t('jailWarn2Cancel');
      let left = 3;
      btnGo.disabled = true;
      btnGo.textContent = t('jailWarn2Wait').replace('{s}', String(left));
      playJailAlertSound('warn2');
      jailCountdownTimer = setInterval(() => {
        left -= 1;
        if (left <= 0) {
          clearInterval(jailCountdownTimer);
          jailCountdownTimer = null;
          btnGo.disabled = false;
          btnGo.textContent = t('jailWarn2Ok');
          playJailAlertSound('ready');
        } else {
          btnGo.textContent = t('jailWarn2Wait').replace('{s}', String(left));
          playJailAlertSound('tick');
        }
      }, 1000);
    }

    btnCancel.onclick = () => cleanup(false);
    btnGo.onclick = () => { if (!btnGo.disabled) cleanup(true); };
    dlg.oncancel = (e) => { e.preventDefault(); cleanup(false); };
    dlg.showModal();
  });
}

/* ============================================================================
 * 1. WINDOW CHROME, RESIZE HANDLES & MAXIMIZE/RESTORE SYNC
 * ========================================================================== */
function updateMaxIcon(maxed) {
  $('maxIcon').style.display = maxed ? 'none' : 'block';
  $('restoreIcon').style.display = maxed ? 'block' : 'none';
  $('btnMax').title = maxed ? 'Khôi phục cửa sổ' : 'Phóng to';
}
window.__onMaximizeChange = (maxed) => updateMaxIcon(Boolean(maxed));

$('btnMin').onclick = () => pyApi('minimize');
$('btnMax').onclick = async () => {
  const maxed = await pyApi('toggle_maximize');
  if (typeof maxed === 'boolean') updateMaxIcon(maxed);
};
$('btnClose').onclick = () => {
  if (appState?.session?.active && (appState.session.mode === 'jail' || appState.session.mode === 'parent')) {
    return;
  }
  if (window.pywebview) pyApi('hide_to_tray');
  else toast('Hãy dùng nút chuột phải trên khay hệ thống → Thoát.');
};

// Reliable pointer-tracked frameless resize (horizontal, vertical, corners)
let activeResize = false;
document.querySelectorAll('.resize-handle').forEach((h) => {
  h.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !window.pywebview) return;
    e.preventDefault();
    activeResize = true;
    h.setPointerCapture?.(e.pointerId);
    pyApi('begin_resize', h.dataset.edge);
  });
});

// Reliable pointer-tracked titlebar drag + Aero Snap + drag-out-of-maximize
const titlebar = $('titlebar');
let activeDrag = false;
let dragRaf = 0;

titlebar?.addEventListener('pointerdown', (e) => {
  if (e.button !== 0 || !window.pywebview) return;
  if (e.target.closest('button, nav, .win-controls, .icon-pill')) return;
  e.preventDefault();
  activeDrag = true;
  titlebar.setPointerCapture?.(e.pointerId);
  pyApi('begin_drag');
});

window.addEventListener('pointermove', () => {
  if (!activeDrag && !activeResize) return;
  if (dragRaf) return;
  dragRaf = requestAnimationFrame(async () => {
    dragRaf = 0;
    if (activeDrag) {
      const maxed = await pyApi('move_drag');
      if (typeof maxed === 'boolean') updateMaxIcon(maxed);
    } else if (activeResize) {
      await pyApi('move_resize');
    }
  });
});

window.addEventListener('pointerup', async () => {
  if (activeDrag) {
    activeDrag = false;
    const maxed = await pyApi('end_drag');
    if (typeof maxed === 'boolean') updateMaxIcon(maxed);
  }
  if (activeResize) {
    activeResize = false;
    await pyApi('end_resize');
  }
});

titlebar?.addEventListener('dblclick', async (e) => {
  if (e.target.closest('button, nav, .win-controls, .icon-pill')) return;
  if (appState?.session?.active && (appState.session.mode === 'jail' || appState.session.mode === 'parent')) return;
  const maxed = await pyApi('toggle_maximize');
  if (typeof maxed === 'boolean') updateMaxIcon(maxed);
});

/* ============================================================================
 * 2. TAB NAVIGATION (with sliding Liquid Glass pill indicator)
 * ========================================================================== */
let activeTab = 'session';
const tabBtns = [...document.querySelectorAll('.tab-btn')];

function moveTabIndicator() {
  const cur = tabBtns.find((b) => b.dataset.tab === activeTab);
  if (!cur) return;
  const ind = $('tabIndicator');
  ind.style.width = `${cur.offsetWidth}px`;
  ind.style.transform = `translateX(${cur.offsetLeft - 3}px)`;
}

function switchTab(tab) {
  activeTab = tab;
  tabBtns.forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.id === `view-${tab}`));
  moveTabIndicator();
  if (window.pywebview) pyApi('set_current_tab', tab);
  else apiFetch('/api/ui/tab', { tab }).catch(() => {});
  if (tab === 'history') renderHistory(appState?.history);
}

tabBtns.forEach((b) => b.addEventListener('click', () => switchTab(b.dataset.tab)));
window.addEventListener('resize', moveTabIndicator);

/* ============================================================================
 * 3. APP STATE & SESSION v2 (Python is authoritative timer)
 * ========================================================================== */
let appState = null;
let selectedSeconds = 25 * 60;
let selectedMode = 'normal';
let jailSelectWarned = false;
let lastCompletedSeen = 0;

const pad2 = (n) => String(n).padStart(2, '0');
function fmtClock(secs) {
  const s = Math.max(0, Math.ceil(secs));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return h > 0 ? `${h}:${pad2(m)}:${pad2(sec)}` : `${pad2(m)}:${pad2(sec)}`;
}

// Build 3-column stepper (Giờ / Phút / Giây) with direct numeric input
const stepDefs = [
  ['Giờ', 3600, 25],
  ['Phút', 60, 60],
  ['Giây', 1, 60],
];
stepDefs.forEach(([name, unit, max]) => {
  const d = document.createElement('div');
  d.className = 'step';
  d.dataset.unit = unit;
  d.dataset.max = max;
  d.innerHTML = `<button aria-label="Tăng ${name}">${I.ico('M6 15l6-6 6 6')}</button><input class="step-val" type="text" inputmode="numeric" maxlength="2" value="00" aria-label="${name}" /><small>${name}</small><button aria-label="Giảm ${name}">${I.ico('M6 9l6 6 6-6')}</button>`;
  const inp = d.querySelector('input.step-val');
  const readParts = () => ({
    h: Math.floor(selectedSeconds / 3600),
    m: Math.floor(selectedSeconds / 60) % 60,
    s: selectedSeconds % 60,
  });
  const commitInput = () => {
    if (appState?.session?.active) return;
    const raw = inp.value.replace(/\D/g, '');
    let v = raw === '' ? 0 : Math.min(max - 1, Math.max(0, parseInt(raw, 10)));
    const p = readParts();
    if (unit === 3600) p.h = v;
    else if (unit === 60) p.m = v;
    else p.s = v;
    if (p.h >= 24) { p.h = 24; p.m = 0; p.s = 0; }
    let total = p.h * 3600 + p.m * 60 + p.s;
    total = Math.max(1, Math.min(86400, total));
    selectedSeconds = total;
    renderSession();
  };
  const bump = (k) => {
    if (appState?.session?.active) return;
    const curVal = unit === 3600 ? Math.floor(selectedSeconds / 3600) : Math.floor(selectedSeconds / unit) % max;
    const nextVal = (curVal + k + max) % max;
    let total = selectedSeconds + (nextVal - curVal) * unit;
    total = Math.max(1, Math.min(86400, total));
    selectedSeconds = total;
    renderSession();
    inp.style.setProperty('--d', `${k * 10}px`);
    inp.classList.remove('roll');
    void inp.offsetWidth;
    inp.classList.add('roll');
  };
  inp.onfocus = () => inp.select();
  inp.oninput = () => { inp.value = inp.value.replace(/\D/g, '').slice(0, 2); };
  inp.onblur = commitInput;
  inp.onkeydown = (e) => {
    if (e.key === 'Enter') { e.preventDefault(); commitInput(); inp.blur(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); bump(1); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); bump(-1); }
  };
  const [up, down] = d.querySelectorAll('button');
  up.onclick = () => bump(1);
  down.onclick = () => bump(-1);
  d.onwheel = (e) => { e.preventDefault(); bump(e.deltaY < 0 ? 1 : -1); };
  $('steppers').appendChild(d);
});

// Presets
[15, 25, 45, 60, 90].forEach((m) => {
  const b = document.createElement('button');
  b.textContent = `${m}′`;
  b.dataset.s = m * 60;
  b.onclick = () => {
    if (appState?.session?.active) return;
    selectedSeconds = m * 60;
    renderSession();
  };
  $('presets').appendChild(b);
});

// Mode cards
[
  ['normal', 'Thường', 'Tự do tạm dừng', 'M5 4h9a5 5 0 015 5v11H10a5 5 0 01-5-5zM9 9h6M9 13h4'],
  ['parent', 'Parent', 'Dừng cần mật khẩu', 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4'],
  ['jail', 'Jail', 'Tập trung sâu', 'M6 11h12v10H6zM8 11V8a4 4 0 018 0v3M12 15v2'],
].forEach(([key, label, sub, path]) => {
  const b = document.createElement('button');
  b.dataset.mode = key;
  b.innerHTML = `${I.ico(path)}<b>${label}</b><small>${sub}</small>`;
  b.onclick = async () => {
    if (appState?.session?.active) return;
    if (key === 'jail' && selectedMode !== 'jail') {
      const ok = await showJailWarning(1, selectedSeconds);
      if (!ok) return;
      jailSelectWarned = true;
    }
    selectedMode = key;
    renderSession();
  };
  $('modeCards').appendChild(b);
});

$('btnPause').innerHTML = `${I.ico('M9 5v14M15 5v14')}Tạm dừng`;
$('btnStop').innerHTML = `${I.ico('M6 6h12v12H6z')}Kết thúc`;

function renderSession() {
  const sess = appState?.session;
  const active = Boolean(sess?.active);
  const mode = active ? sess.mode : selectedMode;
  const dur = active ? Math.max(1, sess.duration) : selectedSeconds;
  const rem = active ? Math.max(0, sess.remaining) : selectedSeconds;

  $('sessionTime').textContent = fmtClock(rem);
  $('dialArc').style.strokeDashoffset = dur ? String(100 - (100 * rem) / dur) : '100';
  const endDt = new Date(Date.now() + Math.ceil(rem) * 1000);
  $('sessionEndTime').textContent = endDt.toLocaleTimeString('vi', { hour: '2-digit', minute: '2-digit' });
  $('sessionStatus').textContent = active
    ? (sess.state === 'paused' ? t('paused') : `${t('focusing')} · ${{ normal: t('modeNormal'), parent: t('modeParent'), jail: t('modeJail') }[mode]}`)
    : t('ready');

  document.querySelectorAll('#steppers .step').forEach((d) => {
    const unit = Number(d.dataset.unit);
    const max = Number(d.dataset.max);
    const inp = d.querySelector('input.step-val');
    if (inp && document.activeElement !== inp) {
      inp.value = pad2(Math.floor((active ? dur : selectedSeconds) / unit) % max);
    }
    if (inp) inp.disabled = active;
    d.querySelectorAll('button').forEach((btn) => (btn.disabled = active));
  });

  [...$('presets').children].forEach((b) => {
    b.classList.toggle('on', Number(b.dataset.s) === (active ? dur : selectedSeconds));
    b.disabled = active;
  });

  [...$('modeCards').children].forEach((b) => {
    b.classList.toggle('on', b.dataset.mode === mode);
    b.disabled = active;
  });

  const isRunning = sess?.state === 'running';
  const isPaused = sess?.state === 'paused';
  $('btnStart').disabled = isRunning || selectedSeconds <= 0;
  $('btnStart').innerHTML = isPaused ? `${I.play}${t('resume')}` : `${I.play}${t('start')}`;

  const locked = active && (mode === 'jail' || mode === 'parent');
  $('btnPause').disabled = !active || mode !== 'normal';
  $('btnPause').innerHTML = isPaused ? `${I.play}${t('resume')}` : `${I.ico('M9 5v14M15 5v14')}${t('pause')}`;
  $('btnStop').disabled = !active || mode === 'jail';
  $('btnStop').innerHTML = `${I.ico('M6 6h12v12H6z')}${t('stop')}`;

  // Disable window caption buttons during Jail / Parent lock
  $('btnClose').disabled = locked;
  $('btnMin').disabled = locked;
  $('btnMax').disabled = locked;

  const st = appState?.storage;
  const alertEl = $('storageAlert');
  if (st?.readFailed || st?.error) {
    alertEl.textContent = `Cảnh báo lưu dữ liệu: ${st.error || 'Không đọc được tệp'}`;
    alertEl.classList.remove('hidden');
  } else {
    alertEl.classList.add('hidden');
  }
}

$('btnStart').onclick = async () => {
  const sess = appState?.session;
  if (sess?.state === 'paused') {
    try {
      applyState(await apiFetch('/api/session/pause', {}));
    } catch (e) { toast(e.message); }
    return;
  }
  let warnings = [];
  if (selectedMode === 'jail') {
    if (!jailSelectWarned) {
      const ok1 = await showJailWarning(1, selectedSeconds);
      if (!ok1) return;
      jailSelectWarned = true;
    }
    const ok2 = await showJailWarning(2, selectedSeconds);
    if (!ok2) return;
    warnings = ['select', 'start'];
  }
  try {
    applyState(await apiFetch('/api/session/start', { seconds: selectedSeconds, mode: selectedMode, warnings }));
  } catch (e) {
    toast(e.message);
  }
};

$('btnPause').onclick = async () => {
  try {
    applyState(await apiFetch('/api/session/pause', {}));
  } catch (e) { toast(e.message); }
};

$('btnStop').onclick = async () => {
  const sess = appState?.session;
  if (!sess?.active) return;
  if (sess.mode === 'parent') {
    $('stopPwInput').value = '';
    $('stopPwErr').textContent = '';
    $('stopParentDialog').showModal();
    return;
  }
  try {
    applyState(await apiFetch('/api/session/stop', {}));
  } catch (e) { toast(e.message); }
};

$('stopPwCancel').onclick = () => $('stopParentDialog').close();
$('stopPwConfirm').onclick = async () => {
  try {
    applyState(await apiFetch('/api/session/stop', { password: $('stopPwInput').value }));
    $('stopParentDialog').close();
  } catch (e) {
    $('stopPwErr').textContent = e.message;
  }
};

/* ============================================================================
 * 4. COMPLETION CHIME (Web Audio)
 * ========================================================================== */
function playChime() {
  const prefs = appState?.preferences;
  if (!prefs?.sound) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const gain = ctx.createGain();
    gain.gain.value = (prefs.volume ?? 70) / 100 * 0.25;
    gain.connect(ctx.destination);
    [523.25, 659.25, 783.99].forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.value = freq;
      osc.connect(gain);
      const t = ctx.currentTime + idx * 0.16;
      osc.start(t);
      osc.stop(t + 0.35);
    });
  } catch (_) {}
}

/* ============================================================================
 * 5. SETTINGS
 * ========================================================================== */
function applyTheme(dark) {
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
}
function applyMotion(on) {
  document.documentElement.dataset.motion = on ? 'on' : 'off';
  updateStardustLoop();
}
function applyAccent(accent) {
  const val = accent || 'ocean';
  document.documentElement.dataset.accent = val;
  document.querySelectorAll('#accentSwatches .swatch').forEach((sw) => {
    sw.classList.toggle('active', sw.dataset.accent === val);
  });
}

/* Stardust canvas wallpaper (lightweight, pauses when motion off or other wallpaper active) */
let stardustRaf = 0;
let stardustParticles = [];
function _initStardust(canvas) {
  const w = (canvas.width = window.innerWidth);
  const h = (canvas.height = window.innerHeight);
  const count = Math.min(72, Math.max(32, Math.floor((w * h) / 18000)));
  stardustParticles = Array.from({ length: count }, () => ({
    x: Math.random() * w,
    y: Math.random() * h,
    r: 0.9 + Math.random() * 2.1,
    vy: 0.14 + Math.random() * 0.32,
    vx: (Math.random() - 0.5) * 0.18,
    phase: Math.random() * Math.PI * 2,
    speed: 0.012 + Math.random() * 0.02,
  }));
}
function _drawStardust() {
  const canvas = $('stardustCanvas');
  if (!canvas) return;
  const wp = document.documentElement.dataset.wallpaper;
  const motion = document.documentElement.dataset.motion === 'on';
  if (wp !== 'stardust') {
    stardustRaf = 0;
    return;
  }
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  if (canvas.width !== window.innerWidth || canvas.height !== window.innerHeight || !stardustParticles.length) {
    _initStardust(canvas);
  }
  const dark = document.documentElement.dataset.theme !== 'light';
  const accentA = getComputedStyle(document.documentElement).getPropertyValue('--accent-a').trim() || '#72d0e0';
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  stardustParticles.forEach((p) => {
    if (motion) {
      p.y += p.vy;
      p.x += p.vx;
      p.phase += p.speed;
      if (p.y > canvas.height + 6) { p.y = -6; p.x = Math.random() * canvas.width; }
      if (p.x < -6) p.x = canvas.width + 6;
      if (p.x > canvas.width + 6) p.x = -6;
    }
    const alpha = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(p.phase));
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
    ctx.fillStyle = p.r > 2.2 ? accentA : (dark ? '#eef4ff' : '#334155');
    ctx.globalAlpha = dark ? alpha : alpha * 0.55;
    ctx.fill();
  });
  ctx.globalAlpha = 1;
  if (motion) stardustRaf = requestAnimationFrame(_drawStardust);
  else stardustRaf = 0;
}
function updateStardustLoop() {
  if (stardustRaf) { cancelAnimationFrame(stardustRaf); stardustRaf = 0; }
  if (document.documentElement.dataset.wallpaper === 'stardust') {
    _drawStardust();
  }
}
window.addEventListener('resize', () => {
  const c = $('stardustCanvas');
  if (c && document.documentElement.dataset.wallpaper === 'stardust') _initStardust(c);
});
function applyWallpaper(wp) {
  const val = wp || 'aurora';
  document.documentElement.dataset.wallpaper = val;
  if ($('setWallpaper')) $('setWallpaper').value = val;
  updateStardustLoop();
}

function paintRange(el) {
  const pct = Number(el.value);
  el.style.setProperty('--v', `${pct}%`);
}

function renderSettings() {
  const prefs = appState?.preferences;
  if (!prefs) return;
  applyTheme(prefs.dark);
  applyMotion(prefs.motion);
  applyWallpaper(prefs.wallpaper || 'aurora');
  applyAccent(prefs.accent || 'ocean');
  if (prefs.lang && prefs.lang !== currentLang) applyLanguage(prefs.lang);
  $('setDark').checked = prefs.dark;
  $('setMotion').checked = prefs.motion;
  $('setBell').checked = prefs.sound;
  if ($('setLang')) $('setLang').value = prefs.lang || currentLang;
  if ($('setWallpaper')) $('setWallpaper').value = prefs.wallpaper || 'aurora';
  $('setVolume').value = prefs.volume ?? 70;
  $('setVolPct').textContent = `${prefs.volume ?? 70}%`;
  paintRange($('setVolume'));
  const mpEl = $('settingsMusicPath');
  if (mpEl) {
    const folderVal = prefs.musicFolder || musicFolder || '';
    mpEl.textContent = folderVal || t('noFolder');
    mpEl.title = folderVal;
  }
  $('parentStatusText').textContent = prefs.hasParentPassword ? t('parentSet') : t('parentUnset');
  $('btnChangePw').textContent = prefs.hasParentPassword ? t('changePw') : t('setupPw');
  if (prefs.downloadLinks) {
    if (prefs.downloadLinks['1']) $('dlLabel1').textContent = prefs.downloadLinks['1'];
    if (prefs.downloadLinks['2']) $('dlLabel2').textContent = prefs.downloadLinks['2'];
  }
}

async function savePref(patch) {
  try {
    applyState(await apiFetch('/api/preferences', patch));
  } catch (e) { toast(e.message); }
}

$('quickThemeBtn').onclick = () => savePref({ dark: !(appState?.preferences?.dark ?? true) });
$('setDark').onchange = (e) => savePref({ dark: e.target.checked });
$('setMotion').onchange = (e) => savePref({ motion: e.target.checked });
$('setLang').onchange = (e) => {
  applyLanguage(e.target.value);
  savePref({ lang: e.target.value });
};
if ($('setWallpaper')) {
  $('setWallpaper').onchange = (e) => {
    applyWallpaper(e.target.value);
    savePref({ wallpaper: e.target.value });
  };
}
document.querySelectorAll('#accentSwatches .swatch').forEach((sw) => {
  sw.onclick = () => {
    const acc = sw.dataset.accent;
    applyAccent(acc);
    savePref({ accent: acc });
  };
});
$('setBell').onchange = (e) => savePref({ sound: e.target.checked });
$('setVolume').oninput = (e) => {
  paintRange(e.target);
  $('setVolPct').textContent = `${e.target.value}%`;
  au.volume = (Number(e.target.value) / 100) * (Number($('barVol').value) / 100);
};
$('setVolume').onchange = (e) => savePref({ volume: Number(e.target.value) });

$('btnChangePw').onclick = () => {
  const hasPw = Boolean(appState?.preferences?.hasParentPassword);
  $('pwDlgTitle').textContent = hasPw ? t('pwDlgChange') : t('pwDlgSetup');
  $('pwOld').style.display = hasPw ? 'block' : 'none';
  ['pwOld', 'pwNew', 'pwAgain'].forEach((i) => ($(i).value = ''));
  $('pwErr').textContent = '';
  $('pwDialog').showModal();
};
$('pwCancel').onclick = () => $('pwDialog').close();
$('pwSave').onclick = async () => {
  const nw = $('pwNew').value;
  if (nw.length < 4) { $('pwErr').textContent = t('pwMinErr'); return; }
  if (nw !== $('pwAgain').value) { $('pwErr').textContent = t('pwMismatchErr'); return; }
  try {
    applyState(await apiFetch('/api/parent-password', { currentPassword: $('pwOld').value, password: nw }));
    $('pwDialog').close();
    toast(t('pwSaved'));
  } catch (e) {
    $('pwErr').textContent = e.message;
  }
};

/* ============================================================================
 * 6. HISTORY REWORK
 * ========================================================================== */
function fmtMins(sec) {
  const m = Math.round(sec / 60);
  if (m >= 60) {
    const h = Math.floor(m / 60);
    const rem = m % 60;
    return rem ? `${h}${t('unitHrShort')} ${rem}${t('unitMinShort')}` : `${h} ${t('unitHour')}`;
  }
  return `${m} ${t('unitMin')}`;
}

function renderHistory(hist) {
  if (!hist) return;
  $('statToday').textContent = fmtMins(hist.todaySeconds || 0);
  $('statWeek').textContent = fmtMins(hist.weekSeconds || 0);
  $('statTotal').textContent = String(hist.totalCount || 0);

  // Rolling 7-day bar chart
  const dayNames = t('days');
  const buckets = [];
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  for (let i = 6; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    buckets.push({ key, label: dayNames[d.getDay()], sec: 0 });
  }
  const map = new Map(buckets.map((b) => [b.key, b]));
  (hist.items || []).forEach((it) => {
    const k = String(it.date || '').slice(0, 10);
    if (map.has(k)) map.get(k).sec += Number(it.seconds || 0);
  });
  const maxSec = Math.max(1, ...buckets.map((b) => b.sec));
  $('weeklyChart').innerHTML = buckets.map((b) => {
    const hPct = b.sec > 0 ? Math.max(14, Math.round((b.sec / maxSec) * 100)) : 0;
    return `<div class="mb-col ${b.sec ? '' : 'zero'}" title="${b.label}: ${fmtMins(b.sec)}">
      <div class="mb-fill" style="height:${hPct}%"></div><span>${b.label}</span>
    </div>`;
  }).join('');

  const list = $('historyList');
  const items = hist.items || [];
  if (!items.length) {
    list.innerHTML = `<div class="history-empty">${t('emptyHistory')}</div>`;
    return;
  }

  let html = '';
  let lastDate = '';
  const modeLabel = { normal: t('modeNormal'), parent: t('modeParent'), jail: t('modeJail') };
  const statusMap = {
    completed: ['completed', t('statusCompleted'), 'M5 12l5 5L20 7'],
    stopped: ['stopped', t('statusStopped'), 'M9 6v12M15 6v12'],
    emergency: ['emergency', t('statusEmergency'), 'M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z'],
  };

  items.forEach((it) => {
    const dt = new Date(it.date);
    const dStr = dt.toLocaleDateString('vi-VN');
    const tStr = dt.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    if (dStr !== lastDate) {
      lastDate = dStr;
      html += `<div class="tl-date">${dStr}</div>`;
    }
    const [cls, sTxt, iconPath] = statusMap[it.status] || statusMap.stopped;
    const mTxt = modeLabel[it.mode] || it.mode;
    html += `<div class="tl-item">
      <span class="tl-node ${cls}">${I.ico(iconPath)}</span>
      <div class="tl-card">
        <div><b>${tStr}</b><small>${t('durationLabel')}: ${fmtMins(it.seconds || 0)}</small></div>
        <div class="tl-badges">
          <span class="badge">${mTxt}</span>
          <span class="badge ${cls}">${sTxt}</span>
        </div>
      </div>
    </div>`;
  });
  list.innerHTML = html;
}

$('btnClearHistory').onclick = async () => {
  const ok = await askConfirm(t('clearConfirmTitle'), t('clearConfirmBody'), t('clearConfirmOk'));
  if (!ok) return;
  try {
    applyState(await apiFetch('/api/history/clear', {}));
    toast(t('clearedToast'));
  } catch (e) { toast(e.message); }
};

/* ============================================================================
 * 7. LOCAL MUSIC PLAYER + DYNAMIC ISLAND MUSIC
 * ========================================================================== */
const au = $('audioEl');
let musicFolder = '';
let allSongs = [];
let currentAlbumKey = '__ALL__';
let currentAlbumSongs = [];
let currentSongIdx = -1;
let shuffleOn = false;
let hasStartedPlayback = false;
let favSet = new Set();

// Dynamic Island idle timers & smooth in-app dragging
const island = $('dynamicIsland');
let islandCollapseTimer = null;
let islandHideTimer = null;
let islandHovered = false;
let islandCustomPos = false;
let islandDragged = false;

(function setupIslandDrag() {
  let dragging = false;
  let startX = 0;
  let startY = 0;
  let origLeft = 0;
  let origTop = 0;

  island.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    if (e.target.closest('button, input')) return;
    dragging = true;
    islandDragged = false;
    const rect = island.getBoundingClientRect();
    startX = e.clientX;
    startY = e.clientY;
    origLeft = rect.left;
    origTop = rect.top;
    island.setPointerCapture?.(e.pointerId);
    island.style.cursor = 'grabbing';
  });

  window.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const dx = e.clientX - startX;
    const dy = e.clientY - startY;
    if (!islandDragged && Math.hypot(dx, dy) < 4) return;
    islandDragged = true;
    islandCustomPos = true;
    const rect = island.getBoundingClientRect();
    const maxL = Math.max(8, window.innerWidth - rect.width - 8);
    const maxT = Math.max(58, window.innerHeight - rect.height - 8);
    const nx = Math.max(8, Math.min(maxL, origLeft + dx));
    const ny = Math.max(58, Math.min(maxT, origTop + dy));
    island.style.left = `${nx}px`;
    island.style.top = `${ny}px`;
    island.style.transform = 'none';
  });

  window.addEventListener('pointerup', (e) => {
    if (!dragging) return;
    dragging = false;
    island.releasePointerCapture?.(e.pointerId);
    island.style.cursor = '';
  });
})();

function showIslandExpanded() {
  if (!hasStartedPlayback) return;
  clearTimeout(islandHideTimer);
  island.classList.remove('hidden', 'compact');
  island.classList.add('expanded');
  scheduleIslandCollapse();
}

function scheduleIslandCollapse() {
  clearTimeout(islandCollapseTimer);
  if (au.paused) return;
  islandCollapseTimer = setTimeout(() => {
    if (!islandHovered && !au.paused) {
      island.classList.remove('expanded');
      island.classList.add('compact');
    }
  }, 3500);
}

function scheduleIslandHide() {
  clearTimeout(islandHideTimer);
  islandHideTimer = setTimeout(() => {
    if (au.paused && !islandHovered) {
      island.classList.add('hidden');
      island.classList.remove('expanded');
      island.classList.add('compact');
    }
  }, 4500);
}

island.addEventListener('mouseenter', () => {
  islandHovered = true;
  clearTimeout(islandCollapseTimer);
  clearTimeout(islandHideTimer);
  if (hasStartedPlayback && !island.classList.contains('hidden')) {
    island.classList.remove('compact');
    island.classList.add('expanded');
  }
});
island.addEventListener('mouseleave', () => {
  islandHovered = false;
  if (!au.paused) scheduleIslandCollapse();
  else scheduleIslandHide();
});
island.addEventListener('click', (e) => {
  if (islandDragged) {
    islandDragged = false;
    return;
  }
  if (island.classList.contains('compact')) {
    e.stopPropagation();
    showIslandExpanded();
  }
});

// Wire static icons
$('musicBigPlay').innerHTML = I.play;
$('musicShuffle').innerHTML = I.shuf;
$('barPrev').innerHTML = I.prev;
$('barPlay').innerHTML = I.play;
$('barNext').innerHTML = I.next;
$('barVolIcon').innerHTML = I.vol;

$('dlBtn1').onclick = () => {
  if (window.pywebview) pyApi('open_link', 1);
  else apiFetch('/api/music/open-link', { index: 1 });
};
$('dlBtn2').onclick = () => {
  if (window.pywebview) pyApi('open_link', 2);
  else apiFetch('/api/music/open-link', { index: 2 });
};

const albumColorCache = new Map();
let albumThemeReqId = 0;

function _hslToRgb(h, s, l) {
  const a = s * Math.min(l, 1 - l);
  const f = (n) => {
    const k = (n + h / 30) % 12;
    return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, Math.min(9 - k, 1)))));
  };
  return [f(0), f(8), f(4)];
}

function _rgbToHsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  let h = 0, s = 0;
  const l = (max + min) / 2;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) * 60;
    else if (max === g) h = ((b - r) / d + 2) * 60;
    else h = ((r - g) / d + 4) * 60;
  }
  return [h, s, l];
}

function _applyAlbumGradient(rgb) {
  const frame = document.querySelector('.music-frame');
  if (!frame) return;
  if (!rgb) {
    frame.style.setProperty('--album-top', '#54399f');
    frame.style.setProperty('--album-mid', '#33256a');
    frame.style.setProperty('--album-fade', '#261d4a');
    return;
  }
  const [h, s] = _rgbToHsl(rgb[0], rgb[1], rgb[2]);
  const sat = Math.min(0.72, Math.max(0.32, s * 1.15));
  const top = _hslToRgb(h, sat, 0.36);
  const mid = _hslToRgb(h, sat * 0.92, 0.22);
  const fade = _hslToRgb(h, sat * 0.85, 0.16);
  frame.style.setProperty('--album-top', `rgb(${top[0]}, ${top[1]}, ${top[2]})`);
  frame.style.setProperty('--album-mid', `rgb(${mid[0]}, ${mid[1]}, ${mid[2]})`);
  frame.style.setProperty('--album-fade', `rgb(${fade[0]}, ${fade[1]}, ${fade[2]})`);
}

function _fallbackAlbumRgb(key) {
  if (!key || key === '__ALL__') return null;
  let hash = 0;
  for (let i = 0; i < key.length; i++) hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
  const hue = hash % 360;
  return _hslToRgb(hue, 0.52, 0.42);
}

function updateAlbumBackground(coverSrc, albumKey) {
  const reqId = ++albumThemeReqId;
  if (!coverSrc) {
    _applyAlbumGradient(_fallbackAlbumRgb(albumKey));
    return;
  }
  const cacheKey = coverSrc.slice(0, 128) + ':' + coverSrc.length;
  if (albumColorCache.has(cacheKey)) {
    _applyAlbumGradient(albumColorCache.get(cacheKey));
    return;
  }
  const img = new Image();
  img.onload = () => {
    if (reqId !== albumThemeReqId) return;
    try {
      const size = 24;
      const canvas = document.createElement('canvas');
      canvas.width = size;
      canvas.height = size;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, size, size);
      const data = ctx.getImageData(0, 0, size, size).data;
      let rSum = 0, gSum = 0, bSum = 0, wSum = 0;
      for (let i = 0; i < data.length; i += 4) {
        const a = data[i + 3];
        if (a < 128) continue;
        const r = data[i], g = data[i + 1], b = data[i + 2];
        const [, s, l] = _rgbToHsl(r, g, b);
        // Weight vibrant, non-extreme pixels higher so black/white borders don't wash out color
        if (l < 0.08 || l > 0.94) continue;
        const weight = 0.25 + s * 1.8;
        rSum += r * weight;
        gSum += g * weight;
        bSum += b * weight;
        wSum += weight;
      }
      const rgb = wSum > 0 ? [rSum / wSum, gSum / wSum, bSum / wSum] : _fallbackAlbumRgb(albumKey);
      albumColorCache.set(cacheKey, rgb);
      _applyAlbumGradient(rgb);
    } catch (_) {
      _applyAlbumGradient(_fallbackAlbumRgb(albumKey));
    }
  };
  img.onerror = () => {
    if (reqId === albumThemeReqId) _applyAlbumGradient(_fallbackAlbumRgb(albumKey));
  };
  img.src = coverSrc;
}

function setCover(el, src, fallbackText = '') {
  if (src) {
    el.style.backgroundImage = `url("${src}")`;
    el.classList.add('has-cover');
    el.textContent = '';
  } else {
    el.style.backgroundImage = '';
    el.classList.remove('has-cover');
    if (fallbackText) el.textContent = fallbackText;
  }
}

async function loadMusicFolder(folder, { preserveState = false, showToast = false } = {}) {
  musicFolder = folder || '';
  const mpEl = $('settingsMusicPath');
  if (mpEl) {
    mpEl.textContent = musicFolder || t('noFolder');
    mpEl.title = musicFolder;
  }
  if (!musicFolder) {
    allSongs = [];
    renderAlbums([], false);
    return;
  }
  try {
    let songs = [];
    if (window.pywebview) {
      songs = (await pyApi('list_songs', musicFolder)) || [];
    } else {
      const data = await apiFetch(`/api/music/list?folder=${encodeURIComponent(musicFolder)}`);
      songs = data.songs || [];
    }
    allSongs = songs;
    renderAlbums(songs, preserveState);
    if (showToast) toast(t('musicRefreshed'));
  } catch (e) {
    toast('Không đọc được thư mục nhạc.');
  }
}

$('btnChooseFolder').onclick = async () => {
  if (!window.pywebview) {
    toast('Hãy chạy ứng dụng desktop để mở hộp thoại chọn thư mục.');
    return;
  }
  const chosen = await pyApi('choose_folder');
  if (chosen) {
    await loadMusicFolder(chosen, { preserveState: false });
    if (appState?.preferences) appState.preferences.musicFolder = chosen;
    renderSettings();
  }
};
$('btnOpenMusicFolder').onclick = async () => {
  try {
    if (window.pywebview) {
      await pyApi('open_music_folder');
    } else {
      const res = await apiFetch('/api/music/open-folder', {});
      if (res?.folder && !musicFolder) musicFolder = res.folder;
    }
  } catch (e) {
    toast(e.message || 'Không mở được thư mục nhạc.');
  }
};
$('btnRefreshMusic').onclick = () => loadMusicFolder(musicFolder, { preserveState: true, showToast: true });

function renderAlbums(songs, preserveState = false) {
  const groups = new Map();
  songs.forEach((s) => {
    const alb = s.album || 'Music';
    if (!groups.has(alb)) groups.set(alb, []);
    groups.get(alb).push(s);
  });

  const strip = $('albumStrip');
  strip.innerHTML = '';
  const openAlbum = (card, key, name, list) => {
    currentAlbumKey = key;
    [...strip.children].forEach((c) => c.classList.toggle('on', c === card));
    $('heroTitle').textContent = name;
    const coverSrc = list[0]?.cover || '';
    setCover($('heroCover'), coverSrc, '♥');
    updateAlbumBackground(coverSrc, key);
    currentAlbumSongs = list;
    // Sync active index if currently loaded song is inside this album
    const curUrl = au.getAttribute('src') || '';
    if (curUrl) {
      const idx = list.findIndex((s) => s.url === curUrl);
      if (idx >= 0) currentSongIdx = idx;
    }
    renderSongRows(list);
  };

  const targetKey = (preserveState && (currentAlbumKey === '__ALL__' || groups.has(currentAlbumKey)))
    ? currentAlbumKey
    : '__ALL__';

  [['__ALL__', songs], ...groups].forEach(([rawName, list]) => {
    const name = rawName === '__ALL__' ? t('allTracks') : rawName;
    const card = document.createElement('button');
    card.className = 'al-card';
    card.dataset.albumKey = rawName;
    card.innerHTML = '<div class="al-pic"></div><b></b><small></small>';
    card.querySelector('b').textContent = name;
    card.querySelector('small').textContent = `${list.length} ${t('tracksWord')}`;
    setCover(card.firstChild, list[0]?.cover, '♪');
    card.onclick = () => openAlbum(card, rawName, name, list);
    strip.appendChild(card);
    if (rawName === targetKey) openAlbum(card, rawName, name, list);
  });
}

function renderSongRows(songs) {
  const listEl = $('songList');
  $('heroCount').textContent = `${songs.length} ${t('tracksWord')}`;
  if (!songs.length) {
    listEl.innerHTML = `<div class="music-empty">${t('emptyMusic')}</div>`;
    return;
  }
  listEl.innerHTML = '';
  const currentUrl = au.getAttribute('src') || '';
  songs.forEach((s, i) => {
    const wrap = document.createElement('div');
    wrap.className = 'song-wrap';
    wrap.dataset.url = s.url;
    if (currentUrl && currentUrl === s.url) wrap.classList.add('on');
    wrap.innerHTML = `
      <button class="song-row">
        <span class="no">${i + 1}</span>
        <span class="s-art">♪</span>
        <span class="s-meta"><span class="s-title-txt"></span><small></small></span>
        <span class="album-col"></span>
        <span class="dur-col"></span>
      </button>
      <div class="song-prog-track"><div class="song-prog-fill"></div></div>`;
    wrap.querySelector('.s-title-txt').textContent = s.name;
    wrap.querySelector('.s-meta small').textContent = (s.artist && s.artist !== 'Nhạc trên máy') ? s.artist : t('localMusic');
    wrap.querySelector('.album-col').textContent = s.album || 'Music';
    wrap.querySelector('.dur-col').textContent = s.info || '';
    const art = wrap.querySelector('.s-art');
    if (s.cover) setCover(art, s.cover, '');
    else art.style.filter = `hue-rotate(${i * 48}deg)`;
    wrap.querySelector('.song-row').onclick = () => playSong(songs, i);
    listEl.appendChild(wrap);
  });
}

function loadSongMetadataUI(s) {
  currentSongObj = s || null;
  $('barNow').textContent = s.name;
  $('barArtist').textContent = (s.artist && s.artist !== 'Nhạc trên máy') ? s.artist : t('localMusic');
  $('islandTitle').textContent = s.name;
  $('islandArtist').textContent = (s.artist && s.artist !== 'Nhạc trên máy') ? s.artist : t('localMusic');
  $('islandMiniText').textContent = s.name;
  setCover($('islandCover'), s.cover, '');
  setCover($('islandDisc'), s.cover, '');
  $('islandFav').classList.toggle('active', favSet.has(s.url));

  document.querySelectorAll('.song-wrap').forEach((w) => {
    const match = w.dataset.url === s.url;
    w.classList.toggle('on', match);
    if (!match) w.querySelector('.song-prog-fill').style.width = '0%';
  });
  pushIslandState(true);
}

function playSong(list, idx) {
  const s = list[idx];
  if (!s) return;
  currentAlbumSongs = list;
  currentSongIdx = idx;
  hasStartedPlayback = true;

  au.src = s.url;
  const master = (Number($('setVolume').value || 70) / 100);
  au.volume = master * (Number($('barVol').value || 80) / 100);
  au.play().catch(() => {});

  loadSongMetadataUI(s);
  showIslandExpanded();
}

function loadSongPaused(list, idx) {
  const s = list[idx];
  if (!s) return;
  currentAlbumSongs = list;
  currentSongIdx = idx;
  hasStartedPlayback = true;

  au.pause();
  au.src = s.url;
  au.currentTime = 0;
  const master = (Number($('setVolume').value || 70) / 100);
  au.volume = master * (Number($('barVol').value || 80) / 100);
  au.load();

  loadSongMetadataUI(s);
  syncPlayIcons();
  syncProgress();
}

/* Drag-and-drop music files into the Music tab */
const AUDIO_EXT_RE = /\.(mp3|wav|ogg|m4a|flac)$/i;
let dragDepth = 0;
function hasDraggedFiles(e) {
  return Array.from(e.dataTransfer?.types || []).includes('Files');
}
window.addEventListener('dragenter', (e) => {
  if (activeTab !== 'music' || !hasDraggedFiles(e)) return;
  e.preventDefault();
  dragDepth += 1;
  $('view-music')?.classList.add('drag-over');
});
window.addEventListener('dragover', (e) => {
  if (activeTab !== 'music' || !hasDraggedFiles(e)) return;
  e.preventDefault();
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
  $('view-music')?.classList.add('drag-over');
});
window.addEventListener('dragleave', (e) => {
  if (activeTab !== 'music') return;
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) $('view-music')?.classList.remove('drag-over');
});
window.addEventListener('drop', async (e) => {
  if (activeTab !== 'music' || !hasDraggedFiles(e)) return;
  e.preventDefault();
  dragDepth = 0;
  $('view-music')?.classList.remove('drag-over');

  const files = Array.from(e.dataTransfer?.files || []).filter((f) => AUDIO_EXT_RE.test(f.name));
  if (!files.length) {
    toast(t('musicUnsupported'));
    return;
  }

  let addedCount = 0;
  let lastSong = null;
  let latestSongs = null;
  let latestFolder = musicFolder;

  for (const file of files) {
    try {
      const res = await fetch(`/api/music/upload?name=${encodeURIComponent(file.name)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/octet-stream' },
        body: file,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `Upload failed (${res.status})`);
      addedCount += 1;
      if (data.song) lastSong = data.song;
      if (Array.isArray(data.songs)) latestSongs = data.songs;
      if (data.folder) latestFolder = data.folder;
    } catch (err) {
      toast(err.message || `Không thêm được ${file.name}`);
    }
  }

  if (addedCount > 0 && latestSongs) {
    musicFolder = latestFolder;
    if (appState?.preferences) appState.preferences.musicFolder = latestFolder;
    renderSettings();
    allSongs = latestSongs;
    renderAlbums(latestSongs, true);

    if (lastSong) {
      let targetList = currentAlbumSongs;
      let idx = targetList.findIndex((s) => s.token === lastSong.token || s.url === lastSong.url);
      if (idx < 0) {
        currentAlbumKey = '__ALL__';
        renderAlbums(latestSongs, true);
        targetList = currentAlbumSongs;
        idx = targetList.findIndex((s) => s.token === lastSong.token || s.url === lastSong.url);
      }
      if (idx >= 0) loadSongPaused(targetList, idx);
    }

    if (addedCount === 1 && lastSong) {
      toast(`${t('musicAddedOne')} ${lastSong.name}`);
    } else if (lastSong) {
      toast(`${t('musicAddedMany').replace('{n}', String(addedCount))} ${lastSong.name}`);
    }
  }
});

function stepSong(delta) {
  const list = currentAlbumSongs.length ? currentAlbumSongs : allSongs;
  if (!list.length) return;
  let nextIdx = 0;
  if (shuffleOn && list.length > 1) {
    nextIdx = (Math.max(0, currentSongIdx) + 1 + Math.floor(Math.random() * (list.length - 1))) % list.length;
  } else {
    nextIdx = (currentSongIdx + delta + list.length) % list.length;
  }
  playSong(list, nextIdx);
}

function togglePlayPause() {
  if (!au.getAttribute('src')) {
    if (currentAlbumSongs.length) playSong(currentAlbumSongs, 0);
    return;
  }
  if (au.paused) {
    au.play().catch(() => {});
    clearTimeout(islandHideTimer);
    if (hasStartedPlayback) island.classList.remove('hidden');
    scheduleIslandCollapse();
  } else {
    au.pause();
    scheduleIslandHide();
  }
}

$('musicBigPlay').onclick = togglePlayPause;
$('barPlay').onclick = togglePlayPause;
$('islandPlay').onclick = (e) => { e.stopPropagation(); togglePlayPause(); };
$('barPrev').onclick = () => stepSong(-1);
$('barNext').onclick = () => stepSong(1);
$('islandPrev').onclick = (e) => { e.stopPropagation(); stepSong(-1); };
$('islandNext').onclick = (e) => { e.stopPropagation(); stepSong(1); };
$('musicShuffle').onclick = () => {
  shuffleOn = !shuffleOn;
  $('musicShuffle').classList.toggle('on', shuffleOn);
  $('islandShuffle').classList.toggle('active', shuffleOn);
};
$('islandShuffle').onclick = (e) => {
  e.stopPropagation();
  shuffleOn = !shuffleOn;
  $('musicShuffle').classList.toggle('on', shuffleOn);
  $('islandShuffle').classList.toggle('active', shuffleOn);
};
$('islandFav').onclick = (e) => {
  e.stopPropagation();
  const url = au.getAttribute('src');
  if (!url) return;
  if (favSet.has(url)) favSet.delete(url);
  else favSet.add(url);
  $('islandFav').classList.toggle('active', favSet.has(url));
  pushIslandState(false);
};

/* Detached native Win32 Dynamic Island 2-way sync */
let islandDetached = false;
let lastSentCoverUrl = null;
let currentSongObj = null;

function setIslandDetachedUI(detached) {
  islandDetached = Boolean(detached);
  island.classList.toggle('detached', islandDetached);
  if (!islandDetached && hasStartedPlayback) {
    island.classList.remove('hidden');
  }
}

async function toggleIslandDetach(detached) {
  try {
    const res = await apiFetch('/api/island/detach', { detached: Boolean(detached) });
    setIslandDetachedUI(Boolean(res.detached));
    await pushIslandState(true);
  } catch (e) {
    toast(e.message || 'Không tách được Dynamic Island.');
  }
}

$('islandDetach')?.addEventListener('click', (e) => {
  e.stopPropagation();
  toggleIslandDetach(true);
});

function handleIslandCommand(cmd) {
  if (!cmd || !cmd.type) return;
  if (cmd.type === 'play_pause') togglePlayPause();
  else if (cmd.type === 'prev') stepSong(-1);
  else if (cmd.type === 'next') stepSong(1);
  else if (cmd.type === 'shuffle') {
    shuffleOn = !shuffleOn;
    $('musicShuffle').classList.toggle('on', shuffleOn);
    $('islandShuffle').classList.toggle('active', shuffleOn);
  } else if (cmd.type === 'favorite') {
    const url = au.getAttribute('src');
    if (url) {
      if (favSet.has(url)) favSet.delete(url);
      else favSet.add(url);
      $('islandFav').classList.toggle('active', favSet.has(url));
    }
  } else if (cmd.type === 'seek') {
    if (au.duration && Number.isFinite(cmd.fraction)) {
      au.currentTime = Math.max(0, Math.min(1, Number(cmd.fraction))) * au.duration;
      syncProgress();
    }
  } else if (cmd.type === 'volume') {
    syncVolumeUI(cmd.value);
  }
}

let islandSyncInFlight = false;
async function pushIslandState(includeCover = false) {
  if (islandSyncInFlight) return;
  islandSyncInFlight = true;
  try {
    const url = au.getAttribute('src') || '';
    const payload = {
      url,
      title: currentSongObj?.name || $('islandTitle').textContent || '',
      artist: currentSongObj?.artist || $('islandArtist').textContent || '',
      playing: !au.paused && Boolean(url),
      currentTime: au.currentTime || 0,
      duration: Number.isFinite(au.duration) ? au.duration : 0,
      volume: Number($('barVol').value || 80),
      shuffle: Boolean(shuffleOn),
      favorite: Boolean(url && favSet.has(url)),
    };
    if (includeCover || url !== lastSentCoverUrl) {
      payload.cover = currentSongObj?.cover || '';
      lastSentCoverUrl = url;
    }
    const res = await apiFetch('/api/island/state', payload);
    if (typeof res.detached === 'boolean' && res.detached !== islandDetached) {
      setIslandDetachedUI(res.detached);
    }
    if (Array.isArray(res.cmds) && res.cmds.length) {
      res.cmds.forEach(handleIslandCommand);
    }
  } catch (_) {
  } finally {
    islandSyncInFlight = false;
  }
}

setInterval(() => {
  if (islandDetached || (!au.paused && au.getAttribute('src'))) {
    pushIslandState(false);
  }
}, 65);

function syncVolumeUI(val) {
  const v = Math.max(0, Math.min(100, Number(val)));
  $('barVol').value = v;
  $('islandVol').value = v;
  $('islandVolPct').textContent = `${v}%`;
  paintRange($('barVol'));
  paintRange($('islandVol'));
  const master = Number($('setVolume').value || 70) / 100;
  au.volume = master * (v / 100);
}
$('barVol').oninput = (e) => syncVolumeUI(e.target.value);
$('islandVol').oninput = (e) => syncVolumeUI(e.target.value);
syncVolumeUI(80);

function fmtMmss(sec) {
  if (!sec || !Number.isFinite(sec)) return '0:00';
  const s = Math.floor(sec);
  return `${Math.floor(s / 60)}:${pad2(s % 60)}`;
}

function syncPlayIcons() {
  const paused = au.paused;
  const html = paused ? I.play : I.pause;
  $('musicBigPlay').innerHTML = html;
  $('barPlay').innerHTML = html;
  $('islandPlay').innerHTML = html;
  $('islandDisc').classList.toggle('paused', paused);
  document.querySelector('.eq')?.classList.toggle('paused', paused);
}

function syncProgress() {
  const cur = au.currentTime || 0;
  const dur = au.duration || 0;
  const pct = dur > 0 ? (cur / dur) * 100 : 0;

  $('barCur').textContent = fmtMmss(cur);
  $('barDur').textContent = fmtMmss(dur);
  $('islandCur').textContent = fmtMmss(cur);
  $('islandDur').textContent = fmtMmss(dur);
  $('barSeek').value = pct;
  $('islandSeek').value = pct;
  paintRange($('barSeek'));
  paintRange($('islandSeek'));

  $('islandMiniProg').style.width = `${pct}%`;
  const activeFill = document.querySelector('.song-wrap.on .song-prog-fill');
  if (activeFill) activeFill.style.width = `${pct}%`;
}

au.onplay = () => { syncPlayIcons(); clearTimeout(islandHideTimer); scheduleIslandCollapse(); };
au.onpause = () => { syncPlayIcons(); scheduleIslandHide(); };
au.onended = () => stepSong(1);
au.ontimeupdate = syncProgress;
au.onloadedmetadata = syncProgress;

$('barSeek').oninput = (e) => {
  if (au.duration) au.currentTime = (Number(e.target.value) / 100) * au.duration;
  paintRange(e.target);
};
$('islandSeek').oninput = (e) => {
  if (au.duration) au.currentTime = (Number(e.target.value) / 100) * au.duration;
  paintRange(e.target);
};
syncPlayIcons();

/* ============================================================================
 * 8. POLLING LOOP (Syncs with authoritative Python timer)
 * ========================================================================== */
function applyState(state) {
  appState = state;
  renderSession();
  renderSettings();
  if (activeTab === 'history') renderHistory(state.history);

  const compAt = state?.session?.lastCompletedAt || 0;
  if (compAt > lastCompletedSeen && lastCompletedSeen !== 0) {
    playChime();
    toast(t('completedToast'));
  }
  lastCompletedSeen = compAt;

  if (!musicFolder && state?.preferences?.musicFolder) {
    loadMusicFolder(state.preferences.musicFolder);
  }
}

async function poll() {
  try {
    const s = await apiFetch('/api/state');
    applyState(s);
  } catch (_) {}
}

window.addEventListener('DOMContentLoaded', () => {
  moveTabIndicator();
  poll();
  pushIslandState(true);
  setInterval(poll, 350);
  window.addEventListener('pywebviewready', async () => {
    pyApi('set_current_tab', activeTab);
    const maxed = await pyApi('is_maximized');
    if (typeof maxed === 'boolean') updateMaxIcon(maxed);
  });
});
