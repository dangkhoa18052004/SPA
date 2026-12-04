import { Select, Tag } from 'antd';
import type { Me } from './types';
import './branch-select.css';

export function BranchFilter({ me, value, onChange, unassigned = true }: { me: Me; value: string; onChange: (value: string) => void; unassigned?: boolean }) {
  if (me.user.role !== 'admin') return null;
  const branches = me.branches.filter(b => b.active && (me.user.role !== 'manager' || me.managed_branch_ids.includes(b.id)));
  return <Select className="branch-filter" classNames={{ popup: { root: 'branch-filter-dropdown' } }} popupMatchSelectWidth={false} aria-label="Lọc theo cơ sở" showSearch optionFilterProp="label" value={value} onChange={onChange}
    options={[{value: '', label: me.user.role === 'admin' ? 'Tất cả cơ sở' : 'Các cơ sở được cấp quyền'},
      ...branches.map(b => ({value: String(b.id), label: b.name})),
      ...(unassigned && me.user.role === 'admin' ? [{value: 'unassigned', label: 'Chưa gắn cơ sở'}] : [])]} />;
}

export function BranchLabel({ name }: { name?: string | null }) {
  const label = name || 'Chưa gắn cơ sở';
  return <Tag className="branch-label" title={label} color={name && name !== 'Chưa gắn cơ sở' ? 'cyan' : 'default'}>{label}</Tag>;
}
