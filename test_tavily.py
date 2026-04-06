#!/usr/bin/env python3
"""
Test script for Tavily Super Web Search tool integration.
Demonstrates the power of Tavily AI Search vs traditional DuckDuckGo searches.
"""

from src.tools.web_search import (
    super_web_search,
    cinema_search,
    weather_search,
    general_search,
)

print("=" * 80)
print("TAVILY SUPER WEB SEARCH - Comprehensive Test Suite")
print("=" * 80)

# Test 1: Movie Showtimes using Tavily
print("\n[Test 1] Tavily Super Web Search - Movie Showtimes")
print("-" * 80)
query1 = "Hôm nay rạp CGV Đống Đa Hà Nội có chiếu những phim gì?"
print(f"Query: {query1}")
print(f"\nResult:")
result1 = super_web_search(query1)
print(result1)

# Test 2: Complex query combining movie + reviews using Tavily
print("\n\n[Test 2] Tavily Super Web Search - Complex Query (Movie + Info)")
print("-" * 80)
query2 = "Phim 'Avengers: Doomsday' được đánh giá thế nào và chiếu ở đâu ở Hà Nội?"
print(f"Query: {query2}")
print(f"\nResult:")
result2 = super_web_search(query2)
print(result2)

# Test 3: Weather forecast using Tavily
print("\n\n[Test 3] Tavily Super Web Search - Weather Forecast")
print("-" * 80)
query3 = "Dự báo thời tiết Hà Nội ngày mai như thế nào?"
print(f"Query: {query3}")
print(f"\nResult:")
result3 = super_web_search(query3)
print(result3)

# Test 4: General information using Tavily
print("\n\n[Test 4] Tavily Super Web Search - General Information")
print("-" * 80)
query4 = "Thông tin du lịch Hà Nội: nhà hát lớn, địa điểm tham quan nổi tiếng?"
print(f"Query: {query4}")
print(f"\nResult:")
result4 = super_web_search(query4)
print(result4)

# Comparison: DuckDuckGo search vs Tavily
print("\n\n" + "=" * 80)
print("COMPARISON: Traditional Search vs Tavily AI Search")
print("=" * 80)

print("\n[Comparison 1] Cinema Search (DuckDuckGo)")
print("-" * 80)
query_cinema = "movies showing today Hanoi"
print(f"Query: {query_cinema}")
result_ddg = cinema_search(query_cinema)
print(f"Result:\n{result_ddg[:300]}...")

print("\n\n[Comparison 2] Super Web Search (Tavily)")
print("-" * 80)
query_tavily = "Những phim gì đang chiếu tại Hà Nội hôm nay?"
print(f"Query: {query_tavily}")
result_tavily = super_web_search(query_tavily)
print(f"Result:\n{result_tavily}")

print("\n" + "=" * 80)
print("ANALYSIS")
print("=" * 80)
print(
    """
✓ Tavily Super Web Search Advantages:
  1. Automatically synthesizes answers from multiple sources
  2. Returns concise, structured information
  3. Better for complex, multi-part queries
  4. Handles Vietnamese queries naturally
  5. No need for separate aggregation steps

✓ Traditional Search (DuckDuckGo) Advantages:
  1. Direct access to search results
  2. Useful for finding specific sources
  3. Can be combined with web scraping (Jina Reader)
  4. More transparent about sources

✓ Recommendation:
  - Use Tavily for most user queries (simple & fast)
  - Use DuckDuckGo + Jina when you need source details
  - Use specialized tools for specific domains (TMDB, weather APIs)
"""
)

print("=" * 80)
print("Test completed successfully!")
print("=" * 80)
