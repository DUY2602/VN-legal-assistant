# TỔNG QUAN CHI TIẾT DỰ ÁN (PROJECT MASTER DOCUMENTATION)
**Dự án Capstone COS40005**: *Consistent AI-Generated Output for Software Licensing and Internal Policy Compliance*  
**Khách hàng (Client)**: Phòng Pháp chế Công ty Katalon (Katalon Legal Department)  
**Mục tiêu cuối cùng**: Xây dựng **Slack Bot** và **Hệ thống AI Tra cứu Pháp chế & Chính sách Doanh nghiệp**, đảm bảo câu trả lời luôn chính xác, có căn cứ trích dẫn Điều/Khoản rõ ràng và triệt tiêu hoàn toàn hiện tượng bịa đặt (No Hallucination).

---

## 1. BẢN ĐỒ CẤU TRÚC THƯ MỤC DỰ ÁN (PROJECT STRUCTURE)

```
VN-legal-assistant/
├── .env                                # Chứa API keys (GEMINI_API_KEY, SLACK_TOKENS, SUPABASE_KEYS)
├── requirements.txt                    # Danh sách thư viện Python (LlamaIndex, PyMuPDF, Supabase, FastMCP...)
├── test_mcp_client.py                  # Script kiểm thử kết nối MCP Client qua giao thức JSON-RPC
│
├── database/                           # 6 file script SQL phân hệ Database (Supabase PostgreSQL + pgvector)
│   ├── 01_extensions.sql               # Bật uuid-ossp, pgvector, pg_trgm
│   ├── 02_employees.sql                # Quản lý nhân viên, phòng ban, ánh xạ slack_user_id
│   ├── 03_documents.sql                # Danh mục gốc văn bản Luật VN & Policy nội bộ
│   ├── 04_document_chunks.sql          # Lưu chunks, metadata và Vector 1024 chiều (Index HNSW)
│   ├── 05_queries.sql                  # Bảng Audit Log lịch sử hỏi đáp, channel_id, thread_ts
│   └── 06_vector_search_function.sql   # Stored function `match_document_chunks()` cho pgvector
│
├── data/                               # Toàn bộ kho dữ liệu của dự án
│   ├── metadata/                       # Master CSV thông tin 86 văn bản luật (vbpl_master.csv)
│   ├── raw_text/                       # 86 văn bản Luật Việt Nam sạch (.txt) đã chuẩn hóa UTF-8
│   ├── raw_html/                       # Bản lưu HTML gốc từ cổng vbpl.vn
│   ├── policies/                       # 50 văn bản Chính sách nội bộ (.md) chuyên sâu 6 trụ cột
│   │   └── policies_metadata.json      # File index metadata của 50 chính sách nội bộ
│   └── llamaindex_storage/             # Vector Store & Docstore đã lập chỉ mục bền vững
│       ├── default__vector_store.json  # Vector embeddings (74 MB)
│       ├── docstore.json               # Dữ liệu nội dung 3.729 nodes (15 MB)
│       └── index_store.json            # Cấu trúc chỉ mục LlamaIndex
│
├── src/                                # Toàn bộ mã nguồn cốt lõi (Source Code)
│   ├── llamaindex_rag/                 # Lõi RAG Engine phân cấp (Hierarchical RAG)
│   │   ├── config.py                   # Cấu hình đường dẫn, model, embedding dimensions
│   │   ├── parser.py                   # UniversalDocumentParser (hỗ trợ .txt, .md, .pdf, .docx)
│   │   ├── embeddings.py               # Local BAAI/bge-m3 embedding (1024 dims, GPU FP16)
│   │   ├── llm.py                      # Google GenAI LLM (gemini-3.5-flash-lite)
│   │   ├── retriever.py                # Hybrid Search (Dense BGE-M3 + BM25 Sparse + RRF)
│   │   ├── query_engine.py             # Sinh câu trả lời kèm Citation trích dẫn và Anti-hallucination
│   │   ├── indexer.py                  # Quản lý build và load index bền vững
│   │   └── pipeline.py                 # CLI quản lý index và query trực tiếp
│   │
│   ├── mcp_server/                     # Middleware Model Context Protocol (Chuẩn Anthropic/Open Source)
│   │   ├── server.py                   # FastMCP Server chính điều phối các công cụ
│   │   └── tools/                      # Các modules đăng ký tools
│   │       ├── llamaindex_tools.py     # Tools RAG: query, search, verify_license_compliance
│   │       └── crawler_tools.py        # Tools cào dữ liệu từ vbpl.vn, kiểm tra hiệu lực văn bản
│   │
│   └── database/                       # Tầng tương tác Cơ sở dữ liệu Cloud
│       ├── __init__.py
│       └── supabase_client.py          # Wrapper tương tác Supabase (pgvector, log_query, offline fallback)
│
├── scripts/                            # Các kịch bản tự động hóa & migration
│   ├── generate_full_policy_dataset.py # Tạo bộ 50 chính sách nội bộ ban đầu
│   ├── expand_policies_p1.py           # Viết sâu chính sách Nhân sự (POL-01 -> POL-08)
│   ├── expand_policies_p2.py           # Viết sâu chính sách Nghỉ phép/Thời gian (POL-09 -> POL-17)
│   ├── expand_policies_p3.py           # Viết sâu chính sách Phúc lợi/Thiết bị (POL-18 -> POL-33)
│   ├── expand_policies_p4.py           # Viết sâu chính sách Bản quyền OSS/AI (POL-42 -> POL-50)
│   └── migrate_to_supabase.py          # Nạp 3.729 nodes từ local lên Supabase Cloud
│
└── tests/                              # Bộ kiểm thử tự động
    └── test_multi_domain.py            # Test truy vấn đồng thời cả Luật SHTT & Chính sách nội bộ
```

