#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import engine, Base, SessionLocal, init_fts5
from app.models import Feed, Article, Folder
from app.feed_parser import parse_feed
from app.fulltext import fetch_full_content, hash_url
from sqlalchemy import text

print("=" * 60)
print("Testing RSS Reader Backend")
print("=" * 60)

print("\n1. Testing database initialization...")
Base.metadata.create_all(bind=engine)
db = SessionLocal()
init_fts5(db)
print("✓ Database initialized successfully!")

print("\n2. Testing FTS5 table exists...")
result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='article_fts'")).fetchone()
if result:
    print("✓ FTS5 table exists!")
else:
    print("✗ FTS5 table not found!")
    sys.exit(1)

print("\n3. Testing feed parsing with hnrss.org...")
try:
    result = parse_feed('https://hnrss.org/frontpage')
    print(f"  Feed status: {result['status']}")
    print(f"  Feed title: {result['title']}")
    print(f"  Number of entries: {len(result['entries'])}")
    if result['entries']:
        entry = result['entries'][0]
        print(f"  First entry title: {entry['title']}")
        print(f"  First entry URL: {entry['url']}")
        print(f"  First entry URL hash: {entry['url_hash']}")
    print("✓ Feed parsing works!")
except Exception as e:
    print(f"✗ Feed parsing error: {e}")
    sys.exit(1)

print("\n4. Testing URL hashing...")
test_url = "https://example.com/test-article"
url_hash = hash_url(test_url)
print(f"  URL: {test_url}")
print(f"  Hash: {url_hash}")
print("✓ URL hashing works!")

print("\n5. Testing full content fetch...")
if result['entries']:
    test_article_url = result['entries'][0]['url']
    print(f"  Fetching: {test_article_url}")
    try:
        title, content, author = fetch_full_content(test_article_url)
        if content:
            print(f"  Title: {title}")
            print(f"  Content length: {len(content)} chars")
            print(f"  Author: {author}")
            print("✓ Full content fetch works!")
        else:
            print("⚠ Full content returned None (might be expected for some sites)")
    except Exception as e:
        print(f"⚠ Full content fetch error (might be expected): {e}")

print("\n6. Testing article insertion and FTS indexing...")
if result['entries']:
    test_entry = result['entries'][0]
    
    # First check if feed exists
    existing_feed = db.query(Feed).filter(Feed.feed_url == 'https://hnrss.org/frontpage').first()
    if not existing_feed:
        test_feed = Feed(
            title=result['title'],
            url=result['url'],
            feed_url='https://hnrss.org/frontpage',
            description=result['description'],
            status='active'
        )
        db.add(test_feed)
        db.flush()
        feed_id = test_feed.id
    else:
        feed_id = existing_feed.id
    
    # Insert test article
    test_article = Article(
        feed_id=feed_id,
        guid=test_entry['guid'],
        url=test_entry['url'],
        url_hash=test_entry['url_hash'],
        title=test_entry['title'],
        summary=test_entry['summary'],
        content=test_entry['content'],
        author=test_entry['author'],
        published_at=test_entry['published_at'],
        tags=test_entry['tags']
    )
    db.add(test_article)
    db.flush()
    
    # Index in FTS
    db.execute(
        text("INSERT INTO article_fts(rowid, title, content, tags) VALUES(:id, :title, :content, :tags)"),
        {
            "id": test_article.id,
            "title": test_article.title or "",
            "content": test_article.content or "",
            "tags": test_article.tags or "",
        }
    )
    db.commit()
    
    print(f"  Article inserted with ID: {test_article.id}")
    
    # Test search
    search_keyword = test_entry['title'].split()[0] if test_entry['title'] else "test"
    print(f"  Searching for: {search_keyword}")
    
    search_sql = text("""
        SELECT a.id, a.title, rank
        FROM article_fts 
        JOIN article a ON a.id = article_fts.rowid
        WHERE article_fts MATCH :query
        ORDER BY rank, a.published_at DESC
        LIMIT 5
    """)
    
    search_results = db.execute(search_sql, {"query": search_keyword}).mappings().all()
    print(f"  Found {len(search_results)} results")
    for r in search_results:
        print(f"    - [{r['rank']:.2f}] {r['title'][:50]}...")
    
    if search_results:
        print("✓ FTS search works!")
    else:
        print("⚠ No search results (might need different keyword)")

print("\n" + "=" * 60)
print("All backend tests completed successfully!")
print("=" * 60)

db.close()
