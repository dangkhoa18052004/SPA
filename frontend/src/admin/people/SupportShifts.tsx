import { useState } from 'react';
import { Alert, App, Button, Card, Col, Drawer, Form, Input, InputNumber, Popconfirm, Row, Select, Space, Tag } from 'antd';
import { post, del } from '../../api';
import { useResource, ResourceState } from '../../components';
import DateInput from '../../DateInput';
import { dateLabel, vnd } from '../../attendance';
import type { Me } from '../../types';
import type { StaffMember } from './model';

const states = { upcoming: 'Sắp tới', active: 'Đang hỗ trợ', ended: 'Đã kết thúc', cancelled: 'Đã hủy' };
type Support = { id: number; home: string; branch: string; work_date: string; start_time: string; end_time: string;
  allowance: number; reason: string; commission: string; status: keyof typeof states };
type Values = Pick<Support, 'start_time' | 'end_time' | 'reason' | 'allowance'> & {
  branch_id: number; from_date: string; to_date: string };
const required = [{ required: true, message: 'Vui lòng nhập thông tin này' }];

export default function SupportShifts({ staff, me, close }: { staff: StaffMember; me: Me; close: () => void }) {
  const { message } = App.useApp();
  const [form] = Form.useForm<Values>();
  const [busy, setBusy] = useState(false);
  const home = staff.branches?.[0];
  const options = me.branches.filter(b => b.active && b.id !== home?.id);
  const path = `/api/admin/staff/${staff.manv}/support`;
  const history = useResource<{ items: Support[] }>(path);
  const today = new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Ho_Chi_Minh' });
  const first = Form.useWatch('from_date', form);
  async function save(values: Values | number) {
    if (busy) return;
    setBusy(true);
    try {
      if (typeof values === 'number') {
        await del(`${path}/${values}`);
        message.success('Đã hủy ca hỗ trợ');
      } else {
        const result = await post<{ ids: number[] }>(path, { ...values, allowance: values.allowance || 0 });
        message.success(`Đã tạo ${result.ids.length} ca hỗ trợ`);
        form.resetFields();
      }
      history.reload();
    } catch (e) { message.error((e as Error).message); } finally { setBusy(false); }
  }
  return <Drawer open width={520} title="Điều động hỗ trợ" onClose={close} closable={!busy} maskClosable={!busy}>
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <div><strong>{staff.hoten}</strong> · Cơ sở chính {home?.name || 'chưa xác định'}</div>
      {staff.trangthai && home && options.length && !me.features.simple_attendance ?
        <Form form={form} layout="vertical" onFinish={save} disabled={busy}
          initialValues={{ from_date: today, to_date: today, start_time: '13:00', end_time: '18:00', allowance: 0 }}
          onValuesChange={v => { if (v.from_date && v.from_date > form.getFieldValue('to_date')) form.setFieldValue('to_date', v.from_date); }}>
          <Form.Item name="branch_id" label="Cơ sở hỗ trợ" rules={required}>
            <Select placeholder="Chọn nơi đến làm việc" options={options.map(b => ({ value: b.id, label: b.name }))} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}><Form.Item name="from_date" label="Từ ngày" rules={required}><DateInput min={today} /></Form.Item></Col>
            <Col span={12}><Form.Item name="to_date" label="Đến hết ngày" rules={required}><DateInput min={first || today} /></Form.Item></Col>
            <Col span={12}><Form.Item name="start_time" label="Giờ bắt đầu" rules={required}><Input type="time" /></Form.Item></Col>
            <Col span={12}><Form.Item name="end_time" label="Giờ kết thúc" rules={required}><Input type="time" /></Form.Item></Col>
          </Row>
          <Form.Item name="allowance" label="Phụ cấp mỗi ca (đ)" extra="Tính một lần cho mỗi ca có giờ công được duyệt.">
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="Lý do điều động" rules={[{ required: true, whitespace: true, min: 3, message: 'Nhập lý do từ 3 ký tự' }]}>
            <Input.TextArea rows={2} maxLength={2000} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={busy} block>Tạo ca hỗ trợ</Button>
          <p className="muted">Mỗi ngày tạo một ca cùng khung giờ, tối đa 31 ngày. Giờ công và hoa hồng được tính vào bảng lương tại {home.name}.</p>
        </Form> : <Alert type="info" message="Cần nhân viên đang hoạt động, có cơ sở chính và chấm công theo ca tại nhiều cơ sở." />}
      <strong>Lịch sử điều động</strong>
      <ResourceState {...history} empty={!history.data?.items.length} emptyText="Chưa có ca hỗ trợ" />
      {history.data?.items.map(row => <Card key={row.id} size="small">
        <Space wrap><b>{row.branch}</b><Tag color={row.status === 'active' ? 'green' : row.status === 'upcoming' ? 'blue' : undefined}>{states[row.status]}</Tag></Space>
        <div>{dateLabel(row.work_date)} · {row.start_time} – {row.end_time}</div>
        <div className="muted">Từ {row.home} · {row.reason}</div>
        {row.status !== 'cancelled' && <div>Phụ cấp dự kiến {vnd(row.allowance)} · Hoa hồng {vnd(row.commission)}</div>}
        {row.status === 'upcoming' && <Popconfirm title="Hủy ca hỗ trợ này?" okText="Hủy ca" cancelText="Giữ lại" onConfirm={() => save(row.id)}>
          <Button type="link" danger size="small" disabled={busy}>Hủy ca</Button>
        </Popconfirm>}
      </Card>)}
    </Space>
  </Drawer>;
}
