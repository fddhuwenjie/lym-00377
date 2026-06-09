from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base


class Folder(Base):
    __tablename__ = "folder"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    parent_id = Column(Integer, ForeignKey("folder.id", ondelete="CASCADE"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    parent = relationship("Folder", remote_side=[id], back_populates="children")
    children = relationship("Folder", back_populates="parent", cascade="all, delete-orphan")
    feeds = relationship("Feed", back_populates="folder", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_folder_parent_id", "parent_id"),
    )


class Feed(Base):
    __tablename__ = "feed"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(512), nullable=False)
    url = Column(String(1024), nullable=False, unique=True)
    feed_url = Column(String(1024), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    folder_id = Column(Integer, ForeignKey("folder.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="active", nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    last_error = Column(Text, nullable=True)
    last_fetched_at = Column(DateTime(timezone=True), nullable=True)
    etag = Column(String(255), nullable=True)
    last_modified = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    folder = relationship("Folder", back_populates="feeds")
    articles = relationship("Article", back_populates="feed", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_feed_status", "status"),
        Index("ix_feed_folder_id", "folder_id"),
    )


class Article(Base):
    __tablename__ = "article"

    id = Column(Integer, primary_key=True, index=True)
    feed_id = Column(Integer, ForeignKey("feed.id", ondelete="CASCADE"), nullable=False)
    guid = Column(String(1024), nullable=True)
    url = Column(String(2048), nullable=False)
    url_hash = Column(String(64), nullable=False, unique=True)
    title = Column(String(1024), nullable=False)
    summary = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    author = Column(String(255), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    is_starred = Column(Boolean, default=False, nullable=False)
    tags = Column(String(1024), nullable=True)
    full_content_fetched = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    feed = relationship("Feed", back_populates="articles")

    __table_args__ = (
        Index("ix_article_feed_id", "feed_id"),
        Index("ix_article_guid", "guid"),
        Index("ix_article_is_read", "is_read"),
        Index("ix_article_is_starred", "is_starred"),
        Index("ix_article_published_at", "published_at"),
    )
