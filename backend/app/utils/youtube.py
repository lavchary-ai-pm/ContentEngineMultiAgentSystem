import re
from urllib.parse import urlparse, parse_qs


def extract_video_id(url: str) -> str:
    """Extract YouTube video ID from various URL formats."""
    # Handle youtu.be/VIDEO_ID
    if "youtu.be" in url:
        path = urlparse(url).path
        return path.strip("/")

    # Handle youtube.com/watch?v=VIDEO_ID
    parsed = urlparse(url)
    if "youtube.com" in parsed.hostname or "www.youtube.com" in parsed.hostname:
        qs = parse_qs(parsed.query)
        if "v" in qs:
            return qs["v"][0]
        # Handle youtube.com/embed/VIDEO_ID
        if "/embed/" in parsed.path:
            return parsed.path.split("/embed/")[1].split("/")[0]
        # Handle youtube.com/v/VIDEO_ID
        if "/v/" in parsed.path:
            return parsed.path.split("/v/")[1].split("/")[0]

    # Try regex as fallback
    patterns = [
        r"(?:v=|v\/|embed\/|youtu\.be\/)([\w-]{11})",
        r"^([\w-]{11})$",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    raise ValueError(f"Could not extract video ID from URL: {url}")
