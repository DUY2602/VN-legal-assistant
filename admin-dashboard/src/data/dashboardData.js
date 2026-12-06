import lawsData from './lawsData.json';
import policiesData from './policiesData.json';
import errorFilesData from './errorFilesData.json';

export const SYSTEM_HEALTH = {
  localLegalTxt: 216,
  localPolicyMd: 50,
  missingFullText: 16,
  missingRateLimit: 13,
  missingNoAttachment: 3,
};

export const INITIAL_ERROR_FILES = errorFilesData;

export const INITIAL_LAWS = lawsData;
export const INITIAL_POLICIES = policiesData;

export const INITIAL_EMPLOYEES = [
  { id: 'emp-1', empCode: 'NV-001', name: 'Nguyễn Minh Anh', email: 'minhanh.nguyen@katalon.com', department: 'Legal', role: 'Head of Legal & Compliance', accessLevel: 'Admin', status: 'Active' },
  { id: 'emp-2', empCode: 'NV-002', name: 'Trần Quốc Bảo', email: 'quocbao.tran@katalon.com', department: 'Legal', role: 'Senior Legal Counsel', accessLevel: 'Editor', status: 'Active' },
  { id: 'emp-3', empCode: 'NV-003', name: 'Lê Hoàng Nam', email: 'hoangnam.le@katalon.com', department: 'Engineering', role: 'AI / RAG Engineer', accessLevel: 'Admin', status: 'Active' },
  { id: 'emp-4', empCode: 'NV-004', name: 'Phạm Thảo Vy', email: 'thaovy.pham@katalon.com', department: 'HR', role: 'People Operations Lead', accessLevel: 'Editor', status: 'Active' },
  { id: 'emp-5', empCode: 'NV-005', name: 'Đỗ Tuấn Kiệt', email: 'tuankiet.do@katalon.com', department: 'IT Security', role: 'Security & Privacy Officer', accessLevel: 'Editor', status: 'Active' },
  { id: 'emp-6', empCode: 'NV-006', name: 'Vũ Ngọc Hân', email: 'ngochan.vu@katalon.com', department: 'Compliance', role: 'Compliance Specialist', accessLevel: 'Viewer', status: 'Active' },
  { id: 'emp-7', empCode: 'NV-007', name: 'Hoàng Gia Huy', email: 'giahuy.hoang@katalon.com', department: 'Engineering', role: 'Backend Developer', accessLevel: 'Viewer', status: 'Inactive' },
  { id: 'emp-8', empCode: 'NV-008', name: 'Bùi Thanh Trúc', email: 'thanhtruc.bui@katalon.com', department: 'HR', role: 'Talent Acquisition Partner', accessLevel: 'Viewer', status: 'Active' },
];
