import { useState, useCallback, useEffect, useRef } from 'react';
import { Menu, AlertCircle, Loader2, RefreshCw } from 'lucide-react';
import Sidebar from './components/Sidebar';
import OverviewPage from './components/OverviewPage';
import LawsPageLive from './components/LawsPageLive';
import PoliciesPage from './components/PoliciesPage';
import ErrorDocsPage from './components/ErrorDocsPage';
import EmployeesPage from './components/EmployeesPage';
import AdminProfileMenu from './components/AdminProfileMenu';
import Toast from './components/Toast';
import { fetchOverview, fetchDocuments } from './services/adminApi';
import { INITIAL_POLICIES, INITIAL_EMPLOYEES } from './data/dashboardData';

const PAGE_META = {
  overview: {
    title: 'Tổng quan Quản trị',
    subtitle: 'Số liệu trực tiếp từ Supabase qua Admin API',
  },
  laws: {
    title: 'Quản lý Văn bản Pháp luật',
    subtitle: 'Danh sách văn bản pháp luật từ Supabase — Tìm kiếm, lọc và quản lý',
  },
  policies: {
    title: 'Quản lý Chính sách Nội bộ',
    subtitle: 'Danh sách chính sách công ty — Tìm kiếm, lọc và quản lý',
  },
  errors: {
    title: 'Phân tích Tài liệu Lỗi',
    subtitle: 'Danh sách văn bản thiếu toàn văn hoặc cần rà soát hiệu lực',
  },
  employees: {
    title: 'Quản lý Nhân sự',
    subtitle: 'Danh sách nhân sự và phân quyền truy cập',
  },
};

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [mobileOpen, setMobileOpen] = useState(false);

  const [overview, setOverview] = useState(null);
  const [laws, setLaws] = useState([]);
  const [lawsTotal, setLawsTotal] = useState(0);
  const [policies, setPolicies] = useState(INITIAL_POLICIES);
  const [employees, setEmployees] = useState(INITIAL_EMPLOYEES);
  const [errorFiles, setErrorFiles] = useState([]);

  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState(null);
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  const notify = useCallback((message, variant = 'success') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({ message, variant });
    toastTimerRef.current = setTimeout(() => {
      setToast(null);
    }, 3000);
  }, []);

  const loadLiveData = useCallback(async () => {
    setLoading(true);
    setApiError(null);
    try {
      const [ov, docsRes] = await Promise.all([
        fetchOverview(),
        fetchDocuments({ page: 1, page_size: 100 }),
      ]);
      setOverview(ov);
      setLaws(docsRes.items || []);
      setLawsTotal(docsRes.total ?? (docsRes.items || []).length);
      setErrorFiles(ov.errorFiles || []);
    } catch (err) {
      setOverview(null);
      setLaws([]);
      setLawsTotal(0);
      setErrorFiles([]);
      setApiError(err.message || 'Không kết nối được tới Admin API (cổng 8000).');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadLiveData();
  }, [loadLiveData]);

  const meta = PAGE_META[activeTab];
  const errorCount = overview
    ? (overview.missingFullTextCount || 0) + (overview.expired || 0)
    : 0;

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        counts={{
          laws: overview ? overview.total : lawsTotal,
          policies: policies.length,
          errors: errorCount,
          employees: employees.length,
        }}
        apiConnected={!apiError && !loading}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
              aria-label="Mở menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-base font-bold text-slate-900 sm:text-lg">
                {meta.title}
              </h1>
              <p className="hidden text-xs text-slate-500 sm:block">
                {meta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadLiveData}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Làm mới
            </button>
            <AdminProfileMenu onNotify={notify} />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            {loading && (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                Đang tải dữ liệu thật từ Supabase...
              </div>
            )}
            {apiError && (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                <span>Không tải được dữ liệu thật: {apiError}</span>
              </div>
            )}
            {activeTab === 'overview' && (
              <OverviewPage
                overview={overview}
                laws={laws}
                policies={policies}
                employees={employees}
                errorFiles={errorFiles}
                onNavigate={setActiveTab}
              />
            )}
            {activeTab === 'laws' && (
              <LawsPageLive
                typeOptions={overview?.byType ? Object.keys(overview.byType) : []}
                onNotify={notify}
              />
            )}
            {activeTab === 'policies' && (
              <PoliciesPage
                policies={policies}
                setPolicies={setPolicies}
                onNotify={notify}
              />
            )}
            {activeTab === 'errors' && (
              <ErrorDocsPage
                errorFiles={errorFiles}
                setErrorFiles={setErrorFiles}
                laws={laws}
                policies={policies}
                onNotify={notify}
              />
            )}
            {activeTab === 'employees' && (
              <EmployeesPage
                employees={employees}
                setEmployees={setEmployees}
                onNotify={notify}
              />
            )}
          </div>
        </main>
      </div>

      <Toast toast={toast} onClose={() => setToast(null)} />
    </div>
  );
}