---

## 2. KHO DỮ LIỆU ĐÃ HOÀN THIỆN (DATASETS)

### 2.1. Dữ liệu Văn bản Quy phạm Pháp luật Việt Nam (86 văn bản sạch)
* **Vị trí**: `data/raw_text/`
* **Nguồn**: Cổng thông tin điện tử Pháp luật (`vbpl.vn`).
* **Đặc điểm**: Đã làm sạch 100% các rác streaming React Flight (`d:[[[`), lọc bỏ thẻ quảng cáo, chuẩn hóa Unicode tiếng Việt.
* **Các văn bản trọng yếu**:
  * *Luật Sở hữu trí tuệ 2005 (50/2005/QH11), Luật SHTT sửa đổi 2022 (07/2022/QH15) và VBHN 11/VBHN-VPQH*.
  * *Nghị định 17/2023/NĐ-CP (Quy định chi tiết Luật SHTT về quyền tác giả, quyền liên quan đối với phần mềm)*.
  * *Luật Công nghệ thông tin 2006 (67/2006/QH11)*.
  * *Luật An toàn thông tin mạng 2015 (86/2015/QH13)*.
  * *Luật Giao dịch điện tử 2023 (20/2023/QH15)*.
  * *Nghị định 13/2023/NĐ-CP (Bảo vệ dữ liệu cá nhân)*.
  * Cùng đầy đủ các Thông tư, Nghị định xử phạt vi phạm hành chính trong lĩnh vực phần mềm, bản quyền.

### 2.2. Dữ liệu Chính sách Nội bộ Doanh nghiệp (50 văn bản chuyên sâu)
* **Vị trí**: `data/policies/`
* **Đặc điểm**: Được viết chi tiết theo thể thức văn bản pháp chế công ty công nghệ (dài từ 2.500 - 5.000 ký tự mỗi văn bản), chia thành các Điều khoản (Điều 1 $\rightarrow$ Điều 7), có đầy đủ số liệu và quy trình phê duyệt.
* **Bao phủ 6 trụ cột doanh nghiệp**:
  1. *Quản trị Nhân sự & Onboarding* (`POL-01` $\rightarrow$ `POL-08`): Thử việc 60 ngày, Đánh giá hiệu suất 1-5, Kế hoạch PIP 30-60 ngày, Thôi việc bàn giao, Thưởng referral 10-40tr.
  2. *Thời gian làm việc & Nghỉ phép* (`POL-09` $\rightarrow$ `POL-17`): Giờ linh hoạt (Core hours), Phép năm PTO (15 ngày, chuyển tối đa 5 ngày sang Q1), Nghỉ ốm (5 ngày nguyên lương + BHXH), Nghỉ thai sản, Nghỉ việc tang, Sabbatical, Quy chế làm thêm giờ OT.
  3. *Lương thưởng & Chế độ Đãi ngộ* (`POL-18` $\rightarrow$ `POL-24`): Xét lương tháng 01 hàng năm, Bảo hiểm PVI hạn mức 250tr/năm, Ngân sách học tập $1,000 USD/năm, Trợ cấp Gym 1tr/tháng, Home Office $300 USD, ESOP 4 năm vesting.
  4. *Quy chế CNTT & An ninh Mạng* (`POL-25` $\rightarrow$ `POL-33`): Máy tính MDM bắt buộc mã hóa FileVault/BitLocker, Chính sách thiết bị cá nhân (BYOD), Mật khẩu 14 ký tự & MFA (YubiKey/1Password), Bàn làm việc sạch, Quyền truy cập Production JIT tối đa 4h, 4 cấp độ phân loại dữ liệu, Quy trình ứng cứu sự cố bảo mật SLA 15 phút.
  5. *Đạo đức Kinh doanh & Pháp chế* (`POL-34` $\rightarrow$ `POL-41`): Bộ quy tắc ứng xử, Chống bắt nạt, Bảo vệ người tố giác vi phạm, Chống xung đột lợi ích & Moonlighting, Chống hối lộ (quà tặng <$50 USD), Thỏa thuận bảo mật NDA vô thời hạn, Tuân thủ Nghị định 13 & GDPR.
  6. *Bản quyền Phần mềm & Quản trị AI* (`POL-42` $\rightarrow$ `POL-50`): Thẩm định thư viện OSS qua Snyk (SCA), **Ma trận phân loại Giấy phép (Whitelist MIT/Apache vs Blacklist GPL/AGPL)**, Quy chế đóng góp mã nguồn cộng đồng, Bảo hộ sáng chế ($2,000 USD bonus), **Chính sách sử dụng GenAI/LLM (Cấm dán code/PII vào Free Tiers)**, Tiêu chuẩn lập trình an toàn OWASP Top 10, Bảo vệ nhánh chính GitHub (Branch Protection).

