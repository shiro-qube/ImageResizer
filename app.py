import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Set, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

APP_NAME = "ImageResizer"


def get_resource_dir() -> Path:
    """Return static asset root for both frozen (.exe) and script execution."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parent


def get_app_data_dir() -> Path:
    """Store settings next to the app if writable, otherwise in LocalAppData."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
    else:
        exe_dir = Path(__file__).resolve().parent

    test_file = exe_dir / ".write_test"
    try:
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink()
        return exe_dir
    except OSError:
        local_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_NAME
        local_dir.mkdir(parents=True, exist_ok=True)
        return local_dir


def get_default_output_dir() -> Path:
    desktop = Path.home() / "Desktop"
    if desktop.exists():
        return desktop / "ImageResizer_Output"
    return Path.home() / "Pictures" / "ImageResizer_Output"


RESOURCE_DIR = get_resource_dir()
STATIC_DIR = RESOURCE_DIR / "static"
DATA_DIR = get_app_data_dir()
SETTINGS_FILE = DATA_DIR / "settings.json"

batch_locks = threading.Lock()
batch_used_names: Dict[str, Set[str]] = {}

main_queue: "queue.Queue[Any]" = queue.Queue()
shutdown_event = threading.Event()
shutdown_timer_lock = threading.Lock()
shutdown_timer: Optional[threading.Timer] = None


def load_settings() -> Dict[str, Any]:
    default_settings = {
        "output_dir": str(get_default_output_dir()),
        "resize_mode": "width",
        "target_px": 1200,
        "no_upscale": True,
        "output_format": "webp",
        "quality": 85,
        "enable_max_size": False,
        "max_size_value": 500,
        "max_size_unit": "KB",
        "auto_shrink_for_size": True,
        "keep_metadata": False,
        "bg_color": "#ffffff",
        "prefix": "",
        "suffix": "",
    }
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            default_settings.update(saved)
        except Exception:
            pass
    return default_settings


