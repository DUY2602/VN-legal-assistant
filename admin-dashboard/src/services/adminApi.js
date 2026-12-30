/**
 * Admin Dashboard API service wrapping FastAPI /api/admin/* endpoints.
 * No Supabase or Neo4j secrets ever live in the frontend.
 */

const DEFAULT_TIMEOUT_MS = 15000
const SESSION_STORAGE_KEY = 'vn_legal_session_token'
const GET_CACHE_TTL_MS = 30000
const _getCache = new Map()

export function invalidateApiCache() {
  _getCache.clear()
}

export function getSessionToken() {
  return typeof sessionStorage !== 'undefined' ? (sessionStorage.getItem(SESSION_STORAGE_KEY) || '') : ''
}

export function setSessionToken(token) {
  _getCache.clear()
  if (typeof sessionStorage !== 'undefined') {
    sessionStorage.removeItem('admin_api_token')
    if (token) sessionStorage.setItem(SESSION_STORAGE_KEY, token)
    else sessionStorage.removeItem(SESSION_STORAGE_KEY)
  }
  if (typeof localStorage !== 'undefined') {
    localStorage.removeItem('admin_api_token')
  }
}

export function clearSessionToken() {
  setSessionToken('')
}

async function apiFetch(path, { method = 'GET', body, timeoutMs = DEFAULT_TIMEOUT_MS, signal, skipCache = false } = {}) {
  const isGet = method === 'GET'
  if (isGet && !skipCache) {
    const hit = _getCache.get(path)
    if (hit && Date.now() - hit.ts < GET_CACHE_TTL_MS) {
      return hit.data
    }
  }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  if (signal) {
    signal.addEventListener('abort', () => controller.abort(), { once: true })
  }
  const sessionToken = getSessionToken()
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  if (sessionToken) headers['Authorization'] = `Bearer ${sessionToken}`
  try {
    const res = await fetch(path, {
      method,
      headers: Object.keys(headers).length ? headers : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      const err = new Error(data.detail || `API error ${res.status}`)
      err.status = res.status
      throw err
    }
    if (isGet) {
      _getCache.set(path, { ts: Date.now(), data })
    } else {
      _getCache.clear()
    }
    return data
  } finally {
    clearTimeout(timer)
  }
}

// Auth endpoints (Phần 3A)
export function authRegister(payload, opts) {
  return apiFetch('/api/auth/register', { ...opts, method: 'POST', body: payload })
}

export function authLogin(payload, opts) {
  return apiFetch('/api/auth/login', { ...opts, method: 'POST', body: payload })
}

export function authLogout(opts) {
  return apiFetch('/api/auth/logout', { ...opts, method: 'POST' })
}

export function authMe(opts) {
  return apiFetch('/api/auth/me', opts)
}

export function authForgotPassword(payload, opts) {
  return apiFetch('/api/auth/forgot-password', { ...opts, method: 'POST', body: payload })
}

export function authVerifyResetCode(payload, opts) {
  return apiFetch('/api/auth/verify-reset-code', { ...opts, method: 'POST', body: payload })
}

export function authResetPassword(payload, opts) {
  return apiFetch('/api/auth/reset-password', { ...opts, method: 'POST', body: payload })
}

export function fetchOverview(opts) {
  return apiFetch('/api/admin/overview', opts)
}

export function fetchRecentChanges(limit = 20, opts) {
  return apiFetch(`/api/admin/recent-changes?limit=${encodeURIComponent(limit)}`, opts)
}

export function suggestDocuments(q, limit = 6, opts) {
  const params = new URLSearchParams({ q: q || '', limit: String(limit) })
  return apiFetch(`/api/admin/documents/suggest?${params}`, opts)
}

export function fetchDocuments({ q = '', type = '', status = '', agency = '', include_deleted = false, has_relations = false, page = 1, page_size = 25 } = {}, opts) {
  const params = new URLSearchParams({
    q,
    type,
    status,
    agency,
    include_deleted: String(Boolean(include_deleted)),
    has_relations: String(Boolean(has_relations)),
    page: String(page),
    page_size: String(page_size),
  })
  return apiFetch(`/api/admin/documents?${params}`, opts)
}

export function fetchDocument(id, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}`, opts)
}

export function fetchDocumentGraph(id, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}/graph`, opts)
}

export function createDocument(payload, opts) {
  return apiFetch('/api/admin/documents', { ...opts, method: 'POST', body: payload })
}

export function updateDocument(id, payload, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}`, { ...opts, method: 'PATCH', body: payload })
}

export function deleteDocument(id, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}`, { ...opts, method: 'DELETE' })
}

export function restoreDocument(id, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}/restore`, { ...opts, method: 'POST' })
}

export function updateDocumentContent(id, payload, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}/content`, { ...opts, method: 'PUT', body: payload })
}

export function fetchDocumentVersions(id, opts) {
  return apiFetch(`/api/admin/documents/${encodeURIComponent(id)}/versions`, opts)
}

export function fetchPolicies({ q = '', category = '', status = '', include_deleted = false } = {}, opts) {
  const params = new URLSearchParams({
    q,
    category,
    status,
    include_deleted: String(Boolean(include_deleted)),
  })
  return apiFetch(`/api/admin/policies?${params}`, opts)
}

export function fetchPolicy(id, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}`, opts)
}

export function createPolicy(payload, opts) {
  return apiFetch('/api/admin/policies', { ...opts, method: 'POST', body: payload })
}

export function updatePolicy(id, payload, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}`, { ...opts, method: 'PATCH', body: payload })
}

export function deletePolicy(id, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}`, { ...opts, method: 'DELETE' })
}

export function restorePolicy(id, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}/restore`, { ...opts, method: 'POST' })
}

export function fetchPolicyVersions(id, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}/versions`, opts)
}

export function restorePolicyVersion(id, versionId, opts) {
  return apiFetch(`/api/admin/policies/${encodeURIComponent(id)}/versions/${encodeURIComponent(versionId)}/restore`, { ...opts, method: 'POST' })
}

export function fetchEmployees({ q = '', department = '', role = '', include_inactive = true } = {}, opts) {
  const params = new URLSearchParams({
    q,
    department,
    role,
    include_inactive: String(Boolean(include_inactive)),
  })
  return apiFetch(`/api/admin/employees?${params}`, opts)
}

export function createEmployee(payload, opts) {
  return apiFetch('/api/admin/employees', { ...opts, method: 'POST', body: payload })
}

export function updateEmployee(id, payload, opts) {
  return apiFetch(`/api/admin/employees/${encodeURIComponent(id)}`, { ...opts, method: 'PATCH', body: payload })
}

export function deactivateEmployee(id, opts) {
  return apiFetch(`/api/admin/employees/${encodeURIComponent(id)}`, { ...opts, method: 'DELETE' })
}

export function updateEmployeePermissions(id, payload, opts) {
  return apiFetch(`/api/admin/employees/${encodeURIComponent(id)}/permissions`, {
    ...opts,
    method: 'PUT',
    body: payload,
  })
}

export function fetchRoleAudit(targetEmployeeId, opts) {
  const qs = targetEmployeeId ? `?target_employee_id=${encodeURIComponent(targetEmployeeId)}` : ''
  return apiFetch(`/api/admin/role-audit${qs}`, opts)
}
