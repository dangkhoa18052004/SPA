import { expireSession } from './session';

export class ApiError extends Error {
  constructor(message: string, public status: number, public code: string, public data: Record<string, unknown> = {}) { super(message); }
}

// These endpoints answer 401 for a wrong current password while the session is still valid.
const PASSWORD_CHECKS = new Set(['/api/profile/change-password']);

// Flask-JWT-Extended returns 422 for malformed tokens and signatures from an old key.
// Match its JWT error envelope so ordinary validation failures keep the current session.
function sessionFailure(status: number, result: Record<string, unknown>, path: string): boolean {
  if ((status === 401 || status === 403) && result.code === 'session_expired') return true;
  const jwtFailure = (status === 401 || status === 422) && typeof result?.msg === 'string' &&
    result.success !== false && !result.message && !result.errors &&
    /^(?:Not enough segments|Signature verification failed|Token has expired|Invalid (?:header|payload|crypto|signature|subject)|Subject must be|The specified alg|Algorithm not supported|Only [\w ]+ tokens are allowed|Missing [\w -]+ Header|Bad [\w -]+ header)/i.test(result.msg);
  return jwtFailure || (status === 401 && !PASSWORD_CHECKS.has(path));
}

const pendingReads = new Map<string, Promise<unknown>>();

// Share only simultaneous default GETs. Completed results and mutations are never cached.
export function api<T>(path: string, options: RequestInit = {}, timeoutMs = 20000): Promise<T> {
  if (Object.keys(options).length) {
    if ((options.method || 'GET').toUpperCase() === 'GET') return request<T>(path, options, timeoutMs);
    pendingReads.clear();
    return request<T>(path, options, timeoutMs).finally(() => pendingReads.clear());
  }
  const key = JSON.stringify([path, localStorage.getItem('admin_token'), timeoutMs]);
  const existing = pendingReads.get(key);
  if (existing) return existing as Promise<T>;
  const pending = request<T>(path, options, timeoutMs).finally(() => {
    if (pendingReads.get(key) === pending) pendingReads.delete(key);
  });
  pendingReads.set(key, pending);
  return pending;
}

async function request<T>(path: string, options: RequestInit, timeoutMs: number): Promise<T> {
  const token = localStorage.getItem('admin_token');
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, { ...options, signal: controller.signal,
      headers: { Accept: 'application/json', ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers }, credentials: 'same-origin' });
    // Error pages from a proxy (413, 502…) may not be JSON; the status still tells the outcome.
    const result = await response.json().catch(() => {
      if (response.ok) throw new ApiError('Máy chủ trả về dữ liệu không hợp lệ. Vui lòng tải lại trang.', response.status, 'invalid_response');
      return {};
    });
    if (token && token !== localStorage.getItem('admin_token'))
      throw new ApiError('Phiên đăng nhập đã thay đổi.', 401, 'session_changed');
    if (!response.ok) {
      if (sessionFailure(response.status, result, path)) { expireSession(); throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401, 'session_expired'); }
      throw new ApiError(result.message || result.msg || (response.status === 413 ? 'Tệp quá lớn.' : 'Không thể thực hiện yêu cầu'), response.status, result.code || 'request_failed', result);
    }
    return result as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (controller.signal.aborted) throw new ApiError('Máy chủ phản hồi quá lâu. Vui lòng thử lại.', 0, 'request_timeout');
    throw new ApiError('Không thể kết nối máy chủ. Vui lòng thử lại.', 0, 'network_error');
  } finally { window.clearTimeout(timeout); }
}

export const post = <T>(path: string, data: unknown) => api<T>(path, { method: 'POST', body: JSON.stringify(data) });
export const put = <T>(path: string, data: unknown) => api<T>(path, { method: 'PUT', body: JSON.stringify(data) });
export const patch = <T>(path: string, data: unknown) => api<T>(path, { method: 'PATCH', body: JSON.stringify(data) });
export const del = <T>(path: string) => api<T>(path, { method: 'DELETE' });
export const upload = <T>(path: string, data: FormData) => api<T>(path, { method: 'POST', body: data });

/** Download a file from an authenticated GET. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const token = localStorage.getItem('admin_token');
  const response = await fetch(path, { headers: token ? { Authorization: `Bearer ${token}` } : {}, credentials: 'same-origin' });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    if (sessionFailure(response.status, result, path)) {
      if (token === localStorage.getItem('admin_token')) expireSession();
      throw new ApiError('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 401, 'session_expired');
    }
    throw new ApiError(result.message || result.msg || 'Không thể tải tệp', response.status, result.code || 'download_failed');
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a'); link.href = url; link.download = filename;
  link.click(); URL.revokeObjectURL(url);
}

export const downloadCsv = (periodId: number) => downloadFile(`/api/admin/payroll-periods/${periodId}/export.csv`, `bang-luong-${periodId}.csv`);
