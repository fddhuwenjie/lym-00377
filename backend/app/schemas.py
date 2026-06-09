from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


class FolderBase(BaseModel):
    name: str
    parent_id: Optional[int] = None


class FolderCreate(FolderBase):
    pass


class FolderUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None


class Folder(FolderBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    children: List["Folder"] = []
    feeds: List["Feed"] = []

    class Config:
        from_attributes = True


class FeedBase(BaseModel):
    feed_url: str
    folder_id: Optional[int] = None


class FeedCreate(FeedBase):
    pass


class FeedUpdate(BaseModel):
    title: Optional[str] = None
    folder_id: Optional[int] = None


class Feed(FeedBase):
    id: int
    title: str
    url: str
    description: Optional[str] = None
    status: str
    error_count: int
    last_error: Optional[str] = None
    last_fetched_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    unread_count: int = 0

    class Config:
        from_attributes = True


class ArticleBase(BaseModel):
    pass


class ArticleUpdate(BaseModel):
    is_read: Optional[bool] = None
    is_starred: Optional[bool] = None


class Article(ArticleBase):
    id: int
    feed_id: int
    guid: Optional[str] = None
    url: str
    title: str
    summary: Optional[str] = None
    content: Optional[str] = None
    author: Optional[str] = None
    published_at: datetime
    is_read: bool
    is_starred: bool
    tags: Optional[str] = None
    full_content_fetched: bool
    feed_title: Optional[str] = None

    class Config:
        from_attributes = True


class PaginatedResponse(BaseModel):
    items: List[Article]
    total: int
    page: int
    page_size: int
    has_next: bool
    has_prev: bool


class SearchResult(BaseModel):
    id: int
    title: str
    url: str
    summary: Optional[str] = None
    published_at: datetime
    is_read: bool
    is_starred: bool
    feed_title: Optional[str] = None
    rank: float


class OPMLImportResult(BaseModel):
    imported: int
    updated: int
    failed: int
    errors: List[str] = []


Folder.model_rebuild()
