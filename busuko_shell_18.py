"""busuko shell 18 - music player with visualizer and playlists"""

import sys
import traceback


def _fatal_startup_error(title, message):
    try:
        import tkinter as _tk
        from tkinter import messagebox as _messagebox
        _root = _tk.Tk()
        _root.withdraw()
        _messagebox.showerror(title, message)
        _root.destroy()
    except Exception:
        print(f"\n{title}\n{'-' * len(title)}\n{message}\n")
    try:
        input("\nPress Enter to close this window...")
    except Exception:
        pass
    sys.exit(1)


try:
    import hashlib
    import hmac
    import io
    import json
    import os
    import random
    import re
    import subprocess
    import threading
    import time
    import urllib.request
    import uuid
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
except Exception as e:
    _fatal_startup_error(
        "Missing tkinter",
        "Python's built-in GUI toolkit (tkinter) is not available.\n\n"
        "Windows/Mac: reinstall Python from python.org (tkinter is "
        "included by default; make sure you didn't uncheck it).\n\n"
        "Linux: run   sudo apt install python3-tk\n\n"
        f"Details: {e}"
    )

try:
    import numpy as np
except Exception as e:
    _fatal_startup_error(
        "Missing dependency: numpy",
        "Open a terminal / command prompt in this folder and run:\n\n"
        "    pip install numpy\n\n"
        f"Details: {e}"
    )

try:
    import pygame
except Exception as e:
    _fatal_startup_error(
        "Missing dependency: pygame",
        "Open a terminal / command prompt in this folder and run:\n\n"
        "    pip install pygame\n\n"
        f"Details: {e}"
    )

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

try:
    from pypresence import Presence
    PYPRESENCE_AVAILABLE = True
except ImportError:
    PYPRESENCE_AVAILABLE = False

try:
    from pypresence import ActivityType
except Exception:
    ActivityType = None

try:
    from PIL import Image, ImageTk, ImageEnhance, ImageDraw, ImageFont, ImageFilter
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import mutagen
    MUTAGEN_AVAILABLE = True
except ImportError:
    MUTAGEN_AVAILABLE = False


APP_NAME = "busuko shell 18"
APP_SLUG = "busuko_shell_18"
_LEGACY_DATA_DIR = os.path.join(os.path.expanduser("~"), ".song_visualizer")
APP_DATA_DIR = os.path.join(os.path.expanduser("~"), "." + APP_SLUG)


def _migrate_legacy_data():
    if os.path.isdir(APP_DATA_DIR) or not os.path.isdir(_LEGACY_DATA_DIR):
        return
    try:
        import shutil
        shutil.copytree(_LEGACY_DATA_DIR, APP_DATA_DIR)
    except Exception as e:
        print("Could not migrate old data:", e)


_migrate_legacy_data()
os.makedirs(APP_DATA_DIR, exist_ok=True)


DISCORD_CLIENT_ID = "1554617596198912111"
DISCORD_ICON_KEY = "crab2"


IMAGE_URL_CACHE_FILE = os.path.join(APP_DATA_DIR, "image_urls.json")


def _clip(text, limit=128):
    text = (text or "").strip()
    if len(text) < 2:
        text = text + "  "
    return text[:limit]


def read_song_tags(path):
    if not MUTAGEN_AVAILABLE:
        return None, None, None
    try:
        tags = mutagen.File(path, easy=True)
        if tags:
            def first(k):
                v = tags.get(k)
                return v[0] if v else None
            return first("title"), first("artist"), first("album")
    except Exception:
        pass
    return None, None, None


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")


IMAGE_FOLDER_FILE = os.path.join(APP_DATA_DIR, "image_folder.txt")
_INDEX_CACHE = {"time": 0.0, "map": {}}


def get_custom_image_folder():
    try:
        with open(IMAGE_FOLDER_FILE, encoding="utf-8") as f:
            d = f.read().strip()
        return d if d and os.path.isdir(d) else None
    except Exception:
        return None


def set_custom_image_folder(d):
    with open(IMAGE_FOLDER_FILE, "w", encoding="utf-8") as f:
        f.write(d or "")
    _INDEX_CACHE["time"] = 0.0


def song_images_dir():
    d = os.path.join(get_exe_dir(), "song_images")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def _norm_name(text):
    return re.sub(r"[\W_]+", "", (text or "").lower())


def _image_index():
    if time.time() - _INDEX_CACHE["time"] < 10:
        return _INDEX_CACHE["map"]
    mapping = {}
    truncated = {}
    roots = []
    shipped = _bundled_folder("music images")
    if shipped:
        roots.append(shipped)
    roots.append(song_images_dir())
    custom = get_custom_image_folder()
    if custom:
        roots.append(custom)
    for root in roots:
        exact, stripped = {}, {}
        base = root.rstrip("\\/").count(os.sep)
        try:
            for dirpath, dirnames, filenames in os.walk(root):
                if dirpath.rstrip("\\/").count(os.sep) - base >= 2:
                    dirnames[:] = []
                for f in filenames:
                    stem, ext = os.path.splitext(f)
                    if ext.lower() not in IMAGE_EXTS:
                        continue
                    full = os.path.join(dirpath, f)
                    key = _norm_name(stem)
                    if not key:
                        continue
                    exact[key] = full
                    if key.endswith("pic") and len(key) > 3:
                        short = key[:-3]
                        stripped[short] = full
                        cut = stem.rstrip()
                        if cut[-3:].lower() == "pic":
                            cut = cut[:-3].rstrip()
                        if cut.endswith("...") or cut.endswith("\u2026"):
                            truncated[short] = full
        except Exception:
            pass
        mapping.update(stripped)
        mapping.update(exact)
    _INDEX_CACHE["map"] = mapping
    _INDEX_CACHE["truncated"] = truncated
    _INDEX_CACHE["time"] = time.time()
    return mapping


def find_song_image(entry):
    path = entry.get("path", "")
    names = {_norm_name(os.path.splitext(os.path.basename(path))[0])}
    tag_title = read_song_tags(path)[0]
    if tag_title:
        names.add(_norm_name(tag_title))
    names.discard("")
    if not names:
        return None
    index = _image_index()
    for n in names:
        if n in index:
            return index[n]
    for short, full in _INDEX_CACHE.get("truncated", {}).items():
        if len(short) >= 8 and any(n.startswith(short) for n in names):
            return full
    try:
        for f in os.listdir(os.path.dirname(path)):
            stem, ext = os.path.splitext(f)
            if ext.lower() in IMAGE_EXTS and _norm_name(stem) in names:
                return os.path.join(os.path.dirname(path), f)
    except Exception:
        pass
    return None


def find_default_image():
    return _image_index().get("default")


def read_embedded_cover(path):
    if not MUTAGEN_AVAILABLE:
        return None
    try:
        f = mutagen.File(path)
        if f is None:
            return None
        tags = f.tags
        if tags is not None:
            for key in list(tags.keys()):
                if str(key).startswith("APIC"):
                    return tags[key].data
            if "covr" in tags and tags["covr"]:
                return bytes(tags["covr"][0])
        pics = getattr(f, "pictures", None)
        if pics:
            return pics[0].data
    except Exception:
        pass
    return None


def _to_square_jpeg(raw):
    if not PIL_AVAILABLE:
        return raw
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        w, h = img.size
        side = min(w, h)
        img = img.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
        img = img.resize((512, 512), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, "JPEG", quality=90)
        return out.getvalue()
    except Exception:
        return raw


def _multipart(fields, file_field, filename, file_bytes):
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
             f"filename=\"{filename}\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    body += file_bytes + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


def _post_file(url, fields, file_field, jpeg, filename="cover.jpg"):
    body, ctype = _multipart(fields, file_field, filename, jpeg)
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": ctype, "User-Agent": APP_SLUG + "/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "ignore").strip()


def _parse_plain_url(text):
    return text if text.startswith("http") else None


def _parse_freeimage(text):
    return json.loads(text)["image"]["url"]


def _parse_tmpfiles(text):
    u = json.loads(text)["data"]["url"]
    return u.replace("tmpfiles.org/", "tmpfiles.org/dl/", 1) if "/dl/" not in u else u


def _parse_uguu(text):
    return json.loads(text)["files"][0]["url"]


UPLOAD_HOSTS = [
    ("freeimage.host", "https://freeimage.host/api/1/upload",
     {"key": "6d207e02198a847aa98d0a2a901485a5", "action": "upload", "format": "json"},
     "source", _parse_freeimage),
    ("0x0.st", "https://0x0.st", {}, "file", _parse_plain_url),
    ("uguu.se", "https://uguu.se/upload", {"output": "json"}, "files[]", _parse_uguu),
    ("tmpfiles.org", "https://tmpfiles.org/api/v1/upload", {}, "file", _parse_tmpfiles),
    ("catbox.moe", "https://catbox.moe/user/api.php", {"reqtype": "fileupload"},
     "fileToUpload", _parse_plain_url),
]


def upload_image(raw):
    jpeg = _to_square_jpeg(raw)
    for name, url, fields, file_field, parse in UPLOAD_HOSTS:
        try:
            link = parse(_post_file(url, fields, file_field, jpeg))
            if link and link.startswith("http"):
                print(f"Image uploaded to {name}: {link}")
                return link
        except Exception as e:
            print(f"Image upload to {name} failed:", e)
    return None


class DiscordPresence:

    def __init__(self, client_id):
        self.client_id = client_id
        self.rpc = None
        self.connected = False
        self._lock = threading.Lock()
        self._state = None
        self._state_time = 0.0
        self._inflight = set()
        self._failed = {}
        self._url_cache = {}
        try:
            with open(IMAGE_URL_CACHE_FILE) as f:
                self._url_cache = json.load(f)
        except Exception:
            pass
        stale = [k for k, v in self._url_cache.items() if isinstance(v, str) and "catbox.moe" in v]
        for k in stale:
            del self._url_cache[k]
        if stale:
            self._save_cache()
        if PYPRESENCE_AVAILABLE:
            threading.Thread(target=self._connect, daemon=True).start()

    def _connect(self):
        try:
            self.rpc = Presence(self.client_id)
            self.rpc.connect()
            self.connected = True
            self._repush()
        except Exception as e:
            print("Discord RPC: could not connect (is Discord running?):", e)
            self.connected = False

    def _save_cache(self):
        try:
            with open(IMAGE_URL_CACHE_FILE, "w") as f:
                json.dump(self._url_cache, f)
        except Exception:
            pass

    def _file_image(self, img):
        try:
            stamp = int(os.path.getmtime(img))
        except Exception:
            return None, None, None
        bundle = get_bundle_dir()
        if os.path.abspath(img).startswith(os.path.abspath(bundle) + os.sep):
            try:
                size = os.path.getsize(img)
            except Exception:
                size = 0
            key = hashlib.sha1(f"bundled:{os.path.basename(img)}:{size}".encode()).hexdigest()
        else:
            key = hashlib.sha1(f"file:{img}:{stamp}".encode()).hexdigest()
        if self._url_cache.get(key):
            return self._url_cache[key], None, None

        def loader():
            with open(img, "rb") as f:
                return f.read()
        return None, key, loader

    def _resolve_image(self, entry):
        img = (entry.get("image") or "").strip()
        if not img:
            img = find_song_image(entry) or ""
        if img.lower().startswith("http"):
            return img, None, None
        if img and os.path.exists(img):
            return self._file_image(img)

        path = entry.get("path")
        if path:
            key = hashlib.sha1(("cover:" + path).encode()).hexdigest()
            cached = self._url_cache.get(key)
            if cached:
                return cached, None, None
            if cached is None:
                raw = read_embedded_cover(path)
                if raw:
                    return None, key, (lambda raw=raw: raw)
                self._url_cache[key] = ""
        album_cover = entry.get("album_cover")
        if album_cover and os.path.isfile(album_cover):
            return self._file_image(album_cover)
        default = find_default_image()
        if default:
            return self._file_image(default)
        return None, None, None

    def _maybe_upload(self, entry, key, loader):
        if not (key and loader) or key in self._inflight:
            return
        if time.time() - self._failed.get(key, 0) < 60:
            return
        self._inflight.add(key)
        threading.Thread(target=self._upload_then_refresh,
                         args=(entry, key, loader), daemon=True).start()

    def _upload_then_refresh(self, entry, key, loader):
        try:
            try:
                raw = loader()
            except Exception:
                raw = None
            url = upload_image(raw) if raw else None
            if url:
                self._url_cache[key] = url
                self._save_cache()
                st = self._state
                if entry is not None and st and st[0] is entry:
                    self._repush()
            else:
                self._failed[key] = time.time()
        finally:
            self._inflight.discard(key)

    def prefetch(self, entry):
        try:
            _url, key, loader = self._resolve_image(entry)
            self._maybe_upload(None, key, loader)
        except Exception:
            pass

    def _repush(self):
        st = self._state
        if not st:
            return
        entry, paused, position, duration = st
        if not paused:
            position += time.time() - self._state_time
        self._push(entry, paused, position, duration)

    def _push(self, entry, paused, position, duration):
        self._state = (entry, paused, position, duration)
        self._state_time = time.time()
        if not self.connected or not self.rpc:
            return
        path = entry.get("path", "")
        tag_title, tag_artist, tag_album = read_song_tags(path)
        title = tag_title or os.path.splitext(entry.get("name") or os.path.basename(path))[0]
        artist = entry.get("artist") or tag_artist
        state_line = f"by {artist}" if artist else APP_NAME
        if paused:
            state_line = "Paused" + (f" · {artist}" if artist else "")

        url, key, loader = self._resolve_image(entry)
        self._maybe_upload(entry, key, loader)

        kwargs = dict(
            details=_clip(title),
            state=_clip(state_line),
            large_image=url or DISCORD_ICON_KEY,
            large_text=_clip(tag_album) if tag_album else None,
            small_image=DISCORD_ICON_KEY,
            small_text=APP_NAME,
        )
        if not paused:
            now = time.time()
            kwargs["start"] = int(now - position)
            if duration:
                kwargs["end"] = int(now - position + duration)
        if ActivityType is not None:
            kwargs["activity_type"] = ActivityType.LISTENING

        with self._lock:
            try:
                self.rpc.update(**kwargs)
            except TypeError:
                kwargs.pop("activity_type", None)
                try:
                    self.rpc.update(**kwargs)
                except Exception as e:
                    print("Discord RPC: update failed:", e)
            except Exception as e:
                print("Discord RPC: update failed:", e)

    def set_playing(self, entry, position=0.0, duration=0.0):
        self._push(entry, False, position, duration)

    def set_paused(self, entry, position=0.0, duration=0.0):
        self._push(entry, True, position, duration)

    def refresh(self):
        self._repush()

    def set_idle(self):
        self._state = None
        if not self.connected or not self.rpc:
            return
        with self._lock:
            try:
                self.rpc.update(
                    details="Browsing playlist",
                    state="Using " + APP_NAME,
                    large_image=DISCORD_ICON_KEY,
                    large_text=APP_NAME,
                )
            except Exception as e:
                print("Discord RPC: update failed:", e)

    def close(self):
        if self.connected and self.rpc:
            try:
                self.rpc.close()
            except Exception:
                pass


SESSION_FILE = os.path.join(APP_DATA_DIR, "session.json")


def get_exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_bundle_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _bundled_folder(name):
    for base in (get_bundle_dir(), get_exe_dir()):
        d = os.path.join(base, name)
        if os.path.isdir(d):
            return d
    return None


DEFAULT_SONG_EXTS = (".mp3", ".wav", ".ogg", ".flac", ".m4a")


def default_song_paths():
    d = _bundled_folder("Default songs")
    if not d:
        return []
    try:
        return sorted(
            (os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(DEFAULT_SONG_EXTS)),
            key=lambda p: os.path.basename(p).lower(),
        )
    except Exception:
        return []


BACKGROUND_PATH = os.path.join(get_exe_dir(), "background.png")

THEME_BACKGROUND_FILES = {
    "Emerald Night": "background_emerald.png",
    "Sunset Purple": "background_sunset.png",
    "Winter Wonderland": "background_winter.png",
}

SUNSET_THEME_NAME = "Sunset Purple"
SUNSET_BUTTON_TINT = (164, 69, 214, 130)
SUNSET_PANEL_TINT = (28, 16, 48, 150)


def get_background_path_for_theme(theme_name):
    if theme_name == "Noir":
        return ""
    filename = THEME_BACKGROUND_FILES.get(theme_name)
    if filename:
        path = os.path.join(get_exe_dir(), filename)
        if os.path.exists(path):
            return path
    return BACKGROUND_PATH


THEMES = {
    "Classic Red": {
        "BG": "#000000", "PANEL": "#050508",
        "RED": "#c81414", "RED_BRIGHT": "#ff2b2b",
        "RING_BLUE": "#3f5f9e", "STAR_WHITE": "#dfe6ff",
        "TEXT": "#e8e8e8",
    },
    "Icy Blue": {
        "BG": "#03101c", "PANEL": "#0a2338",
        "RED": "#2ea7e0", "RED_BRIGHT": "#8be9ff",
        "RING_BLUE": "#4fd3ff", "STAR_WHITE": "#eaffff",
        "TEXT": "#d8f4ff",
    },
    "Emerald Night": {
        "BG": "#020f0a", "PANEL": "#062017",
        "RED": "#1fae6c", "RED_BRIGHT": "#4dffb0",
        "RING_BLUE": "#2f8f6e", "STAR_WHITE": "#e4fff2",
        "TEXT": "#dcf7ea",
    },
    "Neon Purple": {
        "BG": "#0a0724", "PANEL": "#120d3d",
        "RED": "#7c3aed", "RED_BRIGHT": "#c084fc",
        "RING_BLUE": "#5140d6", "STAR_WHITE": "#f3e8ff",
        "TEXT": "#e9ddff",
    },
    "Sunset Purple": {
        "BG": "#0c0714", "PANEL": "#1c1030",
        "RED": "#a445d6", "RED_BRIGHT": "#ff8ad1",
        "RING_BLUE": "#6f4fbf", "STAR_WHITE": "#f6e6ff",
        "TEXT": "#f1e6ff",
    },
    "Noir": {
        "BG": "#000000", "PANEL": "#050505",
        "RED": "#ffffff", "RED_BRIGHT": "#ffffff",
        "RING_BLUE": "#ffffff", "STAR_WHITE": "#ffffff",
        "TEXT": "#ffffff", "ON_RED": "#000000",
    },
    "Winter Wonderland": {
        "BG": "#0a1a2e", "PANEL": "#122840",
        "RED": "#e63946", "RED_BRIGHT": "#ff6b81",
        "RING_BLUE": "#8ecae6", "STAR_WHITE": "#ffffff",
        "TEXT": "#eaf6ff",
    },
}
THEMES = {"Noir": THEMES["Noir"], **{k: v for k, v in THEMES.items() if k != "Noir"}}
DEFAULT_THEME = "Noir"
NOIR_THEME_NAME = "Noir"
NOIR_CHARACTER_FILE = "background_noir.png"

UI_SCALE = 0.8
FONT_SCALE = 0.5 + 0.5 * UI_SCALE


def S(n):
    return max(1, int(round(n * UI_SCALE)))


def find_noir_character():
    for base in (get_bundle_dir(), get_exe_dir()):
        fp = os.path.join(base, NOIR_CHARACTER_FILE)
        if os.path.isfile(fp):
            return fp
    return None
WINTER_THEME_NAME = "Winter Wonderland"

ICE_BG = "#000000"
ICE_PANEL = "#050505"
ICE_ACCENT = "#ffffff"
ICE_BRIGHT = "#ffffff"
ICE_TEXT = "#cfcfcf"


NUM_BARS = 40
FPS = 30
WAVE_HISTORY_LEN = 150


def analyze_audio(path, num_bars=NUM_BARS, fps=FPS):
    if not PYDUB_AVAILABLE:
        return None, 0.0

    audio = AudioSegment.from_file(path)
    audio = audio.set_channels(1)
    sample_rate = audio.frame_rate
    samples = np.array(audio.get_array_of_samples()).astype(np.float32)

    if audio.sample_width == 2:
        samples /= 32768.0
    elif audio.sample_width == 4:
        samples /= 2147483648.0

    duration = len(samples) / sample_rate
    frame_size = max(int(sample_rate / fps), 256)

    frames = []
    freq_bins = np.logspace(np.log10(50), np.log10(sample_rate / 2), num_bars + 1)

    for start in range(0, len(samples), frame_size):
        chunk = samples[start:start + frame_size]
        if len(chunk) < frame_size:
            chunk = np.pad(chunk, (0, frame_size - len(chunk)))

        windowed = chunk * np.hanning(len(chunk))
        spectrum = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(len(windowed), d=1.0 / sample_rate)

        bars = np.zeros(num_bars)
        for i in range(num_bars):
            mask = (freqs >= freq_bins[i]) & (freqs < freq_bins[i + 1])
            if mask.any():
                bars[i] = spectrum[mask].mean()

        frames.append(bars)

    frames = np.array(frames)
    if frames.max() > 0:
        frames = np.log1p(frames)
        frames = frames / frames.max()

    return frames, duration


