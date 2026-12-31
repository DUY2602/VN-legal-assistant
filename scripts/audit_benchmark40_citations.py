"""Audit all 40 questions (110 evidence spans) from Ground Truth Benchmark v1.2
against live Supabase `vbpl_document_fulltexts` and `vbpl_search_provisions`,
and check whether the SystemTreeCanvas 10-article cap hides any cited article.
"""
import json
import sys
import urllib.parse
import urllib.request

# (qid, qtype, spans: list of (doc_code, article_str, vbpl_id, start, end))
QUESTIONS = [
    ("Q01", "A1", [("50/2005/QH11", "Điều 6", "16748", 7259, 7504)]),
    ("Q02", "A1", [
        ("50/2005/QH11", "Điều 84", "16748", 67382, 67447),
        ("50/2005/QH11", "Điều 84", "16748", 67448, 67603),
        ("50/2005/QH11", "Điều 84", "16748", 67604, 67731),
    ]),
    ("Q03", "A1", [("17/2023/NĐ-CP", "Điều 12", "160235", 25375, 25546)]),
    ("Q04", "A2", [
        ("50/2005/QH11", "Điều 39", "16748", 35884, 36079),
        ("17/2023/NĐ-CP", "Điều 12", "160235", 25112, 25374),
    ]),
    ("Q05", "A2", [
        ("91/2015/QH13", "Điều 115", "95942", 70631, 70784),
        ("21/2021/NĐ-CP", "Điều 17", "147004", 13186, 13680),
    ]),
    ("Q06", "A3", [
        ("50/2005/QH11", "Điều 6", "16748", 7259, 7504),
        ("131/2025/QH15", "Điều 1", "187492", 1218, 1268),
        ("131/2025/QH15", "Điều 1", "187492", 1270, 1520),
        ("131/2025/QH15", "Điều 2", "187492", 51312, 51370),
    ]),
    ("Q07", "A3", [
        ("17/2023/NĐ-CP", "Điều 22", "160235", 34873, 35271),
        ("134/2026/NĐ-CP", "Điều 7", "2e11a490-607e-11f1-8ef2-132418de204d", 15011, 15198),
        ("134/2026/NĐ-CP", "Điều 36", "2e11a490-607e-11f1-8ef2-132418de204d", 59167, 59236),
    ]),
    ("Q08", "A4", [("50/2005/QH11", "Điều 22", "16748", 20883, 21156)]),
    ("Q09", "A5", [
        ("08/2023/TT-BVHTTDL", "Điều 1", "160708", 1117, 1304),
        ("08/2026/TT-BVHTTDL", "Điều 4", "5f3b1630-58ec-11f1-baf0-b7b2f44c4f37", 4815, 4866),
        ("08/2026/TT-BVHTTDL", "Điều 4", "5f3b1630-58ec-11f1-baf0-b7b2f44c4f37", 4867, 5421),
        ("08/2026/TT-BVHTTDL", "Đầu văn bản", "5f3b1630-58ec-11f1-baf0-b7b2f44c4f37", 143, 175),
        ("08/2026/TT-BVHTTDL", "Điều 5", "5f3b1630-58ec-11f1-baf0-b7b2f44c4f37", 5453, 5718),
    ]),
    ("Q10", "R1", []),
    ("Q11", "R4", []),
    ("Q12", "A1", [
        ("91/2015/QH13", "Điều 398", "95942", 213176, 213202),
        ("91/2015/QH13", "Điều 398", "95942", 213203, 213227),
        ("91/2015/QH13", "Điều 398", "95942", 213228, 213259),
        ("91/2015/QH13", "Điều 398", "95942", 213260, 213314),
        ("91/2015/QH13", "Điều 398", "95942", 213315, 213346),
        ("91/2015/QH13", "Điều 398", "95942", 213347, 213382),
        ("91/2015/QH13", "Điều 398", "95942", 213383, 213420),
    ]),
    ("Q13", "A1", [("91/2015/QH13", "Điều 328", "95942", 185158, 185603)]),
    ("Q14", "A1", [
        ("36/2005/QH11", "Điều 303", "26117", 165564, 165708),
        ("36/2005/QH11", "Điều 303", "26117", 165709, 165740),
        ("36/2005/QH11", "Điều 303", "26117", 165741, 165765),
        ("36/2005/QH11", "Điều 303", "26117", 165766, 165836),
    ]),
    ("Q15", "A2", [
        ("91/2015/QH13", "Điều 119", "95942", 71729, 71894),
        ("20/2023/QH15", "Điều 9", "165913", 6958, 7171),
        ("20/2023/QH15", "Điều 9", "165913", 7172, 7424),
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
    ]),
    ("Q16", "A2", [
        ("21/2021/NĐ-CP", "Điều 17", "147004", 13186, 13680),
        ("91/2015/QH13", "Điều 295", "95942", 164854, 164967),
        ("91/2015/QH13", "Điều 295", "95942", 164968, 165037),
    ]),
    ("Q17", "A3", [
        ("63/2011/NĐ-CP", "Điều 21", "26687", 24545, 24978),
        ("124/2018/NĐ-CP", "Điều 1", "131266", 1185, 1234),
        ("124/2018/NĐ-CP", "Điều 1", "131266", 1236, 1300),
        ("124/2018/NĐ-CP", "Điều 1", "131266", 1301, 1345),
        ("124/2018/NĐ-CP", "Điều 1", "131266", 1346, 1413),
    ]),
    ("Q18", "A4", [
        ("91/2015/QH13", "Điều 117", "95942", 71082, 71189),
        ("91/2015/QH13", "Điều 117", "95942", 71190, 71247),
        ("91/2015/QH13", "Điều 117", "95942", 71248, 71352),
        ("91/2015/QH13", "Điều 117", "95942", 71353, 71467),
    ]),
    ("Q19", "A5", [
        ("91/2015/QH13", "Điều 418", "95942", 223812, 223902),
        ("36/2005/QH11", "Điều 301", "26117", 164897, 165131),
    ]),
    ("Q20", "R1", []),
    ("Q21", "R2", []),
    ("Q22", "A1", [
        ("91/2025/QH15", "Điều 2", "179252", 994, 1235),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q23", "A1", [
        ("91/2025/QH15", "Điều 4", "179252", 4546, 4646),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q24", "A1", [
        ("20/2023/QH15", "Điều 10", "165913", 7570, 7907),
        ("20/2023/QH15", "Điều 10", "165913", 7908, 7999),
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
    ]),
    ("Q25", "A1", [
        ("20/2023/QH15", "Điều 11", "165913", 8154, 8467),
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
    ]),
    ("Q26", "A2", [
        ("91/2025/QH15", "Điều 3", "179252", 3382, 3506),
        ("91/2025/QH15", "Điều 3", "179252", 3507, 3727),
        ("91/2025/QH15", "Điều 3", "179252", 3728, 3852),
        ("39/VBHN-VPQH", "Điều 21", "165770", 20328, 20470),
        ("39/VBHN-VPQH", "Điều 21", "165770", 20471, 20661),
        ("39/VBHN-VPQH", "Điều 21", "165770", 20662, 20801),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q27", "A2", [
        ("91/2025/QH15", "Điều 4", "179252", 4488, 4545),
        ("39/VBHN-VPQH", "Điều 22", "165770", 21562, 21724),
        ("39/VBHN-VPQH", "Điều 21", "165770", 20802, 21057),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q28", "A2", [
        ("91/2015/QH13", "Điều 119", "95942", 71729, 71894),
        ("20/2023/QH15", "Điều 10", "165913", 7570, 7907),
        ("20/2023/QH15", "Điều 10", "165913", 7908, 7999),
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
    ]),
    ("Q29", "A2", [
        ("68/2024/NĐ-CP", "Điều 3", "168208", 1464, 1571),
        ("68/2024/NĐ-CP", "Điều 3", "168208", 1572, 1732),
        ("20/2023/QH15", "Điều 23", "165913", 22500, 22633),
        ("20/2023/QH15", "Điều 23", "165913", 22634, 22898),
        ("68/2024/NĐ-CP", "Điều 41", "168208", 49719, 49782),
    ]),
    ("Q30", "A3", [
        ("20/2023/QH15", "Điều 12", "165913", 9489, 9566),
        ("20/2023/QH15", "Điều 12", "165913", 9567, 9712),
        ("20/2023/QH15", "Điều 12", "165913", 9713, 9865),
        ("20/2023/QH15", "Điều 12", "165913", 9866, 10217),
        ("137/2024/NĐ-CP", "Điều 5", "171147", 5307, 5512),
        ("137/2024/NĐ-CP", "Điều 5", "171147", 5513, 5777),
        ("137/2024/NĐ-CP", "Điều 5", "171147", 5908, 6196),
        ("137/2024/NĐ-CP", "Điều 22", "171147", 51181, 51293),
        ("137/2024/NĐ-CP", "Đầu văn bản", "171147", 140, 173),
        ("137/2024/NĐ-CP", "Điều 5", "171147", 6197, 6499),
    ]),
    ("Q31", "A3", [
        ("24/2018/QH14", "Điều 26", "132957", 48145, 48566),
        ("53/2022/NĐ-CP", "Điều 27", "180306", 56919, 57116),
        ("53/2022/NĐ-CP", "Điều 27", "180306", 57117, 57431),
    ]),
    ("Q32", "A3", [
        ("24/2018/QH14", "Điều 43", "132957", 61420, 61482),
        ("116/2025/QH15", "Điều 44", "187039", 84879, 84940),
        ("116/2025/QH15", "Điều 44", "187039", 84941, 85140),
        ("116/2025/QH15", "Điều 45", "187039", 85611, 85938),
    ]),
    ("Q33", "A4", [
        ("20/2023/QH15", "Điều 8", "165913", 6775, 6907),
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
    ]),
    ("Q34", "A4", [
        ("91/2025/QH15", "Điều 21", "179252", 26474, 26786),
        ("91/2025/QH15", "Điều 21", "179252", 27768, 27897),
        ("91/2025/QH15", "Điều 38", "179252", 50760, 51182),
        ("91/2025/QH15", "Điều 38", "179252", 51183, 51499),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q35", "A5", [
        ("20/2023/QH15", "Điều 52", "165913", 53148, 53209),
        ("20/2023/QH15", "Điều 52", "165913", 53210, 53356),
        ("20/2023/QH15", "Điều 53", "165913", 53387, 53766),
    ]),
    ("Q36", "A5", [
        ("91/2025/QH15", "Điều 3", "179252", 3507, 3727),
        ("91/2025/QH15", "Điều 38", "179252", 50697, 50759),
    ]),
    ("Q37", "R1", []),
    ("Q38", "R2", []),
    ("Q39", "R3", []),
    ("Q40", "R4", []),
]


