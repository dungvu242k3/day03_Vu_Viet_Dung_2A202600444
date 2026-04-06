import os
import re
import sys
import datetime
from typing import List, Dict, Any, Optional, Tuple

# Ensure proper encoding for Windows
if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# Ensure the project root is on sys.path
project_root = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.core.groq_provider import LLMProvider, GroqProvider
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


class ReActAgent:
    """Legacy ReAct-style agent (kept for compatibility)."""

    def __init__(
        self, llm: LLMProvider, tools: List[Dict[str, Any]], max_steps: int = 7
    ):
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
        self.history = []

    def get_system_prompt(self) -> str:
        current_time = datetime.datetime.now().strftime("%A, %d %B %Y %H:%M:%S")
        tool_descriptions = "\n".join(
            [f"- {t['name']}: {t['description']}" for t in self.tools]
        )

        return f"""
        You are an intelligent AI assistant acting as a ReAct Agent.
        
        CRITICAL CONTEXT: Today's date and time is {current_time}. 
        Your internal training data is outdated. You MUST use tools for current information.
        
        Available tools:
        {tool_descriptions}
        
        You must strictly follow this exact format:
        Thought: your line of reasoning
        Action: tool_name(query_text)
        Observation: the result of the tool call
        
        Only output "Final Answer: " when you have gathered all necessary information.
        """

    def run(self, user_input: str) -> str:
        logger.log_event(
            "AGENT_START", {"input": user_input, "model": self.llm.model_name}
        )

        current_prompt = user_input
        steps = 0
        system_prompt = self.get_system_prompt()

        while steps < self.max_steps:
            result = self.llm.generate(current_prompt, system_prompt=system_prompt)
            response_text = result.get("content", "").strip()

            self.history.append(
                {
                    "step": steps + 1,
                    "prompt": current_prompt,
                    "response": response_text,
                    "provider": result.get("provider"),
                }
            )

            # Check for Final Answer first
            final_answer_match = re.search(
                r"Final Answer:\s*(.*)", response_text, re.IGNORECASE | re.DOTALL
            )
            if final_answer_match:
                final_answer = final_answer_match.group(1).strip()
                logger.log_event("AGENT_FINAL_ANSWER", {"answer": final_answer})
                logger.log_event("AGENT_END", {"steps": steps + 1})
                return final_answer

            # Check for Action
            action_match = re.search(
                r"Action:\s*([A-Za-z0-9_-]+)\((.*?)\)", response_text, re.IGNORECASE
            )
            if action_match:
                tool_name = action_match.group(1).strip()
                tool_args = action_match.group(2).strip().strip("'\"")

                print(f"\n[Agent is using tool: {tool_name} with query: '{tool_args}']")

                observation = self._execute_tool(tool_name, tool_args)
                current_prompt = (
                    f"{current_prompt}\n{response_text}\nObservation: {observation}"
                )
                steps += 1
                continue

            logger.log_event("AGENT_END", {"steps": steps + 1})
            return response_text

        logger.log_event("AGENT_END", {"steps": steps})
        return "I have reached the maximum number of thought steps without finding a final answer."

    def _execute_tool(self, tool_name: str, args: str) -> str:
        for tool in self.tools:
            if tool["name"] == tool_name:
                function = tool.get("function")
                if callable(function):
                    try:
                        result = function(args)
                        if isinstance(result, str):
                            return result
                        return str(result)
                    except TypeError:
                        try:
                            result = function(tool_name, args)
                            return str(result)
                        except Exception as e:
                            return f"Error executing tool {tool_name}: {str(e)}"
        return f"Tool {tool_name} not found."