def save_settings(data: Dict[str, Any]) -> None:
    try:
        SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def sanitize_filename_part(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", text or "")


def parse_hex_color(hex_str: str) -> Tuple[int, int, int]:
    cleaned = (hex_str or "#ffffff").strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return (255, 255, 255)
    try:
        r = int(cleaned[0:2], 16)
        g = int(cleaned[2:4], 16)
        b = int(cleaned[4:6], 16)
        return (r, g, b)
    except ValueError:
        return (255, 255, 255)


def resolve_unique_filename(
    batch_id: str, output_dir: Path, stem: str, ext: str
) -> str:
    """Resolve duplicate filenames within the batch and output folder using sequential numbers."""
    with batch_locks:
        used = batch_used_names.setdefault(batch_id, set())
        if len(batch_used_names) > 20:
            oldest_key = next(iter(batch_used_names))
            if oldest_key != batch_id:
                del batch_used_names[oldest_key]

        counter = 0
        while True:
            if counter == 0:
                candidate = f"{stem}{ext}"
            else:
                candidate = f"{stem} ({counter}){ext}"

            key = candidate.lower()
            if key not in used and not (output_dir / candidate).exists():
                used.add(key)
                return candidate
            counter += 1


def encode_image_bytes(
    pil_img: Image.Image,
    out_fmt: str,
    quality: int,
    extra_kwargs: Dict[str, Any],
) -> bytes:
    buf = io.BytesIO()
    if out_fmt == "JPEG":
        pil_img.save(
            buf, format="JPEG", quality=quality, optimize=True, **extra_kwargs
        )
    elif out_fmt == "WEBP":
        pil_img.save(
            buf, format="WEBP", quality=quality, method=4, **extra_kwargs
        )
    else:
        pil_img.save(
            buf, format="PNG", optimize=True, compress_level=6, **extra_kwargs
        )
    return buf.getvalue()


def process_single_image(
    raw_bytes: bytes, orig_filename: str, batch_id: str, opts: Dict[str, Any]
) -> Dict[str, Any]:
    orig_size = len(raw_bytes)
    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.load()
    except (UnidentifiedImageError, OSError, Exception):
        return {
            "status": "error",
            "orig_name": orig_filename,
            "reason": "Could not load as an image file",
        }

    # Skip multi-frame images (animated GIF / WebP, etc.)
    if getattr(img, "is_animated", False) or getattr(img, "n_frames", 1) > 1:
        return {
            "status": "skipped",
            "orig_name": orig_filename,
            "orig_size": orig_size,
            "reason": "Unsupported (multi-frame image)",
        }

    orig_format = (img.format or "").upper()
    raw_exif = img.info.get("exif")
    icc_profile = img.info.get("icc_profile")

    # Apply Exif orientation to pixel data before stripping or saving metadata
    img = ImageOps.exif_transpose(img)
    orig_w, orig_h = img.size

    # Resize calculation
    resize_mode = opts.get("resize_mode", "none")
    target_px = max(1, int(opts.get("target_px", 1200)))
    no_upscale = bool(opts.get("no_upscale", True))

    new_w, new_h = orig_w, orig_h
    if resize_mode == "width":
        if not (no_upscale and orig_w <= target_px):
            new_w = target_px
            new_h = max(1, round(orig_h * (target_px / orig_w)))
    elif resize_mode == "height":
        if not (no_upscale and orig_h <= target_px):
            new_h = target_px
            new_w = max(1, round(orig_w * (target_px / orig_h)))
    elif resize_mode == "long_edge":
        long_side = max(orig_w, orig_h)
        if not (no_upscale and long_side <= target_px):
            if orig_w >= orig_h:
                new_w = target_px
                new_h = max(1, round(orig_h * (target_px / orig_w)))
            else:
                new_h = target_px
                new_w = max(1, round(orig_w * (target_px / orig_h)))

    if (new_w, new_h) != (orig_w, orig_h):
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Determine output format
    fmt_choice = opts.get("output_format", "webp").lower()
    if fmt_choice == "original":
        if orig_format in ("JPEG", "JPG"):
            out_fmt, out_ext = "JPEG", ".jpg"
        elif orig_format == "WEBP":
            out_fmt, out_ext = "WEBP", ".webp"
        else:
            out_fmt, out_ext = "PNG", ".png"
    elif fmt_choice == "jpeg":
        out_fmt, out_ext = "JPEG", ".jpg"
    elif fmt_choice == "png":
        out_fmt, out_ext = "PNG", ".png"
    else:
        out_fmt, out_ext = "WEBP", ".webp"

    # Handle alpha transparency when converting to JPEG or preserving alpha
    has_alpha = img.mode in ("RGBA", "LA", "PA") or (
        img.mode == "P" and "transparency" in img.info
    )

    if out_fmt == "JPEG":
        if has_alpha:
            rgba_img = img.convert("RGBA")
            r, g, b = parse_hex_color(opts.get("bg_color", "#ffffff"))
            bg_img = Image.new("RGBA", rgba_img.size, (r, g, b, 255))
            img = Image.alpha_composite(bg_img, rgba_img).convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")
    else:
        if has_alpha:
            if img.mode != "RGBA":
                img = img.convert("RGBA")
        elif img.mode not in ("RGB", "L"):
            img = img.convert("RGB")

    # Metadata handling (stripped by default; retained only when enabled)
    extra_kwargs: Dict[str, Any] = {}
    if bool(opts.get("keep_metadata", False)):
        if raw_exif:
            try:
                exif_obj = Image.Exif()
                exif_obj.load(raw_exif)
                if 274 in exif_obj:
                    exif_obj[274] = 1
                extra_kwargs["exif"] = exif_obj.tobytes()
            except Exception:
                pass
        if icc_profile:
            extra_kwargs["icc_profile"] = icc_profile

    # Encode with quality and optional target file size limit
    base_quality = max(1, min(100, int(opts.get("quality", 85))))
    enable_max_size = bool(opts.get("enable_max_size", False))
    max_bytes = 0
    if enable_max_size:
        val = float(opts.get("max_size_value", 500))
        unit = opts.get("max_size_unit", "KB").upper()
        multiplier = 1024 * 1024 if unit == "MB" else 1024
        max_bytes = max(1024, int(val * multiplier))

    encoded = encode_image_bytes(img, out_fmt, base_quality, extra_kwargs)
    warning_note = ""

    if enable_max_size and len(encoded) > max_bytes:
        if out_fmt in ("JPEG", "WEBP"):
            low = 10
            high = max(10, base_quality - 1)
            best_bytes = None
            while low <= high:
                mid = (low + high) // 2
                trial = encode_image_bytes(img, out_fmt, mid, extra_kwargs)
                if len(trial) <= max_bytes:
                    best_bytes = trial
                    low = mid + 1
                else:
                    high = mid - 1
            if best_bytes is not None:
                encoded = best_bytes
            else:
                encoded = encode_image_bytes(img, out_fmt, 10, extra_kwargs)

        if len(encoded) > max_bytes:
            if bool(opts.get("auto_shrink_for_size", True)):
                cur_img = img
                fallback_q = 75 if out_fmt in ("JPEG", "WEBP") else base_quality
                while len(encoded) > max_bytes and min(cur_img.size) > 64:
                    sw = max(1, int(cur_img.width * 0.85))
                    sh = max(1, int(cur_img.height * 0.85))
                    cur_img = cur_img.resize((sw, sh), Image.Resampling.LANCZOS)
                    encoded = encode_image_bytes(
                        cur_img, out_fmt, fallback_q, extra_kwargs
                    )
                new_w, new_h = cur_img.size
                if len(encoded) > max_bytes:
                    warning_note = "(downscaled to min size)"
                else:
                    warning_note = "(auto-downscaled to fit size)"
            else:
                warning_note = "(exceeded target size; saved at min quality)"

    output_dir_str = (opts.get("output_dir") or "").strip()
    output_dir = (
        Path(output_dir_str) if output_dir_str else get_default_output_dir()
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    prefix = sanitize_filename_part(opts.get("prefix", ""))
    suffix = sanitize_filename_part(opts.get("suffix", ""))
    orig_stem = sanitize_filename_part(Path(orig_filename).stem) or "image"
    full_stem = f"{prefix}{orig_stem}{suffix}"

    final_name = resolve_unique_filename(batch_id, output_dir, full_stem, out_ext)
    out_path = output_dir / final_name
    out_path.write_bytes(encoded)

    return {
        "status": "ok",
        "orig_name": orig_filename,
        "output_name": final_name,
        "output_path": str(out_path),
        "orig_width": orig_w,
        "orig_height": orig_h,
        "new_width": new_w,
        "new_height": new_h,
        "orig_size": orig_size,
        "new_size": len(encoded),
        "note": warning_note,
    }


def select_folder_on_main_thread(initial_dir: str) -> Optional[str]:
    done = threading.Event()
    result: Dict[str, Optional[str]] = {"path": None}

    def _ask() -> None:
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.wm_attributes("-topmost", True)
            chosen = filedialog.askdirectory(
                initialdir=initial_dir if os.path.isdir(initial_dir) else None,
                title="Select Output Folder",
            )
            root.destroy()
            if chosen:
                result["path"] = str(Path(chosen))
        except Exception:
            pass
        finally:
            done.set()

    main_queue.put(_ask)
    done.wait(timeout=120)
    return result["path"]


def schedule_shutdown(delay: float = 1.5) -> None:
    global shutdown_timer
    with shutdown_timer_lock:
        if shutdown_timer is not None:
            shutdown_timer.cancel()
        shutdown_timer = threading.Timer(delay, shutdown_event.set)
        shutdown_timer.daemon = True
        shutdown_timer.start()


def cancel_shutdown() -> None:
    global shutdown_timer
    with shutdown_timer_lock:
        if shutdown_timer is not None:
            shutdown_timer.cancel()
            shutdown_timer = None


class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, rel_path: str) -> None:
        safe_path = (STATIC_DIR / rel_path).resolve()
        if not str(safe_path).startswith(str(STATIC_DIR.resolve())) or not safe_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        ext = safe_path.suffix.lower()
        content_types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
        }
        data = safe_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_types.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            cancel_shutdown()
            self._serve_static("index.html")
        elif path == "/style.css":
            self._serve_static("style.css")
        elif path == "/app.js":
            self._serve_static("app.js")
        elif path == "/api/settings":
            cancel_shutdown()
            self._send_json(load_settings())
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get("Content-Length", "0"))
        body_bytes = self.rfile.read(content_length) if content_length > 0 else b""

        if path == "/api/process":
            orig_filename = urllib.parse.unquote(
                self.headers.get("X-Filename", "image.png")
            )
            batch_id = self.headers.get("X-Batch-Id", "default")
            opts_raw = urllib.parse.unquote(self.headers.get("X-Options", "{}"))
            try:
                opts = json.loads(opts_raw)
            except json.JSONDecodeError:
                opts = {}

            res = process_single_image(body_bytes, orig_filename, batch_id, opts)
            self._send_json(res)

        elif path == "/api/settings":
            try:
                data = json.loads(body_bytes.decode("utf-8"))
                save_settings(data)
                self._send_json({"ok": True})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)

        elif path == "/api/select-folder":
            try:
                data = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
            except Exception:
                data = {}
            current = data.get("current", str(get_default_output_dir()))
            chosen = select_folder_on_main_thread(current)
            self._send_json({"path": chosen})

        elif path == "/api/open-folder":
            try:
                data = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
            except Exception:
                data = {}
            target = Path(data.get("path") or get_default_output_dir())
            target.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(str(target))
            self._send_json({"ok": True})

        elif path == "/api/shutdown":
            self._send_json({"ok": True})
            schedule_shutdown(1.5)

        else:
            self.send_error(HTTPStatus.NOT_FOUND)


def launch_browser_app(url: str) -> None:
    """Open in Edge/Chrome standalone app mode if available, otherwise default browser."""
    if sys.platform == "win32":
        candidates = [
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("PROGRAMFILES", "")) / "Microsoft/Edge/Application/msedge.exe",
            Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
        ]
        for exe in candidates:
            if exe.is_file():
                try:
                    subprocess.Popen([str(exe), f"--app={url}", "--window-size=1120,820"])
                    return
                except Exception:
                    pass
    webbrowser.open(url)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), RequestHandler)
    server.daemon_threads = True
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    launch_browser_app(url)

    try:
        while not shutdown_event.is_set():
            try:
                task = main_queue.get(timeout=0.2)
                task()
            except queue.Empty:
                pass
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()