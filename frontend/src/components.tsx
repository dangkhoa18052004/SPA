import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert, Button, Empty, Form, Input, Pagination, Skeleton, Tag } from 'antd';
import { api } from './api';
import { statusLabel } from './attendance';
import type { Page } from './types';

export function useResource<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision(n => n + 1), []);
  useEffect(() => {
    let active = true;
    if (!path) { setLoading(false); setError(''); return; }  // '' = nothing to load yet
    setLoading(true); setError('');
    api<T>(path).then(value => { if (active) setData(value); })
      .catch(error => { if (active) setError(error.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [path, revision]);
  // Background refresh for live views: keeps the current data on screen (no skeleton), ignores
  // transient errors, and only replaces data when the response actually changed.
  const latest = useRef({ path, data });
  latest.current = { path, data };
  const refresh = useCallback(async (): Promise<T | undefined> => {
    const requested = latest.current.path;
    if (!requested) return undefined;
    try {
      const value = await api<T>(requested);
      if (latest.current.path !== requested) return undefined;  // filters changed mid-flight
      if (JSON.stringify(value) !== JSON.stringify(latest.current.data)) setData(value);
      return value;
    } catch { return undefined; }
  }, []);
  return { data, error, loading, reload, refresh };
}

export function ResourceState({ loading, error, reload, empty, emptyText = 'Không có kết quả trong phạm vi đang xem' }: {
  loading: boolean; error: string; reload: () => void; empty?: boolean; emptyText?: string }) {
  if (loading) return <Skeleton active paragraph={{ rows: 3 }} />;
  if (error) return <Alert type="error" showIcon message={error} action={<Button onClick={reload}>Thử lại</Button>} />;
  if (empty) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={emptyText} />;
  return null;
}

export function Status({ value }: { value: string }) {
  const colors: Record<string, string> = { OPEN: 'blue', SUBMITTED: 'gold', APPROVED: 'green', LOCKED: 'green', REJECTED: 'red', PENDING: 'gold' };
  return <Tag color={colors[value]}>{statusLabel[value] || value}</Tag>;
}

export function Pager({ data, setPage }: { data?: Page<unknown>; setPage: (n: number) => void }) {
  return data && data.total > data.per_page ? <Pagination className="pager" current={data.page} total={data.total}
    pageSize={data.per_page} showSizeChanger={false} onChange={setPage} /> : null;
}

export function Reason() {
  return <Form.Item label="Lý do / ghi chú đối soát" name="reason" rules={[{ required: true, min: 3, max: 2000, message: 'Nhập lý do ít nhất 3 ký tự' }]}>
    <Input.TextArea rows={3} maxLength={2000} /></Form.Item>;
}

export const localInput = (value: string) => {
  const date = new Date(Date.parse(value) + 7 * 60 * 60 * 1000);
  return date.toISOString().slice(0, 16);
};
export const inputUtc = (value: string) => new Date(`${value}:00+07:00`).toISOString();

/** Read-only health advice the spa wrote for the booked services; nothing when none has advice. */
export function HealthAdvice({ items, className }: { items: { name: string; advice?: string | null }[]; className?: string }) {
  const listed = items.filter(item => item.advice?.trim());
  if (!listed.length) return null;
  return <Alert className={className} type="warning" showIcon message="Lời khuyên sức khỏe" description={
    <div className="health-advice-list">{listed.map(item => <p key={item.name}><strong>{item.name}:</strong> {item.advice}</p>)}</div>} />;
}