---

## 3. KIẾN TRÚC KỸ THUẬT LÕI AI & RAG (CORE ENGINE)

### 3.1. Bộ Phân tách Phổ quát (`UniversalDocumentParser`)
* **Hỗ trợ định dạng**: Đọc trực tiếp `.txt`, `.md`, `.pdf` (qua `PyMuPDF`), và `.docx` (qua `python-docx`).
* **Cơ chế bóc tách phân cấp (Hierarchical Chunking)**:
  * Tách tự động theo *Phần $\rightarrow$ Chương $\rightarrow$ Mục $\rightarrow$ Điều $\rightarrow$ Khoản*.
  * Tự động phát hiện văn bản dài quá 3.000 ký tự để chia nhỏ có overlap, tránh làm đứt đoạn câu.
* **Context Header Injection**: Mỗi chunk được prepend header:
  `[Lĩnh vực: ... | Phân loại: ... | Văn bản: ... | Điều/Mục ... | Hiệu lực / Phiên bản]`
* **Đánh số trang (PDF Page Tagging)**: Tự động đánh nhãn `[--- TRANG X ---]` giúp bot trích dẫn được số trang thực tế của tài liệu.

### 3.2. Mô hình Embedding: `BAAI/bge-m3` (Local GPU FP16)
* Kích thước vector: **1024 chiều**.
* Cửa sổ ngữ cảnh: Hỗ trợ lên đến **8.192 tokens**.
* Chạy hoàn toàn cục bộ trên GPU (VRAM ~2.5GB), **chi phí 0$**, bảo mật dữ liệu tuyệt đối.

### 3.3. Tìm kiếm Lai (Hybrid Search) & Dung hợp Điểm RRF
* Kết hợp 2 cơ chế tìm kiếm:
  1. **Dense Vector Search**: BGE-M3 bắt trúng ngữ nghĩa trừu tượng và câu hỏi tự nhiên.
  2. **Sparse Lexical Search**: BM25 bắt chính xác các từ khóa số hiệu (ví dụ: *"Nghị định 17/2023"*, *"Điều 22"*, *"GPLv3"*).
* **Thuật toán Reciprocal Rank Fusion (RRF)**:
  $$\text{RRF Score}(d) = \frac{w_{dense}}{60 + \text{rank}_{dense}(d)} + \frac{w_{bm25}}{60 + \text{rank}_{bm25}(d)}$$
* **Hỗ trợ Domain Filtering**: Lọc theo `domain: "legal"`, `domain: "internal_policy"`, hoặc `domain: "all"`.

