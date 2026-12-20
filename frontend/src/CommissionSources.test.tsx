import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import CommissionSources from './CommissionSources';
import { vnd } from './attendance';

it('groups service commissions and reversals by location on one payslip', () => {
  const service = { service_name: 'Massage', earned_at: '2026-10-14', source_label: 'Trả lẻ', status: 'active' };
  const html = renderToStaticMarkup(<CommissionSources source={{
    attendance: [], staff_name: 'Ngọc',
    commissions: [
      { ...service, id: 1, branch_id: 1, branch_name: 'HCMUNRE', amount: '200000' },
      { ...service, id: 2, branch_id: 2, branch_name: 'BINSPA', amount: '50000' },
      { ...service, id: 3, branch_id: 2, branch_name: 'BINSPA', amount: '30000' },
    ],
    commission_deltas: [{ commission_id: 3, branch_id: 2, branch_name: 'BINSPA', amount: '-30000' }],
  }} />);
  expect(html).toContain('HCMUNRE · ' + vnd(200000));
  expect(html).toContain('BINSPA · ' + vnd(50000));
  expect(html).toContain('Điều chỉnh hoa hồng #3');
});
