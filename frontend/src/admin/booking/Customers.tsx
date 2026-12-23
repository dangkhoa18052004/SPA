import { useEffect, useState } from 'react';
import { Alert, App, Button, Card, Checkbox, Descriptions, Drawer, Dropdown, Empty, Form, Image, Input, Pagination, Result, Select, Skeleton, Space, Statistic, Table, Tabs, Tag } from 'antd';
import { api, patch, post, put } from '../../api';
import { ResourceState, useResource } from '../../components';
import { navigate, useQuery } from '../../router';
import type { Me } from '../../types';
import { QuickCustomer } from './BookingDrawer';
import VoucherGifts, { VoucherGiftDialog } from '../care/VoucherGifts';
import RfidCard, { rfidStatus } from './RfidCard';
import type { RfidStatus } from './RfidCard';
import { customerStatus, treatmentStatus, dateTime, dayLabel, matchesCustomer, statusColor, statusLabel } from './model';
import type { AppointmentRow, Customer, Treatment } from './model';
import './booking.css';

const PAGE = 10;
type CustomerDetail = Customer & { diachi: string | null; taikhoan: string };
type FormValues = { hoten: string; sdt: string; email?: string; taikhoan: string; diachi?: string; matkhau?: string; trangthai: string; ownership_verified?:boolean };
const avatar = (c: Customer) => c.anhdaidien ? `/api/profile/avatar/${encodeURIComponent(c.anhdaidien)}` : '/static/images/default-avatar.svg';
const statusTag = (value: string) => <Tag color={customerStatus[value]?.color}>{customerStatus[value]?.label || value}</Tag>;

function CustomerForm({ editing, onClose, onSaved }: { editing: CustomerDetail | 'new' | null; onClose: () => void; onSaved: (makh?: number) => void }) {
  const [form] = Form.useForm<FormValues>();
  const { message, modal } = App.useApp();
  const [busy, setBusy] = useState(false);
  const isNew = editing === 'new';
  function close() {
    if (busy) return;
    if (!form.isFieldsTouched()) { onClose(); return; }
    modal.confirm({ title: 'Bỏ các thay đổi chưa lưu?', okText: 'Bỏ thay đổi', cancelText: 'Tiếp tục sửa', onOk: onClose });
  }
  async function save(values: FormValues) {
    setBusy(true);
    const body = { ...values, hoten: values.hoten.trim(), sdt: values.sdt.trim(), taikhoan: values.taikhoan.trim(), email: values.email?.trim() || null, diachi: values.diachi?.trim() || '' };
    if (!isNew && !body.matkhau) delete body.matkhau;
    try {
      const result = isNew ? await post<{ msg: string; makh?: number }>('/api/admin/customers/add', body)
        : await put<{ msg: string; makh?: number }>(`/api/admin/customers/edit/${(editing as CustomerDetail).makh}`, body);
      message.success(result.msg); onSaved(result.makh);
    } catch (e) { message.error((e as Error).message); } finally { setBusy(false); }
  }
  const initial = editing && editing !== 'new' ? { hoten: editing.hoten, sdt: editing.sdt || '', email: editing.email || '', taikhoan: editing.taikhoan,
    diachi: editing.diachi || '', trangthai: editing.trangthai } : { trangthai: 'active' };
  return <Drawer open={editing !== null} onClose={close} width={520} destroyOnHidden maskClosable={!busy} footer={<Space><Button onClick={close} disabled={busy}>Hủy</Button><Button type="primary" loading={busy} onClick={() => form.submit()}>Lưu khách hàng</Button></Space>} title={isNew ? 'Thêm khách hàng' : 'Sửa thông tin khách hàng'}>
    <p className="muted">{isNew ? 'Tạo tài khoản để khách đăng nhập và đặt lịch trực tuyến. Khách chỉ giao dịch tại quầy có thể dùng “Khách vãng lai”.' : 'Cập nhật hồ sơ và quyền truy cập của khách.'}</p><Form form={form} layout="vertical" initialValues={initial} onFinish={save} disabled={busy}>
      <Form.Item label="Họ tên" name="hoten" rules={[{ required: true, whitespace: true, message: 'Nhập họ tên' }, { max: 100 }]}><Input /></Form.Item>
      <div className="form-grid">
        <Form.Item label="Số điện thoại" name="sdt" rules={[{ required: true, message: 'Nhập số điện thoại' }, { pattern: /^[0-9+ ]{8,15}$/, message: '8–15 chữ số' }]}><Input inputMode="tel" /></Form.Item>
        <Form.Item label="Email" name="email" rules={[{ type: 'email', message: 'Email chưa đúng định dạng' }]}><Input type="email" /></Form.Item>
      </div>
      <Form.Item label="Tên tài khoản" name="taikhoan" rules={[{ required: true, whitespace: true, message: 'Nhập tên tài khoản' }, { max: 50 }]}><Input autoComplete="off" /></Form.Item>
      <Form.Item label="Địa chỉ" name="diachi"><Input /></Form.Item>
      <div className="form-grid">
        <Form.Item label={isNew ? 'Mật khẩu' : 'Mật khẩu mới'} name="matkhau" extra={isNew ? undefined : 'Bỏ trống nếu không đổi'}
          rules={isNew ? [{ required: true, message: 'Nhập mật khẩu' }, { min: 12, max: 128, message: 'Từ 12 đến 128 ký tự' }] : [{ min: 12, max: 128, message: 'Từ 12 đến 128 ký tự' }]}>
          <Input.Password autoComplete="new-password" /></Form.Item>
        <Form.Item label="Trạng thái" name="trangthai" rules={[{ required: true }]}>
          <Select options={Object.entries(customerStatus).map(([value, s]) => ({ value, label: s.label }))} /></Form.Item>
      </div>
      {editing&&editing!=='new'&&editing.trangthai.startsWith('offline')&&<Form.Item name="ownership_verified" valuePropName="checked" extra="Bắt buộc kèm mật khẩu mới khi chuyển sang Hoạt động. Không xác minh chỉ bằng số điện thoại hoặc email tự khai."><Checkbox>Đã xác minh chủ hồ sơ trực tiếp tại spa để kích hoạt online</Checkbox></Form.Item>}
    </Form>
  </Drawer>;
}

