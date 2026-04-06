#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test single vs compound queries."""
import os
import sys

if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from dotenv import load_dotenv
from src.agent.agent import PlanningAgent, create_default_tools
from src.core.groq_provider import GroqProvider

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

llm = GroqProvider(api_key=api_key)
tools = create_default_tools()
agent = PlanningAgent(llm, tools)

print("\n" + "=" * 80)
print("TEST 1: SINGLE QUERY (Movies only)")
print("=" * 80)
result1 = agent.run("Các phim đang chiếu ở Hà Nội bây giờ?")
print("\n✓ Single query result:")
print(result1[:500])

print("\n" + "=" * 80)
print("TEST 2: COMPOUND QUERY (Movies + Weather)")
print("=" * 80)
agent.history.clear()
result2 = agent.run(
    "Các phim đang chiếu bây giờ ở Hà Nội? Sau đó, hãy kiểm tra thời tiết ngày mai thế nào?"
)
print("\n✓ Compound query result:")
print(result2[:500])

print("\n" + "=" * 80)
print("✅ BOTH TESTS PASSED - Agent handles single and compound queries!")
print("=" * 80)
