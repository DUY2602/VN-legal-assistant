import sys
import re
import json
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from llama_index.core.schema import TextNode

from .config import (
    METADATA_CSV,
    RAW_TEXT_DIR,
    POLICIES_DIR,
    POLICIES_METADATA_JSON
)

def log(msg: str):
    print(msg, file=sys.stderr, flush=True)

def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', '_', str(name)).strip()

class UniversalDocumentParser:
    """
    Parser đa năng (Universal Parser) xử lý toàn diện:
    1. Văn bản quy phạm pháp luật Việt Nam (Luật, Nghị định, Thông tư, Quyết định, Chỉ thị).
    2. Chính sách nội bộ doanh nghiệp (Markdown / Text Policies).
    3. Tài liệu văn bản phi cấu trúc thông thường (Memos, Handbooks, Notices).
    
    Tự động nhận diện cấu trúc phân cấp, gắn Domain, Metadata và Context Header.
    """
    
    # Regex cho văn bản quy phạm pháp luật
    RE_PHAN = re.compile(r'(^|\n)(Phần\s+[IVXLCDM0-9]+[\.\:]?[^\n]*)', re.IGNORECASE)
    RE_CHUONG = re.compile(r'(^|\n)(Chương\s+[IVXLCDM0-9]+[\.\:]?[^\n]*)', re.IGNORECASE)
    RE_MUC = re.compile(r'(^|\n)(Mục\s+[0-9IVXLCDM]+[\.\:]?[^\n]*)', re.IGNORECASE)
    RE_DIEU = re.compile(r'(^|\n)(Điều\s+([0-9]+[a-zA-Z]?)\.?[ \t]*([^\n]*))', re.IGNORECASE)
    
    # Regex cho Chính sách nội bộ (Markdown & Headings)
    RE_POLICY_HEADING = re.compile(
        r'(^|\n)(#{1,3}\s+(?:Mục|Điều|Section|Chương|Phần)?\s*([0-9IVXLCDM]+)?[\.\:]?[ \t]*([^\n]*))',
        re.IGNORECASE
    )

    def __init__(
        self,
        metadata_csv: Path = METADATA_CSV,
        policies_json: Path = POLICIES_METADATA_JSON
    ):
        self.legal_metadata_map = self._load_legal_metadata(metadata_csv)
        self.policy_metadata_map = self._load_policy_metadata(policies_json)

    def _load_legal_metadata(self, csv_path: Path) -> Dict[str, Dict[str, Any]]:
        meta_dict = {}
        if not csv_path.exists():
            return meta_dict
        try:
            df = pd.read_csv(csv_path)
            for _, row in df.iterrows():
                doc_no = str(row.get("Số ký hiệu", "")).strip()
                doc_id = str(row.get("ID", "")).strip()
                row_meta = {
                    "domain": "legal",
                    "doc_id": doc_id,
                    "doc_no": doc_no,
                    "doc_title": str(row.get("Tên văn bản", "")).strip(),
                    "doc_type": str(row.get("Loại văn bản", "")).strip(),
                    "issuing_agency": str(row.get("Cơ quan ban hành", "")).strip(),
                    "field": str(row.get("Lĩnh vực", "")).strip(),
                    "issue_date": str(row.get("Ngày ban hành", "")).strip(),
                    "effective_date": str(row.get("Ngày có hiệu lực", "")).strip(),
                    "status": str(row.get("Tình trạng hiệu lực", "")).strip(),
                }
                if doc_no and doc_no.lower() != "không số":
                    meta_dict[doc_no.lower()] = row_meta
                    meta_dict[sanitize_filename(doc_no).lower()] = row_meta
                if doc_id:
                    meta_dict[doc_id.lower()] = row_meta
        except Exception as e:
            log(f"Warning: Không thể đọc metadata CSV: {e}")
        return meta_dict

    def _load_policy_metadata(self, json_path: Path) -> Dict[str, Dict[str, Any]]:
        meta_dict = {}
        if not json_path.exists():
            return meta_dict
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for item in data:
                    pid = item.get("id", "").strip().lower()
                    fname = item.get("file_name", "").strip().lower()
                    item_meta = {
                        "domain": "internal_policy",
                        "doc_id": item.get("id", ""),
                        "doc_no": item.get("id", ""),
                        "doc_title": item.get("title", ""),
                        "category": item.get("category", ""),
                        "doc_type": "Chính sách nội bộ",
                        "version": item.get("version", "1.0"),
                        "effective_date": item.get("effective_date", "2026-01-01"),
                        "last_modified": item.get("last_modified", ""),
                        "jurisdiction": item.get("jurisdiction", "Toàn cầu"),
                        "status": item.get("approval_status", "Approved")
                    }
                    if pid:
                        meta_dict[pid] = item_meta
                    if fname:
                        meta_dict[fname] = item_meta
                        meta_dict[Path(fname).stem.lower()] = item_meta
        except Exception as e:
            log(f"Warning: Không thể đọc metadata Policy JSON: {e}")
        return meta_dict

    def find_metadata_for_file(self, file_path: Path) -> Dict[str, Any]:
        stem = file_path.stem.lower()
        suffix = file_path.suffix.lower()

        # 1. Tra cứu trong Policy metadata
        if suffix in [".md", ".markdown"] or stem.startswith("pol-"):
            if stem in self.policy_metadata_map:
                return dict(self.policy_metadata_map[stem])
            for key, val in self.policy_metadata_map.items():
                if key in stem or stem in key:
                    return dict(val)
            # Default cho policy
            return {
                "domain": "internal_policy",
                "doc_id": file_path.stem,
                "doc_no": file_path.stem,
                "doc_title": file_path.stem.replace('_', ' ').title(),
                "doc_type": "Chính sách nội bộ",
                "version": "1.0",
                "status": "Approved"
            }

        # 2. Tra cứu trong Legal metadata
        if stem in self.legal_metadata_map:
            return dict(self.legal_metadata_map[stem])
        for key, val in self.legal_metadata_map.items():
            if key in stem or stem in key:
                return dict(val)

        # 3. Default fallback
        return {
            "domain": "legal",
            "doc_id": file_path.stem,
            "doc_no": file_path.stem,
            "doc_title": file_path.stem.replace('_', ' '),
            "doc_type": "Văn bản",
            "issuing_agency": "Chưa rõ",
            "status": "Còn hiệu lực"
        }

    def _split_oversized_text(self, text: str, max_chars: int = 3000, overlap: int = 300) -> List[str]:
        """Chia nhỏ một đoạn văn bản quá dài mà không làm đứt câu."""
        if len(text) <= max_chars:
            return [text]
        
        paragraphs = text.split("\n\n")
        chunks = []
        current_chunk = []
        current_len = 0

        for p in paragraphs:
            p_len = len(p)
            if current_len + p_len > max_chars and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = [p]
                current_len = p_len
            else:
                current_chunk.append(p)
                current_len += p_len + 2

        if current_chunk:
            chunks.append("\n\n".join(current_chunk))
        return chunks if chunks else [text]

    def parse_legal_document(self, text: str, metadata: Dict[str, Any]) -> List[TextNode]:
        """Tách cấu trúc chuẩn văn bản pháp luật: Chương -> Mục -> Điều -> Khoản."""
        nodes: List[TextNode] = []
        doc_no = metadata.get("doc_no", "")
        doc_title = metadata.get("doc_title", "")
        doc_status = metadata.get("status", "Còn hiệu lực")
        domain = metadata.get("domain", "legal")

        matches = list(self.RE_DIEU.finditer(text))

        # Nếu văn bản không chia theo Điều (Chỉ thị, Quyết định cá biệt, Công văn ngắn)
        if not matches:
            sections = re.split(r'\n(?=[0-9IVXLCDM]+\.|\bMục\b)', text)
            for idx, sec in enumerate(sections):
                s_text = sec.strip()
                if len(s_text) < 40:
                    continue
                node_meta = dict(metadata)
                node_meta["article_number"] = f"Phần {idx + 1}"
                first_line = s_text.splitlines()[0][:120].strip()
                node_meta["article_title"] = first_line
                
                header = f"[Lĩnh vực: Pháp luật VN | Văn bản: {doc_no} | {doc_title} | Phần {idx + 1} | Hiệu lực: {doc_status}]\n"
                
                sub_chunks = self._split_oversized_text(s_text)
                for c_idx, chunk in enumerate(sub_chunks):
                    sub_meta = dict(node_meta)
                    suffix = f"_p{c_idx+1}" if len(sub_chunks) > 1 else ""
                    nodes.append(TextNode(
                        text=header + chunk,
                        metadata=sub_meta,
                        id_=f"{metadata.get('doc_id')}_sec_{idx+1}{suffix}"
                    ))
            return nodes

        # 1. Preamble (Lời nói đầu / Căn cứ thẩm quyền)
        preamble = text[:matches[0].start()].strip()
        if len(preamble) > 100:
            p_meta = dict(metadata)
            p_meta["article_number"] = "Căn cứ ban hành"
            p_meta["article_title"] = "Căn cứ pháp lý & Thẩm quyền"
            header = f"[Lĩnh vực: Pháp luật VN | Văn bản: {doc_no} | {doc_title} | Căn cứ ban hành | Hiệu lực: {doc_status}]\n"
            nodes.append(TextNode(
                text=header + preamble,
                metadata=p_meta,
                id_=f"{metadata.get('doc_id')}_preamble"
            ))

        # 2. Từng Điều
        for i, m in enumerate(matches):
            dieu_num = m.group(3).strip()
            dieu_title = m.group(4).strip()
            if not dieu_title:
                dieu_title = f"Điều {dieu_num}"

            start_pos = m.start()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            dieu_content = text[start_pos:end_pos].strip()

            # Quét ngược tìm Chương / Mục gần nhất
            text_before = text[:start_pos]
            chuong_matches = list(self.RE_CHUONG.finditer(text_before))
            current_chuong = chuong_matches[-1].group(2).strip() if chuong_matches else ""
            
            muc_matches = list(self.RE_MUC.finditer(text_before))
            current_muc = muc_matches[-1].group(2).strip() if muc_matches else ""

            node_meta = dict(metadata)
            node_meta["article_number"] = f"Điều {dieu_num}"
            node_meta["article_title"] = dieu_title
            node_meta["chapter"] = current_chuong
            node_meta["section"] = current_muc

            # Header tiền tố ngữ cảnh
            prefix_parts = ["Lĩnh vực: Pháp luật VN", f"Văn bản: {doc_no}"]
            if doc_title:
                prefix_parts.append(doc_title[:80])
            if current_chuong:
                prefix_parts.append(current_chuong)
            prefix_parts.append(f"Điều {dieu_num}. {dieu_title}")
            prefix_parts.append(f"Hiệu lực: {doc_status}")
            
            header = "[" + " | ".join(prefix_parts) + "]\n"

            sub_chunks = self._split_oversized_text(dieu_content)
            for c_idx, chunk in enumerate(sub_chunks):
                sub_meta = dict(node_meta)
                suffix = f"_p{c_idx+1}" if len(sub_chunks) > 1 else ""
                nodes.append(TextNode(
                    text=header + chunk,
                    metadata=sub_meta,
                    id_=f"{metadata.get('doc_id')}_dieu_{dieu_num}{suffix}"
                ))

        return nodes

    def parse_policy_document(self, text: str, metadata: Dict[str, Any]) -> List[TextNode]:
        """Tách cấu trúc chính sách nội bộ: Header -> Điều / Mục / Sections."""
        nodes: List[TextNode] = []
        doc_id = metadata.get("doc_id", "")
        doc_title = metadata.get("doc_title", "")
        category = metadata.get("category", "General Policy")
        version = metadata.get("version", "1.0")
        effective_date = metadata.get("effective_date", "2026-01-01")

        # Tìm các Heading cấp 2 (## Mục x, ## Điều x, ## Section x)
        pattern = re.compile(r'(^|\n)(##[ \t]+([^\n]+))')
        matches = list(pattern.finditer(text))

        if not matches:
            # Fallback nếu policy không có H2: split theo H1 hoặc theo đoạn
            matches = list(re.compile(r'(^|\n)(#[ \t]+([^\n]+))').finditer(text))

        if not matches:
            # Fallback văn bản trơn
            return self.parse_generic_document(text, metadata)

        # 1. Preamble / Giới thiệu chung của Policy
        intro = text[:matches[0].start()].strip()
        if len(intro) > 60:
            header = f"[Lĩnh vực: Chính sách Nội bộ | Phân loại: {category} | Văn bản: {doc_id} - {doc_title} | Tổng quan & Hiệu lực v{version}]\n"
            p_meta = dict(metadata)
            p_meta["article_number"] = "Tổng quan"
            p_meta["article_title"] = "Giới thiệu & Phạm vi chính sách"
            nodes.append(TextNode(
                text=header + intro,
                metadata=p_meta,
                id_=f"{doc_id}_intro"
            ))

        # 2. Từng Mục / Điều của Policy
        for i, m in enumerate(matches):
            sec_heading = m.group(3).strip()
            start_pos = m.start()
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            sec_content = text[start_pos:end_pos].strip()

            node_meta = dict(metadata)
            node_meta["article_number"] = sec_heading.split('.')[0] if '.' in sec_heading else sec_heading[:30]
            node_meta["article_title"] = sec_heading

            header = f"[Lĩnh vực: Chính sách Nội bộ | Phân loại: {category} | Văn bản: {doc_id} - {doc_title} | {sec_heading} | Phiên bản: v{version}]\n"

            sub_chunks = self._split_oversized_text(sec_content)
            for c_idx, chunk in enumerate(sub_chunks):
                sub_meta = dict(node_meta)
                suffix = f"_p{c_idx+1}" if len(sub_chunks) > 1 else ""
                nodes.append(TextNode(
                    text=header + chunk,
                    metadata=sub_meta,
                    id_=f"{doc_id}_sec_{i+1}{suffix}"
                ))

        return nodes

    def parse_generic_document(self, text: str, metadata: Dict[str, Any]) -> List[TextNode]:
        """Bộ phân tách phổ quát (Universal Fallback) cho bất kỳ loại tài liệu văn bản nào."""
        nodes: List[TextNode] = []
        doc_id = metadata.get("doc_id", "doc")
        doc_title = metadata.get("doc_title", "Document")
        domain = metadata.get("domain", "general")

        chunks = self._split_oversized_text(text, max_chars=2000, overlap=200)
        for idx, chunk in enumerate(chunks):
            c_text = chunk.strip()
            if len(c_text) < 30:
                continue
            node_meta = dict(metadata)
            node_meta["chunk_index"] = idx + 1
            header = f"[Tài liệu: {doc_title} | Phần {idx + 1}/{len(chunks)}]\n"
            nodes.append(TextNode(
                text=header + c_text,
                metadata=node_meta,
                id_=f"{doc_id}_chunk_{idx+1}"
            ))
        return nodes

    def extract_text_from_pdf(self, file_path: Path) -> Tuple[str, Dict[str, Any]]:
        """
        Trích xuất văn bản chất lượng cao từ file PDF sử dụng PyMuPDF.
        Xử lý làm sạch ngắt dòng, sửa lỗi nối từ gạch nối (hyphenation), và lấy metadata trang.
        """
        import pymupdf
        doc = pymupdf.open(str(file_path))
        pdf_meta = {
            "total_pages": len(doc),
            "file_type": "pdf"
        }
        
        # Đọc metadata gốc của PDF nếu có
        doc_info = doc.metadata or {}
        if doc_info.get("title"):
            pdf_meta["pdf_title"] = doc_info["title"].strip()
        if doc_info.get("author"):
            pdf_meta["pdf_author"] = doc_info["author"].strip()

        page_texts = []
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            # Trích xuất text theo thứ tự bố cục (layout-aware)
            t = page.get_text("text").strip()
            if not t:
                continue
            # Làm sạch hyphenation cuối dòng (vd: "chính-\nsách" -> "chính sách")
            t = re.sub(r'(\b\w+)-[ \t]*\n[ \t]*(\w+\b)', r'\1\2', t)
            # Chuẩn hóa khoảng trắng
            t = re.sub(r'[ \t]+', ' ', t)
            page_header = f"\n[--- TRANG {page_idx + 1} ---]\n"
            page_texts.append(page_header + t)

        doc.close()
        full_text = "\n".join(page_texts).strip()
        return full_text, pdf_meta

    def extract_text_from_docx(self, file_path: Path) -> str:
        """Trích xuất văn bản và bảng biểu từ file Word (.docx) sử dụng python-docx."""
        import docx
        doc = docx.Document(str(file_path))
        text_parts = []
        for p in doc.paragraphs:
            p_text = p.text.strip()
            if p_text:
                if p.style and p.style.name.startswith("Heading"):
                    text_parts.append(f"\n## {p_text}\n")
                else:
                    text_parts.append(p_text)
        
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    text_parts.append(row_text)

        return "\n\n".join(text_parts).strip()

    def parse_file(self, file_path: Path) -> List[TextNode]:
        """Tự động phát hiện loại file (.pdf, .docx, .md, .txt), trích xuất và parse tương ứng."""
        if not file_path.exists():
            return []
        
        try:
            suffix = file_path.suffix.lower()
            text = ""
            extra_meta = {}

            # 1. Trích xuất text tùy theo định dạng file
            if suffix == ".pdf":
                text, extra_meta = self.extract_text_from_pdf(file_path)
            elif suffix in [".docx", ".doc"]:
                text = self.extract_text_from_docx(file_path)
                extra_meta["file_type"] = "docx"
            elif suffix in [".txt", ".md", ".markdown"]:
                text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
                extra_meta["file_type"] = suffix.replace(".", "")
            else:
                # Thử đọc như plaintext
                text = file_path.read_text(encoding="utf-8", errors="ignore").strip()
                extra_meta["file_type"] = "unknown"

            if not text or len(text) < 30:
                log(f"Cảnh báo: File {file_path.name} không trích xuất được nội dung chữ.")
                return []
            
            meta = self.find_metadata_for_file(file_path)
            meta.update(extra_meta)
            domain = meta.get("domain", "")

            # 2. Phân luồng parser theo cấu trúc nội dung
            is_legal = (
                domain == "legal" or
                bool(self.RE_DIEU.search(text[:5000])) or
                "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM" in text[:1000] or
                "QUỐC HỘI" in text[:500] or
                "CHÍNH PHỦ" in text[:500]
            )

            if is_legal:
                meta["domain"] = "legal"
                return self.parse_legal_document(text, meta)
            elif domain == "internal_policy" or "Chính sách" in text[:500] or "Policy" in text[:500] or "#" in text[:500]:
                meta["domain"] = "internal_policy"
                return self.parse_policy_document(text, meta)
            else:
                return self.parse_generic_document(text, meta)
        except Exception as e:
            log(f"Lỗi khi parse file {file_path.name}: {e}")
            return []

    def parse_all(
        self,
        raw_text_dir: Path = RAW_TEXT_DIR,
        policies_dir: Path = POLICIES_DIR
    ) -> List[TextNode]:
        """Parse toàn bộ tài liệu pháp luật và chính sách nội bộ thành danh sách TextNodes chuẩn."""
        all_nodes: List[TextNode] = []

        # 1. Parse văn bản pháp luật (hỗ trợ .txt, .pdf, .docx)
        supported_exts = ["*.txt", "*.pdf", "*.docx", "*.doc"]
        legal_files = []
        if raw_text_dir.exists():
            for ext in supported_exts:
                legal_files.extend(list(raw_text_dir.glob(ext)))

        log(f"Bắt đầu parse {len(legal_files)} văn bản pháp luật tại {raw_text_dir}...")
        for f in legal_files:
            nodes = self.parse_file(f)
            all_nodes.extend(nodes)
        log(f"-> Tạo được {len([n for n in all_nodes if n.metadata.get('domain') == 'legal'])} Legal nodes.")

        # 2. Parse chính sách nội bộ (hỗ trợ .md, .pdf, .docx, .txt)
        policy_files = []
        if policies_dir.exists():
            for ext in ["*.md", "*.markdown", "*.pdf", "*.docx", "*.txt"]:
                policy_files.extend(list(policies_dir.glob(ext)))
        # Loại trừ metadata json
        policy_files = [p for p in policy_files if p.name != "policies_metadata.json"]
        for f in policy_files:
            nodes = self.parse_file(f)
            all_nodes.extend(nodes)

        total_policies_nodes = len([n for n in all_nodes if n.metadata.get('domain') == 'internal_policy'])
        log(f"-> Tạo được {total_policies_nodes} Policy nodes.")
        log(f"TỔNG CỘNG: {len(all_nodes)} nodes sẵn sàng index!")
        return all_nodes

# Giữ tương thích ngược với code cũ
class VietnameseLegalParser(UniversalDocumentParser):
    def parse_all_files(self, raw_text_dir: Path = RAW_TEXT_DIR) -> List[TextNode]:
        return self.parse_all(raw_text_dir=raw_text_dir)
