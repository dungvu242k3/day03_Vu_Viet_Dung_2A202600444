# Individual Report: Lab 3 - Chatbot vs ReAct Agent

- **Student Name**: Vũ Việt Dũng
- **Student ID**: 2A202600444
- **Date**: April 6, 2026

---

## I. Technical Contribution (15 Points)

*Describe your specific contribution to the codebase (e.g., implemented a specific tool, fixed the parser, etc.).*

- **Modules Implemented**: 
  - `src/agent/agent.py`: Implemented `PlanningAgent` class with 5-step structured reasoning (analyze, plan, execute, aggregate, synthesize).
  - `src/tools/web_search.py`: Created specialized search tools (`cinema_search`, `weather_search`, `movie_search`, `news_search`, `general_search`), and added advanced tools (`read_website_content` using Jina Reader API, `get_now_playing_movies` using TMDB API).
  - Updated provider integration to use `GroqProvider` for better reliability.

- **Code Highlights**: 
  - PlanningAgent.run() method: Orchestrates the 5-step pipeline, ensuring complete information gathering without missing tools.
  - read_website_content function: Uses Jina Reader API to extract content from dynamic websites, solving the JavaScript rendering issue for movie showtimes.
  - get_now_playing_movies function: Integrates TMDB API for official movie listings in Vietnam.

- **Documentation**: The code implements a ReAct-style agent with structured planning. The `PlanningAgent` class uses LLM for intent analysis and tool planning, executes tools with context-specific queries, aggregates results, and synthesizes answers. Tools are registered in `create_default_tools()` and selected based on query type via the system prompt. This ensures the agent avoids outdated LLM knowledge by relying on real-time web data.

---

## II. Debugging Case Study (10 Points)

*Analyze a specific failure event you encountered during the lab using the logging system.*

- **Problem Description**: Agent initially returned incorrect or no results for movie and weather queries due to DuckDuckGo search failures (HTTP errors) and API quota limits on Gemini. Search tools fell back to static sample data, leading to inaccurate responses.

- **Log Source**: From logs (e.g., 2026-04-06.log): 
  ```
  {"timestamp": "2026-04-06T08:44:02.036291", "event": "PLANNING_AGENT_START", "data": {"input": "Phim nào đang chiếu ở Hà Nội và thời tiết ngày mai?"}}
  {"timestamp": "2026-04-06T08:44:23.394075", "event": "PLANNING_AGENT_ERROR", "data": {"error": "429 You exceeded your current quota..."}}
  ```
  Tool execution showed "TOOL_EXECUTED" with status "success" but results were empty or fallback.

- **Diagnosis**: The LLM (Gemini) hit free-tier quota limits quickly. DuckDuckGo searches failed due to anti-bot measures (HTTP 403/429), and the old `duckduckgo_search` package caused RuntimeWarnings. The prompt didn't specify language, leading to inconsistent outputs. Tools used full user queries instead of context-specific ones, returning irrelevant results.

- **Solution**: Switched to `GroqProvider` for unlimited API access. Updated to `ddgs` package and removed headers to fix search. Added fallback synthesis for API errors. Implemented `_generate_specific_queries()` to create focused search terms (e.g., "movies showing today Hanoi" for cinema). Added Vietnamese language specification in synthesis prompt.

---

## III. Personal Insights: Chatbot vs ReAct (10 Points)

*Reflect on the reasoning capability difference.*

1. **Reasoning**: The `Thought` block in ReAct allows step-by-step reasoning, breaking down complex queries (e.g., analyzing intent, planning tools, synthesizing answers) compared to a chatbot's direct, potentially hallucinated responses. For example, the agent correctly identified the need for `cinema_search` and `weather_search`, ensuring complete coverage.

2. **Reliability**: The Agent performed worse when tools failed (e.g., search errors or API limits), returning fallback data or errors instead of graceful degradation. A chatbot might guess incorrectly but provide a coherent answer. In cases of tool unavailability, the Agent's structured approach exposed failures rather than hiding them.

3. **Observation**: Environment feedback (tool observations) directly influenced next steps—successful tool calls provided data for aggregation, while failures prompted retries or fallbacks. This feedback loop made the agent adaptive, unlike a static chatbot response.

---

## IV. Future Improvements (5 Points)

*How would you scale this for a production-level AI agent system?*

- **Scalability**: Implement asynchronous tool execution using `asyncio` or a task queue (e.g., Celery) to handle multiple tools in parallel, reducing latency for complex queries. Use a vector database like Pinecone for dynamic tool retrieval in systems with hundreds of tools.

- **Safety**: Add a "Supervisor" LLM to audit agent actions before execution, preventing harmful tool calls (e.g., blocking destructive commands). Implement rate limiting and input sanitization to avoid API abuse.

- **Performance**: Cache tool results with Redis for frequently queried data (e.g., weather forecasts). Optimize LLM calls by batching or using smaller models for planning, and implement streaming responses for real-time user experience.

---

> [!NOTE]
> Submit this report by renaming it to `REPORT_[NGUYEN_VAN_A].md` and placing it in this folder.