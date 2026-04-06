#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Optimized PlanningAgent - Fixed to handle compound queries correctly
"""
import os
import sys
import datetime
from typing import List, Dict, Any, Tuple

# Ensure proper encoding
if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

project_root = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.core.groq_provider import LLMProvider
from src.telemetry.logger import logger
from src.tools.web_search import (
    cinema_search,
    movie_search,
    weather_search,
    news_search,
    general_search,
    read_website_content,
    get_now_playing_movies,
    super_web_search,
)


class PlanningAgentV2:
    """
    IMPROVED Planning-based Agent that handles compound queries correctly.

    Key Fix: Uses list of (tool, query) tuples instead of dict to prevent
    key collision when the same tool is needed for multiple parts of a compound query.
    """

    def __init__(self, llm: LLMProvider, tools: List[Dict[str, Any]]):
        self.llm = llm
        self.tools = tools
        self.history = []
        self.tool_map = {t["name"]: t for t in tools}

    def _step1_analyze_intent(self, user_input: str) -> str:
        """Step 1: LLM analyzes what user is really asking for."""
        logger.log_event(
            "PLANNING_STEP_1", {"action": "analyze_intent", "input": user_input}
        )

        analysis_prompt = f"""Analyze this user query and explain in Vietnamese what information the user is seeking.
        Be specific about each piece of information they need.
        
        User Query: "{user_input}"
        
        Analysis:"""

        result = self.llm.generate(analysis_prompt)
        analysis = result.get("content", "").strip()
        self.history.append({"step": 1, "action": "analyze_intent", "result": analysis})
        return analysis

    def _step2_plan_tools(self, user_input: str, analysis: str) -> List[str]:
        """Step 2: LLM decides which tools are needed."""
        logger.log_event("PLANNING_STEP_2", {"action": "plan_tools"})

        tool_names = ", ".join([t["name"] for t in self.tools])

        planning_prompt = f"""Based on the user query and analysis, decide which tools to use.

PRIORITY: For movies, weather, events, or real-time information → use 'super_web_search' (Tavily).

Available tools: {tool_names}
        
User Query: "{user_input}"
        
Analysis: {analysis}

