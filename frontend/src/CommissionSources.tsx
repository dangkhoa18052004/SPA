import { vnd } from './attendance';
import type { PayrollLine } from './types';

export default function CommissionSources({ source }: { source: PayrollLine['source_snapshot'] }) {
  const groups = new Map<number, { name: string; total: number; items: string[] }>();
  for (const item of [...source.commissions, ...source.commission_deltas]) {
    const key = item.branch_id ?? 0;
    const group = groups.get(key) || { name: item.branch_name || 'Chưa gắn cơ sở', total: 0, items: [] as string[] };
    group.total += Number(item.amount);
    const label = 'service_name' in item ? item.service_name : `Điều chỉnh hoa hồng #${item.commission_id}`;
    group.items.push(`${label} · ${vnd(item.amount)}`);
    groups.set(key, group);
  }
  if (!groups.size) return <>Không có hoa hồng</>;
  return <div>{Array.from(groups, ([key, group]) => <div key={key}>
    <strong>{group.name} · {vnd(group.total)}</strong>
    <div className="muted">{group.items.join(' / ')}</div>
  </div>)}</div>;
}
