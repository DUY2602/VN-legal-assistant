import { useState, useCallback, useEffect, useRef } from 'react';
import { AlertCircle, Loader2, Info, LogOut, ShieldCheck, Eye } from 'lucide-react';
import TopNavBar from './components/TopNavBar';
import { getSearchConfigForTab, SHARED_DOC_STYLES } from './components/navConfig';
import OverviewPage from './components/OverviewPage';
import LawsPageLive from './components/LawsPageLive';
import PoliciesPage from './components/PoliciesPage';
import ErrorDocsPage from './components/ErrorDocsPage';
import EmployeesPage from './components/EmployeesPage';
import AuthModal from './components/AuthModal';
import Toast from './components/Toast';
import {
  fetchOverview,
  fetchDocuments,
  fetchPolicies,
  fetchEmployees,
  authMe,
  authLogout,
  getSessionToken,
  clearSessionToken,
} from './services/adminApi';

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
  const [authChecking, setAuthChecking] = useState(true);
  const [currentUser, setCurrentUser] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [globalQuery, setGlobalQuery] = useState('');

  const [overview, setOverview] = useState(null);
  const [laws, setLaws] = useState([]);
  const [lawsTotal, setLawsTotal] = useState(0);
  const [policies, setPolicies] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [errorFiles, setErrorFiles] = useState([]);

  const [loading, setLoading] = useState(false);
  const [apiError, setApiError] = useState(null);
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  const isAdmin = currentUser?.systemRole === 'admin';

  const notify = useCallback((message, variant = 'success') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({ message, variant });
    toastTimerRef.current = setTimeout(() => {
      setToast(null);
    }, 3000);
  }, []);

  const clearDashboardState = useCallback(() => {
    setOverview(null);
    setLaws([]);
    setLawsTotal(0);
    setPolicies([]);
    setEmployees([]);
    setErrorFiles([]);
    setApiError(null);
    setActiveTab('overview');
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      await authLogout();
    } catch {
      // ignore if session already expired
    }
    clearSessionToken();
    setCurrentUser(null);
    clearDashboardState();
  }, [clearDashboardState]);

  const loadLiveData = useCallback(async (userObj) => {
    const activeUser = userObj || currentUser;
    if (!activeUser) return;
    setLoading(true);
    setApiError(null);
    try {
      const reqs = [
        fetchOverview(),
        fetchDocuments({ page: 1, page_size: 100 }),
        fetchPolicies({ include_deleted: false }),
      ];
      if (activeUser.systemRole === 'admin') {
        reqs.push(fetchEmployees({ include_inactive: true }));
      }
      const results = await Promise.all(reqs);
      const [ov, docsRes, polRes, empRes] = results;
      setOverview(ov);
      setLaws(docsRes.items || []);
      setLawsTotal(docsRes.total ?? (docsRes.items || []).length);
      setPolicies(polRes.items || []);
      setEmployees(empRes?.items || []);
      setErrorFiles(ov.errorFiles || []);
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        clearSessionToken();
        setCurrentUser(null);
        clearDashboardState();
        return;
      }
      setOverview(null);
      setLaws([]);
      setLawsTotal(0);
      setPolicies([]);
      setEmployees([]);
      setErrorFiles([]);
      setApiError(err.message || 'Không kết nối được tới Admin API (cổng 8000).');
    } finally {
      setLoading(false);
    }
  }, [currentUser, clearDashboardState]);

  useEffect(() => {
    let active = true;
    const boot = async () => {
      if (!getSessionToken()) {
        if (active) setAuthChecking(false);
        return;
      }
      try {
        const res = await authMe();
        if (active && res?.user) {
          setCurrentUser(res.user);
          loadLiveData(res.user);
        }
      } catch {
        clearSessionToken();
        if (active) setCurrentUser(null);
      } finally {
        if (active) setAuthChecking(false);
      }
    };
    boot();
    return () => { active = false; };
  }, []);

  if (authChecking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-700" />
        Đang kiểm tra phiên đăng nhập...
      </div>
    );
  }

  if (!currentUser) {
    return (
      <AuthModal
        onAuthenticated={(u) => {
          setCurrentUser(u);
          loadLiveData(u);
        }}
      />
    );
  }

  const safeTab = !isAdmin && (activeTab === 'employees' || activeTab === 'errors') ? 'overview' : activeTab;
  const meta = PAGE_META[safeTab];
  const searchCfg = getSearchConfigForTab(safeTab);
  const errorCount = overview
    ? (overview.missingFullTextCount || 0) + (overview.expired || 0)
    : 0;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-1.5 text-xs">
        <div className="flex items-center gap-2 text-slate-600">
          {isAdmin ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 font-semibold text-indigo-800">
              <ShieldCheck className="h-3.5 w-3.5" />
              Quản trị viên (Admin)
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 font-semibold text-slate-700">
              <Eye className="h-3.5 w-3.5" />
              Người dùng (Chỉ đọc)
            </span>
          )}
          <span className="font-medium text-slate-800">{currentUser.name}</span>
          <span className="text-slate-400">({currentUser.code})</span>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
        >
          <LogOut className="h-3.5 w-3.5" />
          Đăng xuất
        </button>
      </div>
      <TopNavBar
        activeTab={safeTab}
        onSelectTab={(t) => {
          if (!isAdmin && (t === 'employees' || t === 'errors')) return;
          setActiveTab(t);
        }}
        counts={{
          laws: overview ? overview.total : lawsTotal,
          policies: policies.length,
          errors: isAdmin ? errorCount : 0,
          employees: isAdmin ? employees.length : 0,
        }}
        apiConnected={!apiError && !loading}
        loading={loading}
        onRefresh={() => loadLiveData(currentUser)}
        onNotify={notify}
        onGlobalSearch={(q) => {
          setGlobalQuery(q);
          setActiveTab('laws');
        }}
      />

      <main className="flex-1 p-4 sm:p-6">
        <div className="mx-auto max-w-7xl space-y-4">
          <div>
            <h1 className="text-lg font-bold text-slate-900 sm:text-xl">
              {meta.title}
            </h1>
            <p className="text-xs text-slate-500 sm:text-sm">
              {meta.subtitle}
            </p>
          </div>
          {!searchCfg.connected && searchCfg.notice && (
            <div className={SHARED_DOC_STYLES.noticeBanner}>
              <Info className="h-4 w-4 shrink-0 text-amber-600" />
              <span>{searchCfg.notice}</span>
            </div>
          )}
          {loading && (
            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Đang tải dữ liệu thật từ Supabase...
            </div>
          )}
          {apiError && (
            <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>Không tải được dữ liệu thật: {apiError}</span>
            </div>
          )}
          {safeTab === 'overview' && (
            <OverviewPage
              overview={overview}
              laws={laws}
              policies={policies}
              employees={isAdmin ? employees : []}
              errorFiles={isAdmin ? errorFiles : []}
              onNavigate={(t) => {
                if (!isAdmin && (t === 'employees' || t === 'errors')) return;
                setActiveTab(t);
              }}
            />
          )}
          {safeTab === 'laws' && (
            <LawsPageLive
              initialQuery={globalQuery}
              typeOptions={overview?.byType ? Object.keys(overview.byType) : []}
              readOnly={!isAdmin}
              onNotify={notify}
            />
          )}
          {safeTab === 'policies' && (
            <PoliciesPage
              policies={policies}
              setPolicies={setPolicies}
              readOnly={!isAdmin}
              onNotify={notify}
            />
          )}
          {isAdmin && safeTab === 'errors' && (
            <ErrorDocsPage
              errorFiles={errorFiles}
              setErrorFiles={setErrorFiles}
              laws={laws}
              policies={policies}
              onNotify={notify}
            />
          )}
          {isAdmin && safeTab === 'employees' && (
            <EmployeesPage
              employees={employees}
              setEmployees={setEmployees}
              onNotify={notify}
            />
          )}
        </div>
      </main>

      <Toast toast={toast} onClose={() => setToast(null)} />
    </div>
  );
}
