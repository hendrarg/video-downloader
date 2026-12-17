import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


def _find_gallery_dl_executable() -> str:
    venv_candidate = Path(sys.executable).parent / ("gallery-dl.exe" if sys.platform == "win32" else "gallery-dl")
    if venv_candidate.exists():
        return str(venv_candidate)
    return "gallery-dl"


async def dump_gallery_dl_items(url: str, timeout: float = 25.0) -> List[Dict[str, Any]]:
    exe = _find_gallery_dl_executable()

    def _run() -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [exe, "--dump-json", "--no-mtime", url],
            capture_output=True,
            timeout=timeout,
            check=False,
        )

    try:
        proc = await asyncio.to_thread(_run)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return []

    if proc.returncode != 0 or not proc.stdout:
        return []

    raw_text = proc.stdout.decode("utf-8", errors="replace").strip()
    if not raw_text:
        return []

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return []

    items: List[Dict[str, Any]] = []
    # gallery-dl --dump-json emits a list of [type_id, url_or_data, metadata] tuples.
    if isinstance(parsed, list):
        for entry in parsed:
            if not isinstance(entry, list) or len(entry) < 2:
                continue
            item_type = entry[0]
            if item_type == 3 and isinstance(entry[1], str):
                meta = entry[2] if len(entry) > 2 and isinstance(entry[2], dict) else {}
                items.append({"url": entry[1], "meta": meta})
    return items