def blend_hex(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def get_track_length(path):
    if MUTAGEN_AVAILABLE:
        try:
            meta = mutagen.File(path)
            if meta is not None and meta.info is not None and meta.info.length:
                return float(meta.info.length)
        except Exception:
            pass
    try:
        return float(pygame.mixer.Sound(path).get_length())
    except Exception:
        return 0.0


def get_duration_fallback(path):
    try:
        return pygame.mixer.Sound(path).get_length()
    except Exception as e:
        print("Could not determine song duration:", e)
        return 0.0


class _Holder:

    def __init__(self, text=""):
        self.text = text
        self.to = 100

    def config(self, **kw):
        if "text" in kw:
            self.text = kw["text"]
        if "to" in kw:
            self.to = kw["to"]

    configure = config


ALBUM_SKIP_DIRS = {"build", "dist", "default songs", "music images", "song_images", "albums",
                   "__pycache__", ".git", "_internal"}
ALBUM_COVER_HINTS = ("cover", "folder", "album", "front", "art", "icon", "img")
ALBUMS_FOLDER_FILE = os.path.join(APP_DATA_DIR, "albums_folder.txt")


def get_custom_albums_folder():
    try:
        with open(ALBUMS_FOLDER_FILE, encoding="utf-8") as f:
            d = f.read().strip()
        return d if d and os.path.isdir(d) else None
    except Exception:
        return None


def set_custom_albums_folder(d):
    with open(ALBUMS_FOLDER_FILE, "w", encoding="utf-8") as f:
        f.write(d or "")


def _is_song_file(name):
    return name.lower().endswith(DEFAULT_SONG_EXTS)


def _find_album_cover(folder, names):
    others = [n for n in names
              if not _is_song_file(n) and os.path.isfile(os.path.join(folder, n))]
    imgs = sorted((n for n in others if os.path.splitext(n)[1].lower() in IMAGE_EXTS), key=str.lower)
    if not imgs and PIL_AVAILABLE:
        for n in sorted(others, key=str.lower):
            try:
                with Image.open(os.path.join(folder, n)) as im:
                    im.size
                imgs.append(n)
            except Exception:
                pass
    if not imgs:
        return None
    for n in imgs:
        stem = os.path.splitext(n)[0].lower()
        if any(h in stem for h in ALBUM_COVER_HINTS):
            return os.path.join(folder, n)
    return os.path.join(folder, imgs[0])


def album_roots():
    roots, seen = [], set()

    def add(d):
        if d and os.path.isdir(d):
            key = os.path.normcase(os.path.realpath(d))
            if key not in seen:
                seen.add(key)
                roots.append(d)

    for base in (get_bundle_dir(), get_exe_dir()):
        add(os.path.join(base, "Albums"))
    add(get_exe_dir())
    add(get_custom_albums_folder())
    return roots


def scan_albums():
    albums, seen = [], set()

    def consider(folder):
        try:
            names = os.listdir(folder)
        except Exception:
            return
        songs = sorted((os.path.join(folder, n) for n in names if _is_song_file(n)),
                       key=lambda p: os.path.basename(p).lower())
        key = os.path.normcase(os.path.realpath(folder))
        if not songs or key in seen:
            return
        seen.add(key)
        albums.append({"name": os.path.basename(folder.rstrip("\\/")) or folder, "path": folder,
                       "songs": songs, "cover": _find_album_cover(folder, names)})

    for root in album_roots():
        try:
            subs = sorted(os.listdir(root), key=str.lower)
        except Exception:
            continue
        for n in subs:
            d = os.path.join(root, n)
            if os.path.isdir(d) and not n.startswith(".") and n.lower() not in ALBUM_SKIP_DIRS:
                consider(d)
    custom = get_custom_albums_folder()
    if custom:
        consider(custom)
    albums.sort(key=lambda a: a["name"].lower())
    return albums


LYRICS_DIR = os.path.join(APP_DATA_DIR, "lyrics")
LYRICS_CACHE_DIR = os.path.join(APP_DATA_DIR, "lyrics_cache")
LRCLIB_API = "https://lrclib.net/api"
_LRC_STAMP = re.compile(r"\[(\d{1,3}):(\d{2}(?:[.:]\d{1,3})?)\]")
_LRC_TAG = re.compile(r"^\[[A-Za-z#]+:.*\]$")
_BRACKET_JUNK = re.compile(
    r"official|video|audio|lyrics?|youtube|re-?upload|live|visuali[sz]er|full version|"
    r"archived|remaster|\bhq\b|\bhd\b|dir\.", re.I)


def _safe_stem(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r'[\\/:*?"<>|]+', "_", stem).strip() or "song"


def _read_text(fp):
    try:
        raw = open(fp, "rb").read()
    except Exception:
        return None
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return None


def parse_lyrics(text):
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    synced, plain = [], []
    for raw in text.split("\n"):
        stamps = _LRC_STAMP.findall(raw)
        if stamps:
            body = _LRC_STAMP.sub("", raw).strip()
            for mm, ss in stamps:
                synced.append((int(mm) * 60 + float(ss.replace(":", ".")), body))
        elif not _LRC_TAG.match(raw.strip()):
            plain.append((None, raw.strip()))
    if synced:
        synced.sort(key=lambda x: x[0])
        return synced, True
    out = []
    for item in plain:
        if item[1] == "" and (not out or out[-1][1] == ""):
            continue
        out.append(item)
    while out and out[-1][1] == "":
        out.pop()
    return out, False


def _clean_title(t):
    def drop(m):
        g = m.group(0)
        return "" if _BRACKET_JUNK.search(g) or re.fullmatch(r"\s*\(\d+\)", g) else g
    t = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", drop, t or "")
    return re.sub(r"\s+", " ", t).strip(" -_")


def lyrics_candidates(path, meta):
    stem = os.path.splitext(os.path.basename(path))[0]
    out = []

    def add(artist, title):
        artist, title = (artist or "").strip(), _clean_title(title)
        if title and (artist, title) not in out:
            out.append((artist, title))

    add(meta.get("artist"), meta.get("title"))
    parts = [p.strip() for p in stem.split(" - ") if p.strip()]
    if len(parts) >= 2:
        add(parts[0], parts[1])
        add(parts[1], parts[0])
    add("", meta.get("title") or stem)
    out.sort(key=lambda c: not c[0])
    return out[:4]


def embedded_lyrics(path):
    try:
        import mutagen
        f = mutagen.File(path)
        tags = getattr(f, "tags", None)
        if not tags:
            return None
        if hasattr(tags, "getall"):
            for fr in tags.getall("USLT"):
                if getattr(fr, "text", None):
                    return str(fr.text)
        for key in ("\xa9lyr", "LYRICS", "lyrics", "UNSYNCEDLYRICS", "unsyncedlyrics"):
            v = tags.get(key)
            if v:
                v = v[0] if isinstance(v, (list, tuple)) else v
                return str(v)
    except Exception:
        pass
    return None


def find_local_lyrics(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    safe = _safe_stem(path)
    here = os.path.dirname(path)
    seen = set()
    for d in (LYRICS_DIR, here, os.path.join(here, "lyrics"),
              os.path.join(get_exe_dir(), "lyrics"), os.path.join(get_bundle_dir(), "lyrics")):
        if d in seen or not os.path.isdir(d):
            continue
        seen.add(d)
        for name in (safe, stem):
            for ext in (".lrc", ".txt"):
                fp = os.path.join(d, name + ext)
                if os.path.isfile(fp):
                    t = _read_text(fp)
                    if t and t.strip():
                        return t
    return embedded_lyrics(path)


def save_user_lyrics(path, text):
    os.makedirs(LYRICS_DIR, exist_ok=True)
    _lines, synced = parse_lyrics(text)
    base = os.path.join(LYRICS_DIR, _safe_stem(path))
    for ext in (".lrc", ".txt"):
        try:
            os.remove(base + ext)
        except OSError:
            pass
    fp = base + (".lrc" if synced else ".txt")
    with open(fp, "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")
    forget_lyrics_cache(path)
    return fp


def remove_user_lyrics(path):
    base = os.path.join(LYRICS_DIR, _safe_stem(path))
    for ext in (".lrc", ".txt"):
        try:
            os.remove(base + ext)
        except OSError:
            pass


def _cache_file(path):
    h = hashlib.sha1(os.path.normcase(path).encode("utf-8", "replace")).hexdigest()
    return os.path.join(LYRICS_CACHE_DIR, h + ".json")


def load_lyrics_cache(path):
    try:
        with open(_cache_file(path), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("none") and time.time() - d.get("ts", 0) > 3 * 86400:
            return None
        return d
    except Exception:
        return None


def save_lyrics_cache(path, data):
    try:
        os.makedirs(LYRICS_CACHE_DIR, exist_ok=True)
        with open(_cache_file(path), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


def forget_lyrics_cache(path):
    try:
        os.remove(_cache_file(path))
    except OSError:
        pass


def _http_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "busuko-shell-18/1.0 (personal music player)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_lyrics_online(cands, album="", duration=0):
    from urllib.parse import urlencode
    import urllib.error
    tries = errors = 0
    for artist, title in cands:
        tries += 1
        try:
            if artist:
                q = {"track_name": title, "artist_name": artist}
                if album:
                    q["album_name"] = album
                if duration:
                    q["duration"] = int(duration)
                hit = None
                try:
                    hit = _http_json(f"{LRCLIB_API}/get?{urlencode(q)}")
                except urllib.error.HTTPError as e:
                    if e.code != 404:
                        raise
                if hit and (hit.get("syncedLyrics") or hit.get("plainLyrics")):
                    return hit, False
                results = _http_json(f"{LRCLIB_API}/search?" +
                                     urlencode({"track_name": title, "artist_name": artist}))
            else:
                results = _http_json(f"{LRCLIB_API}/search?" + urlencode({"q": title}))
            for item in results or []:
                if item.get("syncedLyrics") or item.get("plainLyrics"):
                    return item, False
        except Exception:
            errors += 1
    return None, bool(tries and errors == tries)


class VisualizerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        set_window_icon(self.root)
        self.root.geometry(f"{S(1100)}x{S(860)}")
        self.root.minsize(S(900), S(760))

        self.themed_widgets = []
        self.theme_name = DEFAULT_THEME
        self.theme = dict(THEMES[DEFAULT_THEME])

        try:
            pygame.mixer.init()
        except Exception as e:
            messagebox.showwarning(
                "Audio device warning",
                "Could not initialize the audio mixer, so playback may not "
                f"work:\n\n{e}\n\nThe app will still open."
            )

        self.playlist = []
        self.current_index = None
        self.is_playing = False
        self.is_paused = False
        self.start_time = None
        self.paused_at = 0.0
        self.frames = None
        self.duration = 0.0
        self.analyzing = False
        self.seek_dragging = False

        self._session_data = self._read_session_file()
        saved_theme = self._session_data.get("theme")
        if not self._session_data.get("noir_applied"):
            saved_theme = NOIR_THEME_NAME
        if saved_theme in THEMES:
            self.theme_name = saved_theme
            self.theme = dict(THEMES[saved_theme])

        self.discord = DiscordPresence(DISCORD_CLIENT_ID)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bar_values = np.zeros(NUM_BARS)
        self.star_points = None
        self.wave_history = [0.0] * WAVE_HISTORY_LEN
        self.snowflakes = None

        self._bg_image_cache = {}
        self.bg_image_pil = None
        self.bg_photo = None
        self.bg_photo_size = None
        self._load_background_for_current_theme()

        self._sunset_full_bg_pil = None
        self._sunset_full_bg_size = None
        self._sunset_photo_cache = {}
        self._last_dynamic_layout_size = None

        self._duration_cache = {}
        self._duration_scanning = False
        self._drag_iid = None
        self._drag_active = False
        self._drag_start_y = 0

        self.shuffle_on = bool(self._session_data.get("shuffle", False))
        try:
            self.repeat_mode = int(self._session_data.get("repeat", 1))
        except Exception:
            self.repeat_mode = 1
        if self.repeat_mode not in (0, 1, 2):
            self.repeat_mode = 1
        self._history = []
        self._going_back = False

        self._meta_cache = {}
        self._cover_pil_cache = {}
        self._cover_pil = None
        self._cover_key = object()
        self._art_cache = {}
        self._backdrop_cache = None
        self._fit_cache = {}
        self._fonts = {}
        self._progress_geom = None
        self._time_text = ("0:00", "0:00")

        self._build_ui()
        self._build_command_bar()
        self._restore_session_playlist()
        if self.theme_name == SUNSET_THEME_NAME:
            self.root.after(60, self._refresh_sunset_glass_ui)
        self._animate()


    def _make_frame(self, parent, role="frame"):
        frame = tk.Frame(parent, bg=self.theme["BG"])
        self.themed_widgets.append((frame, role))
        return frame

    def _make_label(self, parent, text, role="text", font=None):
        if role == "header":
            fg = self.theme["RED_BRIGHT"]
            font = font or ("Consolas", 16, "bold")
        elif role == "dim":
            fg = "#9aa0b4"
            font = font or ("Consolas", 9)
        else:
            fg = self.theme["TEXT"]
            font = font or ("Consolas", 9)
        lbl = tk.Label(parent, text=text, bg=self.theme["BG"], fg=fg, font=font)
        self.themed_widgets.append((lbl, role))
        return lbl

    def _make_button(self, parent, text, command, small=False):
        btn = tk.Label(
            parent, text=text,
            bg=self.theme["PANEL"], fg=self.theme["TEXT"],
            highlightbackground=self.theme["RED"], highlightcolor=self.theme["RED"],
            highlightthickness=1, bd=0,
            font=("Consolas", 9 if small else 10, "bold"),
            padx=8, pady=4, cursor="hand2",
        )
        btn.btn_text = text
        btn.btn_small = small
        btn.btn_command = command
        btn.bind("<Button-1>", lambda e, cmd=command: cmd())
        btn.bind("<Enter>", lambda e, w=btn: w.configure(
            bg=self.theme["RED"], fg=self.theme.get("ON_RED", self.theme["TEXT"]))
            if not getattr(w, "btn_transparent", False) else None)
        btn.bind("<Leave>", lambda e, w=btn: w.configure(
            bg=self.theme["PANEL"], fg=self.theme["TEXT"])
            if not getattr(w, "btn_transparent", False) else None)
        self.themed_widgets.append((btn, "button"))
        return btn

    @staticmethod
    def _format_time(seconds):
        seconds = max(0, int(seconds or 0))
        minutes, secs = divmod(seconds, 60)
        return f"{minutes}:{secs:02d}"


    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        self._configure_ttk_styles(style)

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True)

        self.player_tab = tk.Frame(notebook, bg=self.theme["BG"])
        self.theme_tab = tk.Frame(notebook, bg=ICE_BG)
        notebook.add(self.player_tab, text="▶  Player")
        notebook.add(self.theme_tab, text="⚙  Settings")

        self._build_player_page(self.player_tab)
        self._build_theme_page(self.theme_tab)

    def _configure_ttk_styles(self, style):
        style.configure("Red.Horizontal.TScale", background=self.theme["BG"],
                         troughcolor=self.theme["PANEL"], borderwidth=0)
        style.configure("TScale", background=self.theme["BG"])
        style.configure("Panel.Horizontal.TScale", background=self.theme["PANEL"],
                         troughcolor=blend_hex(self.theme["PANEL"], self.theme["TEXT"], 0.18),
                         borderwidth=0)
        style.configure("TNotebook", background=self.theme["BG"], borderwidth=0)
        style.configure("TNotebook.Tab", background=self.theme["PANEL"],
                         foreground=self.theme["TEXT"], padding=(14, 6),
                         font=("Consolas", 10, "bold"))
        style.map("TNotebook.Tab",
                  background=[("selected", self.theme["RED"])],
                  foreground=[("selected", self.theme.get("ON_RED", "white"))])

        def _fixed_map(option):
            return [e for e in style.map("Treeview", query_opt=option)
                    if e[:2] != ("!disabled", "!selected")]
        style.map("Treeview", foreground=_fixed_map("foreground"),
                  background=_fixed_map("background"))

        panel, bg, text = self.theme["PANEL"], self.theme["BG"], self.theme["TEXT"]
        style.configure("Tracks.Treeview", background=panel, fieldbackground=panel,
                         foreground=text, borderwidth=0, rowheight=S(26),
                         font=("Consolas", max(7, round(10 * FONT_SCALE))))
        style.layout("Tracks.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.map("Tracks.Treeview",
                  background=[("selected", self.theme["RED"])],
                  foreground=[("selected", self.theme.get("ON_RED", "white"))])
        style.configure("Tracks.Treeview.Heading", background=bg,
                         foreground=self.theme["RED_BRIGHT"], relief="flat",
                         borderwidth=0, padding=(6, 4), font=("Consolas", 9, "bold"))
        style.map("Tracks.Treeview.Heading", background=[("active", bg)])
        style.configure("Tracks.Vertical.TScrollbar", background=self.theme["RED"],
                         troughcolor=panel, bordercolor=panel, arrowcolor=text,
                         lightcolor=self.theme["RED"], darkcolor=self.theme["RED"],
                         relief="flat", borderwidth=0)
        style.map("Tracks.Vertical.TScrollbar",
                  background=[("active", self.theme["RED_BRIGHT"])])
        style.configure("Tracks.Horizontal.TScrollbar", background=self.theme["RED"],
                         troughcolor=panel, bordercolor=panel, arrowcolor=text,
                         lightcolor=self.theme["RED"], darkcolor=self.theme["RED"],
                         relief="flat", borderwidth=0)
        style.map("Tracks.Horizontal.TScrollbar",
                  background=[("active", self.theme["RED_BRIGHT"])])


    @staticmethod
    def _draw_glyph(c, kind, cx, cy, col, s=1.0):
        def pts(*a):
            out = []
            for i in range(0, len(a), 2):
                out += [cx + a[i] * s, cy + a[i + 1] * s]
            return out

        if kind == "play":
            c.create_polygon(pts(-6, -9, -6, 9, 10, 0), fill=col, outline=col)
        elif kind == "pause":
            c.create_rectangle(*pts(-8, -9, -2, 9), fill=col, outline=col)
            c.create_rectangle(*pts(2, -9, 8, 9), fill=col, outline=col)
        elif kind == "prev":
            c.create_rectangle(*pts(-10, -8, -7, 8), fill=col, outline=col)
            c.create_polygon(pts(10, -8, 10, 8, -5, 0), fill=col, outline=col)
        elif kind == "next":
            c.create_rectangle(*pts(7, -8, 10, 8), fill=col, outline=col)
            c.create_polygon(pts(-10, -8, -10, 8, 5, 0), fill=col, outline=col)
        elif kind == "shuffle":
            c.create_line(*pts(-11, 6, -4, 6, 3, -6, 8, -6), fill=col, width=2)
            c.create_line(*pts(-11, -6, -4, -6, 3, 6, 8, 6), fill=col, width=2)
            c.create_polygon(pts(7, -10, 13, -6, 7, -2), fill=col, outline=col)
            c.create_polygon(pts(7, 2, 13, 6, 7, 10), fill=col, outline=col)
        elif kind in ("repeat", "repeat1"):
            c.create_line(*pts(-9, 2, -9, -4, -5, -8, 6, -8), fill=col, width=2)
            c.create_polygon(pts(5, -12, 11, -8, 5, -4), fill=col, outline=col)
            c.create_line(*pts(9, -2, 9, 4, 5, 8, -6, 8), fill=col, width=2)
            c.create_polygon(pts(-5, 4, -11, 8, -5, 12), fill=col, outline=col)
            if kind == "repeat1":
                c.create_text(cx, cy, text="1", fill=col,
                              font=("Consolas", max(7, int(8 * s)), "bold"))
        elif kind == "speaker":
            c.create_polygon(pts(-9, -3, -4, -3, 2, -8, 2, 8, -4, 3, -9, 3), fill=col, outline=col)
            c.create_arc(*pts(-1, -6, 9, 6), start=-50, extent=100, style="arc", outline=col, width=2)
            c.create_arc(*pts(-3, -10, 13, 10), start=-50, extent=100, style="arc", outline=col, width=2)
        elif kind == "search":
            c.create_oval(*pts(-8, -8, 4, 4), outline=col, width=2)
            c.create_line(*pts(2, 2, 9, 9), fill=col, width=2)
        elif kind == "sparkle":
            c.create_polygon(pts(0, -10, 2.5, -2.5, 10, 0, 2.5, 2.5, 0, 10, -2.5, 2.5, -10, 0, -2.5, -2.5),
                             fill=col, outline=col)
        elif kind == "list":
            for yy in (-6, 0, 6):
                c.create_oval(*pts(-10, yy - 1.5, -7, yy + 1.5), fill=col, outline=col)
                c.create_line(*pts(-3, yy, 10, yy), fill=col, width=2)
        elif kind == "person":
            c.create_oval(*pts(-4, -9, 4, -1), fill=col, outline=col)
            c.create_arc(*pts(-8, 1, 8, 17), start=0, extent=180, fill=col, outline=col)
        elif kind == "disc":
            c.create_oval(*pts(-8, -8, 8, 8), outline=col, width=2)
            c.create_oval(*pts(-2.5, -2.5, 2.5, 2.5), fill=col, outline=col)
        elif kind == "video":
            c.create_rectangle(*pts(-9, -6, 9, 6), fill=col, outline=col)
            c.create_polygon(pts(-2, -3, -2, 3, 4, 0), fill=c.cget("bg"), outline=c.cget("bg"))

    def _make_glyph_canvas(self, parent, kind, w, h, bg_key="PANEL"):
        c = tk.Canvas(parent, width=w, height=h, highlightthickness=0, bd=0, bg=self.theme[bg_key])
        c.glyph_kind, c.bg_key, c.gw, c.gh = kind, bg_key, w, h

        def redraw(c=c):
            c.delete("all")
            c.configure(bg=self.theme[c.bg_key])
            self._draw_glyph(c, c.glyph_kind, c.gw / 2, c.gh / 2, self.theme["RED_BRIGHT"])
        c.redraw = redraw
        self.themed_widgets.append((c, "redraw"))
        redraw()
        return c

    def _make_icon_button(self, parent, kind, command, w=56, h=42, big=False):
        c = tk.Canvas(parent, width=w, height=h, highlightthickness=0, bd=0,
                      cursor="hand2", bg=self.theme["PANEL"])
        c.icon_kind, c.icon_big = kind, big
        c.icon_active = False
        c.icon_hover = False
        c.gw, c.gh = w, h
        c.redraw = lambda c=c: self._draw_icon_button(c)
        c.bind("<Button-1>", lambda e: command())

        def set_hover(v, c=c):
            c.icon_hover = v
            c.redraw()
        c.bind("<Enter>", lambda e: set_hover(True))
        c.bind("<Leave>", lambda e: set_hover(False))
        self.themed_widgets.append((c, "redraw"))
        c.redraw()
        return c

    def _draw_icon_button(self, c):
        t = self.theme
        w, h = c.gw, c.gh
        c.delete("all")
        c.configure(bg=t["PANEL"])
        if c.icon_big:
            fill = blend_hex(t["RED"], "#ffffff", 0.18 if c.icon_hover else 0.0)
            outline, fg, lw, scale = t["RED_BRIGHT"], t.get("ON_RED", "#ffffff"), 2, 1.25
        else:
            amount = 0.40 if c.icon_hover else (0.20 if c.icon_active else 0.0)
            fill = blend_hex(t["PANEL"], t["RED"], amount)
            outline = t["RED_BRIGHT"] if c.icon_active else t["RING_BLUE"]
            fg = t["RED_BRIGHT"] if c.icon_active else t["TEXT"]
            lw, scale = 1, 1.0
        c.create_rectangle(2, 2, w - 2, h - 2, fill=fill, outline=outline, width=lw)
        self._draw_glyph(c, c.icon_kind, w / 2, h / 2, fg, scale)

    def _make_plabel(self, parent, text, dim=False, title=False):
        if title:
            role, fg, font = "cardtitle", self.theme["RED_BRIGHT"], ("Consolas", 11, "bold")
        elif dim:
            role, fg, font = "pdim", "#9aa0b4", ("Consolas", 9)
        else:
            role, fg, font = "ptext", self.theme["TEXT"], ("Consolas", 10)
        lbl = tk.Label(parent, text=text, bg=self.theme["PANEL"], fg=fg, font=font)
        self.themed_widgets.append((lbl, role))
        return lbl

    def _make_pframe(self, parent):
        f = tk.Frame(parent, bg=self.theme["PANEL"])
        self.themed_widgets.append((f, "panelframe"))
        return f

    def _make_card(self, parent, title, glyph):
        t = self.theme
        card = tk.Frame(parent, bg=t["PANEL"], highlightthickness=1,
                        highlightbackground=t["RING_BLUE"], highlightcolor=t["RED"])
        self.themed_widgets.append((card, "treewrap"))
        head = self._make_pframe(card)
        head.pack(fill="x")
        self._make_glyph_canvas(head, glyph, 28, 32).pack(side="left", padx=(8, 0))
        self._make_plabel(head, title, title=True).pack(side="left", padx=6)
        sep = tk.Frame(card, height=1, bg=t["RING_BLUE"])
        sep.pack(fill="x")
        self.themed_widgets.append((sep, "sep"))
        return card


    def _build_player_page(self, parent):
        t = self.theme

        self.page_backdrop = tk.Label(parent, bd=0, highlightthickness=0, bg=t["BG"])
        self.page_backdrop.place(x=0, y=0, relwidth=1, relheight=1)
        self.page_backdrop.lower()
        parent.bind("<Configure>", self._on_player_tab_resize)

        self.status_label = _Holder("No song loaded")
        self.progress_scale = _Holder()
        self.progress_var = tk.DoubleVar()

        self.canvas = tk.Canvas(parent, bg=t["BG"], height=S(214), highlightthickness=1,
                                highlightbackground=t["RING_BLUE"])
        self.canvas.pack(fill="x", padx=12, pady=(12, 6))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<ButtonPress-1>", self._canvas_seek_press)
        self.canvas.bind("<B1-Motion>", self._canvas_seek_move)
        self.canvas.bind("<ButtonRelease-1>", self._canvas_seek_release)
        self.themed_widgets.append((self.canvas, "canvas"))

        bar = tk.Frame(parent, bg=t["PANEL"], highlightthickness=1,
                       highlightbackground=t["RING_BLUE"], highlightcolor=t["RED"])
        bar.pack(fill="x", padx=12, pady=6)
        self.themed_widgets.append((bar, "treewrap"))
        bar.columnconfigure(0, weight=1)

        btns = self._make_pframe(bar)
        btns.grid(row=0, column=0, pady=10)
        self.shuffle_btn = self._make_icon_button(btns, "shuffle", self.toggle_shuffle, S(58), S(42))
        self.prev_btn = self._make_icon_button(btns, "prev", self.play_previous, S(64), S(42))
        self.play_btn = self._make_icon_button(btns, "play", self.toggle_play, S(112), S(48), big=True)
        self.next_btn = self._make_icon_button(btns, "next", self.play_next, S(64), S(42))
        self.repeat_btn = self._make_icon_button(btns, "repeat", self.cycle_repeat, S(58), S(42))
        for i, b in enumerate((self.shuffle_btn, self.prev_btn, self.play_btn,
                               self.next_btn, self.repeat_btn)):
            b.grid(row=0, column=i, padx=7)
        self._sync_mode_buttons()

        vol = self._make_pframe(bar)
        vol.grid(row=0, column=1, padx=(10, 16), pady=10)
        self._make_glyph_canvas(vol, "speaker", 30, 30).grid(row=0, column=0)
        self.volume_var = tk.DoubleVar(value=0.7)
        vol_scale = ttk.Scale(vol, from_=0, to=1, orient="horizontal",
                              variable=self.volume_var, command=self._on_volume,
                              style="Panel.Horizontal.TScale", length=150)
        vol_scale.grid(row=0, column=1, padx=(6, 6))
        self.volume_pct_label = self._make_plabel(vol, "70%")
        self.volume_pct_label.grid(row=0, column=2)
        pygame.mixer.music.set_volume(self.volume_var.get())

        self._make_plabel(vol, "Boost", dim=True).grid(row=0, column=3, padx=(18, 4))
        self.boost_var = tk.DoubleVar(value=1.0)
        boost_scale = ttk.Scale(vol, from_=1.0, to=3.0, orient="horizontal",
                                variable=self.boost_var, command=self._on_boost_preview,
                                style="Panel.Horizontal.TScale", length=90)
        boost_scale.grid(row=0, column=4)
        boost_scale.bind("<ButtonRelease-1>", self._on_boost_release)
        self.boost_pct_label = self._make_plabel(vol, "100%", dim=True)
        self.boost_pct_label.grid(row=0, column=5, padx=(4, 0))
        if not PYDUB_AVAILABLE:
            self.boost_pct_label.config(text="(needs pydub+ffmpeg)")

        bottom = self._make_frame(parent)
        bottom.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=0, minsize=300)
        bottom.rowconfigure(0, weight=1)

        list_frame = self._make_frame(bottom)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        side = self._make_frame(bottom)
        side.grid(row=0, column=1, sticky="nsew")
        side.columnconfigure(0, weight=1)
        side.rowconfigure(1, weight=1)

        info_card = self._make_card(side, "Now Playing Info", "sparkle")
        info_card.grid(row=0, column=0, sticky="ew")
        self.info_canvas = tk.Canvas(info_card, height=S(104), bg=t["PANEL"], highlightthickness=0)
        self.info_canvas.pack(fill="x")
        self.info_canvas.redraw = self._refresh_info_panel
        self.info_canvas.bind("<Configure>", lambda e: self._refresh_info_panel())
        self.themed_widgets.append((self.info_canvas, "redraw"))

        up_card = self._make_card(side, "Up Next", "list")
        up_wrap = self._make_pframe(up_card)
        up_wrap.pack(fill="both", expand=True)
        self.upnext = ttk.Treeview(up_wrap, columns=("num", "title", "time"), show="headings",
                                   selectmode="browse", style="Tracks.Treeview", height=5)
        self.upnext.heading("num", text="#", anchor="center")
        self.upnext.heading("title", text="Title", anchor="w")
        self.upnext.heading("time", text="Time", anchor="e")
        self.upnext.column("num", width=44, minwidth=44, stretch=False, anchor="center")
        self.upnext.column("title", width=170, minwidth=80, stretch=True, anchor="w")
        self.upnext.column("time", width=56, minwidth=56, stretch=False, anchor="e")
        up_scroll = ttk.Scrollbar(up_wrap, orient="vertical", command=self.upnext.yview,
                                  style="Tracks.Vertical.TScrollbar")
        self.upnext.configure(yscrollcommand=up_scroll.set)
        up_scroll.pack(side="right", fill="y")
        self.upnext.pack(side="left", fill="both", expand=True)
        self.upnext.bind("<Double-Button-1>", self._on_upnext_double)

        self.deco_canvas = tk.Canvas(side, height=84, bg=t["PANEL"], highlightthickness=1,
                                     highlightbackground=t["RING_BLUE"])
        self.deco_canvas.redraw = self._draw_deco
        self.deco_canvas.bind("<Configure>", lambda e: self._draw_deco())
        self.themed_widgets.append((self.deco_canvas, "redraw"))

        self.lyrics_card = self._make_card(side, "Lyrics", "list")
        self.lyrics_card.grid(row=1, column=0, sticky="nsew", pady=(S(10), 0))
        self._build_lyrics_view(self.lyrics_card)

        top = self._make_frame(list_frame)
        top.pack(fill="x", pady=(0, 8))

        search_box = tk.Frame(top, bg=t["PANEL"], highlightthickness=1,
                              highlightbackground=t["RING_BLUE"], highlightcolor=t["RED"])
        search_box.pack(side="left", fill="x", expand=True)
        self.themed_widgets.append((search_box, "treewrap"))
        self._make_glyph_canvas(search_box, "search", 32, 32).pack(side="left", padx=(6, 0))
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            search_box, textvariable=self.search_var,
            bg=t["PANEL"], fg=t["TEXT"], insertbackground=t["TEXT"], relief="flat", bd=0,
            highlightthickness=0, font=("Consolas", 11),
        )
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(4, 6))
        self.themed_widgets.append((self.search_entry, "entry"))

        self._make_button(top, "+ Add", self.add_files, small=True).pack(side="left", padx=(8, 0))
        self._make_button(top, "Folder", self.add_folder, small=True).pack(side="left", padx=(6, 0))
        self.albums_btn = self._make_button(top, "Albums ▾", self._toggle_albums, small=True)
        self.albums_btn.pack(side="left", padx=(6, 0))
        self.more_btn = self._make_button(top, "•••", self._popup_more, small=True)
        self.more_btn.pack(side="left", padx=(6, 0))

        self.more_menu = tk.Menu(self.root, tearoff=0)
        self.more_menu.add_command(label="Add default songs", command=self.add_default_songs)
        self.more_menu.add_command(label="Choose albums folder...", command=self._choose_albums_folder)
        self.more_menu.add_separator()
        self.more_menu.add_command(label="Remove selected", command=self.remove_selected)
        self.more_menu.add_command(label="Clear playlist", command=self.clear_playlist)
        self.more_menu.add_separator()
        self.more_menu.add_command(label="Save playlist...", command=self.save_playlist)
        self.more_menu.add_command(label="Load playlist...", command=self.load_playlist)

        self._build_albums_panel(list_frame)

        self.track_count_label = self._make_label(list_frame, "", role="dim")
        self.track_count_label.configure(anchor="w")
        self.track_count_label.pack(side="bottom", fill="x", padx=2, pady=(4, 0))

        self.tree_wrap = tk.Frame(list_frame, bg=self.theme["PANEL"],
                                   highlightthickness=1,
                                   highlightbackground=self.theme["RING_BLUE"],
                                   highlightcolor=self.theme["RED"])
        self.tree_wrap.pack(fill="both", expand=True)
        self.themed_widgets.append((self.tree_wrap, "treewrap"))

        self.tracklist = ttk.Treeview(
            self.tree_wrap, columns=("num", "title", "time"), show="headings",
            selectmode="extended", style="Tracks.Treeview", height=6,
        )
        self.tracklist.heading("num", text="#", anchor="center")
        self.tracklist.heading("title", text="Title", anchor="w")
        self.tracklist.heading("time", text="Time", anchor="e")
        self.tracklist.column("num", width=48, minwidth=48, stretch=False, anchor="center")
        self.tracklist.column("title", width=300, minwidth=120, stretch=True, anchor="w")
        self.tracklist.column("time", width=70, minwidth=70, stretch=False, anchor="e")

        scroll = ttk.Scrollbar(self.tree_wrap, orient="vertical",
                                command=self.tracklist.yview,
                                style="Tracks.Vertical.TScrollbar")
        self.tracklist.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tracklist.pack(side="left", fill="both", expand=True)

        self.drop_line = tk.Frame(self.tracklist, height=2, bg=self.theme["RED_BRIGHT"])

        self.track_menu = tk.Menu(self.root, tearoff=0)
        self.track_menu.add_command(label="Play", command=self._play_selected)
        self.track_menu.add_separator()
        self.track_menu.add_command(label="Move up      (Alt+↑)", command=lambda: self._move_selected(-1))
        self.track_menu.add_command(label="Move down  (Alt+↓)", command=lambda: self._move_selected(1))
        self.track_menu.add_separator()
        self.track_menu.add_command(label="Set song image...", command=self._set_song_image)
        self.track_menu.add_command(label="Set song image from link...", command=self._set_song_image_url)
        self.track_menu.add_command(label="Clear song image", command=self._clear_song_image)
        self.track_menu.add_command(label="Choose images folder...", command=self._choose_image_folder)
        self.track_menu.add_command(label="Open song_images folder", command=self._open_song_images_folder)
        self.track_menu.add_command(label="Check song image...", command=self._check_song_image)
        self.track_menu.add_separator()
        self.track_menu.add_command(label="Remove from playlist", command=self.remove_selected)

        tl = self.tracklist
        tl.bind("<Double-Button-1>", self._on_double_click)
        tl.bind("<Return>", lambda e: self._play_selected())
        tl.bind("<Delete>", lambda e: self.remove_selected())
        tl.bind("<Alt-Up>", lambda e: self._move_selected(-1))
        tl.bind("<Alt-Down>", lambda e: self._move_selected(1))
        tl.bind("<Button-3>", self._on_track_right_click)
        if sys.platform == "darwin":
            tl.bind("<Button-2>", self._on_track_right_click)
            tl.bind("<Control-Button-1>", self._on_track_right_click)
        tl.bind("<ButtonPress-1>", self._on_track_press, add="+")
        tl.bind("<B1-Motion>", self._on_track_drag, add="+")
        tl.bind("<ButtonRelease-1>", self._on_track_release, add="+")

        self._style_tracklist_widgets()
        self._refresh_tracklist()
        self.search_var.trace_add("write", lambda *_: self._refresh_tracklist())


    def _noir_character(self):
        if getattr(self, "_noir_char", None) is None:
            self._noir_char = False
            path = find_noir_character()
            if path and PIL_AVAILABLE:
                try:
                    img = Image.open(path).convert("RGBA")
                    if img.height > 1100:
                        img = img.resize((int(img.width * 1100 / img.height), 1100), Image.LANCZOS)
                    self._noir_char = img
                except Exception as e:
                    print("Could not load the character picture:", e)
        return self._noir_char or None

    def _character_photo(self, tag, w, h, hmult, strength, xmode, yoff, bg):
        cache = self.__dict__.setdefault("_char_cache", {})
        key = (tag, w, h, bg)
        if key in cache:
            return cache[key]
        char = self._noir_character()
        if char is None or w < 4 or h < 4:
            return None
        ch = max(2, int(h * hmult))
        cw = max(2, int(char.width * ch / char.height))
        im = char.resize((cw, ch), Image.LANCZOS)
        alpha = im.getchannel("A").point(lambda v: int(v * strength))
        base = Image.new("RGB", (w, h), bg)
        x = (w - cw) // 2 if xmode == "center" else w - cw - int(w * 0.03)
        base.paste(im.convert("RGB"), (x, int(yoff * h)), alpha)
        photo = ImageTk.PhotoImage(base)
        if len(cache) > 8:
            cache.clear()
        cache[key] = photo
        return photo

    def _noir_np_backdrop(self, w, h):
        return self._character_photo("np", w, h, 2.1, 0.60, "right", -0.05, self.theme["BG"])

    def _lyrics_backdrop(self, w, h):
        if self.theme_name != NOIR_THEME_NAME:
            return None
        return self._character_photo("ly", w, h, 1.3, 0.5, "center", -0.02, self.theme["PANEL"])


    LYRICS_NONE_MSG = ("No lyrics for this song yet.\n\nPress Find online, Import (a .lrc or .txt file) "
                       "or Paste, and they'll stay connected to this song.")

    def _build_lyrics_view(self, card):
        import queue
        t = self.theme
        self.lyrics_lines, self.lyrics_synced, self._lyrics_times = [], False, []
        self.lyrics_message = "Play a song to see its lyrics here"
        self.lyrics_key, self._lyrics_idx = None, -1
        self._lyrics_scroll, self._lyrics_total = 0, 0
        self._lyrics_manual_until = 0.0
        self._lyrics_queue = queue.Queue()
        self._lyrics_online = bool(self._session_data.get("lyrics_online", True))
        self._lyrics_online_var = tk.BooleanVar(value=self._lyrics_online)

        c = tk.Canvas(card, bg=t["PANEL"], highlightthickness=0, height=S(150))
        c.pack(fill="both", expand=True)
        c.redraw = self._draw_lyrics
        self.themed_widgets.append((c, "redraw"))
        self.lyrics_canvas = c
        c.bind("<Configure>", lambda e: self._draw_lyrics())
        c.bind("<MouseWheel>", self._lyrics_wheel)
        c.bind("<Button-4>", lambda e: self._lyrics_wheel(e, 1))
        c.bind("<Button-5>", lambda e: self._lyrics_wheel(e, -1))

        row = self._make_pframe(card)
        row.pack(fill="x", pady=(4, 4), padx=4)
        for label, cmd in (("Find online", self._lyrics_find_online), ("Import", self._lyrics_import),
                           ("Paste", self._lyrics_paste)):
            self._make_button(row, label, cmd, small=True).pack(side="left", padx=2)
        more = self._make_button(row, "•••", lambda: self._lyrics_menu_popup(None), small=True)
        more.pack(side="right", padx=2)

        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Find online", command=self._lyrics_find_online)
        m.add_command(label="Import lyrics file...", command=self._lyrics_import)
        m.add_command(label="Paste lyrics...", command=self._lyrics_paste)
        m.add_command(label="Import a folder of lyrics (match by name)...", command=self._lyrics_import_folder)
        m.add_separator()
        m.add_checkbutton(label="Look up lyrics online automatically", variable=self._lyrics_online_var,
                          command=self._lyrics_toggle_online)
        m.add_command(label="Remove lyrics for this song", command=self._lyrics_remove)
        m.add_command(label="Open lyrics folder", command=self._lyrics_open_folder)
        self.lyrics_menu = m
        c.bind("<Button-3>", self._lyrics_menu_popup)
        if sys.platform == "darwin":
            c.bind("<Button-2>", self._lyrics_menu_popup)
        self.root.after(400, self._lyrics_tick)

    def _lyrics_menu_popup(self, event):
        x, y = (event.x_root, event.y_root) if event is not None else (
            self.root.winfo_pointerx(), self.root.winfo_pointery())
        try:
            self.lyrics_menu.tk_popup(x, y)
        finally:
            self.lyrics_menu.grab_release()

    def _lyrics_toggle_online(self):
        self._lyrics_online = bool(self._lyrics_online_var.get())
        self._save_session()

    def _lyrics_wheel(self, event, direction=None):
        step = direction if direction is not None else (1 if event.delta > 0 else -1)
        self._lyrics_scroll += step * 36
        self._lyrics_manual_until = time.time() + 5
        self._draw_lyrics()

    def _lyrics_track_changed(self, entry, force=False):
        key = entry["path"] if entry else None
        self.lyrics_key = key
        self.lyrics_lines, self.lyrics_synced, self._lyrics_times = [], False, []
        self._lyrics_idx, self._lyrics_scroll = -1, 0
        if not entry:
            self.lyrics_message = "Play a song to see its lyrics here"
            self._draw_lyrics()
            return
        text = find_local_lyrics(key)
        if text and text.strip():
            self._set_lyrics(text)
            return
        cached = load_lyrics_cache(key)
        if cached and not cached.get("none"):
            self._set_lyrics(cached.get("synced") or cached.get("plain") or "")
            return
        if not force and ((cached and cached.get("none")) or not self._lyrics_online):
            self.lyrics_message = self.LYRICS_NONE_MSG
            self._draw_lyrics()
            return
        self._lyrics_search(entry)

    def _set_lyrics(self, text):
        lines, synced = parse_lyrics(text)
        if not lines:
            self.lyrics_message = self.LYRICS_NONE_MSG
            self.lyrics_lines, self.lyrics_synced, self._lyrics_times = [], False, []
        else:
            self.lyrics_lines, self.lyrics_synced = lines, synced
            self._lyrics_times = [t for t, _ in lines] if synced else []
        self._lyrics_idx, self._lyrics_scroll = -1, 0
        self._draw_lyrics()

    def _lyrics_search(self, entry):
        self.lyrics_message = "Looking for lyrics..."
        self._draw_lyrics()
        meta = self._track_meta(entry)
        cands = lyrics_candidates(entry["path"], meta)
        threading.Thread(target=self._lyrics_worker, daemon=True,
                         args=(entry["path"], cands, meta.get("album", ""), entry.get("duration") or 0)).start()

    def _lyrics_worker(self, key, cands, album, duration):
        try:
            data, net_err = fetch_lyrics_online(cands, album, duration)
        except Exception:
            data, net_err = None, True
        self._lyrics_queue.put((key, data, net_err))

    def _lyrics_tick(self):
        import queue
        import bisect
        try:
            while True:
                try:
                    key, data, net_err = self._lyrics_queue.get_nowait()
                except queue.Empty:
                    break
                if data:
                    synced, plain = data.get("syncedLyrics") or "", data.get("plainLyrics") or ""
                    save_lyrics_cache(key, {"synced": synced, "plain": plain})
                    if key == self.lyrics_key:
                        self._set_lyrics(synced or plain)
                elif key == self.lyrics_key:
                    if net_err:
                        self.lyrics_message = ("Couldn't reach the lyrics service.\n\nCheck your internet "
                                               "connection, or use Import / Paste.")
                    else:
                        save_lyrics_cache(key, {"none": True, "ts": time.time()})
                        self.lyrics_message = self.LYRICS_NONE_MSG
                    self._draw_lyrics()
            if self.lyrics_synced and self._lyrics_times and self.current_index is not None:
                idx = bisect.bisect_right(self._lyrics_times, self._elapsed() + 0.2) - 1
                follow_reset = self._lyrics_scroll and time.time() > self._lyrics_manual_until
                if idx != self._lyrics_idx or follow_reset:
                    self._lyrics_idx = idx
                    if follow_reset:
                        self._lyrics_scroll = 0
                    self._draw_lyrics()
        except Exception as e:
            print("lyrics:", e)
        self.root.after(250, self._lyrics_tick)

    def _draw_lyrics(self):
        c = self.lyrics_canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w <= 4 or h <= 4:
            return
        t = self.theme
        c.delete("all")
        c.configure(bg=t["PANEL"])
        bg = self._lyrics_backdrop(w, h)
        if bg is not None:
            c.create_image(0, 0, anchor="nw", image=bg)
        f, fb = self._font(10), self._font(10, "bold")
        base = t["TEXT"]
        dim = blend_hex(t["PANEL"], base, 0.6)
        if not self.lyrics_lines:
            self._lyrics_draw_text(c, w / 2, h / 2 - 20, self.lyrics_message, w - 28, dim, f, bg is not None,
                                   anchor="center")
            return
        pad = 14
        ids, y = [], pad
        for i, (_tm, txt) in enumerate(self.lyrics_lines):
            if not txt:
                y += 10
                ids.append(None)
                continue
            cur = self.lyrics_synced and i == self._lyrics_idx
            if self.lyrics_synced:
                d = abs(i - self._lyrics_idx) if self._lyrics_idx >= 0 else 1
                col = (t["RED_BRIGHT"] if self.theme_name != NOIR_THEME_NAME else "#ffffff") if cur else \
                    blend_hex(t["PANEL"], base, max(0.38, 0.92 - 0.14 * d))
            else:
                col = base
            ids.append(self._lyrics_draw_text(c, w / 2, y, txt, w - 2 * pad, col, fb if cur else f,
                                              bg is not None))
            bb = c.bbox(ids[-1])
            y = (bb[3] if bb else y + 16) + 6
        self._lyrics_total = y + pad
        if self.lyrics_synced and self._lyrics_idx >= 0 and ids[self._lyrics_idx]:
            bb = c.bbox(ids[self._lyrics_idx])
            off = h * 0.42 - (bb[1] + bb[3]) / 2 + (self._lyrics_scroll if self._lyrics_scroll else 0)
        else:
            lo = min(0, h - self._lyrics_total)
            self._lyrics_scroll = max(lo, min(0, self._lyrics_scroll))
            off = self._lyrics_scroll
        c.move("lyr", 0, off)

    def _lyrics_draw_text(self, c, x, y, text, width, color, font, outline, anchor="n"):
        if outline:
            for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                c.create_text(x + dx, y + dy, text=text, width=width, justify="center", anchor=anchor,
                              fill="#000000", font=font, tags=("lyr",))
        return c.create_text(x, y, text=text, width=width, justify="center", anchor=anchor, fill=color,
                             font=font, tags=("lyr",))


    def _lyrics_entry(self):
        entry = self._current_entry()
        if not entry:
            messagebox.showinfo("Lyrics", "Play (or select) a song first, so the lyrics can be connected to it.")
        return entry

    def _lyrics_find_online(self):
        entry = self._lyrics_entry()
        if entry:
            forget_lyrics_cache(entry["path"])
            self.lyrics_key = entry["path"]
            self._lyrics_search(entry)

    def _lyrics_import(self):
        entry = self._lyrics_entry()
        if not entry:
            return
        fp = filedialog.askopenfilename(
            title="Pick a lyrics file for this song (.lrc or .txt)",
            filetypes=[("Lyrics", "*.lrc *.txt"), ("All files", "*.*")])
        if not fp:
            return
        text = _read_text(fp)
        if not text or not text.strip():
            messagebox.showerror("Lyrics", "That file is empty or couldn't be read.")
            return
        save_user_lyrics(entry["path"], text)
        self._lyrics_track_changed(entry)

    def _lyrics_import_folder(self):
        d = filedialog.askdirectory(title="Pick a folder of .lrc / .txt lyrics files")
        if not d:
            return
        wanted = {}
        for e in self.playlist:
            wanted.setdefault(_norm_name(os.path.splitext(os.path.basename(e.get("path", "")))[0]), e["path"])
        done = 0
        for name in os.listdir(d):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in (".lrc", ".txt"):
                continue
            song = wanted.get(_norm_name(stem))
            text = _read_text(os.path.join(d, name)) if song else None
            if song and text and text.strip():
                save_user_lyrics(song, text)
                done += 1
        messagebox.showinfo("Lyrics", f"Connected lyrics to {done} song{'s' if done != 1 else ''}.\n\n"
                                      "Files are matched to songs by name.")
        self._lyrics_track_changed(self._current_entry())

    def _lyrics_paste(self):
        entry = self._lyrics_entry()
        if not entry:
            return
        t = self.theme
        win = tk.Toplevel(self.root)
        win.title("Paste lyrics")
        win.geometry("520x460")
        win.configure(bg="#000000")
        tk.Label(win, text="Lyrics for: " + os.path.splitext(os.path.basename(entry["path"]))[0],
                 bg="#000000", fg="#ffffff", font=("Consolas", 10, "bold"), wraplength=480,
                 justify="left").pack(anchor="w", padx=12, pady=(10, 4))
        box = tk.Text(win, bg="#050505", fg="#ffffff", insertbackground="#ffffff", relief="flat", bd=0,
                      highlightthickness=1, highlightbackground="#ffffff", wrap="word",
                      font=("Consolas", 10), padx=8, pady=6)
        box.pack(fill="both", expand=True, padx=12, pady=4)
        box.focus_set()

        def save():
            text = box.get("1.0", "end").strip()
            if not text:
                return
            save_user_lyrics(entry["path"], text)
            win.destroy()
            self._lyrics_track_changed(entry)

        row = tk.Frame(win, bg="#000000")
        row.pack(fill="x", padx=12, pady=(4, 10))
        for label, cmd in (("Save to this song", save), ("Cancel", win.destroy)):
            b = tk.Button(row, text=label, command=cmd, bg="#000000", fg="#ffffff", activebackground="#ffffff",
                          activeforeground="#000000", relief="flat", bd=0, highlightthickness=1,
                          highlightbackground="#ffffff", padx=12, pady=4, font=("Consolas", 10, "bold"))
            b.pack(side="left", padx=(0, 8))

    def _lyrics_remove(self):
        entry = self._lyrics_entry()
        if entry:
            remove_user_lyrics(entry["path"])
            forget_lyrics_cache(entry["path"])
            self._lyrics_track_changed(entry)

    def _lyrics_open_folder(self):
        os.makedirs(LYRICS_DIR, exist_ok=True)
        self._open_folder(LYRICS_DIR)


    ALBUM_CARD_W, ALBUM_COVER, ALBUM_H = 116, 96, 176

    def _build_albums_panel(self, parent):
        t = self.theme
        self.albums = []
        self._album_thumbs = {}
        panel = tk.Frame(parent, bg=t["PANEL"], highlightthickness=1,
                         highlightbackground=t["RING_BLUE"], highlightcolor=t["RED"])
        self.themed_widgets.append((panel, "treewrap"))
        self.albums_panel = panel
        c = tk.Canvas(panel, height=self.ALBUM_H, bg=t["PANEL"], highlightthickness=0, bd=0,
                      xscrollincrement=60)
        c.redraw = self._draw_albums
        self.themed_widgets.append((c, "redraw"))
        self.albums_canvas = c
        hbar = ttk.Scrollbar(panel, orient="horizontal", command=c.xview,
                             style="Tracks.Horizontal.TScrollbar")
        c.configure(xscrollcommand=hbar.set)
        c.pack(fill="x")
        self.albums_hbar = hbar
        c.bind("<Configure>", lambda e: self._update_albums_scrollbar())
        c.bind("<MouseWheel>", lambda e: c.xview_scroll(-1 if e.delta > 0 else 1, "units"))
        c.bind("<Button-4>", lambda e: c.xview_scroll(-1, "units"))
        c.bind("<Button-5>", lambda e: c.xview_scroll(1, "units"))

        self.album_menu = tk.Menu(self.root, tearoff=0)
        self.album_menu.add_command(label="Play album", command=lambda: self._open_album(self._menu_album, True))
        self.album_menu.add_command(label="Add to playlist", command=lambda: self._open_album(self._menu_album, False))
        self.album_menu.add_command(label="Open folder", command=lambda: self._open_folder(self._menu_album["path"]))
        self._menu_album = None

    def _toggle_albums(self):
        if self.albums_panel.winfo_ismapped():
            self.albums_panel.pack_forget()
            self._set_button_text(self.albums_btn, "Albums ▾")
        else:
            self._refresh_albums()
            self.albums_panel.pack(fill="x", pady=(0, 8), before=self.tree_wrap)
            self._set_button_text(self.albums_btn, "Albums ▴")

    def _refresh_albums(self):
        try:
            self.albums = scan_albums()
        except Exception as e:
            print("Could not scan albums:", e)
            self.albums = []
        self._draw_albums()

    def _choose_albums_folder(self):
        d = filedialog.askdirectory(title="Pick a folder that holds your album folders")
        if not d:
            return
        set_custom_albums_folder(d)
        self._refresh_albums()
        if not self.albums_panel.winfo_ismapped():
            self._toggle_albums()

    def _album_thumb(self, path):
        size = self.ALBUM_COVER
        key = (path, size)
        if key in self._album_thumbs:
            return self._album_thumbs[key]
        photo = None
        if PIL_AVAILABLE and path:
            try:
                img = Image.open(path).convert("RGB")
                w, h = img.size
                side = min(w, h)
                img = img.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
                photo = ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS))
            except Exception:
                photo = None
        self._album_thumbs[key] = photo
        return photo

    def _draw_albums(self):
        c, t = self.albums_canvas, self.theme
        c.delete("all")
        c.configure(bg=t["PANEL"])
        dim = blend_hex(t["PANEL"], t["TEXT"], 0.55)
        if not self.albums:
            c.create_text(
                16, 16, anchor="nw", fill=dim, font=("Consolas", 10), width=520,
                text="No albums found.\n\nAn album is a folder with songs and one picture in it. Put it "
                     "next to the app or inside an \"Albums\" folder, or use ••• > Choose albums folder...")
            c.configure(scrollregion=(0, 0, 1, self.ALBUM_H))
            self.root.after(20, self._update_albums_scrollbar)
            return
        cw, cv = self.ALBUM_CARD_W, self.ALBUM_COVER
        x = 10
        for i, alb in enumerate(self.albums):
            tag = f"alb{i}"
            rect = c.create_rectangle(x, 6, x + cw, self.ALBUM_H - 6, fill=t["PANEL"],
                                      outline=t["PANEL"], width=2, tags=(tag,))
            ix = x + (cw - cv) // 2
            photo = self._album_thumb(alb.get("cover"))
            if photo is not None:
                c.create_image(ix, 14, image=photo, anchor="nw", tags=(tag,))
                c.create_rectangle(ix, 14, ix + cv, 14 + cv, outline=t["RING_BLUE"], tags=(tag,))
            else:
                c.create_rectangle(ix, 14, ix + cv, 14 + cv, fill=blend_hex(t["PANEL"], t["RED"], 0.25),
                                   outline=t["RING_BLUE"], tags=(tag,))
                c.create_text(ix + cv / 2, 14 + cv / 2, text="♪", fill=t["RED_BRIGHT"],
                              font=("Consolas", 30, "bold"), tags=(tag,))
            name = alb["name"] if len(alb["name"]) <= 26 else alb["name"][:25] + "…"
            c.create_text(x + cw / 2, 14 + cv + 6, text=name, width=cw - 8, anchor="n", justify="center",
                          fill=t["TEXT"], font=("Consolas", 9, "bold"), tags=(tag,))
            n = len(alb["songs"])
            c.create_text(x + cw / 2, self.ALBUM_H - 22, text=f"{n} track{'s' if n != 1 else ''}",
                          fill=dim, font=("Consolas", 8), tags=(tag,))

            def enter(_e, r=rect):
                c.itemconfigure(r, outline=t["RED_BRIGHT"], fill=blend_hex(t["PANEL"], t["RED"], 0.18))
                c.configure(cursor="hand2")

            def leave(_e, r=rect):
                c.itemconfigure(r, outline=t["PANEL"], fill=t["PANEL"])
                c.configure(cursor="")

            c.tag_bind(tag, "<Enter>", enter)
            c.tag_bind(tag, "<Leave>", leave)
            c.tag_bind(tag, "<Button-1>", lambda e, a=alb: self._open_album(a, True))
            c.tag_bind(tag, "<Button-3>", lambda e, a=alb: self._album_right_click(e, a))
            if sys.platform == "darwin":
                c.tag_bind(tag, "<Button-2>", lambda e, a=alb: self._album_right_click(e, a))
            x += cw + 12
        c.configure(scrollregion=(0, 0, x, self.ALBUM_H))
        self.root.after(20, self._update_albums_scrollbar)

    def _update_albums_scrollbar(self):
        c, bar = self.albums_canvas, self.albums_hbar
        try:
            x0, x1 = c.xview()
        except Exception:
            return
        if x0 <= 0.0 and x1 >= 1.0:
            bar.pack_forget()
        elif not bar.winfo_ismapped():
            bar.pack(fill="x")

    def _album_right_click(self, event, album):
        self._menu_album = album
        try:
            self.album_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.album_menu.grab_release()

    def _open_album(self, album, play=True):
        if not album or not album.get("songs"):
            return
        paths = album["songs"]
        norm = {os.path.normcase(p) for p in paths}
        have = {os.path.normcase(e.get("path", "")) for e in self.playlist}
        new = [p for p in paths if os.path.normcase(p) not in have]
        if new:
            self._append_paths(new)
        cover = album.get("cover")
        first = None
        for i, e in enumerate(self.playlist):
            key = os.path.normcase(e.get("path", ""))
            if key in norm:
                if cover:
                    e["album_cover"] = cover
                    self._cover_pil_cache.pop(e.get("path", ""), None)
                if key == os.path.normcase(paths[0]):
                    first = i
        self._save_session()
        if play and first is not None:
            self.play_index(first)

    def _open_folder(self, d):
        try:
            if sys.platform.startswith("win"):
                os.startfile(d)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", d])
            else:
                subprocess.Popen(["xdg-open", d])
        except Exception as e:
            messagebox.showerror("Open folder", f"Could not open:\n{d}\n\n{e}")

    def _popup_more(self):
        b = self.more_btn
        try:
            self.more_menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        finally:
            self.more_menu.grab_release()

    def _on_upnext_double(self, event):
        iid = self.upnext.identify_row(event.y)
        if iid and iid != "empty":
            self.play_index(int(iid))

    def _sync_mode_buttons(self):
        self.shuffle_btn.icon_active = self.shuffle_on
        self.repeat_btn.icon_active = self.repeat_mode != 0
        self.repeat_btn.icon_kind = "repeat1" if self.repeat_mode == 2 else "repeat"
        self.shuffle_btn.redraw()
        self.repeat_btn.redraw()

    def toggle_shuffle(self):
        self.shuffle_on = not self.shuffle_on
        self._sync_mode_buttons()
        self._save_session()

    def cycle_repeat(self):
        self.repeat_mode = {1: 2, 2: 0, 0: 1}[self.repeat_mode]
        self._sync_mode_buttons()
        self._save_session()

    def _set_play_icon(self, playing):
        self.play_btn.icon_kind = "pause" if playing else "play"
        self.play_btn.redraw()


    def _current_entry(self):
        i = self.current_index
        if i is not None and 0 <= i < len(self.playlist):
            return self.playlist[i]
        return None

    def _track_meta(self, entry):
        empty = {"title": "", "artist": "", "album": "", "source": ""}
        if not entry:
            return empty
        path = entry.get("path", "")
        cached = self._meta_cache.get(path)
        if cached is not None:
            return cached
        raw = self._display_title(entry)
        source = ""
        m = re.search(r"\s*\(([A-Za-z]+)\)\s*$", raw)
        if m and m.group(1).lower() in ("youtube", "soundcloud", "spotify", "bandcamp", "tiktok"):
            source = m.group(1).title()
            raw = raw[:m.start()].rstrip()
        tag_title, tag_artist, tag_album = read_song_tags(path)
        title, artist = raw, ""
        if " - " in raw:
            title, artist = [x.strip() for x in raw.rsplit(" - ", 1)]
        meta = {"title": tag_title or title or raw,
                "artist": tag_artist or artist,
                "album": tag_album or "",
                "source": source}
        self._meta_cache[path] = meta
        return meta

    def _load_cover_pil(self, entry):
        if not PIL_AVAILABLE or not entry:
            return None
        path = entry.get("path", "")
        if path in self._cover_pil_cache:
            return self._cover_pil_cache[path]
        img = None
        try:
            img_path = (entry.get("image") or "").strip()
            if not (img_path and os.path.isfile(img_path)):
                img_path = find_song_image(entry)
            if img_path and os.path.isfile(img_path):
                img = Image.open(img_path).convert("RGB")
            else:
                raw = read_embedded_cover(path)
                if raw:
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                else:
                    d = entry.get("album_cover")
                    if not (d and os.path.isfile(d)):
                        d = find_default_image()
                    if d and os.path.isfile(d):
                        img = Image.open(d).convert("RGB")
            if img is not None:
                img.thumbnail((512, 512))
        except Exception:
            img = None
        self._cover_pil_cache[path] = img
        return img

    def _art_photo(self, size):
        pil = self._cover_pil
        if pil is None or not PIL_AVAILABLE:
            return None
        key = (self._cover_key, size)
        photo = self._art_cache.get(key)
        if photo is None:
            try:
                w, h = pil.size
                side = min(w, h)
                sq = pil.crop(((w - side) // 2, (h - side) // 2,
                               (w + side) // 2, (h + side) // 2)).resize((size, size), Image.LANCZOS)
                photo = ImageTk.PhotoImage(sq)
            except Exception:
                return None
            self._art_cache[key] = photo
        return photo

    def _cover_backdrop(self, w, h):
        pil = self._cover_pil
        if pil is None or not PIL_AVAILABLE:
            return None
        key = (self._cover_key, w, h)
        if self._backdrop_cache and self._backdrop_cache[0] == key:
            return self._backdrop_cache[1]
        try:
            small = pil.copy()
            small.thumbnail((160, 160))
            small = small.filter(ImageFilter.GaussianBlur(5))
            iw, ih = small.size
            scale = max(w / iw, h / ih)
            big = small.resize((max(1, round(iw * scale)), max(1, round(ih * scale))), Image.BILINEAR)
            left, top = (big.width - w) // 2, (big.height - h) // 2
            big = big.crop((left, top, left + w, top + h))
            big = ImageEnhance.Brightness(big).enhance(0.38)
            photo = ImageTk.PhotoImage(big)
        except Exception:
            return None
        self._backdrop_cache = (key, photo)
        return photo

    def _font(self, size, weight="normal"):
        key = (size, weight)
        f = self._fonts.get(key)
        if f is None:
            import tkinter.font as tkfont
            f = tkfont.Font(family="Consolas", size=max(7, round(size * FONT_SCALE)), weight=weight)
            self._fonts[key] = f
        return f

    def _fit(self, text, font, maxw):
        if maxw <= 20:
            return ""
        key = (text, id(font), int(maxw))
        r = self._fit_cache.get(key)
        if r is not None:
            return r
        r = text
        if font.measure(r) > maxw:
            while r and font.measure(r + "…") > maxw:
                r = r[:-1]
            r = r.rstrip() + "…"
        if len(self._fit_cache) > 400:
            self._fit_cache.clear()
        self._fit_cache[key] = r
        return r

    def _np_layout(self, w, h):
        pad = S(22)
        art = max(S(90), min(190, h - 2 * pad))
        ax, ay = pad, (h - art) // 2
        tx = ax + art + 26
        x1 = max(tx + 140, int(w * 0.62))
        return {"art": art, "ax": ax, "ay": ay, "tx": tx, "x1": x1}

    def _draw_now_playing(self, w, h, lay, frac):
        c, t = self.canvas, self.theme
        art, ax, ay, tx, x1 = lay["art"], lay["ax"], lay["ay"], lay["tx"], lay["x1"]
        s = art / 190.0
        maxw = x1 - tx
        text_col = t["TEXT"]

        photo = self._art_photo(art)
        if photo is not None:
            c.create_image(ax, ay, anchor="nw", image=photo)
        else:
            c.create_rectangle(ax, ay, ax + art, ay + art, fill=t["PANEL"], outline="")
            c.create_text(ax + art / 2, ay + art / 2, text="♫", fill=t["RED_BRIGHT"],
                          font=("Consolas", max(20, int(art / 3)), "bold"))
        c.create_rectangle(ax - 1, ay - 1, ax + art, ay + art, outline=t["RED_BRIGHT"], width=2)

        c.create_text(tx, ay + 10 * s, anchor="w", text="♫  Now Playing",
                      fill=t["RED_BRIGHT"], font=self._font(17, "bold"))
        entry = self._current_entry()
        meta = self._track_meta(entry) if entry else None
        title = meta["title"] if meta else (self.status_label.text or "No song loaded")
        f_title = self._font(15, "bold")
        c.create_text(tx, ay + 46 * s, anchor="w", text=self._fit(title, f_title, maxw),
                      fill=text_col, font=f_title)

        y = ay + 84 * s
        f_line = self._font(11)
        if meta:
            for kind, key in (("person", "artist"), ("disc", "album"), ("video", "source")):
                val = meta[key]
                if not val:
                    continue
                self._draw_glyph(c, kind, tx + 9, y, t["RED_BRIGHT"], 0.85)
                c.create_text(tx + 28, y, anchor="w", text=self._fit(val, f_line, maxw - 28),
                              fill=text_col, font=f_line)
                y += 26 * s

        py = ay + art * 0.86
        c.create_line(tx, py, x1, py, fill=blend_hex(t["BG"], t["TEXT"], 0.28),
                      width=5, capstyle="round")
        kx = tx + (x1 - tx) * frac
        if frac > 0:
            c.create_line(tx, py, kx, py, fill=t["RED_BRIGHT"], width=5, capstyle="round")
        c.create_oval(kx - 7, py - 7, kx + 7, py + 7, fill="#ffffff",
                      outline=t["RED_BRIGHT"], width=2)
        f_time = self._font(11)
        c.create_text(tx, py + 22, anchor="w", text=self._time_text[0], fill=text_col, font=f_time)
        c.create_text(x1, py + 22, anchor="e", text=self._time_text[1], fill=text_col, font=f_time)
        self._progress_geom = (tx, x1, py)

    def _refresh_info_panel(self):
        c = getattr(self, "info_canvas", None)
        if c is None:
            return
        t = self.theme
        c.delete("all")
        c.configure(bg=t["PANEL"])
        w = c.winfo_width()
        if w <= 1:
            w = 330
        h = int(c["height"])
        art = max(56, min(96, h - 14))
        ax, ay = 14, (h - art) // 2
        photo = self._art_photo(art)
        if photo is not None:
            c.create_image(ax, ay, anchor="nw", image=photo)
        else:
            c.create_rectangle(ax, ay, ax + art, ay + art, fill=t["BG"], outline="")
            c.create_text(ax + art / 2, ay + art / 2, text="♫", fill=t["RED_BRIGHT"],
                          font=("Consolas", 28, "bold"))
        c.create_rectangle(ax - 1, ay - 1, ax + art, ay + art, outline=t["RED_BRIGHT"], width=2)

        entry = self._current_entry()
        meta = self._track_meta(entry) if entry else None
        tx = ax + art + 16
        maxw = w - tx - 12
        f_title, f_line = self._font(11, "bold"), self._font(10)
        y = ay + 10
        if meta is None:
            c.create_text(tx, y, anchor="w", text=self._fit("No song loaded", f_title, maxw),
                          fill=t["TEXT"], font=f_title)
            return
        c.create_text(tx, y, anchor="w", text=self._fit(meta["title"], f_title, maxw),
                      fill=t["TEXT"], font=f_title)
        y += 22
        for kind, key in (("person", "artist"), ("disc", "album"), ("video", "source")):
            val = meta[key]
            if not val:
                continue
            self._draw_glyph(c, kind, tx + 6, y, t["RED_BRIGHT"], 0.7)
            c.create_text(tx + 20, y, anchor="w", text=self._fit(val, f_line, maxw - 20),
                          fill=t["TEXT"], font=f_line)
            y += 18

    def _draw_deco(self):
        c = getattr(self, "deco_canvas", None)
        if c is None:
            return
        t = self.theme
        c.delete("all")
        c.configure(bg=t["PANEL"], highlightbackground=t["RING_BLUE"])
        w = c.winfo_width()
        if w <= 1:
            w = 340
        h = int(c["height"])
        for fx, fy, sz in ((0.08, 0.30, 0.9), (0.93, 0.25, 0.8), (0.52, 0.85, 0.5), (0.80, 0.72, 0.4)):
            self._draw_glyph(c, "sparkle", w * fx, h * fy, t["RED_BRIGHT"], sz)
        c.create_text(w / 2, h / 2, text="また ね ♡", fill=t["RED_BRIGHT"],
                      font=("Yu Gothic UI", 20, "italic"))

    def _refresh_upnext(self):
        tree = getattr(self, "upnext", None)
        if tree is None:
            return
        y_top = tree.yview()[0]
        tree.delete(*tree.get_children())
        start = self.current_index if self.current_index is not None else 0
        rows = list(range(start, min(len(self.playlist), start + 80)))
        if not rows:
            tree.insert("", "end", iid="empty", values=("", "Nothing queued", ""), tags=("empty",))
            return
        for k, i in enumerate(rows):
            entry = self.playlist[i]
            is_current = (i == self.current_index and self.is_playing)
            if is_current:
                marker = "⏸" if self.is_paused else "▶"
                tag = "playing"
            else:
                marker = f"{i + 1}."
                tag = "odd" if k % 2 else "even"
            length = entry.get("duration")
            tree.insert("", "end", iid=str(i),
                        values=(marker, self._display_title(entry),
                                self._format_time(length) if length else "--:--"),
                        tags=(tag,))
        tree.yview_moveto(y_top)


    def _canvas_seek_press(self, e):
        g = self._progress_geom
        if not g or not self.duration:
            return
        x0, x1, py = g
        if abs(e.y - py) <= 14 and x0 - 8 <= e.x <= x1 + 8:
            self.seek_dragging = True
            self._canvas_seek_move(e)

    def _canvas_seek_move(self, e):
        if not self.seek_dragging or not self._progress_geom or not self.duration:
            return
        x0, x1, _ = self._progress_geom
        frac = min(1.0, max(0.0, (e.x - x0) / max(1, x1 - x0)))
        self.progress_var.set(frac * self.duration)

    def _canvas_seek_release(self, e):
        if not self.seek_dragging:
            return
        self._canvas_seek_move(e)
        self.seek_dragging = False
        self._seek_to(float(self.progress_var.get()))


    def _style_tracklist_widgets(self):
        t = self.theme
        for tree in (self.tracklist, self.upnext):
            tree.tag_configure("even", background=t["PANEL"])
            tree.tag_configure("odd", background=blend_hex(t["PANEL"], t["TEXT"], 0.06))
            tree.tag_configure(
                "playing", background=blend_hex(t["PANEL"], t["RED"], 0.30),
                foreground=t["RED_BRIGHT"], font=("Consolas", 10, "bold"))
            tree.tag_configure("empty", background=t["PANEL"], foreground="#9aa0b4")
        self.drop_line.configure(bg=t["RED_BRIGHT"])
        for menu in (self.track_menu, self.more_menu, self.album_menu, self.lyrics_menu):
            menu.configure(
                bg=t["PANEL"], fg=t["TEXT"], activebackground=t["RED"],
                activeforeground=t.get("ON_RED", "white"), bd=0, font=("Consolas", 9))

    @staticmethod
    def _display_title(entry):
        return os.path.splitext(entry.get("name") or os.path.basename(entry.get("path", "")))[0]

    @staticmethod
    def _format_total(seconds):
        seconds = max(0, int(seconds or 0))
        hours, rem = divmod(seconds, 3600)
        minutes, secs = divmod(rem, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"

    def _refresh_tracklist(self, select=None):
        tree = self.tracklist
        keep_selection = [i for i in tree.selection() if i != "empty"]
        y_top = tree.yview()[0]
        tree.delete(*tree.get_children())

        query = self.search_var.get().strip().lower()
        shown = 0
        for i, entry in enumerate(self.playlist):
            title = self._display_title(entry)
            if query and query not in title.lower():
                continue
            is_current = (i == self.current_index and self.is_playing)
            if is_current:
                marker = "⏸" if self.is_paused else "▶"
                tag = "playing"
            else:
                marker = str(i + 1)
                tag = "odd" if shown % 2 else "even"
            length = entry.get("duration")
            time_text = self._format_time(length) if length else "--:--"
            tree.insert("", "end", iid=str(i), values=(marker, title, time_text), tags=(tag,))
            shown += 1

        if shown == 0:
            msg = "No tracks match your search" if query else "No tracks yet - click Add MP3s or Add Folder"
            tree.insert("", "end", iid="empty", values=("", msg, ""), tags=("empty",))

        wanted = [str(i) for i in select] if select is not None else keep_selection
        wanted = [i for i in wanted if tree.exists(i)]
        if wanted:
            tree.selection_set(wanted)
        if select:
            first = str(select[0])
            if tree.exists(first):
                tree.see(first)
        else:
            tree.yview_moveto(y_top)

        total_tracks = len(self.playlist)
        if query:
            summary = f"{shown} of {total_tracks} tracks match"
        else:
            known = sum((e.get("duration") or 0) for e in self.playlist)
            partial = "+" if any(not e.get("duration") for e in self.playlist) else ""
            noun = "track" if total_tracks == 1 else "tracks"
            summary = f"{total_tracks} {noun}"
            if total_tracks:
                summary += f"  ·  {self._format_total(known)}{partial} total"
        self.track_count_label.config(text=summary)
        self._refresh_upnext()

    def _clear_search(self):
        self.search_var.set("")

    def _selected_indexes(self):
        return sorted(int(i) for i in self.tracklist.selection() if i != "empty")

    def _play_selected(self):
        sel = self._selected_indexes()
        if sel:
            self.play_index(sel[0])

    def _on_double_click(self, event):
        iid = self.tracklist.identify_row(event.y)
        if iid and iid != "empty":
            self.play_index(int(iid))


    def _apply_song_image(self, image_value):
        sel = self._selected_indexes()
        if not sel:
            return
        for i in sel:
            if image_value:
                self.playlist[i]["image"] = image_value
            else:
                self.playlist[i].pop("image", None)
        self._save_session()
        self._cover_pil_cache.clear()
        self._cover_key = object()
        if self.current_index in sel and self.is_playing:
            self.discord.set_playing(self.playlist[self.current_index], self._elapsed(), self.duration) \
                if not self.is_paused else \
                self.discord.set_paused(self.playlist[self.current_index], self._elapsed(), self.duration)

    def _set_song_image(self):
        path = filedialog.askopenfilename(
            title="Pick an image for the selected song(s)",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.gif *.bmp"), ("All files", "*.*")])
        if path:
            self._apply_song_image(path)

    def _set_song_image_url(self):
        url = simpledialog.askstring("Song image", "Paste a direct image link (https://...):",
                                     parent=self.root)
        if url and url.strip().lower().startswith("http"):
            self._apply_song_image(url.strip())

    def _clear_song_image(self):
        self._apply_song_image(None)

    def _choose_image_folder(self):
        d = filedialog.askdirectory(title="Pick the folder that holds your song pictures")
        if d:
            set_custom_image_folder(d)
            self._cover_pil_cache.clear()
            self._cover_key = object()
            self.discord.refresh()

    def _check_song_image(self):
        sel = self._selected_indexes()
        if not sel:
            return
        entry = self.playlist[sel[0]]
        set_img = (entry.get("image") or "").strip()
        found = set_img or find_song_image(entry)
        tag = read_song_tags(entry["path"])[0]
        lines = [
            "Song file: " + str(entry.get("name")),
            "Looking for a picture named: " + os.path.splitext(entry.get("name") or "")[0]
            + (f"   (or the tag title: {tag})" if tag else ""),
            "",
            "Your images folder: " + (get_custom_image_folder() or "(none chosen)"),
            "song_images folder: " + song_images_dir(),
            "",
            ("Picture found: " + found) if found else "Picture found: NONE (name must match the song's file name)",
            "",
            self._discord_image_status(entry),
            "",
            "Discord connected: " + ("yes" if self.discord.connected else
                                     "NO - is Discord open on desktop, and is pypresence installed?"),
        ]
        messagebox.showinfo("Check song image", "\n".join(lines))

    def _discord_image_status(self, entry):
        try:
            url, key, loader = self.discord._resolve_image(entry)
        except Exception as e:
            return f"Discord picture: error ({e})"
        if url:
            return "Discord picture link (paste it in a browser to test it):\n" + url
        if key and time.time() - self.discord._failed.get(key, 0) < 60:
            return "Discord picture: UPLOAD FAILED (image host unreachable) - using the default icon"
        if key:
            return "Discord picture: not uploaded yet - click Check again in a few seconds"
        return "Discord picture: none found - using the default icon"

    def _open_song_images_folder(self):
        d = song_images_dir()
        try:
            if sys.platform.startswith("win"):
                os.startfile(d)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", d])
            else:
                subprocess.Popen(["xdg-open", d])
        except Exception as e:
            messagebox.showerror("song_images", f"Could not open the folder:\n{d}\n\n{e}")

    def _on_track_right_click(self, event):
        iid = self.tracklist.identify_row(event.y)
        if not iid or iid == "empty":
            return
        if iid not in self.tracklist.selection():
            self.tracklist.selection_set(iid)
        try:
            self.track_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.track_menu.grab_release()

    def _reindex_current(self, current_entry):
        if current_entry is None:
            return
        for i, e in enumerate(self.playlist):
            if e is current_entry:
                self.current_index = i
                return

    def _move_track(self, src, dst):
        current = self.playlist[self.current_index] if self.current_index is not None else None
        entry = self.playlist.pop(src)
        self.playlist.insert(dst, entry)
        self._reindex_current(current)
        self._refresh_tracklist(select=[dst])

    def _move_selected(self, delta):
        if self.search_var.get().strip():
            return
        sel = self._selected_indexes()
        if not sel:
            return
        if (delta < 0 and sel[0] == 0) or (delta > 0 and sel[-1] == len(self.playlist) - 1):
            return
        current = self.playlist[self.current_index] if self.current_index is not None else None
        for i in (sel if delta < 0 else reversed(sel)):
            self.playlist[i], self.playlist[i + delta] = self.playlist[i + delta], self.playlist[i]
        self._reindex_current(current)
        self._refresh_tracklist(select=[i + delta for i in sel])


    def _on_track_press(self, event):
        iid = self.tracklist.identify_row(event.y)
        can_drag = bool(iid) and iid != "empty" and not self.search_var.get().strip()
        self._drag_iid = iid if can_drag else None
        self._drag_active = False
        self._drag_start_y = event.y

    def _on_track_drag(self, event):
        if self._drag_iid is None:
            return
        if not self._drag_active and abs(event.y - self._drag_start_y) < 6:
            return
        self._drag_active = True
        self.tracklist.configure(cursor="fleur")

        if event.y < 20:
            self.tracklist.yview_scroll(-1, "units")
        elif event.y > self.tracklist.winfo_height() - 20:
            self.tracklist.yview_scroll(1, "units")

        target = self.tracklist.identify_row(event.y)
        if target and target != "empty":
            box = self.tracklist.bbox(target)
            if box:
                moving_down = int(target) > int(self._drag_iid)
                y = box[1] + box[3] - 1 if moving_down else box[1]
                self.drop_line.place(x=0, y=y, relwidth=1, height=2)
                return
        self.drop_line.place_forget()

    def _on_track_release(self, event):
        self.drop_line.place_forget()
        self.tracklist.configure(cursor="")
        src_iid, was_drag = self._drag_iid, self._drag_active
        self._drag_iid, self._drag_active = None, False
        if src_iid is None or not was_drag or not self.playlist:
            return
        target = self.tracklist.identify_row(event.y)
        if target == "empty":
            return
        if target:
            dst = int(target)
        else:
            dst = len(self.playlist) - 1 if event.y > self.tracklist.winfo_height() / 2 else 0
        src = int(src_iid)
        if dst != src:
            self._move_track(src, dst)


    def _safe_after(self, fn):
        try:
            self.root.after(0, fn)
        except Exception:
            pass

    def _start_duration_scan(self):
        if self._duration_scanning:
            return
        self._duration_scanning = True
        threading.Thread(target=self._duration_scan_worker, daemon=True).start()

    def _duration_scan_worker(self):
        try:
            done = 0
            while True:
                pending = [
                    e for e in list(self.playlist)
                    if e.get("path") and not e.get("duration")
                    and (e.get("path") not in self._duration_cache
                         or self._duration_cache[e["path"]])
                ]
                if not pending:
                    break
                for entry in pending:
                    path = entry.get("path")
                    if not path:
                        continue
                    if path not in self._duration_cache:
                        self._duration_cache[path] = get_track_length(path)
                    if self._duration_cache[path]:
                        entry["duration"] = self._duration_cache[path]
                    done += 1
                    if done % 5 == 0:
                        self._safe_after(self._refresh_tracklist)
        finally:
            self._duration_scanning = False
            self._safe_after(self._refresh_tracklist)

    def _build_theme_page(self, parent):
        header = tk.Frame(parent, bg=ICE_BG)
        header.pack(fill="x", pady=(20, 4))
        tk.Label(header, text="THEME SETTINGS", bg=ICE_BG, fg=ICE_BRIGHT,
                  font=("Consolas", 18, "bold")).pack()
        tk.Label(header, text="Pick a color theme for the player page",
                  bg=ICE_BG, fg=ICE_TEXT, font=("Consolas", 9)).pack(pady=(4, 0))

        list_container = tk.Frame(parent, bg=ICE_BG)
        list_container.pack(fill="both", expand=True, padx=28, pady=18)

        self.theme_checkmarks = {}

        for name, colors in THEMES.items():
            row = tk.Frame(list_container, bg=ICE_PANEL, highlightthickness=1,
                            highlightbackground=ICE_ACCENT)
            row.pack(fill="x", pady=6)

            swatch = tk.Canvas(row, width=32, height=32, bg=ICE_PANEL,
                                highlightthickness=0)
            swatch.pack(side="left", padx=12, pady=10)
            swatch.create_oval(3, 3, 29, 29, fill=colors["RED_BRIGHT"],
                                outline=colors["RING_BLUE"], width=2)

            tk.Label(row, text=name, bg=ICE_PANEL, fg=ICE_BRIGHT,
                      font=("Consolas", 11, "bold")).pack(side="left", padx=8)

            check = tk.Label(row, text="", bg=ICE_PANEL, fg=ICE_ACCENT,
                              font=("Consolas", 10, "bold"))
            check.pack(side="right", padx=12)
            self.theme_checkmarks[name] = check

            btn = tk.Button(
                row, text="Apply", command=lambda n=name: self._apply_theme(n),
                bg=ICE_PANEL, fg=ICE_BRIGHT,
                activebackground=ICE_ACCENT, activeforeground=ICE_BG,
                highlightbackground=ICE_ACCENT, highlightthickness=1, bd=0,
                font=("Consolas", 9, "bold"), padx=12, pady=4, cursor="hand2",
            )
            btn.pack(side="right", padx=12)

        tk.Label(parent, text="Your theme is remembered next time you open the app.",
                  bg=ICE_BG, fg=ICE_TEXT, font=("Consolas", 8)).pack(pady=(0, 16))

        self._refresh_theme_page_selection()

    def _refresh_theme_page_selection(self):
        if not hasattr(self, "theme_checkmarks"):
            return
        for name, check_label in self.theme_checkmarks.items():
            check_label.config(text="✓ Active" if name == self.theme_name else "")

    def _apply_theme(self, name):
        if name not in THEMES or name == self.theme_name:
            return
        self.theme_name = name
        self.theme = dict(THEMES[name])

        self.root.configure(bg=self.theme["BG"])
        self.page_backdrop.configure(bg=self.theme["BG"])
        self._configure_ttk_styles(ttk.Style())

        for widget, role in self.themed_widgets:
            try:
                if role in ("frame",):
                    widget.configure(bg=self.theme["BG"])
                elif role == "header":
                    widget.configure(bg=self.theme["BG"], fg=self.theme["RED_BRIGHT"])
                elif role in ("dim", "text"):
                    widget.configure(bg=self.theme["BG"])
                    if role == "text":
                        widget.configure(fg=self.theme["TEXT"])
                elif role == "button":
                    widget.btn_transparent = False
                    widget.configure(
                        image="", text=getattr(widget, "btn_text", ""),
                        bg=self.theme["PANEL"], fg=self.theme["TEXT"],
                        highlightbackground=self.theme["RED"],
                        highlightcolor=self.theme["RED"],
                        highlightthickness=1, bd=0,
                    )
                elif role == "canvas":
                    widget.configure(bg=self.theme["BG"],
                                     highlightbackground=self.theme["RING_BLUE"])
                elif role == "redraw":
                    widget.redraw()
                elif role in ("ptext", "pdim", "panelframe"):
                    widget.configure(bg=self.theme["PANEL"])
                    if role == "ptext":
                        widget.configure(fg=self.theme["TEXT"])
                elif role == "cardtitle":
                    widget.configure(bg=self.theme["PANEL"], fg=self.theme["RED_BRIGHT"])
                elif role == "sep":
                    widget.configure(bg=self.theme["RING_BLUE"])
                elif role == "entry":
                    widget.configure(
                        bg=self.theme["PANEL"], fg=self.theme["TEXT"],
                        insertbackground=self.theme["TEXT"],
                        highlightbackground=self.theme["RING_BLUE"],
                        highlightcolor=self.theme["RED"],
                    )
                elif role == "treewrap":
                    widget.configure(
                        bg=self.theme["PANEL"],
                        highlightbackground=self.theme["RING_BLUE"],
                        highlightcolor=self.theme["RED"],
                    )
            except Exception:
                pass

        self._refresh_theme_page_selection()
        self._style_tracklist_widgets()
        self._load_background_for_current_theme()
        self._backdrop_cache = None
        self._refresh_info_panel()
        self._draw_deco()

        if name == SUNSET_THEME_NAME:
            self._last_dynamic_layout_size = None
            self.root.after(30, self._refresh_sunset_glass_ui)
        else:
            self._clear_sunset_glass_ui()

        self._save_session()

    def _on_canvas_resize(self, _event):
        self.star_points = None
        self.snowflakes = None
        self.bg_photo_size = None

    def _load_background_for_current_theme(self):
        path = get_background_path_for_theme(self.theme_name)
        if path not in self._bg_image_cache:
            image = None
            if PIL_AVAILABLE and os.path.exists(path):
                try:
                    image = Image.open(path).convert("RGB")
                except Exception as e:
                    print(f"Could not load background image {path}:", e)
            self._bg_image_cache[path] = image
        self.bg_image_pil = self._bg_image_cache[path]
        self.bg_photo = None
        self.bg_photo_size = None

    def _ensure_background(self, w, h):
        if self.bg_image_pil is None:
            return
        if self.bg_photo_size == (w, h) and self.bg_photo is not None:
            return
        iw, ih = self.bg_image_pil.size
        scale = max(w / iw, h / ih)
        new_w, new_h = max(1, round(iw * scale)), max(1, round(ih * scale))
        resized = self.bg_image_pil.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - w) // 2
        top = (new_h - h) // 2
        cropped = resized.crop((left, top, left + w, top + h))
        darkened = ImageEnhance.Brightness(cropped).enhance(0.35)
        self.bg_photo = ImageTk.PhotoImage(darkened)
        self.bg_photo_size = (w, h)


    def _on_player_tab_resize(self, event):
        size = (event.width, event.height)
        if size == self._last_dynamic_layout_size:
            return
        self._last_dynamic_layout_size = size
        if self.theme_name == SUNSET_THEME_NAME:
            self.root.after(30, self._refresh_sunset_glass_ui)

    def _ensure_sunset_full_background(self, w, h):
        if not (PIL_AVAILABLE and self.bg_image_pil is not None):
            return None
        if self._sunset_full_bg_size == (w, h) and self._sunset_full_bg_pil is not None:
            return self._sunset_full_bg_pil
        iw, ih = self.bg_image_pil.size
        scale = max(w / iw, h / ih)
        new_w, new_h = max(1, round(iw * scale)), max(1, round(ih * scale))
        resized = self.bg_image_pil.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - w) // 2
        top = (new_h - h) // 2
        self._sunset_full_bg_pil = resized.crop((left, top, left + w, top + h))
        self._sunset_full_bg_size = (w, h)
        return self._sunset_full_bg_pil

    @staticmethod
    def _load_ui_font(size):
        for name in ("consolab.ttf", "Consolas Bold.ttf", "DejaVuSansMono-Bold.ttf",
                     "Menlo-Bold.ttf", "Courier New Bold.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _widget_bbox_in_tab(self, widget):
        try:
            bx = self.page_backdrop.winfo_rootx()
            by = self.page_backdrop.winfo_rooty()
            x = widget.winfo_rootx() - bx
            y = widget.winfo_rooty() - by
            w = widget.winfo_width()
            h = widget.winfo_height()
            if w <= 1 or h <= 1:
                return None
            return (x, y, w, h)
        except Exception:
            return None

    def _composite_glass_image(self, bbox, tint_rgba, text=None, font_size=13):
        x, y, w, h = bbox
        full_w, full_h = self.page_backdrop.winfo_width(), self.page_backdrop.winfo_height()
        base = self._ensure_sunset_full_background(max(full_w, 1), max(full_h, 1))
        if base is None:
            return None
        left = max(0, min(x, base.width - 1))
        top = max(0, min(y, base.height - 1))
        right = max(left + 1, min(x + w, base.width))
        bottom = max(top + 1, min(y + h, base.height))
        crop = base.crop((left, top, right, bottom)).convert("RGBA")

        tint = Image.new("RGBA", crop.size, tint_rgba)
        glass = Image.alpha_composite(crop, tint)

        if text:
            draw = ImageDraw.Draw(glass)
            font = self._load_ui_font(font_size)
            try:
                tb = draw.textbbox((0, 0), text, font=font)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
            except Exception:
                try:
                    tw, th = draw.textsize(text, font=font)
                except Exception:
                    tw, th = len(text) * font_size * 0.6, font_size
            tx, ty = (glass.width - tw) / 2, (glass.height - th) / 2 - 1
            draw.text((tx + 1, ty + 1), text, font=font, fill=(0, 0, 0, 160))
            draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))

        return ImageTk.PhotoImage(glass)

    def _refresh_sunset_glass_ui(self):
        if self.theme_name != SUNSET_THEME_NAME or not PIL_AVAILABLE or self.bg_image_pil is None:
            return
        w = self.page_backdrop.winfo_width()
        h = self.page_backdrop.winfo_height()
        if w <= 1 or h <= 1:
            return

        full = self._ensure_sunset_full_background(w, h)
        if full is None:
            return
        backdrop_photo = ImageTk.PhotoImage(full)
        self._sunset_photo_cache["__backdrop__"] = backdrop_photo
        self.page_backdrop.configure(image=backdrop_photo)

        for widget, role in self.themed_widgets:
            if role != "button":
                continue
            bbox = self._widget_bbox_in_tab(widget)
            if bbox is None:
                continue
            photo = self._composite_glass_image(
                bbox, SUNSET_BUTTON_TINT, text=getattr(widget, "btn_text", ""),
                font_size=11 if getattr(widget, "btn_small", False) else 12,
            )
            if photo is None:
                continue
            self._sunset_photo_cache[id(widget)] = photo
            widget.btn_transparent = True
            widget.configure(image=photo, text="", bg=self.theme["BG"],
                              highlightthickness=0, bd=0)

    def _set_button_text(self, widget, text):
        widget.btn_text = text
        if getattr(widget, "btn_transparent", False):
            bbox = self._widget_bbox_in_tab(widget)
            if bbox is not None:
                photo = self._composite_glass_image(
                    bbox, SUNSET_BUTTON_TINT, text=text,
                    font_size=11 if getattr(widget, "btn_small", False) else 12,
                )
                if photo is not None:
                    self._sunset_photo_cache[id(widget)] = photo
                    widget.configure(image=photo)
        else:
            widget.configure(text=text)

    def _clear_sunset_glass_ui(self):
        self.page_backdrop.configure(image="")
        self._sunset_photo_cache.clear()
        for widget, role in self.themed_widgets:
            if role == "button":
                widget.btn_transparent = False
                widget.configure(image="", text=getattr(widget, "btn_text", ""),
                                  bg=self.theme["PANEL"], fg=self.theme["TEXT"],
                                  highlightthickness=1, bd=0)


    def _append_paths(self, paths):
        for p in paths:
            self.playlist.append({"path": p, "name": os.path.basename(p)})
        self._refresh_tracklist()
        self._start_duration_scan()

    def add_default_songs(self, quiet=False):
        paths = default_song_paths()
        if not paths:
            if not quiet:
                messagebox.showinfo("Default Songs", "No default songs were found (looking for a \"Default songs\" folder next to the app).")
            return 0
        have = {os.path.normcase(e.get("path", "")) for e in self.playlist}
        new = [p for p in paths if os.path.normcase(p) not in have]
        if new:
            self._append_paths(new)
        elif not quiet:
            messagebox.showinfo("Default Songs", "All the default songs are already in your playlist.")
        return len(new)

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Add MP3 files",
            filetypes=[("MP3 files", "*.mp3"), ("All audio", "*.mp3 *.wav *.ogg")]
        )
        if paths:
            self._append_paths(paths)

    def add_folder(self):
        folder = filedialog.askdirectory(title="Add every song in a folder")
        if not folder:
            return
        exts = (".mp3", ".wav", ".ogg")
        paths = sorted(
            (os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(exts)),
            key=lambda p: os.path.basename(p).lower(),
        )
        if not paths:
            messagebox.showinfo("Add Folder", "No .mp3, .wav or .ogg files were found in that folder.")
            return
        self._append_paths(paths)

    def _reset_now_playing_display(self):
        self.current_index = None
        self.frames = None
        self.duration = 0.0
        self.progress_var.set(0)
        self.status_label.config(text="No song loaded")

    def remove_selected(self):
        sel = sorted(self._selected_indexes(), reverse=True)
        if not sel:
            return
        cur = self.current_index
        removed_current = cur in sel
        if removed_current:
            self.stop()
        for i in sel:
            del self.playlist[i]
        if removed_current:
            self._reset_now_playing_display()
        elif cur is not None:
            self.current_index = cur - sum(1 for i in sel if i < cur)
        self._refresh_tracklist()

    def clear_playlist(self):
        self.stop()
        self.playlist.clear()
        self._reset_now_playing_display()
        self._refresh_tracklist()

    def save_playlist(self):
        if not self.playlist:
            messagebox.showinfo("Save Playlist", "Playlist is empty.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("Playlist JSON", "*.json")],
            title="Save playlist as"
        )
        if not path:
            return
        with open(path, "w") as f:
            json.dump(self.playlist, f, indent=2)
        messagebox.showinfo("Save Playlist", f"Saved {len(self.playlist)} tracks to:\n{path}")

    def load_playlist(self):
        path = filedialog.askopenfilename(
            filetypes=[("Playlist JSON", "*.json")],
            title="Load playlist"
        )
        if not path:
            return
        try:
            with open(path) as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Load Playlist", f"Could not read playlist:\n{e}")
            return

        missing = []
        self.clear_playlist()
        for entry in data:
            if os.path.exists(entry["path"]):
                self.playlist.append(entry)
            else:
                missing.append(entry["path"])
        self._refresh_tracklist()
        self._start_duration_scan()

        if missing:
            messagebox.showwarning(
                "Some files missing",
                "These files could not be found and were skipped:\n" + "\n".join(missing)
            )


    def _read_session_file(self):
        if not os.path.exists(SESSION_FILE):
            return {}
        try:
            with open(SESSION_FILE) as f:
                return json.load(f)
        except Exception as e:
            print("Could not load session:", e)
            return {}

    def _save_session(self):
        try:
            data = {
                "playlist": self.playlist,
                "current_index": self.current_index,
                "position": self._elapsed() if self.current_index is not None else 0.0,
                "theme": self.theme_name,
                "shuffle": self.shuffle_on,
                "repeat": self.repeat_mode,
                "defaults_loaded": getattr(self, "_defaults_loaded", False),
                "command_key": getattr(self, "command_key", "Shift_R"),
                "noir_applied": True,
                "lyrics_online": getattr(self, "_lyrics_online", True),
            }
            with open(SESSION_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print("Could not save session:", e)

    def _restore_session_playlist(self):
        data = self._session_data
        saved_playlist = data.get("playlist", [])
        for entry in saved_playlist:
            if os.path.exists(entry.get("path", "")):
                self.playlist.append(entry)

        index = data.get("current_index")
        position = data.get("position", 0.0)
        if index is not None and 0 <= index < len(self.playlist):
            self._restore_track(index, position)
        else:
            self._refresh_tracklist()
        self._defaults_loaded = bool(data.get("defaults_loaded"))
        if not self._defaults_loaded and not self.playlist:
            self.add_default_songs(quiet=True)
            self._defaults_loaded = True
            self._save_session()
        elif not self._defaults_loaded:
            self._defaults_loaded = True
        self._start_duration_scan()

    def _restore_track(self, index, position):
        entry = self.playlist[index]
        self.current_index = index

        try:
            playback_path = self._boosted_path(entry["path"])
            pygame.mixer.music.load(playback_path)
            pygame.mixer.music.play()
            pygame.mixer.music.set_pos(position)
            pygame.mixer.music.pause()
        except Exception as e:
            print("Could not restore playback position:", e)
            position = 0.0

        self.is_playing = True
        self.is_paused = True
        self.start_time = time.time() - position
        self.paused_at = position
        self._set_play_icon(False)
        self.status_label.config(text=f"Paused: {entry['name']} (restored)")
        self.frames = None
        self.duration = 0.0
        self._refresh_tracklist(select=[index])

        threading.Thread(target=self._analyze_in_background, args=(entry["path"], index), daemon=True).start()


    def _boosted_path(self, path):
        factor = getattr(self, "boost_var", None)
        factor = factor.get() if factor is not None else 1.0
        if factor <= 1.001 or not PYDUB_AVAILABLE:
            return path
        try:
            audio = AudioSegment.from_file(path)
            gain_db = 20 * np.log10(factor)
            boosted = audio.apply_gain(gain_db)
            tmp_path = os.path.join(APP_DATA_DIR, "_boost_cache.wav")
            boosted.export(tmp_path, format="wav")
            return tmp_path
        except Exception as e:
            print("Boost render failed, playing at normal volume:", e)
            return path

    def _on_boost_preview(self, _value):
        if PYDUB_AVAILABLE:
            self.boost_pct_label.config(text=f"{int(round(self.boost_var.get() * 100))}%")

    def _on_boost_release(self, _event):
        if not PYDUB_AVAILABLE or self.current_index is None:
            return
        was_paused = self.is_paused
        position = self._elapsed()
        entry = self.playlist[self.current_index]
        playback_path = self._boosted_path(entry["path"])
        try:
            pygame.mixer.music.load(playback_path)
            pygame.mixer.music.play()
            pygame.mixer.music.set_pos(position)
            if was_paused:
                pygame.mixer.music.pause()
        except Exception as e:
            print("Could not reapply boost:", e)
            return
        self.start_time = time.time() - position
        self.paused_at = position

    def play_index(self, index):
        going_back, self._going_back = self._going_back, False
        if not (0 <= index < len(self.playlist)):
            return
        if self.current_index is not None and self.current_index != index and not going_back:
            self._history.append(self.current_index)
            del self._history[:-200]
        self.current_index = index
        entry = self.playlist[index]
        self.status_label.config(text=f"Loading: {entry['name']}...")

        playback_path = self._boosted_path(entry["path"])
        pygame.mixer.music.load(playback_path)
        pygame.mixer.music.play()
        self.is_playing = True
        self.is_paused = False
        self.start_time = time.time()
        self.paused_at = 0.0
        self._set_play_icon(True)
        self.frames = None
        self.duration = 0.0
        self.discord.set_playing(entry)
        if len(self.playlist) > 1:
            self.discord.prefetch(self.playlist[(index + 1) % len(self.playlist)])
        self._refresh_tracklist(select=[index])

        threading.Thread(target=self._analyze_in_background, args=(entry["path"], index), daemon=True).start()

    def _analyze_in_background(self, path, index):
        self.analyzing = True
        frames, duration = None, 0.0

        if PYDUB_AVAILABLE:
            try:
                frames, duration = analyze_audio(path)
            except Exception as e:
                frames, duration = None, 0.0
                print("Analysis failed:", e)

        if not duration:
            duration = get_duration_fallback(path)

        self.analyzing = False

        if self.current_index == index:
            self.frames = frames
            self.duration = duration
            if duration:
                self.progress_scale.config(to=duration)
                self.playlist[index]["duration"] = duration
                self._safe_after(self._refresh_tracklist)
            name = self.playlist[index]["name"]
            if duration and self.is_playing and not self.is_paused:
                self.discord.set_playing(self.playlist[index], self._elapsed(), duration)
            suffix = "" if PYDUB_AVAILABLE else "  (install pydub + ffmpeg for visualizer bars)"
            if self.is_paused:
                self.status_label.config(text=f"Paused: {name}{suffix}")
            else:
                self.status_label.config(text=f"Playing: {name}{suffix}")

    def toggle_play(self):
        if self.current_index is None:
            if self.playlist:
                self.play_index(0)
            return

        if self.is_playing and not self.is_paused:
            pygame.mixer.music.pause()
            self.is_paused = True
            self.paused_at = self._elapsed()
            self._set_play_icon(False)
            self.discord.set_paused(self.playlist[self.current_index], self._elapsed(), self.duration)
            self._refresh_tracklist()
        elif self.is_paused:
            pygame.mixer.music.unpause()
            self.is_paused = False
            self.start_time = time.time() - self.paused_at
            self._set_play_icon(True)
            self.discord.set_playing(self.playlist[self.current_index], self._elapsed(), self.duration)
            self._refresh_tracklist()
        else:
            self.play_index(self.current_index)

    def stop(self):
        pygame.mixer.music.stop()
        self.is_playing = False
        self.is_paused = False
        self.paused_at = 0.0
        self._set_play_icon(False)
        self.bar_values[:] = 0
        self.discord.set_idle()
        self._refresh_tracklist()

    def _auto_advance(self):
        if self.repeat_mode == 2 and self.current_index is not None:
            self.play_index(self.current_index)
            return
        last = self.current_index is not None and self.current_index == len(self.playlist) - 1
        if self.repeat_mode == 0 and not self.shuffle_on and last:
            self.stop()
            return
        self.play_next()

    def play_next(self):
        if not self.playlist:
            return
        if self.shuffle_on and len(self.playlist) > 1:
            choices = [i for i in range(len(self.playlist)) if i != self.current_index]
            self.play_index(random.choice(choices))
            return
        nxt = 0 if self.current_index is None else (self.current_index + 1) % len(self.playlist)
        self.play_index(nxt)

    def play_previous(self):
        if not self.playlist:
            return
        if self.shuffle_on and self._history:
            self._going_back = True
            self.play_index(self._history.pop())
            return
        prev = 0 if self.current_index is None else (self.current_index - 1) % len(self.playlist)
        self.play_index(prev)

    def _elapsed(self):
        if self.is_paused:
            return self.paused_at
        if self.start_time is None:
            return 0.0
        return time.time() - self.start_time


    def _on_seek_start(self, _event):
        self.seek_dragging = True

    def _on_seek_end(self, _event):
        self.seek_dragging = False
        self._seek_to(float(self.progress_var.get()))

    def _on_seek(self, _value):
        if not self.seek_dragging:
            return
        self._seek_to(float(self.progress_var.get()))

    def _seek_to(self, target):
        if self.current_index is None or not self.duration:
            return
        try:
            pygame.mixer.music.set_pos(target)
            self.start_time = time.time() - target
            self.paused_at = target
            if self.is_paused:
                pygame.mixer.music.pause()
            elif self.current_index is not None:
                self.discord.set_playing(self.playlist[self.current_index], target, self.duration)
        except Exception:
            pass

    def _on_volume(self, _value):
        pygame.mixer.music.set_volume(self.volume_var.get())
        self.volume_pct_label.config(text=f"{int(round(self.volume_var.get() * 100))}%")

    def _on_close(self):
        self._save_session()
        self.discord.close()
        self.root.destroy()


    COMMAND_HELP = "Commands: pause, play, skip, volume <0-100>, shuffle, find <song>, keybind"
    MODIFIER_KEYS = ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R")
    KEY_NAMES = {"Shift_R": "Right Shift", "Shift_L": "Left Shift", "Control_R": "Right Ctrl",
                 "Control_L": "Left Ctrl", "Alt_R": "Right Alt", "Alt_L": "Left Alt",
                 "grave": "` (backtick)", "slash": "/", "backslash": "\\", "semicolon": ";"}
    BLOCKED_KEYS = ("Return", "KP_Enter", "Escape", "BackSpace", "Tab", "space", "Up", "Down",
                    "Left", "Right", "Delete", "Caps_Lock", "Num_Lock")

    def _key_name(self, keysym):
        return self.KEY_NAMES.get(keysym, keysym)

    def _build_command_bar(self):
        self.command_key = self._session_data.get("command_key") or "Shift_R"
        self.command_log = []
        self._cmd_history = []
        self._cmd_history_pos = None
        self._key_tap = False
        self._capturing_key = False
        self._result_job = None
        self._log_window = None
        self._log_text = None
        self._log_placeholder = False

        black, white, grey = "#000000", "#ffffff", "#9aa0a6"
        bar = tk.Frame(self.root, bg=black, height=34)
        bar.pack_propagate(False)
        self.command_bar = bar

        tk.Label(bar, text=">", bg=black, fg=white,
                 font=("Consolas", 12, "bold")).pack(side="left", padx=(10, 4))
        tk.Button(bar, text="Logs", command=self._open_command_logs, bg="#141414", fg=white,
                  activebackground="#2a2a2a", activeforeground=white, relief="flat", bd=0,
                  highlightthickness=0, padx=12, cursor="hand2",
                  font=("Consolas", 10)).pack(side="right", padx=(6, 8), pady=5)
        self.command_result = tk.Label(bar, text="", bg=black, fg=grey, anchor="e", width=36,
                                       font=("Consolas", 10))
        self.command_result.pack(side="right", padx=(6, 0))
        self.command_entry = tk.Entry(bar, bg=black, fg=white, insertbackground=white, relief="flat",
                                      bd=0, highlightthickness=0, font=("Consolas", 12))
        self.command_entry.pack(side="left", fill="x", expand=True, ipady=3)

        self.command_entry.bind("<KeyPress>", self._on_entry_key)

        self.root.bind_all("<KeyPress>", self._on_global_key_press, add="+")
        self.root.bind_all("<KeyRelease>", self._on_global_key_release, add="+")
        self.root.bind_all("<Button>", lambda e: setattr(self, "_key_tap", False), add="+")

    def _on_global_key_press(self, event):
        if event.keysym != self.command_key:
            self._key_tap = False
            return
        if self.command_key in self.MODIFIER_KEYS:
            self._key_tap = True
            return
        try:
            w = self.root.focus_get()
        except Exception:
            w = None
        if isinstance(w, (tk.Entry, tk.Text, ttk.Entry)):
            return
        self.show_command_bar()

    def _on_global_key_release(self, event):
        if event.keysym == self.command_key and self.command_key in self.MODIFIER_KEYS and self._key_tap:
            self._key_tap = False
            self.show_command_bar()

    def show_command_bar(self):
        if not self.command_bar.winfo_ismapped():
            self.command_bar.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=34)
        self.command_bar.lift()
        self.command_entry.focus_force()

    def hide_command_bar(self):
        self._capturing_key = False
        self.command_bar.place_forget()
        self.root.focus_set()

    def _on_entry_key(self, event):
        key = event.keysym
        if self._capturing_key:
            self._capture_key(key)
            return "break"
        if key in ("Return", "KP_Enter"):
            self._run_command_bar()
            return "break"
        if key == "Escape":
            self.hide_command_bar()
            return "break"
        if key == "Up":
            return self._recall_command(-1)
        if key == "Down":
            return self._recall_command(1)
        return None

    def _capture_key(self, key):
        self._capturing_key = False
        if key == "Escape":
            self._finish_command("keybind", "Cancelled - keybind unchanged")
            return
        if key in self.BLOCKED_KEYS:
            self._finish_command("keybind", f"{self._key_name(key)} can't be used - try another key")
            return
        self.command_key = key
        self._save_session()
        self._finish_command("keybind", f"Keybind set to {self._key_name(key)}")

    def _recall_command(self, step):
        if not self._cmd_history:
            return "break"
        if self._cmd_history_pos is None:
            pos = len(self._cmd_history) if step < 0 else 0
        else:
            pos = self._cmd_history_pos
        pos = max(0, min(len(self._cmd_history), pos + step))
        self._cmd_history_pos = pos
        self.command_entry.delete(0, "end")
        if pos < len(self._cmd_history):
            self.command_entry.insert(0, self._cmd_history[pos])
        return "break"

    def _run_command_bar(self):
        text = self.command_entry.get().strip()
        self.command_entry.delete(0, "end")
        if not text:
            return
        self._cmd_history.append(text)
        self._cmd_history_pos = None
        try:
            result = self.run_command(text)
        except Exception as e:
            result = f"Error: {e}"
        if result is not None:
            self._finish_command(text, result)

    def _finish_command(self, command, result):
        self._log_command(command, result)
        shown = result if len(result) <= 36 else result[:35] + "\u2026"
        self.command_result.config(text=shown)
        if self._result_job is not None:
            try:
                self.root.after_cancel(self._result_job)
            except Exception:
                pass
        self._result_job = self.root.after(6000, lambda: self.command_result.config(text=""))

    def run_command(self, text):
        cmd, _, arg = text.strip().partition(" ")
        cmd, arg = cmd.lower(), arg.strip().lower()

        def current_name():
            i = self.current_index
            return self.playlist[i]["name"] if i is not None and 0 <= i < len(self.playlist) else "?"

        if cmd == "pause":
            if self.current_index is None or not self.is_playing:
                return "Nothing is playing"
            if self.is_paused:
                return "Already paused"
            self.toggle_play()
            return "Paused: " + current_name()

        if cmd == "play":
            if not self.playlist:
                return "Playlist is empty"
            if self.is_playing and not self.is_paused:
                return "Already playing"
            self.toggle_play()
            return "Playing: " + current_name()

        if cmd in ("skip", "next"):
            if not self.playlist:
                return "Playlist is empty"
            self.play_next()
            return "Skipped to: " + current_name()

        if cmd in ("volume", "vol"):
            if not arg:
                return f"Volume is {round(self.volume_var.get() * 100)}%"
            m = re.fullmatch(r"(\d{1,3})\s*%?", arg)
            if not m:
                return "Usage: volume <0-100>"
            level = min(100, int(m.group(1)))
            self.volume_var.set(level / 100)
            self._on_volume(None)
            return f"Volume set to {level}%"

        if cmd == "shuffle":
            if arg not in ("", "on", "off"):
                return "Usage: shuffle [on|off]"
            want = (not self.shuffle_on) if arg == "" else (arg == "on")
            if want != self.shuffle_on:
                self.toggle_shuffle()
            return "Shuffle is " + ("on" if self.shuffle_on else "off")

        if cmd == "find":
            want = _norm_name(arg)
            if not want:
                return "Usage: find <song name>"
            hits = [i for i, e in enumerate(self.playlist)
                    if want in _norm_name(os.path.splitext(e.get("name", ""))[0])]
            if not hits:
                return f'No song matches "{arg}"'
            self.play_index(hits[0])
            more = f" (+{len(hits) - 1} more matches)" if len(hits) > 1 else ""
            return "Playing: " + current_name() + more

        if cmd == "keybind":
            self._capturing_key = True
            self.command_result.config(text="Press the new key... (Esc cancels)")
            return None

        return f'Unknown command "{cmd}". ' + self.COMMAND_HELP


    def _log_command(self, command, result):
        entry = (time.strftime("%H:%M:%S"), command, result)
        self.command_log.append(entry)
        self.command_log = self.command_log[-500:]
        if self._log_window is not None and self._log_window.winfo_exists():
            self._append_log_line(*entry)

    def _append_log_line(self, stamp, command, result):
        t = self._log_text
        t.config(state="normal")
        if self._log_placeholder:
            t.delete("1.0", "end")
            self._log_placeholder = False
        t.insert("end", f"[{stamp}] ", "time")
        t.insert("end", f"> {command}\n", "cmd")
        t.insert("end", f"    {result}\n\n", "result")
        t.config(state="disabled")
        t.see("end")

    def _close_command_logs(self):
        if self._log_window is not None:
            try:
                self._log_window.destroy()
            except Exception:
                pass
        self._log_window = None
        self._log_text = None

    def _open_command_logs(self):
        if self._log_window is not None and self._log_window.winfo_exists():
            self._log_window.lift()
            self._log_window.focus_force()
            return
        win = tk.Toplevel(self.root)
        win.title("Command Logs")
        win.geometry("480x320")
        win.configure(bg="#000000")
        text = tk.Text(win, bg="#000000", fg="#ffffff", relief="flat", bd=0, highlightthickness=0,
                       wrap="word", padx=10, pady=8, font=("Consolas", 10), state="disabled")
        bar = tk.Scrollbar(win, command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        text.tag_configure("time", foreground="#6b7280")
        text.tag_configure("cmd", foreground="#ffffff")
        text.tag_configure("result", foreground="#9aa0a6")
        self._log_window, self._log_text = win, text
        win.protocol("WM_DELETE_WINDOW", self._close_command_logs)
        win.bind("<Escape>", lambda e: self._close_command_logs())
        if self.command_log:
            self._log_placeholder = False
            for entry in self.command_log:
                self._append_log_line(*entry)
        else:
            self._log_placeholder = True
            text.config(state="normal")
            text.insert("end", f"No commands yet. Tap {self._key_name(self.command_key)}, "
                               "type a command and press Enter.", "result")
            text.config(state="disabled")


    def _ensure_starfield(self, w, h):
        if self.star_points is not None:
            return
        rng = np.random.default_rng(42)
        n = max(40, int(w * h / 4000))
        xs = rng.uniform(0, w, n)
        ys = rng.uniform(0, h, n)
        sizes = rng.choice([1, 1, 1, 2, 2, 3], n)
        colors = rng.choice([self.theme["STAR_WHITE"], "#ffffff"] if self.theme_name == NOIR_THEME_NAME
                            else [self.theme["STAR_WHITE"], "#8fa3ff", "#ffffff"], n)
        angles = rng.uniform(0, 2 * np.pi, n)
        speeds = (0.15 + 0.1 * (sizes - 1)) * rng.uniform(0.6, 1.4, n)
        vxs = np.cos(angles) * speeds
        vys = np.sin(angles) * speeds
        self.star_points = [list(row) for row in zip(xs, ys, vxs, vys, sizes, colors)]

    def _update_starfield(self, w, h):
        for star in self.star_points:
            star[0] += star[2]
            star[1] += star[3]
            if star[0] < -3:
                star[0] = w + 3
            elif star[0] > w + 3:
                star[0] = -3
            if star[1] < -3:
                star[1] = h + 3
            elif star[1] > h + 3:
                star[1] = -3

    def _ensure_snowflakes(self, w, h):
        if self.snowflakes is not None:
            return
        rng = np.random.default_rng(7)
        n = max(30, int(w * h / 6000))
        xs = rng.uniform(0, w, n)
        ys = rng.uniform(-h, h, n)
        sizes = rng.uniform(2, 4, n)
        fall_speeds = rng.uniform(0.6, 1.8, n)
        sway_phase = rng.uniform(0, 2 * np.pi, n)
        sway_speed = rng.uniform(0.02, 0.05, n)
        self.snowflakes = [list(row) for row in zip(xs, ys, fall_speeds, sway_phase, sway_speed, sizes)]

    def _update_snowflakes(self, w, h):
        for flake in self.snowflakes:
            flake[1] += flake[2]
            flake[3] += flake[4]
            flake[0] += np.sin(flake[3]) * 0.6
            if flake[1] > h + 5:
                flake[1] = -5
                flake[0] = np.random.uniform(0, w)
            if flake[0] < -5:
                flake[0] = w + 5
            elif flake[0] > w + 5:
                flake[0] = -5

    def _draw_candy_cane(self, x, y, size=44, flip=False):
        r = size * 0.22
        stick_len = size * 0.85
        direction = -1 if flip else 1
        cx = x + r * direction
        cy = y + r

        path = []
        steps = 14
        for i in range(steps + 1):
            theta = np.deg2rad(180 + (180 * i / steps))
            px = cx + r * np.cos(theta) * direction
            py = cy + r * np.sin(theta)
            path.append((px, py))
        stick_top = path[-1]
        path.append((stick_top[0], stick_top[1] + stick_len))

        white = True
        for i in range(len(path) - 1):
            x0, y0 = path[i]
            x1, y1 = path[i + 1]
            color = "#ffffff" if white else "#e63946"
            self.canvas.create_line(x0, y0, x1, y1, fill=color, width=max(4, size * 0.14),
                                     capstyle="round")
            white = not white

    def _animate(self):
        w = self.canvas.winfo_width() or 760
        h = self.canvas.winfo_height() or 300
        cx, cy = w / 2, h / 2
        self.canvas.configure(bg=self.theme["BG"])
        self.canvas.delete("all")
        entry = self._current_entry()
        key = entry["path"] if entry else None
        if key != self._cover_key:
            self._cover_key = key
            self._cover_pil = self._load_cover_pil(entry)
            self._art_cache.clear()
            self._backdrop_cache = None
            self._refresh_info_panel()
            self._lyrics_track_changed(entry)

        self._ensure_background(w, h)
        if self.theme_name == NOIR_THEME_NAME:
            art_bg = self._noir_np_backdrop(w, h)
            if art_bg is not None:
                self.canvas.create_image(0, 0, anchor="nw", image=art_bg)
        elif self.bg_photo is not None:
            self.canvas.create_image(0, 0, anchor="nw", image=self.bg_photo)
        else:
            backdrop = self._cover_backdrop(w, h)
            if backdrop is not None:
                self.canvas.create_image(0, 0, anchor="nw", image=backdrop)

        is_winter = self.theme_name == WINTER_THEME_NAME
        if is_winter:
            self._ensure_snowflakes(w, h)
            self._update_snowflakes(w, h)
        else:
            self._ensure_starfield(w, h)
            self._update_starfield(w, h)

        target_bars = np.zeros(NUM_BARS)
        bass_pulse = 0.0

        if self.is_playing and not self.is_paused:
            elapsed = self._elapsed()

            if self.duration and elapsed >= self.duration and not pygame.mixer.music.get_busy():
                self._auto_advance()
                self.root.after(33, self._animate)
                return

            if not self.seek_dragging:
                self.progress_var.set(min(elapsed, self.duration or elapsed))

            if self.frames is not None and len(self.frames) > 0:
                frame_idx = int(elapsed * FPS)
                frame_idx = max(0, min(frame_idx, len(self.frames) - 1))
                target_bars = self.frames[frame_idx]
                bass_pulse = float(np.mean(target_bars[:6]))
            elif self.analyzing:
                t = time.time()
                target_bars = 0.15 + 0.10 * np.sin(np.linspace(0, 6.28, NUM_BARS) + t * 3)
                target_bars = np.clip(target_bars, 0, 1)

        if self.current_index is not None:
            if self.seek_dragging:
                shown = float(self.progress_var.get())
            else:
                shown = min(self._elapsed(), self.duration) if self.duration else self._elapsed()
        else:
            shown = 0.0
        self._time_text = (self._format_time(shown), self._format_time(self.duration))
        frac = min(1.0, max(0.0, shown / self.duration)) if self.duration else 0.0
        lay = self._np_layout(w, h)

        self.bar_values += (target_bars - self.bar_values) * 0.35

        if is_winter:
            for (sx, sy, _fs, _ph, _ss, size) in self.snowflakes:
                self.canvas.create_oval(sx - size, sy - size, sx + size, sy + size,
                                         fill="#ffffff", outline="")
            self._draw_candy_cane(24, 16, size=46, flip=False)
            self._draw_candy_cane(w - 24, 16, size=46, flip=True)
        else:
            for (sx, sy, _vx, _vy, size, color) in self.star_points:
                self.canvas.create_oval(sx - size, sy - size, sx + size, sy + size,
                                         fill=color, outline="")

        loudness = float(np.mean(self.bar_values)) if len(self.bar_values) else 0.0
        self.wave_history.append(loudness)
        if len(self.wave_history) > WAVE_HISTORY_LEN:
            self.wave_history = self.wave_history[-WAVE_HISTORY_LEN:]

        wx0, wx1 = lay["x1"] + 36, w - 28
        mid_y = cy
        max_amp = h * 0.30
        n = len(self.wave_history)

        if wx1 - wx0 > 80:
            self.canvas.create_line(wx0, mid_y, wx1, mid_y, fill=self.theme["RING_BLUE"], width=1)

            top_points = []
            bottom_points = []
            for i, v in enumerate(self.wave_history):
                x = wx0 + ((i / (n - 1)) * (wx1 - wx0) if n > 1 else (wx1 - wx0) / 2)
                top_points.extend([x, mid_y - v * max_amp])
                bottom_points.extend([x, mid_y + v * max_amp])

            if len(top_points) >= 4:
                self.canvas.create_line(*top_points, fill=self.theme["RED_BRIGHT"],
                                         width=2, smooth=True, capstyle="round", joinstyle="round")
            if len(bottom_points) >= 4:
                self.canvas.create_line(*bottom_points, fill=self.theme["RED_BRIGHT"],
                                         width=2, smooth=True, capstyle="round", joinstyle="round")

        self._draw_now_playing(w, h, lay, frac)

        self.root.after(33, self._animate)

    def _bar_color(self, v):
        base = self.theme["RED_BRIGHT"]
        r = int(base[1:3], 16)
        g = int(base[3:5], 16)
        b = int(base[5:7], 16)
        mix = lambda c: int(255 + (c - 255) * v)
        return f"#{mix(r):02x}{mix(g):02x}{mix(b):02x}"


AUTH_BG, AUTH_FG, AUTH_HINT = "#000000", "#ffffff", "#cfcfcf"
USERS_FILE = os.path.join(APP_DATA_DIR, "users.json")
LOGO_NAME = "musiclogo"
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,20}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)


