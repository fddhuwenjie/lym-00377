import feedparser
import requests
import hashlib
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse
from .config import settings
from .fulltext import hash_url

logger = logging.getLogger(__name__)

feedparser.USER_AGENT = settings.USER_AGENT


def parse_datetime(entry: Dict[str, Any]) -> Optional[datetime]:
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        return datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
    if hasattr(entry, "updated_parsed") and entry.updated_parsed:
        return datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def get_entry_content(entry: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    content = None
    summary = None

    if hasattr(entry, "content") and entry.content:
        for c in entry.content:
            if c.get("type", "") in ["text/html", "text/plain", "application/xhtml+xml"]:
                content = c.get("value")
                break

    if hasattr(entry, "summary") and entry.summary:
        summary = entry.summary

    if content is None and summary:
        content = summary

    return content, summary


def get_entry_guid(entry: Dict[str, Any]) -> Optional[str]:
    if hasattr(entry, "id") and entry.id:
        return entry.id
    return None


def get_entry_tags(entry: Dict[str, Any]) -> Optional[str]:
    if hasattr(entry, "tags") and entry.tags:
        tags = []
        for tag in entry.tags:
            if hasattr(tag, "term"):
                tags.append(tag.term)
            elif isinstance(tag, dict) and "term" in tag:
                tags.append(tag["term"])
        if tags:
            return ",".join(tags)
    return None


def get_entry_author(entry: Dict[str, Any]) -> Optional[str]:
    if hasattr(entry, "author_detail") and entry.author_detail:
        if hasattr(entry.author_detail, "name"):
            return entry.author_detail.name
    if hasattr(entry, "author") and entry.author:
        return entry.author
    return None


def get_entry_link(entry: Dict[str, Any]) -> Optional[str]:
    if hasattr(entry, "link") and entry.link:
        return entry.link
    if hasattr(entry, "links") and entry.links:
        for link in entry.links:
            if link.get("rel", "alternate") == "alternate":
                return link.get("href")
    return None


def parse_feed(feed_url: str, etag: Optional[str] = None, last_modified: Optional[str] = None) -> Dict[str, Any]:
    headers = {}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    try:
        if headers:
            parsed = feedparser.parse(feed_url, request_headers=headers)
        else:
            parsed = feedparser.parse(feed_url)

        if hasattr(parsed, "status"):
            if parsed.status == 304:
                return {"status": "not_modified", "entries": []}
            if parsed.status >= 400:
                raise Exception(f"HTTP Error {parsed.status}")

        if hasattr(parsed, "bozo") and parsed.bozo != 0:
            logger.warning(f"Feed parsing warning for {feed_url}: {parsed.bozo_exception}")

        feed_info = parsed.feed
        feed_title = getattr(feed_info, "title", "Untitled Feed")
        feed_link = getattr(feed_info, "link", "")
        feed_description = getattr(feed_info, "description", "")

        new_etag = getattr(parsed, "etag", None)
        new_last_modified = getattr(parsed, "modified", None) or getattr(parsed, "updated", None)

        entries = []
        for entry in parsed.entries:
            try:
                entry_url = get_entry_link(entry)
                if not entry_url:
                    continue

                url_h = hash_url(entry_url)
                guid = get_entry_guid(entry)
                content, summary = get_entry_content(entry)
                published_at = parse_datetime(entry)
                tags = get_entry_tags(entry)
                author = get_entry_author(entry)
                entry_title = getattr(entry, "title", "Untitled")

                entries.append({
                    "guid": guid,
                    "url": entry_url,
                    "url_hash": url_h,
                    "title": entry_title,
                    "summary": summary,
                    "content": content,
                    "author": author,
                    "published_at": published_at,
                    "tags": tags,
                })
            except Exception as e:
                logger.error(f"Error parsing entry from {feed_url}: {e}")
                continue

        return {
            "status": "ok",
            "title": feed_title,
            "url": feed_link,
            "description": feed_description,
            "etag": new_etag,
            "last_modified": new_last_modified,
            "entries": entries,
        }

    except Exception as e:
        logger.error(f"Error fetching/parsing feed {feed_url}: {e}")
        raise
