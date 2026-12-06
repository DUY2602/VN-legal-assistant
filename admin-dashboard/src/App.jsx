import { useState, useCallback } from 'react';
import { Menu } from 'lucide-react';
import Sidebar from './components/Sidebar';
import OverviewPage from './components/OverviewPage';
import LawsPage from './components/LawsPage';
import PoliciesPage from './components/PoliciesPage';
import ErrorDocsPage from './components/ErrorDocsPage';
import EmployeesPage from './components/EmployeesPage';
import AdminProfileMenu from './components/AdminProfileMenu';
import Toast from './components/Toast';
import {
  INITIAL_LAWS,
  INITIAL_POLICIES,
  INITIAL_EMPLOYEES,
  INITIAL_ERROR_FILES,
} from './data/dashboardData';

const PAGE_META = {
  overview: {
    title: 'Tổng quan Quản trị',
    subtitle: 'Theo dõi tổng số tài liệu, phân loại theo nhóm và tình trạng file lỗi',
  },
  laws: {
    title: 'Quản lý Văn bản Pháp luật',
    subtitle: 'Danh sách 195 văn bản pháp luật — Tìm kiếm, lọc và CRUD',
  },
  policies: {
    title: 'Quản lý Chính sách Nội bộ',
    subtitle: 'Danh sách 50 chính sách công ty — Tìm kiếm, lọc và CRUD',
  },
  errors: {
    title: 'Phân tích Tài liệu Lỗi',
    subtitle: 'Chi tiết nguyên nhân lỗi, quy định vi phạm và hướng dẫn khắc phục',
  },
  employees: {
    title: 'Quản lý Nhân sự',
    subtitle: 'Danh sách nhân sự và phân quyền truy cập (Mock Data CRUD)',
  },
};

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [mobileOpen, setMobileOpen] = useState(false);

  const [laws, setLaws] = useState(INITIAL_LAWS);
  const [policies, setPolicies] = useState(INITIAL_POLICIES);
  const [employees, setEmployees] = useState(INITIAL_EMPLOYEES);
  const [errorFiles, setErrorFiles] = useState(INITIAL_ERROR_FILES);
  const [toast, setToast] = useState(null);

  const unresolvedErrorCount =
    errorFiles.filter((f) => !f.resolved).length +
    laws.filter((l) => l.status !== 'Còn hiệu lực').length +
    policies.filter((p) => p.status !== 'Approved').length;

  const notify = useCallback((message) => {
    setToast({ message });
    setTimeout(() => {
      setToast(null);
    }, 3000);
  }, []);

  const meta = PAGE_META[activeTab];

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        counts={{
          laws: laws.length,
          policies: policies.length,
          errors: unresolvedErrorCount,
          employees: employees.length,
        }}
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

          <AdminProfileMenu onNotify={notify} />
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            {activeTab === 'overview' && (
              <OverviewPage
                laws={laws}
                policies={policies}
                employees={employees}
                onNavigate={setActiveTab}
              />
            )}
            {activeTab === 'laws' && (
              <LawsPage laws={laws} setLaws={setLaws} onNotify={notify} />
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
