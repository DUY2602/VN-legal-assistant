export function CardListSkeleton({ rows = 5 }) {
  return (
    <div className="space-y-2.5" aria-busy="true" aria-label="Đang tải danh sách">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center gap-2">
            <div className="skeleton h-4 w-28" />
            <div className="skeleton h-4 w-16 rounded-full" />
            <div className="skeleton h-4 w-24 rounded-full" />
          </div>
          <div className="skeleton mt-2.5 h-3.5 w-3/4" />
          <div className="skeleton mt-2 h-3 w-1/3" />
        </div>
      ))}
    </div>
  );
}

export function OverviewSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Đang tải tổng quan">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="skeleton h-3 w-24" />
            <div className="skeleton mt-3 h-7 w-16" />
            <div className="skeleton mt-2 h-3 w-32" />
          </div>
        ))}
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="skeleton h-4 w-40" />
        <div className="skeleton mt-4 h-44 w-full" />
      </div>
    </div>
  );
}

export function TableSkeleton({ rows = 5, cols = 5 }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4" aria-busy="true" aria-label="Đang tải bảng">
      <div className="space-y-3">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="grid gap-3" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
            {Array.from({ length: cols }).map((_, c) => (
              <div key={c} className="skeleton h-4 w-full" />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function TextSkeleton({ lines = 8 }) {
  return (
    <div className="space-y-2.5 py-2" aria-busy="true" aria-label="Đang tải nội dung">
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className="skeleton h-3.5"
          style={{ width: i % 3 === 2 ? '65%' : i % 2 === 0 ? '96%' : '88%' }}
        />
      ))}
    </div>
  );
}
