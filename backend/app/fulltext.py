import requests
import hashlib
import logging
from typing import Optional, Tuple
import trafilatura
from charset_normalizer import from_bytes
from .config import settings

logger = logging.getLogger(__name__)


def hash_url(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def fetch_full_content(url: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    headers = {
        "User-Agent": settings.USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=settings.REQUEST_TIMEOUT,
            allow_redirects=True,
            verify=True,
        )
        response.raise_for_status()

        if len(response.content) > 10 * 1024 * 1024:
            logger.warning(f"Content too large for {url}: {len(response.content)} bytes")
            return None, None, None

        result = from_bytes(response.content).best()
        if result:
            html_content = str(result)
        else:
            html_content = response.text

        content_html = trafilatura.extract(
            html_content,
            url=url,
            include_links=True,
            include_images=True,
            include_tables=True,
            include_formatting=True,
            output_format="html",
        )

        if content_html:
            extracted_meta = trafilatura.bare_extraction(
                html_content,
                url=url,
            )
            title = extracted_meta.get("title") if extracted_meta else None
            author = extracted_meta.get("author") if extracted_meta else None
            return title, content_html, author

        return None, None, None

    except requests.exceptions.Timeout:
        logger.error(f"Timeout fetching {url}")
        return None, None, None
    except requests.exceptions.TooManyRedirects:
        logger.error(f"Too many redirects for {url}")
        return None, None, None
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error fetching {url}: {e}")
        return None, None, None
    except Exception as e:
        logger.error(f"Error parsing content for {url}: {e}")
        return None, None, None