class UserStore:

    def __init__(self, path=USERS_FILE):
        self.path = path
        self.data = {"users": {}, "last_user": ""}
        try:
            with open(path, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded.get("users"), dict):
                self.data = {"users": loaded["users"], "last_user": loaded.get("last_user", "")}
        except Exception:
            pass

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            print("Could not save accounts:", e)

    @property
    def last_user(self):
        return self.data.get("last_user", "")

    def _find(self, ident):
        ident = (ident or "").strip().lower()
        if not ident:
            return None
        for key, u in self.data["users"].items():
            if key == ident or u.get("email", "").lower() == ident:
                return u
        return None

    @staticmethod
    def _set_password(user, password):
        salt = os.urandom(16)
        user["salt"] = salt.hex()
        user["hash"] = _hash_password(password, salt).hex()

    def create(self, username, email, password, confirm):
        username, email = (username or "").strip(), (email or "").strip()
        if not _USERNAME_RE.match(username):
            return "USERNAME: 3-20 LETTERS, NUMBERS, . _ -"
        if not _EMAIL_RE.match(email):
            return "ENTER A VALID EMAIL"
        if len(password) < 6:
            return "PASSWORD MUST BE AT LEAST 6 CHARACTERS"
        if password != confirm:
            return "PASSWORDS DON'T MATCH"
        if self._find(username) or self._find(email):
            return "THAT USERNAME OR EMAIL IS ALREADY USED"
        user = {"username": username, "email": email}
        self._set_password(user, password)
        self.data["users"][username.lower()] = user
        self.data["last_user"] = username
        self._save()
        return None

    def check(self, ident, password):
        u = self._find(ident)
        if not u:
            _hash_password(password or "", b"\0" * 16)
            return None
        try:
            ok = hmac.compare_digest(_hash_password(password or "", bytes.fromhex(u["salt"])),
                                     bytes.fromhex(u["hash"]))
        except Exception:
            return None
        if not ok:
            return None
        self.data["last_user"] = u["username"]
        self._save()
        return u["username"]

    def reset(self, email, password, confirm):
        email = (email or "").strip().lower()
        u = next((x for x in self.data["users"].values() if x.get("email", "").lower() == email), None)
        if not email or not u:
            return "NO ACCOUNT USES THAT EMAIL"
        if len(password) < 6:
            return "PASSWORD MUST BE AT LEAST 6 CHARACTERS"
        if password != confirm:
            return "PASSWORDS DON'T MATCH"
        self._set_password(u, password)
        self._save()
        return None