type SkinType = { code: string; label: string; group: string; count: number };
type SkinHistoryItem = {
  id: number;
  status: string;
  types?: SkinType[];
  lesion_count: number;
  confident_count: number;
  created_at: string;
  has_image?: boolean;
  angle?: string;
  batch_id?: string;
};

const skinGroupColors: Record<string, string> = { 'Mụn viêm': 'red', 'Mụn không viêm': 'orange', 'Nám / tăng sắc tố': 'purple', 'Sẹo': 'blue' };

/** Lesion types of one photo or a whole session, most frequent first. */
function SkinTypes({ items, compact }: { items: SkinHistoryItem[]; compact?: boolean }) {
  const totals = new Map<string, SkinType>();
  items.forEach(item => (item.types || []).forEach(type => {
    const current = totals.get(type.code);
    totals.set(type.code, current ? { ...current, count: current.count + type.count } : { ...type });
  }));
  const types = [...totals.values()].sort((a, b) => b.count - a.count);
  if (!types.length) {
    const locationOnly = items.some(item => item.status === 'location_only');
    return <small style={{ color: '#888', fontSize: compact ? 11 : 12 }}>{locationOnly ? 'Chỉ xác định vị trí, chưa phân loại loại mụn' : 'Chưa có dữ liệu phân loại'}</small>;
  }
  return <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', justifyContent: compact ? 'center' : 'flex-start', maxWidth: compact ? 140 : undefined }}>
    {types.map(type => <Tag key={type.code} color={skinGroupColors[type.group] || 'default'} style={{ margin: 0, fontSize: compact ? 11 : 12 }}
      title={type.group}>{type.label}: {type.count}</Tag>)}
  </div>;
}