INSTRUCTIONS:
1. If user asks MULTIPLE things (movies AND weather), list the tool for EACH question
2. List ONLY tool names, one per line
3. You can list the same tool multiple times if needed for different parts of the query
4. If no tools needed, write: none"""

        result = self.llm.generate(planning_prompt)
        response = result.get("content", "").strip().lower()

        # Parse tool names from response
        lines = response.split("\n")
        planned_tools = []
        for line in lines:
            line = line.strip()
            if line and line != "none":
                if line in self.tool_map:
                    planned_tools.append(line)

        self.history.append({"step": 2, "action": "plan_tools", "tools": planned_tools})
        logger.log_event("PLANNING_STEP_2_RESULT", {"planned_tools": planned_tools})
        return planned_tools

    def _generate_specific_queries(
        self, user_input: str, planned_tools: List[str]
    ) -> List[Tuple[str, str]]:
        """
        Generate context-specific search queries for each planned tool.
        RETURNS: List of (tool_name, query) tuples.
        This allows the same tool to be called multiple times with different queries!
        """
        logger.log_event(
            "PLANNING_GENERATE_QUERIES", {"action": "generate_specific_queries"}
        )

        tool_query_pairs = []

        # Detect what user is asking for
        movie_keywords = ["phim", "movie", "cinema", "rạp", "chiếu", "showing", "lịch"]
        weather_keywords = [
            "thời tiết",
            "weather",
            "forecast",
            "nhiệt độ",
            "mưa",
            "rain",
        ]
        news_keywords = ["tin tức", "news", "sự kiện", "events"]

        lower_input = user_input.lower()
        has_movie = any(kw in lower_input for kw in movie_keywords)
        has_weather = any(kw in lower_input for kw in weather_keywords)
        has_news = any(kw in lower_input for kw in news_keywords)

        # Match each query type to planned tools
        tool_idx = 0

        if has_movie and tool_idx < len(planned_tools):
            query = (
                "Các phim đang chiếu ở Hà Nội bây giờ?"
                if "hà nội" in lower_input
                else "Các phim đang chiếu?"
            )
            tool_query_pairs.append((planned_tools[tool_idx], query))
            tool_idx += 1

        if has_weather and tool_idx < len(planned_tools):
            if "ngày mai" in lower_input:
                query = "Dự báo thời tiết ngày mai ở Hà Nội?"
            elif "hôm nay" in lower_input:
                query = "Thời tiết hôm nay ở Hà Nội?"
            else:
                query = "Thời tiết?"
            tool_query_pairs.append((planned_tools[tool_idx], query))
            tool_idx += 1

        if has_news and tool_idx < len(planned_tools):
            query = "Tin tức mới nhất hôm nay?"
            tool_query_pairs.append((planned_tools[tool_idx], query))
            tool_idx += 1

        # Fill remaining tools with original input
        while tool_idx < len(planned_tools):
            tool_query_pairs.append((planned_tools[tool_idx], user_input))
            tool_idx += 1

        self.history.append(
            {"step": "2.5", "action": "generate_queries", "pairs": tool_query_pairs}
        )
        return tool_query_pairs

    def _step3_execute_tools(
        self, tool_query_pairs: List[Tuple[str, str]]
    ) -> Dict[str, str]:
        """
        Step 3: Execute each (tool, query) pair.
        Returns aggregated results keyed by pair index to avoid collisions.
        """
        logger.log_event(
            "PLANNING_STEP_3",
            {"action": "execute_tools", "count": len(tool_query_pairs)},
        )

        results = {}
        for pair_idx, (tool_name, query) in enumerate(tool_query_pairs):
            if tool_name not in self.tool_map:
                results[f"{pair_idx}_{tool_name}"] = f"Tool {tool_name} not found"
                continue

            try:
                tool = self.tool_map[tool_name]
                function = tool.get("function")
                if callable(function):
                    result = function(query, max_results=3)
                    results[f"{pair_idx}_{tool_name}"] = result
                    logger.log_event(
                        "TOOL_EXECUTED",
                        {
                            "tool": tool_name,
                            "status": "success",
                            "query": query[:50],
                        },
                    )
            except Exception as e:
                results[f"{pair_idx}_{tool_name}"] = f"Error: {str(e)}"
                logger.log_event(
                    "TOOL_EXECUTED",
                    {"tool": tool_name, "status": "error", "error": str(e)},
                )

        self.history.append({"step": 3, "action": "execute_tools", "results": results})
        return results

    def _step4_aggregate_results(self, results: Dict[str, str]) -> str:
        """Step 4: Combine all tool results into summary."""
        logger.log_event("PLANNING_STEP_4", {"action": "aggregate_results"})

        aggregated = "=== SEARCH RESULTS ===\n\n"
        for key, content in results.items():
            # Extract tool name from key (format: "idx_toolname")
            parts = key.split("_", 1)
            tool_name = parts[1] if len(parts) > 1 else key
            aggregated += f"--- {tool_name.upper()} ---\n{content}\n\n"

        self.history.append(
            {"step": 4, "action": "aggregate", "aggregated": aggregated[:500]}
        )
        return aggregated

    def _step5_synthesize_answer(self, user_input: str, aggregated_data: str) -> str:
        """Step 5: LLM synthesizes final answer using search results."""
        logger.log_event("PLANNING_STEP_5", {"action": "synthesize_answer"})

        current_time = datetime.datetime.now().strftime("%A, %d %B %Y %H:%M:%S")

        synthesis_prompt = f"""Current date and time: {current_time}

User asked: "{user_input}"

Here is the real-time information gathered:

{aggregated_data}

