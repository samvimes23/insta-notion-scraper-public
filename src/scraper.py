"""Instagram reel scraping module.

Fetches reel metadata via ``yt-dlp`` and returns raw structured payload.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import subprocess
from typing import Any
from urllib.parse import urlparse


@dataclass(slots=True)
class ReelRawData:
    """Raw reel payload returned by the scraper layer."""

    reel_id: str
    source_url: str
    payload: dict[str, Any]


class InstagramReelScraper:
    """Scraper for collecting reels from Instagram via yt-dlp."""

    def __init__(self, session_cookie: str | None = None) -> None:
        self.session_cookie = session_cookie

    def fetch_reel(self, reel_url: str) -> ReelRawData:
        """Fetch a single reel using yt-dlp JSON extraction."""

        command = [
            "yt-dlp",
            "--no-warnings",
            "--skip-download",
            "--dump-single-json",
            reel_url,
        ]
        if self.session_cookie:
            command.extend(["--add-header", f"Cookie: sessionid={self.session_cookie}"])

        try:
            result = subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(
                "yt-dlp is required but not installed or not found in PATH."
            ) from exc
        except subprocess.CalledProcessError as exc:
            stderr = (exc.stderr or "").strip()
            raise RuntimeError(f"yt-dlp failed to fetch reel data: {stderr}") from exc

        try:
            metadata = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Unable to parse yt-dlp JSON output.") from exc

        caption = metadata.get("description") or metadata.get("title") or ""
        payload: dict[str, Any] = {
            "caption": caption,
            "metadata": metadata,
        }

        reel_id = str(metadata.get("id") or _extract_reel_id(reel_url))
        return ReelRawData(
            reel_id=reel_id,
            source_url=reel_url,
            payload=payload,
        )


def _extract_reel_id(reel_url: str) -> str:
    """Best-effort extraction of reel id from the URL path."""

    path = urlparse(reel_url).path.strip("/")
    if not path:
        return "unknown"
    parts = [part for part in path.split("/") if part]
    if not parts:
        return "unknown"
    return parts[-1]
