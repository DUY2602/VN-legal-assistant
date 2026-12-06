import { PROJECT_METRICS } from '../data/dashboardData';
import { Calendar, CheckCircle2, AlertCircle } from 'lucide-react';

export default function ProgressPage() {
  const { evaluation, timeline, outstandingWork, metadataAudit, filterValidation } =
    PROJECT_METRICS;

  return (
    <div className="space-y-6">
      {/* Top Row: Full 20-question RAG Evaluation + Benchmark */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* 11 Evaluation Metrics */}
        <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Kết quả Đánh giá Full RAG ({evaluation.runId})
              </h2>
              <p className="text-xs text-slate-500">
                Mẫu {evaluation.sampleSize} câu hỏi ({evaluation.answerableCount} trả lời, {evaluation.unanswerableCount} từ chối)
              </p>
            </div>
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
              0 lỗi schema
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <tr>
                  <th className="px-5 py-2.5">Chỉ số</th>
                  <th className="px-5 py-2.5">Kết quả</th>
                  <th className="px-5 py-2.5">Mẫu / Diễn giải</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {evaluation.fullMetrics.map((row) => (
                  <tr key={row.metric} className="hover:bg-slate-50/70">
                    <td className="px-5 py-2.5 font-medium text-slate-800">{row.metric}</td>
                    <td className="px-5 py-2.5 font-semibold text-indigo-900 tabular-nums">
                      {row.result}
                    </td>
                    <td className="px-5 py-2.5 text-slate-500 tabular-nums">
                      {row.denominator}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Benchmark & Metadata Audit */}
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="border-b border-slate-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-900">
                So sánh Retrieval / Embedding (6,198 nodes)
              </h2>
              <p className="text-xs text-slate-500">
                Dữ liệu từ ev10_embedding_benchmark.json & Sprint 2 report
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-2.5">Cấu hình</th>
                    <th className="px-4 py-2.5 text-right">R@1</th>
                    <th className="px-4 py-2.5 text-right">R@3</th>
                    <th className="px-4 py-2.5 text-right">MRR</th>
                    <th className="px-4 py-2.5 text-right">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {evaluation.benchmark6198.map((b) => (
                    <tr key={b.mode} className="hover:bg-slate-50/70">
                      <td className="px-4 py-2.5 font-medium text-slate-900">{b.mode}</td>
                      <td className="px-4 py-2.5 text-right font-semibold text-slate-800 tabular-nums">
                        {b.r1}
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-600 tabular-nums">
                        {b.r3}
                      </td>
                      <td className="px-4 py-2.5 text-right font-semibold text-indigo-800 tabular-nums">
                        {b.mrr}
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-600 tabular-nums">
                        {b.latency}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Metadata Audit & Filter Validation */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-semibold text-slate-900">
              Kiểm toán Metadata & Bộ lọc Pháp luật
            </h2>
            <div className="mt-3 space-y-2.5">
              {metadataAudit.map((m) => (
                <div
                  key={m.field}
                  className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                >
                  <div>
                    <p className="font-medium text-slate-800">{m.field}</p>
                    <p className="text-[11px] text-slate-500">{m.detail}</p>
                  </div>
                  <span className="font-bold text-indigo-800 tabular-nums">
                    {m.coverage}
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-center text-xs">
              <div className="rounded-lg bg-emerald-50 p-2">
                <p className="text-[11px] text-emerald-700">Active Target</p>
                <p className="font-bold text-emerald-900 tabular-nums">
                  {filterValidation.targetActive}
                </p>
              </div>
              <div className="rounded-lg bg-slate-100 p-2">
                <p className="text-[11px] text-slate-600">Expired Test</p>
                <p className="font-bold text-slate-900 tabular-nums">
                  {filterValidation.targetExpired}
                </p>
              </div>
              <div className="rounded-lg bg-indigo-50 p-2">
                <p className="text-[11px] text-indigo-700">221 Candidates</p>
                <p className="font-bold text-indigo-900 tabular-nums">
                  {filterValidation.relevant} phù hợp
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Milestones Timeline + 10 Outstanding Work Items */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Timeline */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <Calendar className="h-4 w-4 text-indigo-700" />
            <h2 className="text-sm font-semibold text-slate-900">
              Cột mốc Tiến độ (Milestones)
            </h2>
          </div>
          <div className="mt-4 space-y-4">
            {timeline.map((t) => (
              <div key={t.date} className="flex gap-3">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <div>
                  <p className="text-xs font-semibold text-indigo-900 tabular-nums">
                    {t.date}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-600">{t.event}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 10 Outstanding Work Items */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <AlertCircle className="h-4 w-4 text-amber-600" />
            <h2 className="text-sm font-semibold text-slate-900">
              10 Hạng mục Tồn đọng Cần Triển khai Tiếp
            </h2>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {outstandingWork.map((item) => (
              <div
                key={item.id}
                className="rounded-lg border border-slate-100 bg-slate-50 p-3"
              >
                <p className="text-xs font-semibold text-slate-900">
                  <span className="mr-1.5 text-indigo-700 tabular-nums">
                    #{item.id}
                  </span>
                  {item.title}
                </p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                  {item.detail}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
