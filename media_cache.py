import logging
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

MEDIA_CACHE_DIR = Path(
    os.getenv(
        "MEDIA_CACHE_DIR",
        str(Path(__file__).resolve().parent / "media-cache"),
    )
)
MEDIA_MAX_AGE_SECONDS = 30 * 24 * 60 * 60
IMAGE_CACHE_SECONDS = 7 * 24 * 60 * 60
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MEDIA_ID_PATTERNS = {
    "player": re.compile(r"(?:\d+|default)\Z"),
    "team": re.compile(r"(?:\d+|[a-z]{2,3})\Z"),
    "league": re.compile(r"\d+\Z"),
}


def _normalise_media_id(media_type, media_id):
    if not isinstance(media_id, str):
        media_id = str(media_id)
    if media_type == "team" and media_id.isalpha():
        media_id = media_id.lower()
    pattern = MEDIA_ID_PATTERNS.get(media_type)
    if pattern is None or not pattern.fullmatch(media_id):
        raise ValueError("Invalid media type or ID")
    return media_id


def media_source_url(media_type, media_id):
    media_id = _normalise_media_id(media_type, media_id)
    if media_type == "player":
        return f"https://images.fotmob.com/image_resources/playerimages/{media_id}.png"
    if media_type == "team":
        return f"https://images.fotmob.com/image_resources/logo/teamlogo/{media_id}.png"
    return f"https://images.fotmob.com/image_resources/logo/leaguelogo/dark/{media_id}.png"


def media_cache_path(media_type, media_id):
    media_id = _normalise_media_id(media_type, media_id)
    return MEDIA_CACHE_DIR / media_type / f"{media_id}.png"


def media_url(media_type, media_id):
    return f"/media/{quote(str(media_type), safe='')}/{quote(str(media_id), safe='')}.png"


def cache_media(media_type, media_id):
    source_url = media_source_url(media_type, media_id)
    target = media_cache_path(media_type, media_id)
    try:
        if target.is_file() and time.time() - target.stat().st_mtime < MEDIA_MAX_AGE_SECONDS:
            return target
    except OSError:
        pass

    response = requests.get(source_url, timeout=15)
    response.raise_for_status()
    if len(response.content) > 10 * 1024 * 1024 or not response.content.startswith(PNG_SIGNATURE):
        raise ValueError(f"FotMob returned a non-PNG image for {media_type} {media_id}")

    _ensure_cache_directory(MEDIA_CACHE_DIR)
    _ensure_cache_directory(target.parent)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as image_file:
            temporary_path = Path(image_file.name)
            image_file.write(response.content)
        temporary_path.chmod(0o664)
        os.replace(temporary_path, target)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return target


def _ensure_cache_directory(path):
    try:
        path.mkdir(mode=0o2775)
    except FileExistsError:
        if path.stat().st_mode & 0o2775 == 0o2775:
            return
    path.chmod(0o2775)