### 3.4. Mô hình Sinh & Chống Ảo giác (LLM & Anti-Hallucination)
* **Model**: Google Gemini API (`gemini-3.5-flash-lite`), context window 1M tokens.
* **Nguyên tắc Prompt Grounding**:
  * Bắt buộc trích dẫn Số hiệu, Tên văn bản, Điều/Khoản và tình trạng hiệu lực.
  * Nếu tài liệu được trích xuất không chứa câu trả lời, LLM bắt buộc thông báo *"Hiện tại dữ liệu pháp lý và chính sách chưa có quy định về vấn đề này"*, tuyệt đối không tự suy đoán.

---

## 4. MIDDLEWARE MCP SERVER (MODEL CONTEXT PROTOCOL)

MCP Server (`src/mcp_server/server.py`) đóng vai trò là "Legal Brain API" chuẩn hóa giao tiếp theo chuẩn mở JSON-RPC 2.0:
* Cung cấp sẵn **8 Tools chuẩn**:
  1. `query_legal_assistant`: Trả lời câu hỏi pháp lý/chính sách kèm trích dẫn chi tiết (hỗ trợ lọc domain).
  2. `search_legal_provisions`: Tra cứu đoạn trích Điều/Khoản theo từ khóa (kết hợp Dense + BM25).
  3. `verify_license_compliance`: Thẩm định nhanh giấy phép OSS (MIT, Apache, GPL, AGPL, LGPL) theo ma trận `POL-43`.
  4. `check_document_validity`: Tra cứu trạng thái hiệu lực văn bản theo số hiệu.
  5. `get_crawled_document`: Đọc toàn văn văn bản đã tải về.
  6. `crawl_vbpl_document`: Kích hoạt cào văn bản mới theo số hiệu.
  7. `crawl_all_vbpl_documents`: Cào đồng loạt danh mục văn bản từ vbpl.vn.
  8. `list_available_laws`: Liệt kê danh mục văn bản trong kho dữ liệu.
* **Khả năng tương thích**: Ngoài Slack Bot, server này có thể cắm trực tiếp vào **Claude Desktop** hoặc **Cursor IDE** của các kỹ sư chỉ bằng 1 file cấu hình JSON.

---

## 5. THIẾT KẾ CƠ SỞ DỮ LIỆU CLOUD (SUPABASE POSTGRESQL + PGVECTOR)

Thư mục `database/` đã được chia nhỏ thành 6 script SQL mô-đun:
1. `01_extensions.sql`: Kích hoạt `uuid-ossp`, `vector` (pgvector), `pg_trgm`.
2. `02_employees.sql`: Bảng `employees` (quản trị người dùng, phòng ban, ánh xạ `slack_user_id`).
3. `03_documents.sql`: Bảng `documents` (danh mục gốc các văn bản Luật và Policy).
4. `04_document_chunks.sql`: Bảng `document_chunks` (lưu vector 1024 chiều kèm **HNSW Index** tốc độ cao).
5. `05_queries.sql`: Bảng `queries` (lưu log kiểm toán audit, câu hỏi, câu trả lời, trích dẫn, `channel_id`, `thread_ts`).
6. `06_vector_search_function.sql`: Stored function `match_document_chunks()` cho pgvector.

* **Client & Migration**:
  * `src/database/supabase_client.py`: Module kết nối Supabase, có sẵn cơ chế fallback an toàn khi offline.
  * `scripts/migrate_to_supabase.py`: Tự động nạp 3.729 nodes và vector từ local lên Cloud.

---

## 6. LỘ TRÌNH VÀ CÁC BƯỚC TIẾP THEO (NEXT MILESTONES)

* **Phase 2 (Ưu tiên số 1 tiếp theo)**:
  * Xây dựng **Slack Bot (`src/slack_bot/`)** chạy **Socket Mode** bằng thư viện `slack_bolt`.
  * Tích hợp cơ chế **Đọc Ngữ cảnh Kênh (Channel Context)**: Đọc 5-10 tin nhắn gần nhất trong thread/kênh trước câu hỏi của user để hiểu ngữ cảnh kỹ thuật mà các thành viên đang thảo luận trước khi tag bot.
  * Thiết kế giao diện phản hồi đẹp mắt bằng **Slack Block Kit**.
* **Phase 3**:
  * Tạo project trên Supabase Free Tier, chạy 6 script SQL trong `database/` và kích hoạt đồng bộ dữ liệu.
* **Phase 4**:
  * Đóng gói Backend REST API bằng `FastAPI` và tạo `Dockerfile / docker-compose.yml`.
* **Phase 5**:
  * Xây dựng WebUI Dashboard quản lý tài liệu và thực hiện bộ đánh giá benchmark định lượng bằng **RAGAS** phục vụ Báo cáo Đồ án Capstone.
