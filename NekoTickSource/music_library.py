"""Local music library scanner, metadata reader, and download-link helper.

NOTE FOR USER: Replace the placeholder URLs & names below with your preferred
music download websites.
"""
import base64
import hashlib
import mimetypes
import os
import threading
import webbrowser
from pathlib import Path

# ==============================================================================
# TÙY CHỈNH 2 NÚT "TẢI NHẠC TẠI ĐÂY" (xanh lá = 1, đỏ = 2)
# Thay thế tên hiển thị và đường dẫn URL bên dưới theo ý bạn:
# ==============================================================================
MUSIC_DOWNLOAD_LINKS = {
    1: {
        'label': 'Spotify',
        'url': 'https://spotisaver.net',  # <-- Thay URL nút xanh lá tại đây
    },
    2: {
        'label': 'Youtube',
        'url': 'https://app.ytsave.to',  # <-- Thay URL nút đỏ tại đây
    },
}

AUDIO_EXTENSIONS = {'.mp3', '.wav', '.ogg', '.m4a', '.flac'}

try:
    import mutagen
    from mutagen.id3 import APIC
    HAS_MUTAGEN = True
except ImportError:
    HAS_MUTAGEN = False


def default_music_folder():
    """Return the user's default Windows Music folder if available."""
    music = Path.home() / 'Music'
    if music.is_dir():
        return str(music)
    return ''


def open_folder_in_explorer(folder_path):
    """Open folder_path in the OS file explorer (Windows Explorer)."""
    target = Path(folder_path) if folder_path else (Path.home() / 'Music')
    if not target.exists():
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError:
            return False
    if not target.is_dir():
        return False
    try:
        if os.name == 'nt':
            os.startfile(str(target))
        else:
            webbrowser.open(target.as_uri())
        return True
    except OSError:
        return False


def _sanitize_filename(name):
    raw = Path(str(name or '')).name.strip()
    if not raw:
        return ''
    # Remove Windows forbidden characters
    forbidden = '<>:"/\\|?*'
    cleaned = ''.join('_' if ch in forbidden else ch for ch in raw).strip(' .')
    return cleaned


def _unique_dest_path(folder, filename):
    candidate = folder / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    idx = 1
    while True:
        alt = folder / f'{stem} ({idx}){suffix}'
        if not alt.exists():
            return alt
        idx += 1


def open_download_link(index):
    """Open configured music download link 1 or 2 in the default browser."""
    entry = MUSIC_DOWNLOAD_LINKS.get(int(index))
    if not entry:
        return False
    url = (entry.get('url') or '').strip()
    if url.startswith(('http://', 'https://')):
        webbrowser.open(url)
        return True
    return False


def format_duration(seconds):
    if not seconds or seconds <= 0:
        return ''
    total = int(round(seconds))
    mins, secs = divmod(total, 60)
    return f'{mins}:{secs:02d}'


def _extract_cover_data_uri(audio_path):
    """Extract embedded cover art as a data: URI from an audio file."""
    if not HAS_MUTAGEN:
        return ''
    try:
        mf = mutagen.File(str(audio_path))
        if mf is None:
            return ''
        # ID3 (MP3 / some WAV)
        tags = getattr(mf, 'tags', None)
        if tags is not None:
            # MP3 APIC frames
            if hasattr(tags, 'values'):
                for val in tags.values():
                    if isinstance(val, APIC) and getattr(val, 'data', None):
                        mime = val.mime or 'image/jpeg'
                        b64 = base64.b64encode(val.data).decode('ascii')
                        return f'data:{mime};base64,{b64}'
            # MP4 / M4A covr atom
            covr = tags.get('covr') if hasattr(tags, 'get') else None
            if covr:
                raw = bytes(covr[0])
                mime = 'image/png' if raw[:8] == b'\x89PNG\r\n\x1a\n' else 'image/jpeg'
                b64 = base64.b64encode(raw).decode('ascii')
                return f'data:{mime};base64,{b64}'
        # FLAC pictures
        pics = getattr(mf, 'pictures', None)
        if pics:
            pic = pics[0]
            mime = pic.mime or 'image/jpeg'
            b64 = base64.b64encode(pic.data).decode('ascii')
            return f'data:{mime};base64,{b64}'
    except Exception:
        return ''
    return ''


def _read_metadata(audio_path):
    """Read title, artist, and duration (seconds) using mutagen when available."""
    title = audio_path.stem
    artist = ''
    duration = 0.0
    if not HAS_MUTAGEN:
        return title, artist, duration
    try:
        mf = mutagen.File(str(audio_path), easy=True)
        if mf is not None:
            if getattr(mf, 'info', None) and getattr(mf.info, 'length', None):
                duration = float(mf.info.length)
            tags = getattr(mf, 'tags', None)
            if tags:
                t = tags.get('title')
                if t and str(t[0]).strip():
                    title = str(t[0]).strip()
                a = tags.get('artist')
                if a and str(a[0]).strip():
                    artist = str(a[0]).strip()
    except Exception:
        pass
    return title, artist, duration


def _make_token(path_str):
    return hashlib.sha1(path_str.encode('utf-8')).hexdigest()[:24]


class MusicLibrary:
    """Scans a local music directory and maps tokens to file paths for streaming."""

    def __init__(self):
        self._lock = threading.Lock()
        self._tokens = {}  # token -> Path
        self._cover_cache = {}  # str(path) -> data URI

    def resolve_token(self, token):
        with self._lock:
            p = self._tokens.get(token)
        if p and p.is_file():
            return p
        return None

    def scan(self, folder_path):
        """Scan folder_path recursively.

        - Files directly in folder_path belong to album "Music".
        - Files in subfolders belong to the album named after their folder.
        - Cover art is read from the first song in each album (mutagen).
        """
        if not folder_path:
            return []
        root = Path(folder_path)
        if not root.is_dir():
            return []

        files = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort(key=str.casefold)
            for fname in sorted(filenames, key=str.casefold):
                p = Path(dirpath) / fname
                if p.suffix.lower() in AUDIO_EXTENSIONS:
                    files.append(p)

        album_covers = {}
        songs = []
        new_tokens = {}

        for p in files:
            try:
                rel = p.relative_to(root)
            except ValueError:
                continue
            album = 'Music' if len(rel.parts) == 1 else p.parent.name
            title, artist, duration = _read_metadata(p)
            token = _make_token(str(p.resolve()))
            new_tokens[token] = p.resolve()

            key = str(p.resolve())
            if key not in self._cover_cache:
                self._cover_cache[key] = _extract_cover_data_uri(p)
            cover = self._cover_cache[key]

            if album not in album_covers:
                album_covers[album] = cover
            info = format_duration(duration)
            if not info:
                try:
                    info = f'{p.stat().st_size / 1048576:.1f} MB'
                except OSError:
                    info = ''

            songs.append({
                'name': title,
                'artist': artist or 'Nhạc trên máy',
                'album': album,
                'duration': duration,
                'info': info,
                'cover': cover,
                'token': token,
                'url': f'/api/music/file?token={token}',
            })

        with self._lock:
            self._tokens.update(new_tokens)

        return songs


def guess_audio_mime(path):
    ext = Path(path).suffix.lower()
    mapping = {
        '.mp3': 'audio/mpeg',
        '.wav': 'audio/wav',
        '.ogg': 'audio/ogg',
        '.m4a': 'audio/mp4',
        '.flac': 'audio/flac',
    }
    return mapping.get(ext) or mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
