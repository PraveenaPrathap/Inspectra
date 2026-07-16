from __future__ import annotations

from typing import Optional, Tuple


def parse_github_url(url: str) -> Tuple[Optional[str], Optional[str]]:
    normalized = url.strip()
    if not normalized.startswith("https://github.com/"):
        return None, None

    parts = normalized.removeprefix("https://github.com/").strip("/").split("/")
    if len(parts) < 2:
        return None, None
    return parts[0], parts[1]
