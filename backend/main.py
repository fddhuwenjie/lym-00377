import logging
from contextlib import asynccontextmanager
from typing import List, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, Query, UploadFile, File, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, and_, text

from app.config import settings
from app.database import Base, engine, get_db, init_fts5, rebuild_fts_index
from app.models import Feed, Article, Folder
from app import schemas
from app.feed_parser import parse_feed
from app.services import (
    fetch_feed, fetch_all_feeds, get_article_full_content,
    search_articles, get_unread_count, mark_all_read,
    process_feed_entries,
)
from app.opml_handler import import_opml, export_opml
from app.scheduler import start_scheduler, stop_scheduler, trigger_manual_fetch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    init_fts5(db)
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="RSS Reader API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"status": "ok", "message": "RSS Reader API"}


@app.get("/folders", response_model=List[schemas.Folder])
def get_folders(db: Session = Depends(get_db)):
    folders = db.query(Folder).filter(Folder.parent_id.is_(None)).all()
    return folders


@app.post("/folders", response_model=schemas.Folder)
def create_folder(folder: schemas.FolderCreate, db: Session = Depends(get_db)):
    db_folder = Folder(name=folder.name, parent_id=folder.parent_id)
    db.add(db_folder)
    db.commit()
    db.refresh(db_folder)
    return db_folder


@app.delete("/folders/{folder_id}")
def delete_folder(folder_id: int, db: Session = Depends(get_db)):
    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    db.delete(folder)
    db.commit()
    return {"status": "ok"}


@app.get("/feeds", response_model=List[schemas.Feed])
def get_feeds(db: Session = Depends(get_db)):
    feeds = db.query(Feed).order_by(Feed.title).all()
    result = []
    for feed in feeds:
        feed_dict = schemas.Feed.model_validate(feed).model_dump()
        feed_dict["unread_count"] = get_unread_count(db, feed_id=feed.id)
        result.append(schemas.Feed(**feed_dict))
    return result


@app.post("/feeds", response_model=schemas.Feed)
def create_feed(feed_create: schemas.FeedCreate, db: Session = Depends(get_db)):
    existing = db.query(Feed).filter(Feed.feed_url == feed_create.feed_url).first()
    if existing:
        raise HTTPException(status_code=400, detail="Feed already exists")

    try:
        result = parse_feed(feed_create.feed_url)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse feed: {e}")

    if result["status"] != "ok":
        raise HTTPException(status_code=400, detail="Failed to fetch feed")

    db_feed = Feed(
        title=result["title"],
        url=result["url"],
        feed_url=feed_create.feed_url,
        description=result["description"],
        folder_id=feed_create.folder_id,
        status="active",
        etag=result["etag"],
        last_modified=result["last_modified"],
        last_fetched_at=datetime.now(timezone.utc),
    )
    db.add(db_feed)
    db.commit()
    db.refresh(db_feed)

    process_feed_entries(db, db_feed.id, result["entries"])

    feed_dict = schemas.Feed.model_validate(db_feed).model_dump()
    feed_dict["unread_count"] = get_unread_count(db, feed_id=db_feed.id)
    return schemas.Feed(**feed_dict)


