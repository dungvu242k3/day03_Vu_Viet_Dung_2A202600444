#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script to debug combined query issue
"""
import os
import json
import sys

# Ensure UTF-8 encoding for output
if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from dotenv import load_dotenv
from src.agent.agent import PlanningAgent, create_default_tools
from src.core.groq_provider import GroqProvider

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

print("\n" + "=" * 80)
print("TESTING COMBINED QUERY - DEBUG MODE")
print("=" * 80)

llm = GroqProvider(api_key=api_key)
tools = create_default_tools()
agent = PlanningAgent(llm, tools)

# Test 1: Single query (should work)
print("\n[TEST 1] SINGLE QUERY - Movies only")
print("-" * 80)
result1 = agent.run("Các phim đang chiếu ở Hà Nội bây giờ?")
print("\nRESULT 1:")
print(result1[:500])

# Analyze history
print("\nHISTORY ANALYSIS:")
for i, h in enumerate(agent.history):
    print(f"  Step {i}: {h.get('action', 'unknown')}")
    if h.get("action") == "plan_tools":
        print(f"    → Planned tools: {h.get('tools')}")
    if h.get("action") == "generate_queries":
        print(f"    → Generated queries: {h.get('queries')}")

agent.history.clear()

# Test 2: Combined query (might fail)
print("\n\n[TEST 2] COMBINED QUERY - Movies + Weather")
print("-" * 80)
result2 = agent.run(
    "Các phim đang chiếu bây giờ ở Hà Nội? Sau đó, hãy kiểm tra thời tiết ngày mai thế nào?"
)
print("\nRESULT 2:")
print(result2[:500])

# Analyze history
print("\nHISTORY ANALYSIS:")
for i, h in enumerate(agent.history):
    print(f"  Step {i}: {h.get('action', 'unknown')}")
    if h.get("action") == "plan_tools":
        print(f"    → Planned tools: {h.get('tools')}")
    if h.get("action") == "generate_queries":
        queries = h.get("queries", {})
        print(f"    → Generated queries:")
        for tool, query in queries.items():
            print(f"       - {tool}: '{query}'")
    if h.get("action") == "execute_tools":
        results = h.get("results", {})
        print(f"    → Tool results:")
        for tool, result in results.items():
            print(f"       - {tool}: {result[:100]}...")

print("\n" + "=" * 80)
print("ANALYSIS COMPLETE")
print("=" * 80)
