import logging
from typing import List, Dict, Any, Tuple, Optional
from io import BytesIO
from lxml import etree
from sqlalchemy.orm import Session

from .models import Feed, Folder
from .feed_parser import parse_feed
from .services import get_or_create_folder
from .fulltext import hash_url

logger = logging.getLogger(__name__)


def parse_opml(content: bytes) -> List[Dict[str, Any]]:
    feeds = []
    try:
        tree = etree.parse(BytesIO(content))
        root = tree.getroot()

        if root.tag.lower() != "opml":
            raise ValueError("Not an OPML file")

        body = root.find(".//body")
        if body is None:
            raise ValueError("OPML file has no body")

        def parse_outline(outline, category_path: List[str] = None):
            if category_path is None:
                category_path = []

            xml_url = outline.get("xmlUrl")
            title = outline.get("title") or outline.get("text") or "Untitled"
            html_url = outline.get("htmlUrl") or ""
            feed_type = outline.get("type", "rss")

            current_path = category_path.copy()
            if not xml_url:
                if title and title not in current_path:
                    current_path.append(title)

            if xml_url and feed_type.lower() in ["rss", "atom"]:
                feeds.append({
                    "title": title,
                    "feed_url": xml_url,
                    "url": html_url,
                    "category": category_path.copy(),
                })

            children = outline.findall("outline")
            for child in children:
                parse_outline(child, current_path)

        for outline in body.findall("outline"):
            parse_outline(outline)

    except Exception as e:
        logger.error(f"Error parsing OPML: {e}")
        raise

    return feeds


def import_opml(db: Session, content: bytes) -> Dict[str, Any]:
    result = {
        "imported": 0,
        "updated": 0,
        "failed": 0,
        "errors": [],
    }

    try:
        feeds = parse_opml(content)
    except Exception as e:
        result["failed"] = 1
        result["errors"].append(f"Failed to parse OPML: {e}")
        return result

    existing_feed_urls = {f.feed_url: f for f in db.query(Feed).all()}

    for feed_data in feeds:
        try:
            feed_url = feed_data["feed_url"]

            folder_id = None
            if feed_data["category"]:
                folder_id = get_or_create_folder(db, feed_data["category"])
                db.flush()

            if feed_url in existing_feed_urls:
                feed = existing_feed_urls[feed_url]
                feed.title = feed_data["title"] or feed.title
                feed.url = feed_data["url"] or feed.url
                if folder_id:
                    feed.folder_id = folder_id
                result["updated"] += 1
            else:
                try:
                    parsed = parse_feed(feed_url)
                    if parsed["status"] == "ok":
                        feed = Feed(
                            title=parsed["title"] or feed_data["title"],
                            url=parsed["url"] or feed_data["url"],
                            feed_url=feed_url,
                            description=parsed["description"],
                            folder_id=folder_id,
                            status="active",
                            etag=parsed["etag"],
                            last_modified=parsed["last_modified"],
                        )
                    else:
                        feed = Feed(
                            title=feed_data["title"],
                            url=feed_data["url"],
                            feed_url=feed_url,
                            folder_id=folder_id,
                            status="active",
                        )
                except Exception as e:
                    logger.warning(f"Could not validate feed {feed_url}: {e}")
                    feed = Feed(
                        title=feed_data["title"],
                        url=feed_data["url"],
                        feed_url=feed_url,
                        folder_id=folder_id,
                        status="active",
                    )

                db.add(feed)
                result["imported"] += 1

            db.flush()

        except Exception as e:
            logger.error(f"Failed to import feed {feed_data.get('feed_url')}: {e}")
            result["failed"] += 1
            result["errors"].append(f"{feed_data.get('feed_url')}: {e}")

    db.commit()
    return result


def export_opml(db: Session) -> str:
    root = etree.Element("opml", version="2.0")
    head = etree.SubElement(root, "head")
    title = etree.SubElement(head, "title")
    title.text = "RSS Reader Subscriptions"
    date_created = etree.SubElement(head, "dateCreated")
    date_created.text = etree.tostring(etree.Element("dateCreated")).decode()

    body = etree.SubElement(root, "body")

    folders = db.query(Folder).filter(Folder.parent_id.is_(None)).all()

    def build_folder_tree(parent_element, folder: Folder):
        outline = etree.SubElement(parent_element, "outline", text=folder.name, title=folder.name)

        for child in folder.children:
            build_folder_tree(outline, child)

        for feed in folder.feeds:
            etree.SubElement(
                outline,
                "outline",
                type="rss",
                text=feed.title,
                title=feed.title,
                xmlUrl=feed.feed_url,
                htmlUrl=feed.url,
            )

    for folder in folders:
        build_folder_tree(body, folder)

    uncategorized_feeds = db.query(Feed).filter(Feed.folder_id.is_(None)).all()
    for feed in uncategorized_feeds:
        etree.SubElement(
            body,
            "outline",
            type="rss",
            text=feed.title,
            title=feed.title,
            xmlUrl=feed.feed_url,
            htmlUrl=feed.url,
        )

    return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8").decode("UTF-8")
