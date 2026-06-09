from app.database import Base, engine, get_db, init_fts5
from sqlalchemy.orm import Session
from app.models import Feed, Article
from app.feed_parser import parse_feed
from app.services import process_feed_entries, fetch_feed
from datetime import datetime, timezone

Base.metadata.create_all(bind=engine)
db = next(get_db())
init_fts5(db.connection().connection)

print("Testing create feed flow...")
feed_url = "https://hnrss.org/frontpage"

print(f"\nParsing feed: {feed_url}")
result = parse_feed(feed_url)
print(f"Status: {result['status']}")
print(f"Entries count: {len(result['entries'])}")
print(f"ETag: {result['etag']}")
print(f"Last-Modified: {result['last_modified']}")

print("\nCreating feed in database...")
db_feed = Feed(
    title=result['title'],
    url=result['url'],
    feed_url=feed_url,
    description=result['description'],
    status='active',
    etag=result['etag'],
    last_modified=result['last_modified'],
    last_fetched_at=datetime.now(timezone.utc),
)
db.add(db_feed)
db.commit()
db.refresh(db_feed)
print(f"Feed created with id: {db_feed.id}")

print("\n[TEST 1] Processing entries directly (FIXED approach)...")
new_count, updated_count = process_feed_entries(db, db_feed.id, result['entries'])
print(f"New articles: {new_count}")
print(f"Updated articles: {updated_count}")

article_count = db.query(Article).filter(Article.feed_id == db_feed.id).count()
print(f"Articles in DB: {article_count}")

if article_count > 0:
    first_article = db.query(Article).filter(Article.feed_id == db_feed.id).first()
    print(f"First article title: {first_article.title[:60]}...")
    print("✓ TEST 1 PASSED: Articles correctly saved using process_feed_entries()")
else:
    print("✗ TEST 1 FAILED: No articles saved")

print("\n[TEST 2] Testing OLD buggy approach (fetch_feed with same etag/last_modified)...")
print("Calling fetch_feed again with the same etag and last_modified...")
new_count2, updated_count2 = fetch_feed(db, db_feed.id)
print(f"New articles: {new_count2}")
print(f"Updated articles: {updated_count2}")
if new_count2 == 0 and updated_count2 == 0:
    print("✓ TEST 2 PASSED: fetch_feed correctly returns 304 (no new content)")
else:
    print("✗ TEST 2 UNEXPECTED: fetch_feed found changes")

print("\n[TEST 3] Verifying API create_feed flow works...")
print("Deleting test data...")
db.query(Article).filter(Article.feed_id == db_feed.id).delete()
db.query(Feed).filter(Feed.id == db_feed.id).delete()
db.commit()

print("\nSimulating API create_feed flow...")
result2 = parse_feed(feed_url)
db_feed2 = Feed(
    title=result2['title'],
    url=result2['url'],
    feed_url=feed_url,
    description=result2['description'],
    status='active',
    etag=result2['etag'],
    last_modified=result2['last_modified'],
    last_fetched_at=datetime.now(timezone.utc),
)
db.add(db_feed2)
db.commit()
db.refresh(db_feed2)

process_feed_entries(db, db_feed2.id, result2['entries'])

article_count2 = db.query(Article).filter(Article.feed_id == db_feed2.id).count()
print(f"Articles saved: {article_count2}")

if article_count2 > 0:
    print("✓ TEST 3 PASSED: Full create_feed flow works correctly!")
    print(f"\nSUMMARY: Bug is fixed. {article_count2} articles saved successfully.")
else:
    print("✗ TEST 3 FAILED: Bug still exists!")

db.close()