@app.get("/feeds/{feed_id}", response_model=schemas.Feed)
def get_feed(feed_id: int, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")
    feed_dict = schemas.Feed.model_validate(feed).model_dump()
    feed_dict["unread_count"] = get_unread_count(db, feed_id=feed.id)
    return schemas.Feed(**feed_dict)


@app.put("/feeds/{feed_id}", response_model=schemas.Feed)
def update_feed(feed_id: int, feed_update: schemas.FeedUpdate, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")

    if feed_update.title:
        feed.title = feed_update.title
    if feed_update.folder_id is not None:
        feed.folder_id = feed_update.folder_id

    db.commit()
    db.refresh(feed)
    feed_dict = schemas.Feed.model_validate(feed).model_dump()
    feed_dict["unread_count"] = get_unread_count(db, feed_id=feed.id)
    return schemas.Feed(**feed_dict)


@app.delete("/feeds/{feed_id}")
def delete_feed(feed_id: int, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")

    db.execute(text("DELETE FROM article_fts WHERE rowid IN (SELECT id FROM article WHERE feed_id = :feed_id)"), {"feed_id": feed_id})
    db.delete(feed)
    db.commit()
    return {"status": "ok"}


@app.post("/feeds/{feed_id}/refresh")
def refresh_feed(feed_id: int, db: Session = Depends(get_db)):
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=404, detail="Feed not found")

    feed.status = "active"
    feed.error_count = 0
    db.commit()

    new_count, updated_count = fetch_feed(db, feed_id)
    return {"status": "ok", "new": new_count, "updated": updated_count}


@app.post("/feeds/refresh-all")
def refresh_all_feeds(db: Session = Depends(get_db)):
    trigger_manual_fetch()
    return {"status": "ok", "message": "Refresh triggered"}


@app.post("/feeds/{feed_id}/mark-all-read")
def mark_feed_read(feed_id: int, db: Session = Depends(get_db)):
    count = mark_all_read(db, feed_id=feed_id)
    return {"status": "ok", "marked_count": count}


@app.get("/articles", response_model=schemas.PaginatedResponse)
def get_articles(
    feed_id: Optional[int] = None,
    folder_id: Optional[int] = None,
    unread_only: bool = False,
    starred_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(Article, Feed.title.label("feed_title")).outerjoin(Feed, Article.feed_id == Feed.id)

    if feed_id:
        query = query.filter(Article.feed_id == feed_id)
    elif folder_id:
        feed_ids = db.query(Feed.id).filter(Feed.folder_id == folder_id).all()
        feed_ids = [f[0] for f in feed_ids]
        if feed_ids:
            query = query.filter(Article.feed_id.in_(feed_ids))

    if unread_only:
        query = query.filter(Article.is_read == False)
    if starred_only:
        query = query.filter(Article.is_starred == True)

    total = query.count()
    offset = (page - 1) * page_size
    results = query.order_by(Article.published_at.desc()).offset(offset).limit(page_size).all()

    articles = []
    for article, feed_title in results:
        article_dict = schemas.Article.model_validate(article).model_dump()
        article_dict["feed_title"] = feed_title
        articles.append(schemas.Article(**article_dict))

    return schemas.PaginatedResponse(
        items=articles,
        total=total,
        page=page,
        page_size=page_size,
        has_next=offset + page_size < total,
        has_prev=page > 1,
    )


@app.get("/articles/{article_id}", response_model=schemas.Article)
def get_article(article_id: int, db: Session = Depends(get_db)):
    result = db.query(Article, Feed.title.label("feed_title")).outerjoin(Feed, Article.feed_id == Feed.id).filter(Article.id == article_id).first()

    if not result:
        raise HTTPException(status_code=404, detail="Article not found")

    article, feed_title = result
    article = get_article_full_content(db, article_id)

    article_dict = schemas.Article.model_validate(article).model_dump()
    article_dict["feed_title"] = feed_title
    return schemas.Article(**article_dict)


@app.patch("/articles/{article_id}", response_model=schemas.Article)
def update_article(article_id: int, update: schemas.ArticleUpdate, db: Session = Depends(get_db)):
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    if update.is_read is not None:
        article.is_read = update.is_read
    if update.is_starred is not None:
        article.is_starred = update.is_starred

    db.commit()
    db.refresh(article)

    result = db.query(Article, Feed.title.label("feed_title")).outerjoin(Feed, Article.feed_id == Feed.id).filter(Article.id == article_id).first()
    article, feed_title = result

    article_dict = schemas.Article.model_validate(article).model_dump()
    article_dict["feed_title"] = feed_title
    return schemas.Article(**article_dict)


@app.get("/search")
def search(
    q: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    if not q.strip():
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    offset = (page - 1) * page_size
    results, total = search_articles(db, q, limit=page_size, offset=offset)

    return {
        "items": results,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": offset + page_size < total,
        "has_prev": page > 1,
    }


@app.post("/opml/import", response_model=schemas.OPMLImportResult)
async def import_opml_endpoint(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.endswith(".opml") and not file.filename.endswith(".xml"):
        raise HTTPException(status_code=400, detail="File must be .opml or .xml")

    content = await file.read()
    result = import_opml(db, content)

    for feed in db.query(Feed).all():
        if feed.status == "active":
            fetch_feed(db, feed.id)

    return schemas.OPMLImportResult(**result)


@app.get("/opml/export")
def export_opml_endpoint(db: Session = Depends(get_db)):
    content = export_opml(db)
    return Response(
        content=content,
        media_type="text/xml",
        headers={"Content-Disposition": "attachment; filename=subscriptions.opml"},
    )


@app.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    total_feeds = db.query(Feed).count()
    total_articles = db.query(Article).count()
    unread_articles = db.query(Article).filter(Article.is_read == False).count()
    starred_articles = db.query(Article).filter(Article.is_starred == True).count()
    error_feeds = db.query(Feed).filter(Feed.status == "error").count()

    return {
        "total_feeds": total_feeds,
        "total_articles": total_articles,
        "unread_articles": unread_articles,
        "starred_articles": starred_articles,
        "error_feeds": error_feeds,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
