import DateInput from './DateInput';
import CommissionSources from './CommissionSources';
import { BranchFilter, BranchLabel } from './BranchSelect';
import { useState } from 'react';
import { Alert, App, Button, Card, Descriptions, Drawer, Form, Input, InputNumber, Modal, Select, Space, Table, Tag } from 'antd';
import { api, post, downloadCsv } from './api';
import { useResource, ResourceState, Pager, Reason } from './components';
import { dateLabel, vnd } from './attendance';
import type { Me, Page, PayrollLine, Period } from './types';

type Detail = Period & { lines: PayrollLine[]; warnings: unknown[]; branch_commissions?: { name: string; amount: string }[] };
export default function MonthlyPayroll({ me }: { me: Me }) {
  const { message } = App.useApp();
  const branches = me.branches.filter(b => me.managed_branch_ids.includes(b.id));
  const [branch, setBranch] = useState<number | undefined>(branches[0]?.id);
  const [month, setMonth] = useState(new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Ho_Chi_Minh' }).slice(0, 7));
  const [page, setPage] = useState(1);
  const [filterBranch, setFilterBranch] = useState('');
  const list = useResource<Page<Period>>(`/api/admin/payroll-periods?page=${page}&branch_id=${filterBranch}`);
  const [selected, setSelected] = useState<Detail>();
  const [line, setLine] = useState<PayrollLine>();
  const [decision, setDecision] = useState<{ period: Period; action: 'finalize' | 'reopen' }>();
  const [busy, setBusy] = useState(false);
  async function view(id: number) { setSelected(await api<Detail>(`/api/admin/payroll-periods/${id}`)); }
  async function run(fn: () => Promise<void>) {
    if (busy) return; setBusy(true);
    try { await fn(); list.reload(); } catch (e) { message.error((e as Error).message); } finally { setBusy(false); }
  }
  const status = (p: Period) => <Tag color={p.status === 'LOCKED' ? 'green' : 'gold'}>{p.status === 'LOCKED' ? 'Đã chốt' : 'Bản nháp'}</Tag>;
  return <section><h1>Bảng lương tháng</h1><p>Chọn tháng và tính lương → Kiểm tra / điều chỉnh → Chốt.</p>
    <details className="compact-help"><summary>Cách tính và đối soát lương</summary><Alert type="info" message="Lương công + tăng ca + hoa hồng + thưởng/phụ cấp − khấu trừ. Tổng trước thuế/bảo hiểm; chốt phiếu chưa chuyển tiền."
      description="Tính lương lấy toàn bộ tháng đã chọn, chỉ tính công đã duyệt. Nếu đã có một bảng lương cho vài ngày trong tháng, bản nháp sẽ được mở rộng và giữ các điều chỉnh. Với kỳ đã chốt, quản trị viên cần bấm Mở lại để chỉnh sửa trước khi tính cả tháng." /></details>
    <Space wrap className="section-title"><DateInput type="month" aria-label="Tháng lương" value={month} onChange={e => setMonth(e.target.value)} />
      <Select aria-label="Cơ sở tính lương" value={branch} onChange={setBranch} options={branches.map(b => ({ value: b.id, label: b.name }))} style={{minWidth:180}} />
      <Button type="primary" disabled={!month || !branch || !me.features.payroll} loading={busy} onClick={() => void run(async () => {
        const period = await post<Period>('/api/admin/payroll-month', { month, branch_id: branch }); await view(period.id);
      })}>Tính lương</Button></Space>
    <div className="operation-filters section-title"><BranchFilter me={me} unassigned={false} value={filterBranch} onChange={v => { setFilterBranch(v); setPage(1); }} /></div><ResourceState {...list} empty={!list.data?.items.length} />
    <div className="list-grid">{list.data?.items.map(p => <Card key={p.id}><BranchLabel name={me.branches.find(b => b.id === p.branch_id)?.name} /><h3>{dateLabel(p.from_date)} → {dateLabel(p.to_date)}</h3>{status(p)}
      <Space wrap><Button onClick={() => void run(() => view(p.id))}>Xem chi tiết / Điều chỉnh</Button>
        {(p.status !== 'LOCKED' || me.user.role === 'admin') && <Button disabled={!me.features.payroll} onClick={() => setDecision({period:p,action:p.status === 'LOCKED' ? 'reopen' : 'finalize'})}>{p.status === 'LOCKED' ? 'Mở lại để chỉnh sửa' : 'Chốt bảng lương'}</Button>}
        <Button onClick={() => void run(() => downloadCsv(p.id))}>Xuất CSV</Button></Space></Card>)}</div><Pager data={list.data} setPage={setPage} />
    <Drawer title="Kiểm tra bảng lương" width="100vw" open={!!selected} onClose={() => setSelected(undefined)}>
      {selected && <>{status(selected)}<Space wrap><Button href={`/admin/operations/attendance?branch_id=${selected.branch_id}&from_date=${selected.from_date}&to_date=${selected.to_date}`}>Xử lý công trong tháng</Button><Button href="/admin/operations/adjustments">Yêu cầu chỉnh công</Button><Button href="/admin/operations/audit">Lịch sử thay đổi</Button></Space>
        {!!selected.warnings.length && <Alert type="warning" message="Hoa hồng nguồn đã thay đổi. Bấm Tính lương để đối soát lại." />}
        {!!selected.branch_commissions?.length && <Alert type="info" className="section-title"
          message={`Chi phí hoa hồng phát sinh tại cơ sở · ${vnd(selected.branch_commissions.reduce((sum, c) => sum + Number(c.amount), 0))}`}
          description={<>{selected.branch_commissions.map(c => `${c.name} · ${vnd(c.amount)}`).join(' / ')}
            <div>Đối soát theo dịch vụ hiện còn hiệu lực, gồm cả nhân viên hỗ trợ. Tiền được trả một lần tại cơ sở chính.</div></>} />}
        <Table<PayrollLine> rowKey="id" dataSource={selected.lines} pagination={false} scroll={{x:1500}} expandable={{ expandedRowRender: r => <Descriptions column={1} items={[
          { key: 'work', label: 'Nguồn giờ công', children: r.source_snapshot.attendance.length ? r.source_snapshot.attendance.map(s => <div key={s.id}>{dateLabel(s.work_date)} · {s.paid_minutes} phút, tăng ca {s.overtime_minutes} phút
            {s.support_branch && ` · Hỗ trợ ${s.support_branch} · Phụ cấp ${vnd(s.support_allowance || 0)}`}</div>) : 'Chưa có công được duyệt' },
          { key: 'commission', label: 'Nguồn hoa hồng', children: <CommissionSources source={r.source_snapshot} /> }
        ]} />, columnTitle: 'Nguồn tính', columnWidth: 100 }} columns={[
          {title:'Nhân viên',fixed:'left',width:200,render:(_,r)=><><strong>{r.staff_name}</strong><div className="muted">NV #{r.staff_id}</div></>}, {title:'Giờ công được tính',render:(_,r)=>(r.paid_minutes/60).toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })},
          ...(['base','overtime','commission','allowance','deduction','net'] as const).map((k,i)=>({title:['Lương công','Tăng ca','Hoa hồng','Thưởng/phụ cấp','Khấu trừ','Tổng lương'][i],render:(_:unknown,r:PayrollLine)=>vnd(r[k])})),
          {title:'Thao tác',fixed:'right',width:140,render:(_,r)=><Button disabled={selected.status !== 'DRAFT'} onClick={()=>setLine(r)}>Điều chỉnh</Button>}
        ]}/>
      </>}
    </Drawer>
    <Modal title="Điều chỉnh lương" open={!!line} onCancel={()=>setLine(undefined)} footer={null} destroyOnHidden>
      <Form initialValues={{allowance_delta:0,deduction_delta:0}} layout="vertical" onFinish={values=>void run(async()=>{
        await post(`/api/admin/payroll-lines/${line!.id}/adjust`,{...values,version:selected!.version}); await view(selected!.id); setLine(undefined);
      })}><Form.Item name="allowance_delta" label="Thưởng/phụ cấp thêm"><InputNumber precision={0}/></Form.Item><Form.Item name="deduction_delta" label="Khấu trừ thêm"><InputNumber precision={0}/></Form.Item><Reason/><Button htmlType="submit" loading={busy}>Lưu điều chỉnh</Button></Form>
    </Modal>
    <Modal title={decision?.action === 'reopen' ? 'Mở lại để chỉnh sửa' : 'Chốt bảng lương'} open={!!decision} onCancel={()=>setDecision(undefined)} footer={null} destroyOnHidden>
      <Form layout="vertical" onFinish={values=>void run(async()=>{
        const d=decision!; await post(`/api/admin/payroll-periods/${d.period.id}/${d.action}`,{...values,version:d.period.version});
        if(selected?.id===d.period.id) await view(d.period.id); setDecision(undefined); message.success('Đã lưu bảng lương và lịch sử');
      })}><Reason/><Button htmlType="submit" type="primary" loading={busy}>Xác nhận</Button></Form>
    </Modal>
  </section>;
}
