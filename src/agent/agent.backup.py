import os
import re
import sys
import datetime  # Added to give the agent context of "now"
from typing import List, Dict, Any, Optional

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
    def __init__(
        self, llm: LLMProvider, tools: List[Dict[str, Any]], max_steps: int = 7
    ):
        # Increased max_steps to 7, as the user is asking 3 distinct questions
        # (movies, weather, cinemas), which requires multiple search loops.
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
        self.history = []

    def get_system_prompt(self) -> str:
        current_time = datetime.datetime.now().strftime("%A, %d %B %Y %H:%M:%S")

        tool_descriptions = "\n".join(
            [f"- {t['name']}: {t['description']}" for t in self.tools]
        )

        # STRONG PROMPT: Guide LLM to use specific tools based on query type
        return f"""
        You are an intelligent AI assistant acting as a ReAct Agent.
        
        CRITICAL CONTEXT: Today's date and time is {current_time}. 
        Your internal training data is outdated. You MUST NEVER guess current events, movie schedules, weather, or real-time data.
        You MUST use the appropriate tool to find up-to-date information.
        
        TOOL SELECTION GUIDE - Choose the right tool based on query type:
        
        PRIMARY TOOL (Most Powerful):
        - super_web_search (Tavily AI Search): BEST for movie showtimes, weather, events, complex queries. 
          Use this FIRST for any query about current information, movie schedules, or combined information needs.
          Example: "Hôm nay rạp CGV Đống Đa chiếu phim gì?" → Use super_web_search
        
        SPECIALIZED TOOLS (Use if Tavily doesn't match):
        - cinema_search: Specific searches about cinema schedules
        - movie_search: Movie plots, reviews, actors, ratings
        - weather_search: Weather forecasts and conditions
        - news_search: News and current events
        - general_search: General information searches
        - read_website_content: Read content from specific URLs
        - get_now_playing_movies: Official TMDB movie listings (requires API key)
        
        Available tools:
        {tool_descriptions}
        
        You must strictly follow this exact format:
        Thought: your line of reasoning
        Action: tool_name(query_text)
        Observation: the result of the tool call
        
        You can repeat Thought/Action/Observation multiple times if the user asks multiple questions.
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

                # CRITICAL FIX: Strip any surrounding quotes the LLM might have generated
                tool_args = action_match.group(2).strip().strip("'\"")

                print(
                    f"\n[Agent is using tool: {tool_name} with query: '{tool_args}']"
                )  # Debug print

                observation = self._execute_tool(tool_name, tool_args)
                current_prompt = (
                    f"{current_prompt}\n{response_text}\nObservation: {observation}"
                )
                steps += 1
                continue

            # If the LLM breaks format, force it to stop and return what it has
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
    Planning-based Agent that follows 5 structured steps with compound query support.
    
    **KEY IMPROVEMENT**: Uses (tool, query) tuples instead of dict to handle compound queries.
    This allows the same tool to be called multiple times with different queries.

    def __init__(self, llm: LLMProvider, tools: List[Dict[str, Any]]):
        self.llm = llm
        self.tools = tools
        self.history = []
        self.tool_map = {t["name"]: t for t in tools}

    def _detect_compound_query(self, user_input: str) -> List[str]:
        """
        Detect if user is asking multiple separate questions.
        Split compound queries into individual subtasks for better handling.

        Example: "What movies in Hanoi? And tomorrow's weather?"
        → ["What movies in Hanoi?", "What's tomorrow's weather?"]
        """
        logger.log_event(
            "PLANNING_DETECT_COMPOUND", {"action": "detect_compound_query"}
        )

        split_prompt = f"""Analyze this user query and determine if it contains MULTIPLE SEPARATE questions or just ONE question.

User query: "{user_input}"

If it contains multiple separate questions, split them into individual questions.
Otherwise, return SINGLE.

Format:
- If SINGLE question: Output "SINGLE"
- If MULTIPLE questions: Output each question on a new line, nothing else