def load_env():
    env = {}
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip("\"'")
    return env


def sb_get(sb_url, sb_key, path):
    req = urllib.request.Request(sb_url + path)
    req.add_header("apikey", sb_key)
    req.add_header("Authorization", "Bearer " + sb_key)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "before"
    env = load_env()
    sb_url = env["SUPABASE_URL"].rstrip("/")
    sb_key = env["SUPABASE_SERVICE_ROLE_KEY"]

    doc_ids = sorted({s[2] for _, _, spans in QUESTIONS for s in spans})
    fulltexts = {}
    provisions_by_doc = {}
    for did in doc_ids:
        ft = sb_get(sb_url, sb_key, f"/rest/v1/vbpl_document_fulltexts?vbpl_id=eq.{urllib.parse.quote(did)}&select=normalized_text")
        fulltexts[did] = ft[0]["normalized_text"] if ft else ""
        # fetch all provisions for this doc
        rows = []
        offset = 0
        while True:
            req = urllib.request.Request(
                sb_url + f"/rest/v1/vbpl_search_provisions?vbpl_id=eq.{urllib.parse.quote(did)}&select=*"
            )
            req.add_header("apikey", sb_key)
            req.add_header("Authorization", "Bearer " + sb_key)
            req.add_header("Range-Unit", "items")
            req.add_header("Range", f"{offset}-{offset+999}")
            with urllib.request.urlopen(req, timeout=30) as r:
                batch = json.loads(r.read().decode("utf-8"))
            rows.extend(batch)
            if len(batch) < 1000:
                break
            offset += 1000
        provisions_by_doc[did] = rows

    total_spans = sum(len(sp) for _, _, sp in QUESTIONS)
    ok_spans = 0
    missing_leaf = 0
    bad_offset = 0
    missing_data = 0

    for qid, qtype, spans in QUESTIONS:
        if not spans:
            print(f"{qid} ({qtype}): 0/0 (TỪ CHỐI)")
            continue
        q_ok = 0
        q_issues = []
        for code, art, did, start, end in spans:
            txt = fulltexts.get(did, "")
            if not txt:
                missing_data += 1
                q_issues.append(f"thiếu_dl:{code}")
                continue
            if start < 0 or end > len(txt) or start >= end:
                bad_offset += 1
                q_issues.append(f"sai_offset:{code} {art}")
                continue
            if art == "Đầu văn bản":
                # Preamble is always reachable via InternalSourceModal offset
                q_ok += 1
                ok_spans += 1
                continue
            # Check article in doc provisions (sorted by start_char)
            arts = sorted(
                [p for p in provisions_by_doc[did] if str(p.get("label", "")).startswith("Điều ")],
                key=lambda p: p.get("start_char", 0),
            )
            art_num = art.replace("Điều ", "").strip()
            idx = next(
                (i for i, p in enumerate(arts) if str(p.get("label", "")).strip() == art or str(p.get("label", "")).startswith(art + " ") or str(p.get("label", "")).startswith(art + ".")),
                -1,
            )
            if idx == -1:
                missing_data += 1
                q_issues.append(f"thiếu_điều:{code} {art}")
            elif mode == "before" and idx >= 10:
                missing_leaf += 1
                q_issues.append(f"thiếu_lá:{code} {art}(#{idx+1}/{len(arts)})")
            else:
                q_ok += 1
                ok_spans += 1
        status = "Đạt" if q_ok == len(spans) else ", ".join(q_issues)
        print(f"{qid} ({qtype}): {q_ok}/{len(spans)} | {status}")

    print(f"TOTAL_SPANS={total_spans} OK={ok_spans} MISSING_LEAF={missing_leaf} BAD_OFFSET={bad_offset} MISSING_DATA={missing_data}")


if __name__ == "__main__":
    main()