def find_logo_path():
    for base in (get_bundle_dir(), get_exe_dir()):
        try:
            names = os.listdir(base)
        except Exception:
            continue
        cands = [n for n in names if os.path.splitext(n)[0].lower() == LOGO_NAME
                 and os.path.isfile(os.path.join(base, n))]
        cands.sort(key=lambda n: os.path.splitext(n)[1].lower() not in IMAGE_EXTS)
        if cands:
            return os.path.join(base, cands[0])
    return None


ICON_NAME = "AppIconShells"


def set_window_icon(win):
    for base in (get_bundle_dir(), get_exe_dir()):
        for ext in (".ico", ".png"):
            path = os.path.join(base, ICON_NAME + ext)
            if not os.path.isfile(path):
                continue
            try:
                if ext == ".ico":
                    win.iconbitmap(path)
                else:
                    photo = tk.PhotoImage(file=path)
                    win.iconphoto(True, photo)
                    win._icon_ref = photo
                return
            except Exception:
                continue


class _AuthField:

    def __init__(self, parent, hint, secret=False, on_enter=None):
        self.hint, self.secret, self.revealed, self.showing_hint = hint, secret, False, True
        self.box = tk.Frame(parent, bg=AUTH_BG, highlightthickness=2,
                            highlightbackground=AUTH_FG, highlightcolor=AUTH_FG)
        self.entry = tk.Entry(self.box, bg=AUTH_BG, fg=AUTH_HINT, insertbackground=AUTH_FG,
                              relief="flat", bd=0, highlightthickness=0, font=("Consolas", 10))
        self.entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(10, 6))
        self.eye = None
        if secret:
            self.eye = tk.Canvas(self.box, width=34, height=22, bg=AUTH_BG,
                                 highlightthickness=0, cursor="hand2")
            self.eye.pack(side="right", padx=(0, 8))
            self.eye.bind("<Button-1>", lambda e: self._toggle_eye())
            self._draw_eye()
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        if on_enter:
            self.entry.bind("<Return>", lambda e: on_enter())
        self._show_hint()

    def _mask(self):
        return "\u2022" if self.secret and not self.revealed else ""

    def _show_hint(self):
        self.showing_hint = True
        self.entry.config(show="", fg=AUTH_HINT)
        self.entry.delete(0, "end")
        self.entry.insert(0, self.hint)

    def _focus_in(self, _e=None):
        if self.showing_hint:
            self.entry.delete(0, "end")
            self.showing_hint = False
            self.entry.config(fg=AUTH_FG, show=self._mask())

    def _focus_out(self, _e=None):
        if not self.entry.get():
            self._show_hint()

    def _draw_eye(self):
        c = self.eye
        c.delete("all")
        c.create_polygon(2, 11, 10, 3, 24, 3, 32, 11, 24, 19, 10, 19, smooth=True,
                         outline=AUTH_FG, fill="", width=2)
        c.create_oval(12, 7, 22, 15, outline=AUTH_FG, width=2)
        if self.revealed:
            c.create_line(5, 20, 29, 2, fill=AUTH_FG, width=2)

    def _toggle_eye(self):
        self.revealed = not self.revealed
        if not self.showing_hint:
            self.entry.config(show=self._mask())
        self._draw_eye()

    def get(self):
        return "" if self.showing_hint else self.entry.get()

    def set_text(self, text):
        self.showing_hint = False
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        self.entry.config(fg=AUTH_FG, show=self._mask())