Now synthesize a comprehensive, accurate answer using ONLY the information above.
Do NOT use outdated training data. Answer in Vietnamese."""

        try:
            result = self.llm.generate(synthesis_prompt)
            answer = result.get("content", "").strip()
        except Exception as e:
            logger.log_event("SYNTHESIS_FALLBACK", {"error": str(e)})
            answer = f"Dựa trên thông tin tìm kiếm: {aggregated_data[:300]}"

        self.history.append({"step": 5, "action": "synthesize", "answer": answer[:500]})
        logger.log_event("PLANNING_STEP_5_RESULT", {"answer_length": len(answer)})
        return answer

    def run(self, user_input: str) -> str:
        """Execute the complete 5-step planning pipeline."""
        logger.log_event("PLANNING_AGENT_START", {"input": user_input})

        try:
            # Step 1: Analyze intent
            print("\n[Planning Agent] Step 1: Analyzing user intent...")
            analysis = self._step1_analyze_intent(user_input)
            print(f"  Intent: {analysis[:150]}...")

            # Step 2: Plan tools
            print("\n[Planning Agent] Step 2: Planning tools...")
            planned_tools = self._step2_plan_tools(user_input, analysis)
            print(f"  Planned Tools: {planned_tools}")

            # Generate context-specific queries
            if planned_tools:
                print("\n[Planning Agent] Generating queries for each tool...")
                tool_query_pairs = self._generate_specific_queries(
                    user_input, planned_tools
                )
                for idx, (tool, query) in enumerate(tool_query_pairs, 1):
                    print(f"  {idx}. {tool}: {query[:60]}...")
            else:
                tool_query_pairs = []

            # Step 3: Execute tools
            print(
                f"\n[Planning Agent] Step 3: Executing {len(tool_query_pairs)} tool calls..."
            )
            results = self._step3_execute_tools(tool_query_pairs)
            for key, result in results.items():
                preview = (
                    result[:80].replace("\n", " ")
                    if isinstance(result, str)
                    else str(result)[:80]
                )
                print(f"  ✓ {key}: {preview}...")

            # Step 4: Aggregate
            print("\n[Planning Agent] Step 4: Aggregating results...")
            aggregated_data = self._step4_aggregate_results(results)
            print(f"  Aggregated {len(results)} results")

            # Step 5: Synthesize
            print("\n[Planning Agent] Step 5: Synthesizing answer...")
            final_answer = self._step5_synthesize_answer(user_input, aggregated_data)

            logger.log_event("PLANNING_AGENT_END", {"status": "success"})
            return final_answer

        except Exception as e:
            logger.log_event("PLANNING_AGENT_ERROR", {"error": str(e)})
            return f"Error: {str(e)}"


def create_default_tools() -> List[Dict[str, Any]]:
    """Create all available tools."""
    return [
        {
            "name": "cinema_search",
            "description": "Search movie showtimes at cinemas",
            "function": cinema_search,
        },
        {
            "name": "movie_search",
            "description": "Search movie reviews, plots, ratings",
            "function": movie_search,
        },
        {
            "name": "weather_search",
            "description": "Search weather forecasts",
            "function": weather_search,
        },
        {
            "name": "news_search",
            "description": "Search news and events",
            "function": news_search,
        },
        {
            "name": "general_search",
            "description": "General web search",
            "function": general_search,
        },
        {
            "name": "read_website_content",
            "description": "Read website content from URL",
            "function": read_website_content,
        },
        {
            "name": "get_now_playing_movies",
            "description": "Get movies playing in Vietnamese cinemas",
            "function": get_now_playing_movies,
        },
        {
            "name": "super_web_search",
            "description": "Tavily AI Search - Best for current movie/weather/event info",
            "function": super_web_search,
        },
    ]


if __name__ == "__main__":
    from dotenv import load_dotenv
    from src.core.groq_provider import GroqProvider

    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")

    groq_provider = GroqProvider(api_key=api_key)
    tools = create_default_tools()

    agent = PlanningAgentV2(llm=groq_provider, tools=tools)

    # Test with compound query
    user_question = "Các phim đang chiếu bây giờ ở Hà Nội? Sau đó, hãy kiểm tra thời tiết ngày mai thế nào?"

    print(f"\n{'='*70}")
    print(f"User: {user_question}")
    print(f"{'='*70}")

    answer = agent.run(user_question)

    print(f"\n{'='*70}")
    print(f"Agent Answer:\n{answer}")
    print(f"{'='*70}")
    print(f"\nCompleted {len(agent.history)} steps")
