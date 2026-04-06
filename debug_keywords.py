#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Debug script for query generation
"""
import os
import sys

if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# Test keyword detection
user_input = "Các phim đang chiếu bây giờ ở Hà Nội? Sau đó, hãy kiểm tra thời tiết ngày mai thế nào?"

movie_keywords = [
    "phim",
    "movie",
    "cinema",
    "rạp",
    "chiếu",
    "showing",
    "showtimes",
    "lịch",
]
weather_keywords = [
    "thời tiết",
    "weather",
    "forecast",
    "temperature",
    "nhiệt độ",
    "mưa",
    "rain",
    "nắng",
    "sunny",
]

lower_input = user_input.lower()

print("=" * 80)
print("KEYWORD DETECTION DEBUG")
print("=" * 80)
print(f"\nUser Input: {user_input}")
print(f"\nLower Input: {lower_input}")

# Check each keyword
print("\nMovie Keywords Check:")
for kw in movie_keywords:
    found = kw in lower_input
    print(f"  '{kw}' in input? {found}")

print("\nWeather Keywords Check:")
for kw in weather_keywords:
    found = kw in lower_input
    print(f"  '{kw}' in input? {found}")

has_movie = any(kw in lower_input for kw in movie_keywords)
has_weather = any(kw in lower_input for kw in weather_keywords)

print(f"\nFinal: has_movie={has_movie}, has_weather={has_weather}")
print("=" * 80)