def _auth_button(parent, text, command, big=True):
    b = tk.Button(parent, text=text, command=command, bg=AUTH_BG, fg=AUTH_FG,
                  activebackground=AUTH_FG, activeforeground=AUTH_BG, relief="flat", bd=0,
                  highlightthickness=2, highlightbackground=AUTH_FG, highlightcolor=AUTH_FG,
                  cursor="hand2", font=("Consolas", 10 if big else 9, "bold"), pady=6 if big else 4)
    b.bind("<Enter>", lambda e: b.config(bg=AUTH_FG, fg=AUTH_BG))
    b.bind("<Leave>", lambda e: b.config(bg=AUTH_BG, fg=AUTH_FG))
    return b


def _auth_link(parent, text, command):
    lbl = tk.Label(parent, text=text, bg=AUTH_BG, fg=AUTH_FG, cursor="hand2", font=("Consolas", 9))
    lbl.bind("<Button-1>", lambda e: command())
    lbl.bind("<Enter>", lambda e: lbl.config(font=("Consolas", 9, "underline")))
    lbl.bind("<Leave>", lambda e: lbl.config(font=("Consolas", 9)))
    return lbl


def _auth_divider(parent, text="OR"):
    row = tk.Frame(parent, bg=AUTH_BG)
    tk.Frame(row, bg=AUTH_FG, height=1).pack(side="left", fill="x", expand=True)
    tk.Label(row, text=text, bg=AUTH_BG, fg=AUTH_FG, font=("Consolas", 10)).pack(side="left", padx=12)
    tk.Frame(row, bg=AUTH_FG, height=1).pack(side="left", fill="x", expand=True)
    return row