class PlanningAgent:
    """
    Planning-based Agent with 5-step pipeline and compound query support.

    KEY FEATURE: Uses (tool, query) tuples instead of dict to properly handle
    compound queries where the same tool needs to be called multiple times.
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

        analysis_prompt = f"""Analyze this user query and explain in Vietnamese what information they seek.
        Be specific about each piece of information.
        
        User Query: "{user_input}"
        
        Analysis:"""

        # Log Thought/Action
        logger.log_step(
            step_number="1.1",
            thought=f"Phân tích ý định của người dùng cho yêu cầu: '{user_input}'",
            action="LLM Analysis Prompt"
        )

        result = self.llm.generate(analysis_prompt)
        analysis = result.get("content", "").strip()

        # Log Observation
        logger.log_step(
            step_number="1.1",
            thought="Phân tích đã hoàn tất.",
            observation=analysis
        )
        
        self.history.append({"step": 1, "action": "analyze_intent", "result": analysis})
        return analysis

    def _extract_location(self, user_input: str) -> str:
        """Extract location from user query using LLM."""
        logger.log_event("EXTRACT_LOCATION", {"input": user_input})

        location_prompt = f"""Extract the location mentioned in this user query.
        If no specific location is mentioned, return "Hà Nội" as default (Vietnam's capital).
        Return ONLY the location name, nothing else.
        
        User Query: "{user_input}"
        
        Location:"""

        # Log Thought/Action
        logger.log_step(
            step_number="1.5",
            thought="Trích xuất địa điểm từ yêu cầu người dùng.",
            action="LLM Location Extraction"
        )

        result = self.llm.generate(location_prompt)
        content = result.get("content", "").strip()

        # Clean up the response - remove <think> tags and extract final answer
        import re

        # Remove <think> ... </think> blocks
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        # If still has multiple lines, take the last non-empty line
        lines = [line.strip() for line in content.split("\n") if line.strip()]
        location = lines[-1] if lines else "Hà Nội"

        if not location:
            location = "Hà Nội"
            
        # Log Observation
        logger.log_step(
            step_number="1.5",
            thought="Xử lý địa điểm hoàn tất.",
            observation=f"Địa điểm xác định: {location}"
        )
        
        self.history.append(
            {"step": "1.5", "action": "extract_location", "location": location}
        )
        return location

    def _step2_plan_tools(self, user_input: str, analysis: str) -> List[str]:
        """Step 2: LLM decides which tools are needed."""
        logger.log_event("PLANNING_STEP_2", {"action": "plan_tools"})

        tool_names = ", ".join([t["name"] for t in self.tools])

        planning_prompt = f"""Based on the user query, decide which tools to use.

PRIORITY: For movies, weather, events → use 'super_web_search' (Tavily AI).

Available tools: {tool_names}
        
User Query: "{user_input}"
Analysis: {analysis}

INSTRUCTIONS:
1. For compound queries (multiple questions), list tool for EACH question
2. List ONLY raw tool names, one per line
3. List same tool multiple times if needed for different parts
4. Write "none" if no tools needed"""

        # Log Thought/Action
        logger.log_step(
            step_number="2",
            thought="Lên kế hoạch các công cụ cần thiết để trả lời yêu cầu.",
            action=f"Planning tools from: {tool_names}"
        )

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

        # Log Observation
        logger.log_step(
            step_number="2",
            thought="Danh sách công cụ đã được lên kế hoạch.",
            observation=f"Công cụ sẽ sử dụng: {', '.join(planned_tools) if planned_tools else 'None'}"
        )
        
        self.history.append({"step": 2, "action": "plan_tools", "tools": planned_tools})
        logger.log_event("PLANNING_STEP_2_RESULT", {"planned_tools": planned_tools})
        return planned_tools

    def _generate_specific_queries(
        self, user_input: str, planned_tools: List[str], location: str
    ) -> List[Tuple[str, str]]:
        """
        Generate context-specific queries for each tool.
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
            query = f"current movies showing in {location} cinemas"
            tool_query_pairs.append((planned_tools[tool_idx], query))
            tool_idx += 1

        if has_weather and tool_idx < len(planned_tools):
            if "ngày mai" in lower_input:
                query = f"weather forecast for tomorrow in {location}"
            elif "hôm nay" in lower_input:
                query = f"current weather in {location}"
            else:
                query = f"weather in {location}"
            tool_query_pairs.append((planned_tools[tool_idx], query))
            tool_idx += 1

        if has_news and tool_idx < len(planned_tools):
            query = f"latest news in {location} today"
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
        Returns results keyed by pair index to avoid collisions.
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

            # Log Tool Execution Step
            logger.log_step(
                step_number=f"3.{pair_idx+1}",
                thought=f"Đang thực thi công cụ '{tool_name}' để lấy thông tin.",
                action=f"{tool_name}(query='{query}')"
            )

            try:
                tool = self.tool_map[tool_name]
                function = tool.get("function")
                if callable(function):
                    result = function(query, max_results=15)
                    results[f"{pair_idx}_{tool_name}"] = result
                    
                    # Log Success Observation
                    logger.log_step(
                        step_number=f"3.{pair_idx+1}",
                        thought="Thực thi công cụ thành công.",
                        observation=str(result)
                    )
            except Exception as e:
                error_msg = str(e)
                results[f"{pair_idx}_{tool_name}"] = f"Error: {error_msg}"
                
                # Log Error Observation
                logger.log_step(
                    step_number=f"3.{pair_idx+1}",
                    thought="Lỗi khi thực thi công cụ.",
                    error=error_msg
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

        # Log Thought/Action
        logger.log_step(
            step_number="5",
            thought="Tổng hợp kết quả cuối cùng từ các dữ liệu đã tìm kiếm được.",
            action="Final Answer Synthesis"
        )

        try:
            result = self.llm.generate(synthesis_prompt)
            answer = result.get("content", "").strip()
            
            # Log Final Observation
            logger.log_step(
                step_number="5",
                thought="Dữ liệu đã được tổng hợp thành công.",
                observation=answer
            )
        except Exception as e:
            error_msg = str(e)
            logger.log_event("SYNTHESIS_FALLBACK", {"error": error_msg})
            answer = f"Dựa trên thông tin tìm kiếm: {aggregated_data[:300]}"
            
            # Log Error during synthesis
            logger.log_step(
                step_number="5",
                thought="Lỗi khi đang tổng hợp câu trả lời.",
                error=error_msg
            )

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

            # Extract location
            print("\n[Planning Agent] Extracting location...")
            location = self._extract_location(user_input)
            print(f"  Location: {location}")

            # Step 2: Plan tools
            print("\n[Planning Agent] Step 2: Planning tools...")
            planned_tools = self._step2_plan_tools(user_input, analysis)
            print(f"  Planned Tools: {planned_tools}")

            # Generate context-specific queries
            if planned_tools:
                print("\n[Planning Agent] Generating queries for each tool...")
                tool_query_pairs = self._generate_specific_queries(
                    user_input, planned_tools, location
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

    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")

    groq_provider = GroqProvider(api_key=api_key)
    tools = create_default_tools()

    agent = PlanningAgent(llm=groq_provider, tools=tools)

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
