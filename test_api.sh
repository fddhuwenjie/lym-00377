#!/bin/bash
set -e

echo "=========================================="
echo "Testing RSS Reader API"
echo "=========================================="

BASE_URL="http://localhost:8001"

echo ""
echo "1. Testing API root..."
curl -s "$BASE_URL/"

echo ""
echo ""
echo "2. Testing stats..."
curl -s "$BASE_URL/stats" | python3 -m json.tool

echo ""
echo "3. Testing get feeds..."
curl -s "$BASE_URL/feeds" | python3 -m json.tool

echo ""
echo "4. Adding test feed (Hacker News)..."
curl -s -X POST "$BASE_URL/feeds" \
  -H "Content-Type: application/json" \
  -d '{"feed_url": "https://hnrss.org/frontpage"}' | python3 -m json.tool

echo ""
echo "5. Waiting 5 seconds for feed to fetch..."
sleep 5

echo ""
echo "6. Testing get articles..."
curl -s "$BASE_URL/articles?page_size=5" | python3 -m json.tool

echo ""
echo "7. Testing stats again..."
curl -s "$BASE_URL/stats" | python3 -m json.tool

echo ""
echo "=========================================="
echo "API tests completed!"
echo "=========================================="
