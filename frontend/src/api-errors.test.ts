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
  it('shares simultaneous reads and releases the result after completion', async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
    const first = api('/appointments'), second = api('/appointments');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    finish(response(200, { total: 2 }));
    expect(await Promise.all([first, second])).toEqual([{ total: 2 }, { total: 2 }]);
    fetchMock.mockResolvedValueOnce(response(200, { total: 3 }));
    expect(await api('/appointments')).toEqual({ total: 3 });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
  it('never shares reads across authenticated accounts', async () => {
    let finish!: (value: unknown) => void;
    fetchMock.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
    const old = api('/me');
    const oldOutcome = expect(old).rejects.toMatchObject({ code: 'session_changed' });
    values.set('admin_token', 'another-token');
    fetchMock.mockResolvedValueOnce(response(200, { name: 'another account' }));
    expect(await api('/me')).toEqual({ name: 'another account' });
    finish(response(200, { name: 'old account' }));
    await oldOutcome;
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
  it('does not reuse a pre-mutation read or let it clear a newer read', async () => {
    let oldFinish!: (value: unknown) => void, newFinish!: (value: unknown) => void;
    fetchMock.mockReturnValueOnce(new Promise(resolve => { oldFinish = resolve; }));
    const old = api('/invoices');
    fetchMock.mockResolvedValueOnce(response(200, { saved: true }));
    await api('/invoices/1', { method: 'POST', body: '{}' });
    fetchMock.mockReturnValueOnce(new Promise(resolve => { newFinish = resolve; }));
    const fresh = api('/invoices');
    oldFinish(response(200, { total: 1 })); await old;
    const sameFresh = api('/invoices');
    expect(fetchMock).toHaveBeenCalledTimes(3);
    newFinish(response(200, { total: 2 }));
    expect(await Promise.all([fresh, sameFresh])).toEqual([{ total: 2 }, { total: 2 }]);
  });
  it('does not share custom reads or parallel mutations', async () => {
    fetchMock.mockResolvedValue(response(200, { ok: true }));
    await Promise.all([api('/list', { cache: 'no-store' }), api('/list', { cache: 'no-store' }),
      api('/write', { method: 'POST' }), api('/write', { method: 'POST' })]);
    expect(fetchMock).toHaveBeenCalledTimes(4);
  });
  it('releases failed reads so a user can retry', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'));
    await expect(api('/retryable-list')).rejects.toMatchObject({ code: 'network_error' });
    fetchMock.mockResolvedValueOnce(response(200, { total: 1 }));
    expect(await api('/retryable-list')).toEqual({ total: 1 });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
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
