import asyncio
import re
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import yt_dlp

from app.models.schemas import MediaFormat
from app.services.extractors.base import ExtractionError

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def find_ffmpeg_location() -> Optional[str]:
    path = shutil.which("ffmpeg")
    return str(Path(path).parent) if path else None


def _detect_js_runtimes() -> Dict[str, Dict[str, str]]:
    runtimes: Dict[str, Dict[str, str]] = {}
    node_path = shutil.which("node")
    if node_path:
        runtimes["node"] = {"path": node_path}
    deno_path = shutil.which("deno")
    if deno_path:
        runtimes["deno"] = {"path": deno_path}
    return runtimes


def _common_ydl_opts() -> Dict[str, Any]:
    opts: Dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "nocolor": True,
        "noplaylist": True,
        "socket_timeout": 25,
        "retries": 3,
        "fragment_retries": 3,
    }
    ffmpeg_loc = find_ffmpeg_location()
    if ffmpeg_loc:
        opts["ffmpeg_location"] = ffmpeg_loc

    js_runtimes = _detect_js_runtimes()
    if js_runtimes:
        opts["js_runtimes"] = js_runtimes
        opts["remote_components"] = {"ejs:github"}

    return opts


def _friendly_ytdlp_error(exc: Exception) -> str:
    msg = _ANSI_ESCAPE_RE.sub("", str(exc)).strip()
    lower = msg.lower()
    if "login" in lower or "cookies" in lower or "sign in" in lower or "private" in lower:
        return "This content appears to be private or requires login, so it cannot be downloaded publicly."
    if "age" in lower and "restrict" in lower:
        return "This video is age-restricted and cannot be accessed without an account."
    if "unavailable" in lower or "removed" in lower or "404" in lower:
        return "Media was not found or is no longer publicly available."
    return f"Failed to extract media: {msg}"


async def extract_ytdlp_info(url: str) -> Dict[str, Any]:
    ydl_opts = _common_ydl_opts()
    ydl_opts.update(
        {
            "skip_download": True,
            "extract_flat": False,
        }
    )

    def _run() -> Dict[str, Any]:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                raise ExtractionError("No media metadata returned.")
            if "entries" in info and info["entries"]:
                entries = [entry for entry in info["entries"] if entry]
                if entries:
                    return entries[0]
            return info

    try:
        return await asyncio.to_thread(_run)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(_friendly_ytdlp_error(exc)) from exc


def build_video_formats(info: Dict[str, Any], include_audio_mp3: bool = True) -> List[MediaFormat]:
    raw_formats = info.get("formats") or []
    duration = info.get("duration") or 0

    best_audio_size = 0
    has_audio_stream = False
    for fmt in raw_formats:
        acodec = fmt.get("acodec")
        vcodec = fmt.get("vcodec")
        if acodec and acodec != "none":
            has_audio_stream = True
            if not vcodec or vcodec == "none":
                sz = fmt.get("filesize") or fmt.get("filesize_approx") or 0
                if sz > best_audio_size:
                    best_audio_size = sz

    height_buckets: Dict[int, Dict[str, Any]] = {}
    for fmt in raw_formats:
        vcodec = fmt.get("vcodec")
        if not vcodec or vcodec == "none":
            continue
        height = fmt.get("height") or 0
        if height <= 0:
            continue

        bucket_height = height
        sz = fmt.get("filesize") or fmt.get("filesize_approx")
        if not sz and fmt.get("tbr") and duration:
            sz = int((float(fmt["tbr"]) * 1000 / 8) * float(duration))

        acodec = fmt.get("acodec")
        has_own_audio = bool(acodec and acodec != "none")
        total_est = (sz + best_audio_size) if (sz and not has_own_audio and best_audio_size) else sz

        score = (
            1 if fmt.get("ext") == "mp4" else 0,
            1 if has_own_audio else 0,
            float(fmt.get("tbr") or 0),
        )
        prev = height_buckets.get(bucket_height)
        if not prev or score > prev["score"]:
            height_buckets[bucket_height] = {
                "score": score,
                "height": bucket_height,
                "size": total_est,
            }

    results: List[MediaFormat] = []
    for h in sorted(height_buckets.keys(), reverse=True):
        entry = height_buckets[h]
        results.append(
            MediaFormat(
                format_id=f"height:{h}",
                label=f"{h}p MP4",
                ext="mp4",
                resolution=f"{h}p",
                filesize_bytes=entry["size"],
                has_video=True,
                has_audio=True,
                is_audio_only=False,
                direct_url=None,
            )
        )

    if not results and info.get("url"):
        top_ext = (info.get("ext") or "").lower()
        top_vcodec = info.get("vcodec")
        top_acodec = info.get("acodec")
        if top_acodec and top_acodec != "none":
            has_audio_stream = True
        if top_vcodec != "none" and top_ext not in {"mp3", "m4a", "aac", "ogg", "opus", "wav", "flac"}:
            results.append(
                MediaFormat(
                    format_id="best",
                    label="Best Quality MP4",
                    ext=info.get("ext") or "mp4",
                    resolution=f"{info['height']}p" if info.get("height") else None,
                    filesize_bytes=info.get("filesize") or info.get("filesize_approx"),
                    has_video=True,
                    has_audio=True,
                    is_audio_only=False,
                    direct_url=None,
                )
            )

    if include_audio_mp3 and (has_audio_stream or results):
        results.append(
            MediaFormat(
                format_id="audio:mp3",
                label="Audio Only (MP3)",
                ext="mp3",
                resolution="192 kbps",
                filesize_bytes=best_audio_size or None,
                has_video=False,
                has_audio=True,
                is_audio_only=True,
            )
        )

    return results