class AuthWindow:

    WIN_W = 640
    LOGO_SIZE = 150
    COL_W = 330

    def __init__(self, root, store=None):
        self.root = root
        self.store = store or UserStore()
        self.user = None
        self._logo_photo = None
        self._logo_loaded = False
        self.win = tk.Toplevel(root)
        self.win.title(APP_NAME)
        set_window_icon(self.win)
        self.win.configure(bg=AUTH_BG)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)
        self.body = tk.Frame(self.win, bg=AUTH_BG)
        self.body.pack(fill="both", expand=True)
        self.show_login()
        self.win.focus_force()

    def _resize(self, h):
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        w = self.WIN_W
        self.win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")

    def _load_logo(self):
        if self._logo_loaded:
            return self._logo_photo
        self._logo_loaded = True
        path = find_logo_path()
        if path and PIL_AVAILABLE:
            try:
                img = Image.open(path).convert("RGBA")
                img.thumbnail((self.LOGO_SIZE, self.LOGO_SIZE), Image.LANCZOS)
                self._logo_photo = ImageTk.PhotoImage(img)
            except Exception as e:
                print("Could not load logo:", e)
        return self._logo_photo

    def _page(self, height):
        self._resize(height)
        for child in self.body.winfo_children():
            child.destroy()
        row = tk.Frame(self.body, bg=AUTH_BG)
        row.place(relx=0.5, rely=0.5, anchor="center")
        size = self.LOGO_SIZE
        holder = tk.Frame(row, bg=AUTH_BG, width=size, height=size)
        holder.pack_propagate(False)
        holder.pack(side="left", padx=(0, 28), anchor="n")
        photo = self._load_logo()
        if photo is not None:
            tk.Label(holder, image=photo, bg=AUTH_BG, bd=0).pack(expand=True)
        else:
            box = tk.Frame(holder, bg=AUTH_BG, highlightthickness=2, highlightbackground=AUTH_FG)
            box.pack(fill="both", expand=True)
            tk.Label(box, text="\u266a", bg=AUTH_BG, fg=AUTH_FG, font=("Consolas", 40, "bold")).pack(expand=True)
        col = tk.Frame(row, bg=AUTH_BG)
        col.pack(side="left", anchor="n")
        tk.Frame(col, bg=AUTH_BG, width=self.COL_W, height=1).pack()
        return col

    def _msg_label(self, col):
        lbl = tk.Label(col, text="", bg=AUTH_BG, fg=AUTH_FG, font=("Consolas", 8),
                       wraplength=self.COL_W - 10, justify="left", anchor="w")
        lbl.pack(fill="x", pady=(6, 0))
        return lbl

    def show_login(self, message=""):
        col = self._page(270)
        ident = _AuthField(col, "USERNAME OR EMAIL")
        ident.box.pack(fill="x", pady=(0, 8))
        pw = _AuthField(col, "PASSWORD", secret=True)
        pw.box.pack(fill="x")
        if self.store.last_user:
            ident.set_text(self.store.last_user)

        def submit():
            user = self.store.check(ident.get(), pw.get())
            if user:
                self.user = user
                self.win.destroy()
            else:
                msg.config(text="INCORRECT USERNAME/EMAIL OR PASSWORD")

        ident.entry.bind("<Return>", lambda e: pw.entry.focus_set())
        pw.entry.bind("<Return>", lambda e: submit())
        _auth_button(col, "LOG IN", submit).pack(fill="x", pady=(14, 0))
        msg = self._msg_label(col)
        msg.config(text=message)
        links = tk.Frame(col, bg=AUTH_BG)
        links.pack(fill="x", pady=(8, 0))
        _auth_link(links, "SIGN UP", self.show_signup).pack(side="left")
        _auth_link(links, "FORGOT PASSWORD?", self.show_reset).pack(side="right")

    def show_signup(self):
        col = self._page(360)
        f_user = _AuthField(col, "USERNAME")
        f_mail = _AuthField(col, "EMAIL")
        f_pw = _AuthField(col, "PASSWORD", secret=True)
        f_pw2 = _AuthField(col, "CONFIRM PASSWORD", secret=True)
        fields = [f_user, f_mail, f_pw, f_pw2]
        for f in fields:
            f.box.pack(fill="x", pady=(0, 8))

        def submit():
            err = self.store.create(f_user.get(), f_mail.get(), f_pw.get(), f_pw2.get())
            if err:
                msg.config(text=err)
                return
            self.user = f_user.get().strip()
            self.win.destroy()

        for a, b in zip(fields, fields[1:]):
            a.entry.bind("<Return>", lambda e, nxt=b: nxt.entry.focus_set())
        f_pw2.entry.bind("<Return>", lambda e: submit())
        _auth_button(col, "CREATE ACCOUNT", submit).pack(fill="x", pady=(6, 0))
        msg = self._msg_label(col)
        _auth_link(col, "BACK TO LOG IN", self.show_login).pack(anchor="w", pady=(8, 0))

    def show_reset(self):
        col = self._page(310)
        f_mail = _AuthField(col, "EMAIL OF YOUR ACCOUNT")
        f_pw = _AuthField(col, "NEW PASSWORD", secret=True)
        f_pw2 = _AuthField(col, "CONFIRM NEW PASSWORD", secret=True)
        for f in (f_mail, f_pw, f_pw2):
            f.box.pack(fill="x", pady=(0, 8))

        def submit():
            err = self.store.reset(f_mail.get(), f_pw.get(), f_pw2.get())
            if err:
                msg.config(text=err)
            else:
                self.show_login("PASSWORD UPDATED - LOG IN")

        f_mail.entry.bind("<Return>", lambda e: f_pw.entry.focus_set())
        f_pw.entry.bind("<Return>", lambda e: f_pw2.entry.focus_set())
        f_pw2.entry.bind("<Return>", lambda e: submit())
        _auth_button(col, "RESET PASSWORD", submit).pack(fill="x", pady=(6, 0))
        msg = self._msg_label(col)
        _auth_link(col, "BACK TO LOG IN", self.show_login).pack(anchor="w", pady=(8, 0))


