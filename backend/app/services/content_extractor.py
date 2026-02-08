import asyncio
import logging
import requests

from app.utils.youtube import extract_video_id

logger = logging.getLogger(__name__)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


async def extract_content(source_type: str, content: str) -> dict:
    """Extract text content from a source. Returns dict with title and text."""
    if source_type == "youtube":
        return await extract_youtube_transcript(content)
    elif source_type == "article":
        return await extract_article_text(content)
    elif source_type == "text":
        return {"title": "Raw Text Input", "text": content}
    else:
        raise ValueError(f"Unknown source type: {source_type}")


async def extract_youtube_transcript(url: str) -> dict:
    """Extract transcript from a YouTube video using yt-dlp with youtube-transcript-api fallback."""
    def _extract():
        video_id = extract_video_id(url)

        # Primary: yt-dlp (most robust against YouTube's bot detection)
        try:
            return _extract_with_ytdlp(video_id)
        except Exception as e:
            logger.warning(f"yt-dlp failed for {video_id}: {e}")

        # Fallback: youtube-transcript-api
        try:
            return _extract_with_transcript_api(video_id)
        except Exception as e:
            logger.warning(f"youtube-transcript-api failed for {video_id}: {e}")

        raise ValueError(
            f"Could not extract transcript from YouTube video: {video_id}. "
            "The video may not have captions available."
        )

    return await asyncio.to_thread(_extract)


def _extract_with_ytdlp(video_id: str) -> dict:
    """Extract YouTube transcript using yt-dlp."""
    import yt_dlp

    ydl_opts = {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en"],
        "subtitlesformat": "json3",
        "quiet": True,
        "no_warnings": True,
        "extractor_args": {"youtube": {"player_client": ["android_vr"]}},
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(
            f"https://www.youtube.com/watch?v={video_id}", download=False
        )
        title = info.get("title", f"YouTube Video ({video_id})")

        # Get English subtitles (manual preferred over auto)
        subs = info.get("subtitles", {})
        auto_subs = info.get("automatic_captions", {})
        en_subs = subs.get("en", auto_subs.get("en", []))

        if not en_subs:
            raise ValueError("No English subtitles found")

        # Find json3 format for structured parsing
        json3_sub = next(
            (s for s in en_subs if s.get("ext") == "json3"), None
        )
        if not json3_sub:
            raise ValueError("No json3 subtitle format available")

        # Download and parse the subtitle data
        resp = requests.get(json3_sub["url"], timeout=15)
        resp.raise_for_status()
        data = resp.json()

        text_parts = []
        for event in data.get("events", []):
            for seg in event.get("segs", []):
                t = seg.get("utf8", "").strip()
                if t and t != "\n":
                    text_parts.append(t)

        full_text = " ".join(text_parts)
        if not full_text:
            raise ValueError("Subtitle file was empty")

        if len(full_text) > 12000:
            full_text = full_text[:12000] + "... [truncated]"

        return {"title": title, "text": full_text}


def _extract_with_transcript_api(video_id: str) -> dict:
    """Extract YouTube transcript using youtube-transcript-api."""
    from youtube_transcript_api import YouTubeTranscriptApi

    ytt_api = YouTubeTranscriptApi()
    transcript = ytt_api.fetch(video_id)
    full_text = " ".join([snippet.text for snippet in transcript])

    title = f"YouTube Video ({video_id})"

    if len(full_text) > 12000:
        full_text = full_text[:12000] + "... [truncated]"

    return {"title": title, "text": full_text}


async def extract_article_text(url: str) -> dict:
    """Extract text from an article URL using trafilatura with newspaper3k fallback."""
    def _extract():
        # Fetch HTML with browser-like headers (avoids bot blocks)
        html = None
        try:
            resp = requests.get(url, headers=BROWSER_HEADERS, timeout=15)
            resp.raise_for_status()
            html = resp.text
        except Exception as e:
            logger.warning(f"Failed to fetch article URL: {e}")

        # Primary: trafilatura
        try:
            import trafilatura

            source = html
            if not source:
                source = trafilatura.fetch_url(url)

            if source:
                extracted = trafilatura.extract(source)
                if extracted and len(extracted) > 100:
                    metadata = trafilatura.extract(
                        source, output_format="json", include_comments=False
                    )
                    title = "Article"
                    try:
                        import json
                        meta = json.loads(metadata) if metadata else {}
                        title = meta.get("title", "Article") or "Article"
                    except Exception:
                        pass

                    if len(extracted) > 12000:
                        extracted = extracted[:12000] + "... [truncated]"

                    return {"title": title, "text": extracted}
        except Exception as e:
            logger.warning(f"trafilatura failed for {url}: {e}")

        # Fallback: newspaper3k
        try:
            from newspaper import Article
            article = Article(url)
            if html:
                article.set_html(html)
            else:
                article.download()
            article.parse()
            text = article.text
            if text and len(text) > 100:
                if len(text) > 12000:
                    text = text[:12000] + "... [truncated]"
                return {"title": article.title or "Article", "text": text}
        except Exception as e:
            logger.warning(f"newspaper3k failed for {url}: {e}")

        raise ValueError(f"Could not extract text from article: {url}")

    return await asyncio.to_thread(_extract)