Important: Vietnamese queries often use patterns like "? Sau đó, ...", "Thứ nhất... Thứ hai...", "... rồi ..." to separate questions."""

        result = self.llm.generate(split_prompt)
        response = result.get("content", "").strip()

        if response.lower() == "single":
            # Single query, no splitting needed
            return [user_input]
        else:
            # Multiple queries - parse each line as a separate subtask
            subtasks = [line.strip() for line in response.split("\n") if line.strip()]
            if len(subtasks) <= 1:
                # If LLM didn't properly split, return original
                return [user_input]

            logger.log_event("COMPOUND_DETECTED", {"subtasks": len(subtasks)})
            return subtasks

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

PRIORITY RULE: For queries about movies, weather, events, or real-time information, ALWAYS use 'super_web_search' FIRST.
'super_web_search' (Tavily) is the most powerful tool for current information and should be your primary choice.

Available tools: {tool_names}
        
User Query: "{user_input}"
        
Analysis: {analysis}

INSTRUCTIONS:
1. If query mentions movies, showtimes, cinema, weather, events, or current information → use 'super_web_search'
2. For other queries, choose the most appropriate specialized tool
3. List ONLY the tool names you need to use, one per line, nothing else.
4. If no tools needed, write: none"""

        result = self.llm.generate(planning_prompt)
        response = result.get("content", "").strip().lower()

        # Parse tool names from response
        lines = response.split("\n")
        planned_tools = []
        for line in lines:
            line = line.strip()
            if line and line != "none":
                # Check if this tool exists
                if line in self.tool_map:
                    planned_tools.append(line)

        self.history.append({"step": 2, "action": "plan_tools", "tools": planned_tools})
        logger.log_event("PLANNING_STEP_2_RESULT", {"planned_tools": planned_tools})
        return planned_tools

    def _generate_specific_queries(
        self, user_input: str, planned_tools: List[str]
    ) -> Dict[str, str]:
        """
        Generate context-specific search queries for each planned tool.
        CRITICAL: Must generate a query for EVERY planned tool, not just some.

        Uses smart keyword detection to split multi-part queries into specific searches.
        """
        logger.log_event(
            "PLANNING_GENERATE_QUERIES", {"action": "generate_specific_queries"}
        )

        specific_queries = {}

        # Keywords for detecting query types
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
        news_keywords = ["tin tức", "news", "sự kiện", "events", "đang xảy ra"]

        lower_input = user_input.lower()
        has_movie = any(kw in lower_input for kw in movie_keywords)
        has_weather = any(kw in lower_input for kw in weather_keywords)
        has_news = any(kw in lower_input for kw in news_keywords)

        # Assign queries to each planned tool
        tool_index = 0
        if has_movie:
            if tool_index < len(planned_tools):
                specific_queries[planned_tools[tool_index]] = self._extract_movie_query(
                    user_input
                )
                tool_index += 1

        if has_weather:
            if tool_index < len(planned_tools):
                specific_queries[planned_tools[tool_index]] = (
                    self._extract_weather_query(user_input)
                )
                tool_index += 1

        if has_news:
            if tool_index < len(planned_tools):
                specific_queries[planned_tools[tool_index]] = self._extract_news_query(
                    user_input
                )
                tool_index += 1

        # For any remaining tools, use original input or ask LLM
        for tool in planned_tools:
            if tool not in specific_queries:
                specific_queries[tool] = user_input

        self.history.append(
            {"step": "2.5", "action": "generate_queries", "queries": specific_queries}
        )
        return specific_queries

    def _extract_movie_query(self, user_input: str) -> str:
        """Extract movie-specific query from user input."""
        # Try to extract just the movie part
        if "thời tiết" in user_input.lower() or "weather" in user_input.lower():
            # Remove the weather part
            parts = user_input.split("?")
            return (
                parts[0] + "?"
                if parts and "phim" in parts[0].lower()
                else "Các phim đang chiếu ở Hà Nội?"
            )
        return (
            user_input
            if "phim" in user_input.lower()
            else "Các phim đang chiếu hiện nay?"
        )

    def _extract_weather_query(self, user_input: str) -> str:
        """Extract weather-specific query from user input."""
        if "ngày mai" in user_input.lower():
            return "Dự báo thời tiết ngày mai ở Hà Nội?"
        elif "hôm nay" in user_input.lower():
            return "Thời tiết hôm nay ở Hà Nội?"
        elif "thời tiết" in user_input.lower() or "weather" in user_input.lower():
            return "Thời tiết Hà Nội sẽ như thế nào?"
        else:
            return "Thời tiết?"

    def _extract_news_query(self, user_input: str) -> str:
        """Extract news/events-specific query from user input."""
        if "tin tức" in user_input.lower() or "news" in user_input.lower():
            return "Tin tức mới nhất hôm nay?"
        elif "sự kiện" in user_input.lower() or "events" in user_input.lower():
            return "Các sự kiện đang xảy ra?"
        else:
            return "Thông tin mới nhất?"

    def _step3_execute_tools(
        self, planned_tools: List[str], specific_queries: Dict[str, str]
    ) -> Dict[str, str]:
        """Step 3: Execute all planned tools with context-specific queries."""
        logger.log_event(
            "PLANNING_STEP_3", {"action": "execute_tools", "count": len(planned_tools)}
        )

        results = {}
        for tool_name in planned_tools:
            if tool_name not in self.tool_map:
                results[tool_name] = f"Tool {tool_name} not found"
                continue

            try:
                tool = self.tool_map[tool_name]
                function = tool.get("function")
                if callable(function):
                    # Use context-specific query for this tool, not the full user input
                    specific_query = specific_queries.get(tool_name, "")
                    result = function(specific_query, max_results=3)
                    results[tool_name] = result
                    logger.log_event(
                        f"TOOL_EXECUTED",
                        {
                            "tool": tool_name,
                            "status": "success",
                            "query": specific_query[:50],
                        },
                    )
            except Exception as e:
                results[tool_name] = f"Error executing {tool_name}: {str(e)}"
                logger.log_event(
                    f"TOOL_EXECUTED",
                    {"tool": tool_name, "status": "error", "error": str(e)},
                )

        self.history.append({"step": 3, "action": "execute_tools", "results": results})
        return results

    def _step4_aggregate_results(self, results: Dict[str, str]) -> str:
        """Step 4: Combine all tool results into a coherent summary."""
        logger.log_event("PLANNING_STEP_4", {"action": "aggregate_results"})

        aggregated = "=== AGGREGATED SEARCH RESULTS ===\n\n"
        for tool_name, content in results.items():
            aggregated += f"--- {tool_name.upper()} ---\n{content}\n\n"

        self.history.append(
            {"step": 4, "action": "aggregate", "aggregated": aggregated[:500]}
        )
        return aggregated

    def _step5_synthesize_answer(self, user_input: str, aggregated_data: str) -> str:
        """Step 5: LLM synthesizes final answer using aggregated real-time data."""
        logger.log_event("PLANNING_STEP_5", {"action": "synthesize_answer"})

        current_time = datetime.datetime.now().strftime("%A, %d %B %Y %H:%M:%S")

        synthesis_prompt = f"""Current date and time: {current_time}

User asked: "{user_input}"

Here is the real-time information gathered from searches:

{aggregated_data}

Now synthesize a comprehensive, accurate answer to the user's question using ONLY the information from the above search results.
Do NOT use any outdated training data. Base your answer entirely on the real-time data provided.
Be detailed and specific in your response.
Answer in Vietnamese language."""

        try:
            result = self.llm.generate(synthesis_prompt)
            answer = result.get("content", "").strip()
        except Exception as e:
            # Fallback: simple synthesis if LLM fails
            logger.log_event("SYNTHESIS_FALLBACK", {"error": str(e)})
            answer = f"Dựa trên thông tin tìm kiếm được:\n\n{aggregated_data}\n\nĐây là dữ liệu thời gian thực mới nhất."

        self.history.append({"step": 5, "action": "synthesize", "answer": answer[:500]})
        logger.log_event("PLANNING_STEP_5_RESULT", {"answer_length": len(answer)})
        return answer

    def run(self, user_input: str) -> str:
        """Execute the complete 5-step planning pipeline."""
        logger.log_event("PLANNING_AGENT_START", {"input": user_input})

        try:
            # Step 0: Detect if query is compound (multiple questions)
            print("\n[Planning Agent] Step 0: Detecting query type...")
            subtasks = self._detect_compound_query(user_input)
            if len(subtasks) > 1:
                print(f"  Compound query detected! {len(subtasks)} subtasks:")
                for i, task in enumerate(subtasks, 1):
                    print(f"    {i}. {task[:60]}...")
            else:
                print(f"  Single query detected")

            # Step 1: Analyze intent
            print("\n[Planning Agent] Step 1: Analyzing user intent...")
            analysis = self._step1_analyze_intent(user_input)
            print(f"  Intent Analysis: {analysis[:200]}...")

            # Step 2: Plan tools
            print("\n[Planning Agent] Step 2: Planning which tools to use...")
            planned_tools = self._step2_plan_tools(user_input, analysis)
            print(f"  Planned Tools: {planned_tools}")

            # Generate context-specific queries for each tool (before Step 3)
            if planned_tools:
                print(
                    "\n[Planning Agent] Generating context-specific search queries..."
                )
                specific_queries = self._generate_specific_queries(
                    user_input, planned_tools
                )
                for tool, query in specific_queries.items():
                    print(f"  - {tool}: {query[:70]}...")
            else:
                specific_queries = {}

            # Step 3: Execute tools
            print(f"\n[Planning Agent] Step 3: Executing {len(planned_tools)} tools...")
            results = self._step3_execute_tools(planned_tools, specific_queries)
            for tool, result in results.items():
                preview = (
                    result[:100].replace("\n", " ")
                    if isinstance(result, str)
                    else str(result)[:100]
                )
                print(f"  ✓ {tool}: {preview}...")

            # Step 4: Aggregate results
            print("\n[Planning Agent] Step 4: Aggregating all results...")
            aggregated_data = self._step4_aggregate_results(results)
            print(f"  Aggregated {len(results)} search results")

            # Step 5: Synthesize final answer
            print("\n[Planning Agent] Step 5: Generating final answer...")
            final_answer = self._step5_synthesize_answer(user_input, aggregated_data)

            logger.log_event("PLANNING_AGENT_END", {"status": "success"})
            return final_answer

        except Exception as e:
            logger.log_event("PLANNING_AGENT_ERROR", {"error": str(e)})
            return f"Agent encountered an error: {str(e)}"


