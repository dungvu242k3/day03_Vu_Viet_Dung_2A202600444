from ddgs import DDGS
import requests
from tavily import TavilyClient
import os

def _format_search_results(results: list, max_title_chars: int = 150) -> str:
    """Helper function to format search results in a readable way."""
    if not results:
        return "Không tìm thấy thông tin nào cho truy vấn này."

    formatted = ""
    for i, r in enumerate(results, 1):
        # Handle both DuckDuckGo and Tavily formats
        title = r.get("title", "N/A")[:max_title_chars]
        # DuckDuckGo uses 'body', Tavily uses 'content'
        content = r.get("body") or r.get("content") or "N/A"
        # DuckDuckGo uses 'href', Tavily uses 'url'
        link = r.get("href") or r.get("url") or "N/A"
        
        formatted += (
            f"Kết quả {i}:\n- Tiêu đề: {title}\n- Nội dung: {content[:500]}\n- Nguồn: {link}\n\n"
        )
    return formatted


def cinema_search(query: str, max_results: int = 5) -> str:
    """
    Tìm kiếm lịch chiếu phim hiện tại tại các rạp chiếu.
    """
    try:
        with DDGS() as ddgs:
            search_query = f"{query} lịch chiếu phim rạp hôm nay"
            results = list(ddgs.text(search_query, max_results=max_results))
            if results:
                return _format_search_results(results)
            raise ValueError("No results from DDGS")
    except Exception:
        # Better fallback: use general search-like prompt but return more realistic mock data if needed
        # Or better, just try super_web_search if this fails
        return super_web_search(f"lịch chiếu phim tại {query}")


def movie_search(query: str, max_results: int = 5) -> str:
    """Tìm kiếm thông tin phim chi tiết."""
    try:
        with DDGS() as ddgs:
            search_query = f"{query} movie review rating"
            results = list(ddgs.text(search_query, max_results=max_results))
            return _format_search_results(results)
    except Exception as e:
        return super_web_search(query)


def weather_search(query: str, max_results: int = 3) -> str:
    """Tìm kiếm thông tin thời tiết."""
    try:
        with DDGS() as ddgs:
            search_query = f"{query} weather forecast"
            results = list(ddgs.text(search_query, max_results=max_results))
            return _format_search_results(results)
    except Exception:
        return super_web_search(f"thời tiết tại {query}")


def news_search(query: str, max_results: int = 5) -> str:
    """Tìm kiếm tin tức mới nhất."""
    try:
        with DDGS() as ddgs:
            search_query = f"{query} latest news today"
            results = list(ddgs.text(search_query, max_results=max_results))
            return _format_search_results(results)
    except Exception:
        return super_web_search(f"tin tức mới nhất {query}")


def general_search(query: str, max_results: int = 5) -> str:
    """Tìm kiếm thông tin chung."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
            return _format_search_results(results)
    except Exception:
        return super_web_search(query)


def read_website_content(url: str) -> str:
    """Đọc nội dung trang web bằng Jina Reader."""
    try:
        from urllib.parse import quote
        encoded_url = quote(url, safe="")
        jina_url = f"https://r.jina.ai/{encoded_url}"
        response = requests.get(jina_url, timeout=10)

        if response.status_code == 200:
            return response.text[:4000] + "\n...[Content Truncated]..."
        return f"Không thể lấy nội dung từ {url}"
    except Exception as e:
        return f"Lỗi truy cập web: {str(e)}"


def get_now_playing_movies(query: str = "Vietnam", max_results: int = 15) -> str:
    """Lấy danh sách phim đang chiếu bằng search thay vì API key chết."""
    search_query = f"danh sách phim đang chiếu rạp {query} mới nhất hôm nay"
    return super_web_search(search_query, max_results=max_results)


def super_web_search(query: str, max_results: int = 8) -> str:
    """
    Sử dụng Tavily AI Search để lấy danh sách kết quả phong phú hơn.
    Đã chuyển từ qna_search (trả về 1 câu) sang search (trả về nhiều kết quả).
    """
    api_key = os.getenv("TAVILY_API_KEY", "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")
    try:
        client = TavilyClient(api_key=api_key)
        # Sử dụng search thay vì qna_search để lấy danh sách đầy đủ hơn
        response = client.search(query=query, max_results=max_results, search_depth="advanced")
        results = response.get("results", [])
        
        if not results:
            return "Tavily không tìm thấy kết quả nào."
            
        return _format_search_results(results)
    except Exception as e:
        return f"Lỗi Tavily Search: {str(e)}"
