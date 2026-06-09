import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, text, and_, or_
from sqlalchemy.sql import label
import jieba

from .models import Feed, Article, Folder
from .feed_parser import parse_feed
from .fulltext import fetch_full_content, hash_url
from .config import settings
from . import schemas

logger = logging.getLogger(__name__)


def tokenize_for_search(query: str) -> str:
    words = jieba.cut(query)
    return " ".join(words)


def get_or_create_folder(db: Session, folder_path: List[str], parent_id: Optional[int] = None) -> int:
    if not folder_path:
        return parent_id

    folder_name = folder_path[0]
    folder = db.query(Folder).filter(
        Folder.name == folder_name,
        Folder.parent_id == parent_id
    ).first()

    if not folder:
        folder = Folder(name=folder_name, parent_id=parent_id)
        db.add(folder)
        db.flush()

    return get_or_create_folder(db, folder_path[1:], folder.id)


def process_feed_entries(db: Session, feed_id: int, entries: List[Dict[str, Any]]) -> Tuple[int, int]:
    new_count = 0
    updated_count = 0
    existing_hashes = {a.url_hash for a in db.query(Article.url_hash).filter(Article.feed_id == feed_id).all()}
    existing_guids = {a.guid for a in db.query(Article.guid).filter(Article.feed_id == feed_id, Article.guid.isnot(None)).all()}

    for entry in entries:
        is_new = False
        article = None

        if entry["guid"] and entry["guid"] in existing_guids:
            article = db.query(Article).filter(
                Article.feed_id == feed_id,
                Article.guid == entry["guid"]
            ).first()

        if not article and entry["url_hash"] in existing_hashes:
            article = db.query(Article).filter(
                Article.feed_id == feed_id,
                Article.url_hash == entry["url_hash"]
            ).first()

        if not article:
            article = Article(
                feed_id=feed_id,
                guid=entry["guid"],
                url=entry["url"],
                url_hash=entry["url_hash"],
                title=entry["title"],
                summary=entry["summary"],
                content=entry["content"],
                author=entry["author"],
                published_at=entry["published_at"],
                tags=entry["tags"],
            )
            db.add(article)
            is_new = True
            new_count += 1
        else:
            if article.title != entry["title"] or article.content != entry["content"]:
                article.title = entry["title"]
                article.summary = entry["summary"]
                article.content = entry["content"]
                article.author = entry["author"]
                article.published_at = entry["published_at"]
                article.tags = entry["tags"]
                updated_count += 1

        if is_new:
            db.flush()
            db.execute(
                text("INSERT INTO article_fts(rowid, title, content, tags) VALUES(:id, :title, :content, :tags)"),
                {
                    "id": article.id,
                    "title": article.title or "",
                    "content": article.content or "",
                    "tags": article.tags or "",
                }
            )

    db.commit()
    return new_count, updated_count


def fetch_feed(db: Session, feed_id: int) -> Tuple[int, int]:
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        return 0, 0

    if feed.status == "error":
        return 0, 0

    try:
        result = parse_feed(feed.feed_url, feed.etag, feed.last_modified)

        feed.error_count = 0
        feed.last_error = None
        feed.last_fetched_at = datetime.now(timezone.utc)

        if result["status"] == "not_modified":
            db.commit()
            return 0, 0

        feed.title = result["title"] or feed.title
        feed.url = result["url"] or feed.url
        feed.description = result["description"]
        feed.etag = result["etag"]
        feed.last_modified = result["last_modified"]

        new_count, updated_count = process_feed_entries(db, feed_id, result["entries"])

        db.commit()
        return new_count, updated_count

    except Exception as e:
        logger.error(f"Error fetching feed {feed_id}: {e}")
        feed.error_count += 1
        feed.last_error = str(e)

        if feed.error_count >= settings.MAX_RETRIES:
            feed.status = "error"
            logger.warning(f"Feed {feed_id} marked as error after {feed.error_count} failures")

        db.commit()
        return 0, 0


def fetch_all_feeds(db: Session) -> Dict[str, int]:
    feeds = db.query(Feed).filter(Feed.status == "active").all()
    total_new = 0
    total_updated = 0

    for feed in feeds:
        new_count, updated_count = fetch_feed(db, feed.id)
        total_new += new_count
        total_updated += updated_count

    return {"new": total_new, "updated": total_updated}


def get_article_full_content(db: Session, article_id: int) -> Optional[Article]:
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        return None

    if article.full_content_fetched and article.content:
        return article

    title, content, author = fetch_full_content(article.url)

    if content:
        article.content = content
        article.full_content_fetched = True
        if title:
            article.title = title
        if author:
            article.author = author

        db.execute(
            text("UPDATE article_fts SET title = :title, content = :content WHERE rowid = :id"),
            {
                "id": article.id,
                "title": article.title or "",
                "content": article.content or "",
            }
        )
        db.commit()

    return article


def search_articles(db: Session, query: str, limit: int = 50, offset: int = 0) -> Tuple[List[Dict[str, Any]], int]:
    tokenized = tokenize_for_search(query)
    search_query = f'"{tokenized}"' if " " in tokenized else tokenized

    sql = text(f"""
        SELECT 
            a.id, a.title, a.url, a.summary, a.published_at, 
            a.is_read, a.is_starred, f.title as feed_title,
            rank
        FROM article_fts 
        JOIN article a ON a.id = article_fts.rowid
        LEFT JOIN feed f ON f.id = a.feed_id
        WHERE article_fts MATCH :query
        ORDER BY rank, a.published_at DESC
        LIMIT :limit OFFSET :offset
    """)

    count_sql = text(f"""
        SELECT COUNT(*) as total
        FROM article_fts 
        WHERE article_fts MATCH :query
    """)

    try:
        results = db.execute(sql, {"query": search_query, "limit": limit, "offset": offset}).mappings().all()
        total_result = db.execute(count_sql, {"query": search_query}).mappings().first()
        total = total_result["total"] if total_result else 0

        return [dict(r) for r in results], total
    except Exception as e:
        logger.error(f"Search error: {e}")
        return [], 0


def get_unread_count(db: Session, feed_id: Optional[int] = None, folder_id: Optional[int] = None) -> int:
    query = db.query(func.count(Article.id)).filter(Article.is_read == False)

    if feed_id:
        query = query.filter(Article.feed_id == feed_id)
    elif folder_id:
        feed_ids = db.query(Feed.id).filter(Feed.folder_id == folder_id).all()
        feed_ids = [f[0] for f in feed_ids]
        if feed_ids:
            query = query.filter(Article.feed_id.in_(feed_ids))

    return query.scalar() or 0


def mark_all_read(db: Session, feed_id: Optional[int] = None, folder_id: Optional[int] = None) -> int:
    query = db.query(Article).filter(Article.is_read == False)

    if feed_id:
        query = query.filter(Article.feed_id == feed_id)
    elif folder_id:
        feed_ids = db.query(Feed.id).filter(Feed.folder_id == folder_id).all()
        feed_ids = [f[0] for f in feed_ids]
        if feed_ids:
            query = query.filter(Article.feed_id.in_(feed_ids))

    count = query.update({Article.is_read: True}, synchronize_session=False)
    db.commit()
    return count
