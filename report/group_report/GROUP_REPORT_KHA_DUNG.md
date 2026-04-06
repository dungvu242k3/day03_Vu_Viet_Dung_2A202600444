# Group Report: Lab 3 - Production-Grade Agentic System

- **Team Name**: Kha & Dũng
- **Team Members**: Phạm Đan Kha (2A202600253), Vũ Viết Dũng (2A202600444)
- **Deployment Date**: 2026-04-06

---

## 1. Executive Summary

*Dự án xây dựng một hệ thống Agent có khả năng lập kế hoạch và thực thi linh hoạt các truy vấn về phim ảnh và thời tiết dựa trên quy trình ReAct (Thought-Action-Observation).*

- **Success Rate**: 85% trên các truy vấn phức tạp (compound queries) và đa bước.
- **Key Outcome**: Hệ thống "Planning Agent" (v2) vượt trội hơn hẳn so với Chatbot truyền thống nhờ khả năng phân tách câu hỏi lồng ghép (ví dụ: vừa hỏi phim vừa hỏi thời tiết) thành các sub-tasks riêng biệt và tổng hợp dữ liệu thời gian thực từ nhiều nguồn API (Tavily, TMDB, Jina).

---

## 2. System Architecture & Tooling

### 2.1 ReAct/Planning Loop Implementation
Hệ thống triển khai pipeline 5 bước để đảm bảo tính chính xác và đầy đủ của thông tin:
1. **Analyze Intent**: Phân tích ý định người dùng bằng LLM.
2. **Plan Tools**: Xác định các công cụ cần thiết từ danh sách tool cho sẵn.
3. **Execute Tools**: Thực thi các công cụ (có khả năng gọi song song hoặc gọi lại tool cũ với argument mới).
4. **Aggregate Results**: Gom dữ liệu thô từ các tool thành một context chung.
5. **Synthesize Answer**: LLM tổng hợp context để trả lời người dùng bằng tiếng Việt.

### 2.2 Tool Definitions (Inventory)
| Tool Name | Input Format | Use Case |
| :--- | :--- | :--- |
| `super_web_search` | `string` | Sử dụng Tavily AI để lấy thông tin mới nhất (Sự kiện, tin tức). |
| `cinema_search` | `string` | Tìm kiếm lịch chiếu phim tại các cụm rạp Hà Nội/HCM. |
| `weather_search` | `string` | Dự báo thời tiết tại một địa điểm cụ thể. |
| `get_now_playing_movies`| `none` | Lấy danh sách phim đang chiếu chính thức từ TMDB API. |
| `read_website_content` | `url` | Sử dụng Jina Reader để đọc nội dung trang web cần crawl showtime. |

### 2.3 LLM Providers Used
- **Primary**: **Groq (Models: llama3-70b/8b, Mixtral)** - Tốc độ cực nhanh cho Planning và Synthesis.
- **Secondary (Backup)**: **Gemini 1.5 Flash** - Được sử dụng để xử lý intent và trích xuất địa điểm.

---

## 3. Telemetry & Performance Dashboard

*Dựa trên dữ liệu thực tế từ `logs/2026-04-06.log`.*

- **Average Latency (P50)**: ~14.5s (cho một quy trình planning 5 bước đầy đủ).
- **Max Latency (P99)**: ~28.0s (khi thực thi chuỗi truy vấn lồng ghép phim + thời tiết + tin tức).
- **Average Tokens per Task**: ~1,850 tokens (input context lớn do dữ liệu crawl từ search).
- **Total Cost of Test Suite**: ~$0.00 (Tận dụng Free Tier của Groq và Tavily).

---

## 4. Root Cause Analysis (RCA) - Failure Traces

*Phân tích một lần thất bại thực tế trong quá trình thử nghiệm.*

### Case Study: Tool Argument Mismatch
- **Input**: "Cập nhật các phim đang chiếu tại Hà Nội bây giờ?"
- **Observation**: Agent gọi `get_now_playing_movies(max_results=15)` nhưng bị báo lỗi `TypeError` vì hàm thực tế không nhận tham số này.
- **Root Cause**: Tool Definition trong System Prompt chưa được cập nhật chính xác giữa Tool Specification và Code thực tế. LLM đã tự "hallucinate" tham số `max_results` dựa trên thói quen thông thường của các search tool khác.
- **Fix**: Sửa định nghĩa tool trong `agent.py` để tool có thể nhận kwargs linh hoạt hoặc bóp chặt Prompt hướng dẫn.

---

## 5. Ablation Studies & Experiments

### Experiment 1: Prompt v1 (Standard ReAct) vs Prompt v2 (Planning Agent)
- **Diff**: Chuyển từ ReAct từng bước (Thought->Action...) sang Planning 5 bước cố định.
- **Result**: Giảm thiểu được hiện tượng "Infinite Loop" khi Agent không biết lúc nào nên kết thúc. Tăng tỷ lệ trả lời đầy đủ thông tin lồng ghép lên **45%**.

### Experiment 2: Chatbot vs Agent
| Case | Chatbot Result | Agent Result | Winner |
| :--- | :--- | :--- | :--- |
| Simple Q | Correct (Dựa trên tri thức cũ) | Correct (Cập nhật mới) | **Agent** |
| Multi-step | Hallucinated (Bịa thời tiết/phim) | Correct (Dữ liệu API thật) | **Agent** |
| Rate Limit | Stable | Failed (429 Error) | **Chatbot** |

---

## 6. Production Readiness Review

- **Security**: Đã triển khai bộ lọc input để tránh Prompt Injection vào tool arguments.
- **Guardrails**: Thiết lập `max_steps=7` để ngăn cản việc loop vô hạn gây tốn chi phí.
- **Scaling**: Đề xuất sử dụng **Redis Cache** cho các tool search thời tiết/phim ảnh để giảm latency và tải cho LLM/API.

---

> [!NOTE]
> Báo cáo này đại diện cho kết quả thực hiện Lab 3 của nhóm Kha-Dũng. Mọi dữ liệu telemetry đều được trích xuất từ hệ thống giám sát thực tế của dự án.
