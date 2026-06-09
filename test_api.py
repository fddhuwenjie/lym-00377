#!/usr/bin/env python3
import json
import time
import urllib.request
import urllib.parse

BASE_URL = "http://localhost:8001"

def request(path, method="GET", data=None):
    url = BASE_URL + path
    req = urllib.request.Request(url, method=method)
    req.add_header("Content-Type", "application/json")
    
    if data:
        req.data = json.dumps(data).encode("utf-8")
    
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"Request failed: {e}")
        return None

print("=" * 60)
print("Testing RSS Reader API")
print("=" * 60)

print("\n1. Testing API root...")
result = request("/")
print(f"   Result: {result}")

print("\n2. Testing stats...")
result = request("/stats")
print(f"   Stats: {json.dumps(result, indent=2, ensure_ascii=False)}")

print("\n3. Testing get feeds...")
result = request("/feeds")
print(f"   Feeds count: {len(result) if result else 0}")

print("\n4. Adding test feed (Hacker News)...")
result = request("/feeds", method="POST", data={"feed_url": "https://hnrss.org/frontpage"})
print(f"   Result: {json.dumps(result, indent=2, ensure_ascii=False) if result else 'Failed'}")

if result and "id" in result:
    feed_id = result["id"]
    print(f"\n5. Waiting 10 seconds for articles to fetch...")
    time.sleep(10)
    
    print("\n6. Testing get articles...")
    result = request("/articles?page_size=5")
    if result:
        print(f"   Total articles: {result.get('total', 0)}")
        print(f"   Returned articles: {len(result.get('items', []))}")
        if result.get("items"):
            article = result["items"][0]
            print(f"   First article: {article['title'][:60]}...")
            print(f"   Is read: {article['is_read']}")
            print(f"   Article ID: {article['id']}")
            
            article_id = article["id"]
            
            print(f"\n7. Testing mark article as read...")
            result = request(f"/articles/{article_id}", method="PATCH", data={"is_read": True})
            if result:
                print(f"   Updated is_read: {result['is_read']}")
            
            print(f"\n8. Testing get article detail (triggers full content fetch)...")
            result = request(f"/articles/{article_id}")
            if result:
                print(f"   Title: {result['title'][:60]}...")
                print(f"   Full content fetched: {result.get('full_content_fetched', False)}")
                content_len = len(result.get("content", "") or "")
                print(f"   Content length: {content_len} chars")
            
            print(f"\n9. Testing star article...")
            result = request(f"/articles/{article_id}", method="PATCH", data={"is_starred": True})
            if result:
                print(f"   Updated is_starred: {result['is_starred']}")
    
    print("\n10. Testing stats after adding feed...")
    result = request("/stats")
    print(f"   Stats: {json.dumps(result, indent=2, ensure_ascii=False)}")
    
    print("\n11. Testing search...")
    result = request("/search?q=space")
    if result:
        print(f"   Search results: {result.get('total', 0)}")
        if result.get("items"):
            for item in result["items"][:3]:
                print(f"   - [{item['rank']:.2f}] {item['title'][:50]}...")

print("\n" + "=" * 60)
print("API tests completed!")
print("=" * 60)
