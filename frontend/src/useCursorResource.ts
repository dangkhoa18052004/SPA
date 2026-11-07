import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { useResource } from './components';

type CursorPage = { has_more?: boolean; next_before_id?: number | null };

/** Append bounded server pages; changed filters/reloads invalidate older responses. */
export function useCursorResource<T, K extends string>(path: string, key: K) {
  type Page = CursorPage & Record<K, T[]>;
  const resource = useResource<Page>(path);
  const [extra, setExtra] = useState<{ path: string; source?: Page; rows: T[]; next: number | null; busy: boolean; error: string }>();
  const latest = useRef({ path, data: resource.data });
  latest.current = { path, data: resource.data };
  const pending = useRef<symbol>();
  useEffect(() => () => { pending.current = undefined; }, [path, resource.data]);
  const current = extra?.path === path && extra.source === resource.data ? extra : undefined;
  const next = current ? current.next : resource.data?.next_before_id ?? null;

  async function loadMore() {
    if (!next || pending.current || resource.loading) return;
    const source = resource.data;
    const token = Symbol();
    pending.current = token;
    const previous = current?.rows || [];
    setExtra({ path, source, rows: previous, next, busy: true, error: '' });
    try {
      const page = await api<Page>(`${path}${path.includes('?') ? '&' : '?'}before_id=${next}`);
      if (pending.current !== token || latest.current.path !== path || latest.current.data !== source) return;
      setExtra({ path, source, rows: [...previous, ...page[key]], next: page.next_before_id ?? null, busy: false, error: '' });
    } catch (error) {
      if (pending.current !== token || latest.current.path !== path || latest.current.data !== source) return;
      setExtra({ path, source, rows: previous, next, busy: false, error: (error as Error).message });
    } finally {
      if (pending.current === token) pending.current = undefined;
    }
  }

  return { ...resource, rows: [...(resource.data?.[key] || []), ...(current?.rows || [])],
    hasMore: !!next, moreLoading: current?.busy || false, moreError: current?.error || '', loadMore };
}
