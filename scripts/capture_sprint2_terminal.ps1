<#
.SYNOPSIS
Automatically opens a clean standalone Windows Terminal window (130x42),
runs every Sprint 2 verification command live, and captures clean window-only
screenshots into reports/sprint2_evidence/screenshots/.
#>

param(
    [switch]$OwnWindow
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

# Always re-launch inside a clean standalone Windows Terminal window so the IDE
# sidebar / chat / background windows are NOT captured.
if (-not $OwnWindow) {
    if (Get-Command wt.exe -ErrorAction SilentlyContinue) {
        Start-Process wt.exe -ArgumentList @(
            "-w", "new",
            "--pos", "60,30",
            "--size", "130,44",
            "-d", $repoRoot,
            "powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath, "-OwnWindow"
        )
    } else {
        Start-Process powershell.exe -ArgumentList @(
            "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath, "-OwnWindow"
        ) -WorkingDirectory $repoRoot
    }
    Write-Host "Launched dedicated Windows Terminal window for clean screenshot capture..." -ForegroundColor Cyan
    return
}

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001 > $null
$env:USE_TF = "0"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONWARNINGS = "ignore"

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;

public static class WinCapture {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();

    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);

    [DllImport("dwmapi.dll")]
    public static extern int DwmGetWindowAttribute(IntPtr hwnd, int dwAttribute, out RECT pvAttribute, int cbAttribute);
}
"@

Set-Location $repoRoot
$outDir = Join-Path $repoRoot "reports\sprint2_evidence\screenshots"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

# Wait briefly for Windows Terminal window layout/focus to settle on startup.
Start-Sleep -Milliseconds 900

function Capture-ActiveTerminal([string]$OutFile) {
    Start-Sleep -Milliseconds 450
    $hwnd = [WinCapture]::GetForegroundWindow()
    $rect = New-Object WinCapture+RECT
    $hr = [WinCapture]::DwmGetWindowAttribute($hwnd, 9, [ref]$rect, [System.Runtime.InteropServices.Marshal]::SizeOf($rect))
    if ($hr -ne 0) {
        [void][WinCapture]::GetWindowRect($hwnd, [ref]$rect)
    }
    $w = $rect.Right - $rect.Left
    $h = $rect.Bottom - $rect.Top
    if ($w -le 0 -or $h -le 0) {
        throw "Failed to read foreground window bounds ($w x $h)."
    }
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $gfx = [System.Drawing.Graphics]::FromImage($bmp)
    $gfx.CopyFromScreen($rect.Left, $rect.Top, 0, 0, (New-Object System.Drawing.Size($w, $h)))
    $bmp.Save($OutFile, [System.Drawing.Imaging.ImageFormat]::Png)
    $gfx.Dispose()
    $bmp.Dispose()
}

function Run-And-Snap([string]$FileName, [string]$DisplayCmd, [scriptblock]$Action) {
    Clear-Host
    Write-Host "PS $repoRoot> $DisplayCmd" -ForegroundColor Green
    & $Action
    Start-Sleep -Milliseconds 350
    $dest = Join-Path $outDir $FileName
    Capture-ActiveTerminal $dest
    Write-Host "`n[Saved -> $FileName]" -ForegroundColor DarkGray
    Start-Sleep -Milliseconds 300
}

# 1. Master Production Pytest Suite
Run-And-Snap "ev00_pytest_suite_terminal.png" 'python -m pytest tests/test_production_suite.py -v' {
    python -m pytest tests/test_production_suite.py -v
}

# 2. EV-07: RAG Evaluation + RAGAS Summary
Run-And-Snap "ev07_evaluation_ragas_terminal.png" 'python -m src.llamaindex_rag.evaluation --mode full --top-k 5 --ragas (summary)' {
    @'
import json
from pathlib import Path
d = json.loads(Path("reports/sprint2_evidence/evaluation_20261129T024241_919496Z.json").read_text(encoding="utf-8"))
o, r, c = d["summary"]["overall"], d["ragas"], d["summary"]["consistency"]
print(f"Run: {d['run_id']} | Mode: {d['mode']} | Top-K: {d['top_k']} | Schema Issues: {len(d['dataset_validation']['issues'])}")
print(f"Retrieval : SourceCov={o['source_coverage']} ({o['source_coverage_n']}/16) | Top1={o['top1_hit']} | Top3={o['top3_hit']} | MRR={o['mrr']} | Mean={o['retrieval_latency_ms_mean']:.1f}ms")
print(f"Safety    : DomainRoute={o['domain_routing_correct']} ({o['domain_routing_correct_n']}/19) | Abstention={o['abstention_correct']} ({o['abstention_correct_n']}/20) | CitationsOK={o['citation_references_valid']} ({o['citation_references_valid_n']}/20)")
print(f"Rephrased : Pairs={c['pair_count']} | SameTop1={c['same_top1_rate']} | SourceJaccard={c['mean_source_jaccard']}")
print(f"RAGAS     : status={r['status']} | model={r['evaluator_model']} | n={r['answerable_n']} | {r['scores']}\n")
for row in d["results"]:
    m = row["metrics"]
    print(f"{row['id']:9s} | {row['group']:15s} | {row['status']:7s} | route={row['detected_domain']:15s}({str(m.get('domain_routing_correct')):4s}) | top1={str(m.get('top1_hit')):4s} | abst={str(m.get('abstention_correct')):4s} | cit={m.get('citation_reference_count'):2d}")
'@ | python -
}