function CustomerSkinAnalyses({ makh }: { makh: number }) {
  const [items, setItems] = useState<SkinHistoryItem[]>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const token = localStorage.getItem('admin_token') || '';

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    api<{ success: boolean; data: SkinHistoryItem[] }>(`/api/admin/customers/${makh}/skin-analyses`)
      .then(res => {
        if (active) setItems(res.data || []);
      })
      .catch(e => {
        if (active) setError(e.message || 'Chưa tải được hồ sơ soi da.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [makh]);

  if (loading) return <Skeleton active />;
  if (error) return <Alert type="error" showIcon message={error} />;
  if (!items || !items.length) return <Empty description="Khách hàng chưa có lần soi da nào" />;

  // Nhóm các ảnh chụp trong cùng một phiên soi da (cùng batch_id hoặc chụp cách nhau <= 2 phút)
  const sessions: SkinHistoryItem[][] = [];
  items.forEach(item => {
    const found = sessions.find(group => {
      const first = group[0];
      if (item.batch_id && first.batch_id && item.batch_id === first.batch_id) return true;
      const t1 = new Date(item.created_at).getTime();
      const t0 = new Date(first.created_at).getTime();
      return Math.abs(t1 - t0) <= 120000;
    });
    if (found) {
      found.push(item);
    } else {
      sessions.push([item]);
    }
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {sessions.map((group, sIdx) => {
        const primary = group[0];
        const totalLesions = group.reduce((sum, g) => sum + (g.lesion_count || 0), 0);
        return (
          <Card
            key={primary.batch_id || primary.id || sIdx}
            size="small"
            className="small-card"
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <span>Lần soi da ngày {dateTime(primary.created_at)}</span>
                <Tag color="cyan"><i className="fas fa-layer-group" style={{ marginRight: 4 }}></i>{group.length} góc ảnh</Tag>
              </div>
            }
            extra={<Tag color="green">Tổng {totalLesions} điểm cần lưu ý</Tag>}
          >
            <div style={{ marginBottom: 12 }}>
              <p style={{ margin: '0 0 6px', fontSize: 13, color: '#555' }}>
                <strong>Loại mụn / tình trạng ghi nhận:</strong>{group.some(g => g.status === 'demo') && <Tag style={{ marginLeft: 6 }}>Chế độ thử nghiệm</Tag>}
              </p>
              <SkinTypes items={group} />
              <p style={{ margin: '6px 0 0', fontSize: 11, color: '#888' }}>Số vùng do AI nhận diện trên ảnh, không phải chẩn đoán; kỹ thuật viên kiểm tra lại khi tư vấn.</p>
            </div>
            <div style={{ marginBottom: 12 }}>
              <p style={{ margin: 0, fontSize: 13, color: '#555' }}>
                <strong>Ảnh các góc khuôn mặt:</strong> (Bấm vào ảnh bất kỳ để phóng to và duyệt toàn bộ ảnh)
              </p>
            </div>

            <Image.PreviewGroup>
              <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                {group.map(photo => (
                  <div
                    key={photo.id}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      gap: 6,
                      background: '#faf8f5',
                      padding: 8,
                      borderRadius: 10,
                      border: '1px solid #ede7dc'
                    }}
                  >
                    <Image
                      width={120}
                      height={150}
                      style={{ objectFit: 'cover', borderRadius: 8, border: '1px solid #dcd5c8' }}
                      src={`/api/admin/customers/${makh}/skin-analyses/${photo.id}/image?token=${encodeURIComponent(token)}`}
                      alt={`Góc ${photo.angle || 'Chính diện'}`}
                      fallback="/static/images/default-avatar.svg"
                    />
                    <Tag color="gold" style={{ margin: 0 }}>
                      <i className="fas fa-camera" style={{ marginRight: 4 }}></i>
                      {photo.angle || 'Chính diện'}
                    </Tag>
                    <small style={{ color: '#666', fontSize: 11 }}>
                      {photo.lesion_count || 0} điểm phát hiện
                    </small>
                    {group.length > 1 && <SkinTypes items={[photo]} compact />}
                  </div>
                ))}
              </div>
            </Image.PreviewGroup>
          </Card>
        );
      })}
    </div>
  );
}

/** Profile: contact details, appointment history and treatments — each tab only calls APIs this role may use. */
function Profile({ makh, revision, me, onClose, onEdit }: { makh: number | null; revision: number; me: Me; onClose: () => void; onEdit: (c: CustomerDetail) => void }) {
  const [data, setData] = useState<CustomerDetail>();
  const [error, setError] = useState('');
  const [appointments, setAppointments] = useState<AppointmentRow[]>();
  const [treatments, setTreatments] = useState<Treatment[]>();
  const [tabError, setTabError] = useState('');
  const canEdit = me.user.role === 'admin';
  useEffect(() => {
    let active = true; setData(undefined); setError(''); setAppointments(undefined); setTreatments(undefined); setTabError('');
    if (makh === null) return;
    api<CustomerDetail>(`/api/admin/customers/detail/${makh}`).then(d => { if (active) setData(d); }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [makh, revision]);
  async function load(tab: string) {
    if (makh === null) return;
    try {
      if (tab === 'appointments' && !appointments) setAppointments(await api<AppointmentRow[]>(`/api/admin/appointments?makh=${makh}`));
      if (tab === 'treatments' && !treatments) setTreatments((await api<{ treatments: Treatment[] }>(`/api/admin/appointments/customers/${makh}/treatments`)).treatments);
    } catch (e) { setTabError((e as Error).message); }
  }
  return <Drawer open={makh !== null} onClose={onClose} width="min(620px, 100vw)" title="Hồ sơ khách hàng" destroyOnHidden>
    {error ? <Alert type="error" showIcon message={error} /> : !data ? <Skeleton active /> : <>
      <div className="profile-head"><img className="profile-avatar" src={avatar(data)} alt="" onError={e => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/images/default-avatar.svg'; }} />
        <div><h2>{data.hoten}</h2><p className="muted">#{data.makh} · {data.sdt || 'Chưa có SĐT'}</p>{statusTag(data.trangthai)}</div></div>
      <Space wrap className="section-title">
        <Button type="primary" onClick={() => navigate(`/admin/appointments?makh=${data.makh}&new=1`)}>Đặt lịch cho khách</Button>
        <Button onClick={() => navigate(`/admin/appointments?makh=${data.makh}`)}>Mở trong Lịch hẹn</Button>
        {canEdit && <Button onClick={() => onEdit(data)}>Sửa thông tin</Button>}
      </Space>
      <Tabs className="section-title" onChange={key => { setTabError(''); void load(key); }} items={[
        { key: 'voucher-gifts', label: 'Voucher tặng', children: <VoucherGifts key={data.makh} recipient={data} me={me} /> },
        { key: 'info', label: 'Thông tin', children: <Descriptions column={1} size="small" items={[
          { key: 'email', label: 'Email', children: data.email || 'Chưa có' }, { key: 'account', label: 'Tài khoản', children: data.taikhoan },
          { key: 'address', label: 'Địa chỉ', children: data.diachi || 'Chưa có' }]} /> },
        { key: 'rfid', label: 'Thẻ RFID', children: <RfidCard key={data.makh} makh={data.makh} /> },
        { key: 'skin-analyses', label: 'Hồ sơ soi da & Ảnh', children: <CustomerSkinAnalyses key={data.makh} makh={data.makh} /> },
        { key: 'appointments', label: 'Lịch hẹn', children: tabError ? <Alert type="error" showIcon message={tabError} /> : !appointments ? <Skeleton active /> : !appointments.length
          ? <Empty description="Khách chưa có lịch hẹn" /> : <ul className="history-list">{appointments.slice(0, 30).map(a => <li key={a.malh}>
            <div><strong>{dateTime(a.ngaygio)}</strong> · #{a.malh}<div className="muted">{a.dichvu_ten} · {a.nhanvien_hoten}</div></div>
            <Space size={4} wrap><Tag color={statusColor[a.trangthai]}>{statusLabel[a.trangthai] || a.trangthai_vi}</Tag>{a.payment_status && <Tag>{a.payment_status}</Tag>}</Space></li>)}</ul> },
        { key: 'treatments', label: 'Liệu trình', children: tabError ? <Alert type="error" showIcon message={tabError} /> : !treatments ? <Skeleton active /> : !treatments.length
          ? <Empty description="Khách chưa có gói/liệu trình" /> : treatments.map(t => <Card key={t.mathe} size="small" className="small-card" title={`${t.tengoi} · #${t.mathe}`}
            extra={<Tag color={treatmentStatus[t.status]?.color}>{treatmentStatus[t.status]?.label || t.status}</Tag>}>{t.items.map(i => <div key={i.id} className="ledger-row"><div><strong>{i.tendv}</strong>{i.source_type === 'gift' && <Tag color="magenta">Spa tặng</Tag>}
              <p>Còn {i.available_sessions}/{i.total_sessions ?? '—'} · Đã dùng {i.consumed ?? 0} · Đang giữ {i.reserved ?? 0}</p></div>
              <small className="muted">{i.effective_expires_at ? `Hạn ${dayLabel(i.effective_expires_at)}` : 'Không giới hạn'}</small></div>)}</Card>) }]} />
    </>}
  </Drawer>;
}

/**
 * Customer list for the desk. Buttons follow the server's real permissions: quick add for
 * admin/manager/front desk, full add for admin/manager, edit/lock for admin.
 */
export default function Customers({ me }: { me: Me }) {
  if (!['admin', 'manager', 'letan'].includes(me.user.role)) return <Result status="403" title="Không có quyền xem danh sách khách hàng" extra={<Button href="/admin/dashboard">Về tổng quan</Button>} />;
  return <CustomerList me={me} />;
}

function CustomerList({ me }: { me: Me }) {
  const { message, modal } = App.useApp();
  const [query, setQuery] = useQuery();
  const resource = useResource<Customer[]>('/api/admin/customers/list');
  const canManage = ['admin', 'manager'].includes(me.user.role);
  const canEdit = me.user.role === 'admin';
  const canQuick = canManage || me.user.role === 'letan';
  const statusFilter = query.get('status') || '';
  const search = query.get('q') || '';
  const page = Math.max(1, Number(query.get('page')) || 1);
  const viewing = Number(query.get('view')) || null;
  const [draft, setDraft] = useState(search);
  useEffect(() => setDraft(search), [search]);
  const [editing, setEditing] = useState<CustomerDetail | 'new' | null>(null);
  const [quick, setQuick] = useState(false);
  const [gifting, setGifting] = useState<Customer | null>(null);
  const [revision, setRevision] = useState(0);
  const rows = (resource.data || []).filter(c => (!statusFilter || c.trangthai === statusFilter) && matchesCustomer(c, search))
    .sort((a, b) => b.makh - a.makh);
  const pageRows = rows.slice((page - 1) * PAGE, page * PAGE);
  async function openEdit(makh: number) {
    try { setEditing(await api<CustomerDetail>(`/api/admin/customers/detail/${makh}`)); } catch (e) { message.error((e as Error).message); }
  }
  function toggleLock(c: Customer) {
    const lock = !['blocked','offline_blocked'].includes(c.trangthai);
    modal.confirm({ title: `${lock ? 'Khóa' : 'Mở khóa'} khách hàng #${c.makh}?`, content: lock ? `${c.hoten} sẽ không đăng nhập và đặt lịch trực tuyến được cho đến khi mở khóa.` : `${c.hoten} sẽ dùng lại được tài khoản.`,
      okText: lock ? 'Khóa' : 'Mở khóa', okButtonProps: { danger: lock }, cancelText: 'Quay lại', autoFocusButton: 'cancel',
      onOk: async () => { try { const r = await patch<{ msg: string }>(`/api/admin/customers/update-status/${c.makh}`, { trangthai: lock ? 'blocked' : c.trangthai==='offline_blocked'?'offline':'active' });
        message.success(r.msg); resource.reload(); } catch (e) { message.error((e as Error).message); } } });
  }
  const actions = (c: Customer) => <Space size={8}>
    <Button size="small" onClick={() => setQuery({ view: c.makh })}>Hồ sơ khách</Button>
    <Dropdown trigger={['click']} menu={{ items: [
      { key: 'appointments', label: 'Lịch hẹn của khách', onClick: () => navigate(`/admin/appointments?makh=${c.makh}`) },
      { key: 'gift', label: 'Tặng voucher', disabled: c.trangthai !== 'active', onClick: () => setGifting(c) },
      ...(canEdit ? [{ key: 'edit', label: 'Sửa thông tin', onClick: () => openEdit(c.makh) },
        { type: 'divider' as const }, { key: 'lock', danger: !['blocked', 'offline_blocked'].includes(c.trangthai),
          label: ['blocked', 'offline_blocked'].includes(c.trangthai) ? 'Mở khóa khách' : 'Khóa khách', onClick: () => toggleLock(c) }] : [])
    ] }}><Button size="small" aria-label={`Thao tác khác cho ${c.hoten}`}>Thêm ▾</Button></Dropdown>
  </Space>;
  return <>
    <div className="page-heading section-toolbar">
      <div><span className="eyebrow">VẬN HÀNH</span><h1>Khách hàng</h1><p>Tìm khách, tặng voucher và xem lịch sử phục vụ.</p></div>
      <Space wrap>{canQuick && <Button onClick={() => setQuick(true)}>+ Khách vãng lai</Button>}{canManage && <Button type="primary" onClick={() => setEditing('new')}>+ Thêm khách hàng</Button>}</Space>
    </div>
    <p className="stats-scope">Tổng toàn bộ khách hàng · không thay đổi theo bộ lọc</p><div className="appointment-summary admin-stats">
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Tổng khách hàng" value={resource.data?.length ?? '…'} /></Card>
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Đang hoạt động" value={resource.data?.filter(c => c.trangthai === 'active').length ?? '…'} /></Card>
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Đã khóa" value={resource.data?.filter(c => ['blocked', 'offline_blocked'].includes(c.trangthai)).length ?? '…'} /></Card>
    </div>
    <Card className="section-title">
      <div className="booking-filters customers">
        <Select className="customer-status-filter" popupMatchSelectWidth={320} aria-label="Trạng thái khách" value={statusFilter} onChange={v => setQuery({ status: v || null, page: null })}
          options={[{ value: '', label: 'Tất cả trạng thái' }, ...Object.entries(customerStatus).map(([value, s]) => ({ value, label: s.label }))]} />
        <Input.Search aria-label="Tìm khách hàng" placeholder="Tên, SĐT, email, mã khách…" allowClear value={draft}
          onChange={e => { setDraft(e.target.value); if (!e.target.value) setQuery({ q: null, page: null }, true); }} onSearch={v => setQuery({ q: v.trim() || null, page: null })} />
        <Button onClick={() => setQuery({ status: null, q: null, page: null })} disabled={!statusFilter && !search}>Xóa bộ lọc</Button>
      </div>
      <p className="muted section-title" aria-live="polite">{rows.length} khách hàng{statusFilter || search ? ' · đang lọc' : ''}</p>
      <ResourceState {...resource} />
      {!resource.loading && !resource.error && (!rows.length ? <Empty description="Không tìm thấy khách hàng" /> : <>
        <div className="desktop-table"><Table rowKey="makh" dataSource={pageRows} pagination={false} columns={[
          { title: 'Khách hàng', render: (_: unknown, c: Customer) => <Space><img className="table-avatar" src={avatar(c)} alt="" onError={e => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/images/default-avatar.svg'; }} />
            <span><strong>{c.hoten}</strong><div className="muted">#{c.makh}</div></span></Space> },
          { title: 'Điện thoại', dataIndex: 'sdt', render: (v: string | null) => v || '—' }, { title: 'Email', dataIndex: 'email', render: (v: string | null) => v || '—' },
          { title: 'Trạng thái', dataIndex: 'trangthai', render: statusTag },
          { title: 'Thẻ RFID', render: (_: unknown, c: Customer) => c.rfid_uid ? <Space size={4} wrap><code>{c.rfid_uid}</code>
            {c.rfid_status !== 'active' && <Tag color={rfidStatus[c.rfid_status as RfidStatus]?.color}>{rfidStatus[c.rfid_status as RfidStatus]?.label}</Tag>}</Space> : <span className="muted">—</span> },
          { title: 'Thao tác', render: (_: unknown, c: Customer) => actions(c), width: 220 }]} /></div>
        <div className="mobile-cards">{pageRows.map(c => <Card key={c.makh} className="small-card"><div className="card-head"><h2>{c.hoten}</h2>{statusTag(c.trangthai)}</div>
          <p>{c.sdt || 'Chưa có SĐT'}{c.email ? ` · ${c.email}` : ''}</p>{actions(c)}</Card>)}</div>
        {rows.length > PAGE && <Pagination className="pager" current={page} pageSize={PAGE} total={rows.length} showSizeChanger={false} onChange={n => setQuery({ page: n > 1 ? n : null })} />}
      </>)}
    </Card>
    <Profile makh={viewing} revision={revision} me={me} onClose={() => setQuery({ view: null })} onEdit={c => setEditing(c)} />
    {gifting && <VoucherGiftDialog key={gifting.makh} recipient={gifting} actorId={me.user.id} canManage={canManage} close={() => setGifting(null)} saved={() => { setGifting(null); setRevision(n => n + 1); }} />}
    <CustomerForm key={editing === 'new' ? 'new' : editing?.makh ?? 'none'} editing={editing} onClose={() => setEditing(null)}
      onSaved={makh => { setEditing(null); resource.reload(); setRevision(n => n + 1); if (makh) setQuery({ view: makh }); }} />
    <QuickCustomer open={quick} onClose={() => setQuick(false)} onCreated={makh => { setQuick(false); resource.reload(); setQuery({ view: makh }); }} />
  </>;
}
