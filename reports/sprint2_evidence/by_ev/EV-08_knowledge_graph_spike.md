# EV-08 (`PB-036`) — Knowledge Graph Spike (LightRAG)

- **Task Description (Tracker):** Spike: build a minimal knowledge graph with SUPERSEDES / REFERS_TO links on a few documents
- **Acceptance Criteria (Tracker):** Graph retrieval follows one amendment link correctly on sample data
- **Owner:** Do Duc Duy | **Date:** 29/11/2026
- **Implementation:** `src/visualization/lightrag_graph.py`, `src/visualization/legal_graph.py`, `src/visualization/lightrag_webui.py`
- **Artifacts:**
  - Graph Screenshot: `reports/sprint2_evidence/ev08_lightrag_graph.png`
  - Terminal Query Screenshot: `reports/sprint2_evidence/screenshots/ev08_graph_query_terminal.png`
  - Graph Traversal Output: `reports/sprint2_evidence/ev08_graph_traversal_test.txt`
  - Interactive HTML: `data/legal_graph.html`

## Verified Traversal & Live Hybrid Query Results (`ev08_graph_traversal_test.txt`)
- Graph size: **2,069 nodes**, **2,049 edges** (`data/lightrag_storage/graph_chunk_entity_relation.graphml`, `44` ingested core legal docs / `545` chunks)
- Amendment / cross-reference / legal-link edges matched: **356 edges**
- **2-Hop Amendment & Legal-Hierarchy BFS Traversal:**
  - `[01/2008/TT-BKHCN] --(bổ sung,sửa đổi)--> [04/2009/TT-BKHCN]` & `[04/2012/TT-BKHCN]`
  - `[01/2008/TT-BKHCN] --(căn cứ pháp lý)--> [Nghị định số 54/2003/NĐ-CP] --(sửa đổi bổ sung)--> [Nghị định số 28/2004/NĐ-CP]`
  - `[01/2008/TT-BKHCN] --(căn cứ pháp lý)--> [Nghị định số 105/2006/NĐ-CP] --(hướng dẫn thi hành)--> [Luật Sở hữu trí tuệ]`
- **Live LightRAG Hybrid Graph Query (`QueryParam(mode="hybrid")`, `34 entities, 108 relations, 12 chunks`):**
  - Correctly resolved amending circulars (`04/2009/TT-BKHCN`, `04/2012/TT-BKHCN`, `18/2011/TT-BKHCN`), legal basis decrees (`105/2006/NĐ-CP`, `54/2003/NĐ-CP`, `28/2004/NĐ-CP`), and parent statute (`Luật Sở hữu trí tuệ`) with document references.