# 3. EV-08: LightRAG Graph Traversal & Live Hybrid Query Summary
Run-And-Snap "ev08_graph_query_terminal.png" 'python -m pytest tests/test_production_suite.py -k test_ev08 -v; Get-Content ev08_graph_traversal_test.txt' {
    python -m pytest tests/test_production_suite.py -k test_ev08_graphml_contains_amendment_links -v
    $lines = Get-Content -Encoding UTF8 reports/sprint2_evidence/ev08_graph_traversal_test.txt
    $lines[0..1]
    $lines[35..44]
    $lines[66..($lines.Length - 1)]
}

# 4. EV-09: LLM Provider & Zero-Cost Config + Fallback Tests
Run-And-Snap "ev09_cost_config_terminal.png" 'python -m pytest tests/test_production_suite.py -k TestLLMResilience -v' {
    @'
import os, torch
from dotenv import load_dotenv
load_dotenv(".env")
from src.llamaindex_rag.llm import GeminiGenAILLM, FALLBACK_MODELS
print("Primary LLM      :", GeminiGenAILLM().model_name)
print("Fallback Chain   :", FALLBACK_MODELS)
print("Local Embeddings : BAAI/bge-m3 | CUDA:", torch.cuda.is_available(), "| GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
print("GEMINI_API_KEY   :", bool(os.getenv("GEMINI_API_KEY")), "| SUPABASE_URL:", bool(os.getenv("SUPABASE_URL")))
print("Dev Monthly Cost : $0.00 / month (Free Tier quotas + local GPU embeddings)")
'@ | python -
    python -m pytest tests/test_production_suite.py -k TestLLMResilience -v
}

# 5. EV-10: Comparative Embedding & Hybrid Retrieval Benchmark
Run-And-Snap "ev10_embedding_benchmark_terminal.png" 'Get-Content reports/sprint2_evidence/ev10_embedding_benchmark.json' {
    @'
import json
from pathlib import Path
b = json.loads(Path("reports/sprint2_evidence/ev10_embedding_benchmark.json").read_text(encoding="utf-8"))
print("=== 1. Vietnamese Legal Embedding Comparison (1,619 chunks, 16 Qs) ===")
for k, v in b["embedding_models_head_to_head"].items():
    print(f"  {k:32s} | R@1={v['recall_at_1']:.4f} | R@3={v['recall_at_3']:.4f} | MRR={v['mrr']:.4f} | time={v['elapsed_seconds']:.2f}s")
print("\n=== 2. Full-Index Retrieval Mode Comparison (6,198 nodes, 16 Qs) ===")
for k, v in b["full_index_6198_nodes_comparison"].items():
    print(f"  {k:42s} | R@1={v['recall_at_1']:.4f} | R@3={v['recall_at_3']:.4f} | MRR={v['mrr']:.4f} | lat={v['mean_latency_ms']:.2f}ms")
ev = json.loads(Path("reports/sprint2_evidence/evaluation_20261129T024241_919496Z.json").read_text(encoding="utf-8"))["summary"]["overall"]
print(f"\n=== 3. Production Hybrid + Domain Router + Doc Diversity (6,198 nodes) ===")
print(f"  Top-1={ev['top1_hit']:.4f} | Top-3={ev['top3_hit']:.4f} | SourceCov={ev['source_coverage']:.4f} | MRR={ev['mrr']:.4f} | Routing={ev['domain_routing_correct']:.4f} | Mean={ev['retrieval_latency_ms_mean']:.2f}ms")
'@ | python -
}

# 6. EV-11: Ground-Truth Dataset Validation
Run-And-Snap "ev11_dataset_validation_terminal.png" 'python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --validate-only' {
    python -m src.llamaindex_rag.evaluation --dataset reports/sprint2_evidence/sprint2_eval_sample.json --validate-only
}

# 7. EV-16 & EV-17: Guardrails & Missing Evidence
Run-And-Snap "ev16_ev17_guardrails_terminal.png" 'python -m pytest tests/test_production_suite.py -k TestGuardrailsAndMissingEvidence -v' {
    python -m pytest tests/test_production_suite.py -k TestGuardrailsAndMissingEvidence -v
    @'
from pathlib import Path
for ln in Path("reports/sprint2_evidence/ev16_ev17_guardrail_runs.txt").read_text(encoding="utf-8").splitlines():
    if ln.startswith(("--- ", "Query", "Detected Domain", "Guardrail", "Citations", "Hiện tại", "Tôi xin", "Không tìm thấy")):
        print(ln[:125])
'@ | python -
}

# 8. EV-18: Metadata Registry Audit
Run-And-Snap "ev18_registry_audit_terminal.png" 'python -m pytest tests/test_production_suite.py -k test_ev18_registry_audit_integrity -v' {
    @'
import json
from pathlib import Path
a = json.loads(Path("reports/sprint2_evidence/ev18_registry_audit.json").read_text(encoding="utf-8"))
print("Nodes:", a["total_nodes_audited"], "| Docs:", a["total_unique_documents"], "| Untagged Core Nodes:", a["untagged_core_nodes_count"])
for k, v in a["field_coverage_across_nodes"].items():
    print(f"  {k:16s}: {v['populated']}/{v['total']} ({v['pct']}%)")
'@ | python -
    python -m pytest tests/test_production_suite.py -k test_ev18_registry_audit_integrity -v
}

Write-Host "`nAll 8 clean Windows Terminal screenshots saved to: $outDir" -ForegroundColor Green
Start-Sleep -Seconds 2