DEFAULT_BEAT_STUDIO_PATH = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop", "dylanstudio", "dist", "BeatStudio.exe")
BEAT_STUDIO_PATH_FILE = os.path.join(APP_DATA_DIR, "beatstudio_path.txt")


def find_beat_studio():
    cands = []
    try:
        with open(BEAT_STUDIO_PATH_FILE, encoding="utf-8") as f:
            cands.append(f.read().strip())
    except Exception:
        pass
    cands.append(DEFAULT_BEAT_STUDIO_PATH)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


class LauncherWindow:

    LOGO_SIZE = 190

    def __init__(self, root, user):
        self.root = root
        self.choice = None
        self._photo = None
        self.win = tk.Toplevel(root)
        self.win.title(APP_NAME)
        set_window_icon(self.win)
        self.win.configure(bg=AUTH_BG)
        self.win.resizable(False, False)
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        w, h = 640, 300
        self.win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 20)}")
        self.win.protocol("WM_DELETE_WINDOW", self.win.destroy)

        row = tk.Frame(self.win, bg=AUTH_BG)
        row.place(relx=0.5, rely=0.5, anchor="center")
        size = self.LOGO_SIZE
        holder = tk.Frame(row, bg=AUTH_BG, width=size, height=size)
        holder.pack_propagate(False)
        holder.pack(side="left", padx=(0, 28))
        path = find_logo_path()
        if path and PIL_AVAILABLE:
            try:
                img = Image.open(path).convert("RGBA")
                img.thumbnail((size, size), Image.LANCZOS)
                self._photo = ImageTk.PhotoImage(img)
            except Exception as e:
                print("Could not load logo:", e)
        if self._photo is not None:
            tk.Label(holder, image=self._photo, bg=AUTH_BG, bd=0).pack(expand=True)
        else:
            box = tk.Frame(holder, bg=AUTH_BG, highlightthickness=2, highlightbackground=AUTH_FG)
            box.pack(fill="both", expand=True)
            tk.Label(box, text="\u266a", bg=AUTH_BG, fg=AUTH_FG, font=("Consolas", 40, "bold")).pack(expand=True)

        col = tk.Frame(row, bg=AUTH_BG)
        col.pack(side="left")
        tk.Frame(col, bg=AUTH_BG, width=300, height=1).pack()
        tk.Label(col, text=f"LOGGED IN AS {user.upper()}", bg=AUTH_BG, fg=AUTH_HINT,
                 font=("Consolas", 9)).pack(anchor="w", pady=(0, 14))
        _auth_button(col, "Dylans music player", self._open_player).pack(fill="x", pady=(0, 12))
        _auth_button(col, "Dylan Bootleg FL", self._open_studio).pack(fill="x")
        self.win.focus_force()

    def _open_player(self):
        self.choice = "player"
        self.win.destroy()

    def _open_studio(self):
        path = find_beat_studio()
        if not path:
            messagebox.showinfo(APP_NAME, "Couldn't find BeatStudio.exe in its usual spot.\n\n"
                                "Pick it now and I'll remember where it is.", parent=self.win)
            path = filedialog.askopenfilename(parent=self.win, title="Find BeatStudio.exe",
                                              filetypes=[("Programs", "*.exe"), ("All files", "*.*")])
            if not path:
                return
            try:
                with open(BEAT_STUDIO_PATH_FILE, "w", encoding="utf-8") as f:
                    f.write(path)
            except Exception:
                pass
        try:
            subprocess.Popen([path], cwd=os.path.dirname(path))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Couldn't open Dylan Bootleg FL:\n{e}", parent=self.win)


def main():
    try:
        root = tk.Tk()
        root.withdraw()
        auth = AuthWindow(root)
        root.wait_window(auth.win)
        if not auth.user:
            root.destroy()
            return
        launcher = LauncherWindow(root, auth.user)
        root.wait_window(launcher.win)
        if launcher.choice != "player":
            root.destroy()
            return
        app = VisualizerApp(root)
        app.current_user = auth.user
        root.title(f"{APP_NAME}  \u00b7  {auth.user}")
        root.deiconify()
        root.mainloop()
    except Exception:
        tb = traceback.format_exc()
        log_path = None
        try:
            log_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "error_log.txt"
            )
            with open(log_path, "w") as f:
                f.write(tb)
        except Exception:
            pass

        where = f"\n\nFull details were saved to:\n{log_path}" if log_path else ""
        _fatal_startup_error(
            f"{APP_NAME} crashed",
            f"The app hit an error and couldn't start.{where}\n\n{tb[-1200:]}"
        )


if __name__ == "__main__":
    main()
