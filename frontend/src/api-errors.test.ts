import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, downloadFile } from './api';

const response = (status: number, data: unknown) => ({ ok: status < 400, status, json: async () => data });
let surface: EventTarget;
let values: Map<string, string>;
let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  surface = new EventTarget(); values = new Map([['admin_token', 'original-token']]);
  Object.assign(surface, { setTimeout, clearTimeout, location: { assign: vi.fn() } });
  vi.stubGlobal('window', surface);
  vi.stubGlobal('localStorage', { getItem: (k: string) => values.get(k) ?? null, removeItem: (k: string) => values.delete(k) });
  fetchMock = vi.fn(); vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

describe('authenticated API error handling', () => {
  it('sends a successful action once with the original body', async () => {
    fetchMock.mockResolvedValueOnce(response(200, { saved: true }));
    const body = JSON.stringify({ reason: 'keep this reason', version: 3 });
    expect(await api('/sensitive', { method: 'POST', body })).toEqual({ saved: true });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][1].body).toBe(body);
  });
  it('shows permission errors without another mutation or clearing a valid session', async () => {
    fetchMock.mockResolvedValue(response(403, { code: 'forbidden', message: 'Không có quyền' }));
    await expect(api('/sensitive', { method: 'POST' })).rejects.toMatchObject({ status: 403, code: 'forbidden' });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(values.get('admin_token')).toBe('original-token');
  });
  it('never repeats a request after an unknown network outcome', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(api('/sensitive', { method: 'POST' })).rejects.toMatchObject({ code: 'network_error' });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('reports invalid server responses separately from network failures', async () => {
    fetchMock.mockResolvedValue({ok:true,status:200,json:async()=>{throw new SyntaxError('HTML instead of JSON');}});
    await expect(api('/api/chat/conversations')).rejects.toMatchObject({status:200,code:'invalid_response'});
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('reports a timeout without replaying a request', async () => {
    fetchMock.mockImplementation((_path, options) => new Promise((_resolve,reject) => {
      options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError')));
    }));
    await expect(api('/api/chat/conversations',{},5)).rejects.toMatchObject({code:'request_timeout'});
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('expires the session on an unauthorized request', async () => {
    fetchMock.mockResolvedValue(response(401, {}));
    await expect(api('/sensitive')).rejects.toMatchObject({ code: 'session_expired' });
    expect(values.has('admin_token')).toBe(false);
  });
  it('keeps a wrong current password separate from session expiry', async () => {
    fetchMock.mockResolvedValue(response(401, { message: 'Sai mật khẩu hiện tại' }));
    await expect(api('/api/profile/change-password', { method: 'PUT' })).rejects.toMatchObject({ status: 401 });
    expect(values.get('admin_token')).toBe('original-token');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('rejects a forbidden download without retrying or clearing the session', async () => {
    fetchMock.mockResolvedValue(response(403, { code: 'forbidden' }));
    await expect(downloadFile('/report', 'report.csv')).rejects.toMatchObject({ status: 403 });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(values.get('admin_token')).toBe('original-token');
  });
});
