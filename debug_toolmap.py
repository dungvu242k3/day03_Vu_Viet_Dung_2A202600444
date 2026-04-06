#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Debug script for tool_map
"""
import os
import sys

if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from src.agent.agent import create_default_tools

tools = create_default_tools()
tool_map = {t["name"]: t for t in tools}

print("=" * 80)
print("TOOL_MAP DEBUG")
print("=" * 80)
print(f"\nTotal tools: {len(tools)}")
print(f"Tool names in map:")
for name in tool_map.keys():
    print(f"  - '{name}'")

planned_tools = ["super_web_search", "super_web_search"]
print(f"\nPlanned tools: {planned_tools}")

for tool in planned_tools:
    exists = tool in tool_map
    print(f"  '{tool}' in tool_map? {exists}")

print("=" * 80)