def _resolve_ytdlp_selector(format_id: Optional[str], audio_only: bool) -> str:
    if audio_only or format_id == "audio:mp3":
        return "bestaudio[ext=m4a]/bestaudio/best"
    if format_id and format_id.startswith("height:"):
        try:
            h = int(format_id.split(":", 1)[1])
            return (
                f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
            )
        except ValueError:
            pass
    if format_id and format_id != "best":
        return format_id
    return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"


async def download_with_ytdlp(
    url: str,
    output_stem: Path,
    format_id: Optional[str],
    audio_only: bool,
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Path:
    is_audio = audio_only or format_id == "audio:mp3"
    selector = _resolve_ytdlp_selector(format_id, is_audio)

    def _hook(d: Dict[str, Any]) -> None:
        if progress_cb:
            progress_cb(d)

    ydl_opts = _common_ydl_opts()
    ydl_opts.update(
        {
            "format": selector,
            "outtmpl": f"{output_stem}.%(ext)s",
            "progress_hooks": [_hook],
        }
    )

    if is_audio:
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]
    else:
        ydl_opts["merge_output_format"] = "mp4"

    def _cleanup_partial() -> None:
        parent = output_stem.parent
        prefix = output_stem.name
        for p in parent.glob(f"{prefix}.*"):
            if p.is_file() and (p.name.endswith(".part") or p.name.endswith(".ytdl")):
                p.unlink(missing_ok=True)

    def _run_once(opts: Dict[str, Any]) -> Path:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                raise ExtractionError("yt-dlp did not produce an output file.")

            expected_ext = "mp3" if is_audio else "mp4"
            candidate = Path(f"{output_stem}.{expected_ext}")
            if candidate.exists():
                return candidate

            parent = output_stem.parent
            prefix = output_stem.name
            matches = sorted(
                (p for p in parent.glob(f"{prefix}.*") if p.is_file() and not p.name.endswith(".part")),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if matches:
                return matches[0]
            raise ExtractionError("Download finished but the output file could not be found.")

    def _run() -> Path:
        attempts: List[Dict[str, Any]] = [
            dict(ydl_opts),
            {
                **ydl_opts,
                "extractor_args": {"youtube": {"player_client": ["visionos", "android_vr"]}},
            },
        ]
        if is_audio:
            attempts.append(
                {
                    **ydl_opts,
                    "format": "18/best[ext=mp4]/best",
                    "extractor_args": {"youtube": {"player_client": ["android_vr", "visionos"]}},
                }
            )

        last_exc: Optional[Exception] = None
        for idx, attempt_opts in enumerate(attempts):
            try:
                return _run_once(attempt_opts)
            except Exception as exc:
                last_exc = exc
                lower = str(exc).lower()
                is_forbidden = "403" in lower or "forbidden" in lower
                if not is_forbidden or idx == len(attempts) - 1:
                    raise
                _cleanup_partial()

        assert last_exc is not None
        raise last_exc

    try:
        return await asyncio.to_thread(_run)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(_friendly_ytdlp_error(exc)) from exc