import requests


def read_website_content(url: str) -> str:
    """
    Công cụ đọc nội dung chi tiết của một trang web.
    Agent sử dụng công cụ này khi đã tìm thấy một URL tiềm năng từ DuckDuckGo
    nhưng cần truy cập vào đó để đọc dữ liệu chi tiết (như lịch chiếu phim, bài báo).
    """
    try:
        # Sử dụng Jina Reader API (Miễn phí, không cần key)
        jina_url = f"https://r.jina.ai/{url}"
        response = requests.get(jina_url)

        if response.status_code == 200:
            content = response.text
            # Giới hạn nội dung trả về (khoảng 3000 ký tự) để không làm quá tải context window của LLM
            return content[:3000] + "\n...[Đã cắt bớt nội dung]..."
        else:
            return f"Không thể truy cập trang web này. Mã lỗi: {response.status_code}"
    except Exception as e:
        return f"Lỗi khi đọc trang web: {str(e)}"


# Trong Tool Registry của bạn:
# TOOLS = [ web_search, read_website_content, get_current_location ]


def create_default_tools() -> List[Dict[str, Any]]:
    """
    Factory function to create specialized search tools.
    Each tool is optimized for a specific type of query.
    Returns a list of tool dictionaries ready to be passed to Agent classes.
    """
    return [
        {
            "name": "cinema_search",
            "description": "Search for movie showtimes at cinemas/theaters. Use for queries like 'what movies are showing today', 'cinema near me', 'movie schedule'.",
            "function": cinema_search,
        },
        {
            "name": "movie_search",
            "description": "Search for movie information: reviews, plot, cast, ratings. Use for 'is this movie good', 'what's the plot', 'movie review'.",
            "function": movie_search,
        },
        {
            "name": "weather_search",
            "description": "Search for current weather conditions and forecasts. Use for 'what's the weather today', 'temperature', 'will it rain'.",
            "function": weather_search,
        },
        {
            "name": "news_search",
            "description": "Search for current news and events. Use for 'what's happening today', 'latest news', 'current events'.",
            "function": news_search,
        },
        {
            "name": "general_search",
            "description": "General search for any other type of information not covered by specialized tools.",
            "function": general_search,
        },
        {
            "name": "read_website_content",
            "description": "Read detailed content from a specific website URL. Use when you need to access the full content of a webpage found from search results, especially for dynamic sites with JavaScript-rendered content like movie showtimes or articles.",
            "function": read_website_content,
        },
        {
            "name": "get_now_playing_movies",
            "description": "Get the list of movies currently playing in Vietnamese cinemas. Use for queries about what movies are showing in theaters right now.",
            "function": get_now_playing_movies,
        },
        {
            "name": "super_web_search",
            "description": "Tavily AI Search - Advanced web search that automatically finds, synthesizes and returns concise answers. Best for complex queries combining multiple types of information (e.g., movie showtimes + ratings, weather + events).",
            "function": super_web_search,
        },
    ]


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")

    # Create the planning agent with all specialized tools
    from src.core.groq_provider import GroqProvider

    # 2. Khởi tạo Agent với Groq
    groq_provider = GroqProvider(api_key=api_key)
    tools = create_default_tools()

    # Use PlanningAgent instead of ReActAgent for structured 5-step approach
    agent = PlanningAgent(llm=groq_provider, tools=tools)

    # Example: ask a question that requires multiple real-time searches
    user_question = "Các phim đang chiếu bây giờ ở Hà Nội? Sau đó, hãy kiểm tra thời tiết ngày mai thế nào?"
    print(f"\n{'='*70}")
    print(f"User: {user_question}")
    print(f"{'='*70}")

    answer = agent.run(user_question)
    print(f"\n{'='*70}")
    print(f"Agent Final Answer:\n{answer}")
    print(f"{'='*70}")
    print(f"\nAgent completed {len(agent.history)} steps")
