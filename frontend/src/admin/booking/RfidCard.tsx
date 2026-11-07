import { useEffect, useRef, useState } from 'react';
import { Alert, App, Button, Descriptions, Empty, Input, Modal, Progress, Select, Skeleton, Space, Tag } from 'antd';
import { api, patch, post } from '../../api';

export type RfidStatus = 'active' | 'locked' | 'lost' | 'revoked';
export type RfidCardRow = { id: number; makh: number; uid: string; status: RfidStatus; created_at: string | null; updated_at: string | null;
  revoked_at: string | null; last_used_at: string | null };
type Enrollment = { id: number; status: 'pending' | 'completed' | 'failed' | 'cancelled' | 'expired'; seconds_left: number;
  uid: string | null; error: string | null; device_id: string | null };
type CardsResponse = { cards: RfidCardRow[]; current: RfidCardRow | null; enrollment: Enrollment | null };

export const rfidStatus: Record<RfidStatus, { label: string; color: string }> = {
  active: { label: 'Đang dùng', color: 'green' }, locked: { label: 'Đang khóa', color: 'orange' },
  lost: { label: 'Báo mất', color: 'red' }, revoked: { label: 'Đã gỡ', color: 'default' },
};
const ENROLL_ERRORS: Record<string, string> = {
  card_in_use: 'Thẻ vừa quét đang thuộc khách hàng khác.', invalid_uid: 'Đầu đọc gửi UID không hợp lệ.',
  superseded: 'Một yêu cầu gán thẻ khác vừa được tạo trên đầu đọc này.',
};
const POLL_MS = 1500;
const when = (iso: string | null) => iso ? new Date(iso).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' }) : '—';

/** Scan-to-assign dialog: waits for the next card on the reader; a typed UID is only a fallback. */
function EnrollDialog({ makh, devices, replacing, onClose, onDone }: { makh: number; devices: string[]; replacing: boolean; onClose: () => void; onDone: () => void }) {
  const { message } = App.useApp();
  const [device, setDevice] = useState<string>(devices.length === 1 ? devices[0] : '');
  const [enrollment, setEnrollment] = useState<Enrollment>();
  const [total, setTotal] = useState(60);
  const [error, setError] = useState('');
  const [manual, setManual] = useState('');
  const [busy, setBusy] = useState(false);
  const pendingId = useRef<number | null>(null);

  async function start() {
    setError(''); setBusy(true);
    try {
      const r = await post<{ enrollment: Enrollment }>(`/api/admin/customers/${makh}/rfid-cards/enroll`, { device_id: device || null });
      pendingId.current = r.enrollment.id; setTotal(Math.max(1, r.enrollment.seconds_left)); setEnrollment(r.enrollment);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  useEffect(() => { void start(); return () => {  // closing the dialog releases the reader for normal check-in
    if (pendingId.current) void post(`/api/admin/rfid/enrollments/${pendingId.current}/cancel`, {}).catch(() => undefined);
  }; }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (enrollment?.status !== 'pending') return;
    const timer = window.setTimeout(async () => {
      try {
        const r = await api<{ enrollment: Enrollment }>(`/api/admin/rfid/enrollments/${enrollment.id}`);
        if (r.enrollment.status !== 'pending') pendingId.current = null;
        if (r.enrollment.status === 'completed') { message.success(`Đã gán thẻ ${r.enrollment.uid}`); onDone(); return; }
        setEnrollment(r.enrollment);
      } catch (e) { setError((e as Error).message); }
    }, POLL_MS);
    return () => window.clearTimeout(timer);
  }, [enrollment]); // eslint-disable-line react-hooks/exhaustive-deps

  async function assignManual() {
    setBusy(true); setError('');
    try {
      const r = await post<{ msg: string; card: RfidCardRow }>(`/api/admin/customers/${makh}/rfid-cards`, { uid: manual.trim() });
      message.success(`${r.msg}: ${r.card.uid}`); onDone();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const state = enrollment?.status;
  return <Modal open onCancel={onClose} title={replacing ? 'Đổi thẻ RFID' : 'Gán thẻ RFID'} footer={<Button onClick={onClose}>Đóng</Button>} destroyOnHidden>
    {devices.length > 1 && <Space className="section-title" wrap><span>Đầu đọc:</span>
      <Select style={{ minWidth: 220 }} value={device} onChange={setDevice} options={[{ value: '', label: 'Bất kỳ đầu đọc nào' }, ...devices.map(d => ({ value: d, label: d }))]} />
      {state !== 'pending' && <Button onClick={() => void start()} loading={busy}>Bắt đầu chờ quét</Button>}</Space>}
    {error && <Alert type="error" showIcon message={error} className="section-title" />}
    {state === 'pending' && <div role="status" aria-live="polite" style={{ textAlign: 'center', padding: '12px 0' }}>
      <Progress type="circle" size={96} percent={Math.round((enrollment!.seconds_left / total) * 100)} format={() => `${enrollment!.seconds_left}s`} />
      <p><strong>Mời khách đặt thẻ lên đầu đọc{enrollment!.device_id ? ` ${enrollment!.device_id}` : ''}.</strong></p>
      <p className="muted">{replacing ? 'Thẻ mới sẽ thay thẻ hiện tại; thẻ cũ không dùng để check-in được nữa.' : 'Thẻ quét kế tiếp sẽ được gán cho khách này.'}</p></div>}
    {(state === 'expired' || state === 'failed' || state === 'cancelled') && <Alert type="warning" showIcon className="section-title"
      message={state === 'expired' ? 'Hết thời gian chờ quét thẻ.' : ENROLL_ERRORS[enrollment!.error || ''] || 'Chưa gán được thẻ.'}
      action={<Button size="small" onClick={() => void start()} loading={busy}>Quét lại</Button>} />}
    <details className="section-title"><summary className="muted">Không quét được? Nhập UID thủ công</summary>
      <Space.Compact style={{ width: '100%', marginTop: 8 }}>
        <Input aria-label="UID thẻ" placeholder="VD: FB:6E:4E:06" value={manual} onChange={e => setManual(e.target.value)} onPressEnter={() => manual.trim() && void assignManual()} />
        <Button type="primary" disabled={!manual.trim()} loading={busy} onClick={() => void assignManual()}>Gán</Button>
      </Space.Compact></details>
  </Modal>;
}

/** RFID card of one customer: current card, status actions and card history. */
export default function RfidCard({ makh }: { makh: number }) {
  const { message, modal } = App.useApp();
  const [data, setData] = useState<CardsResponse>();
  const [devices, setDevices] = useState<string[]>();
  const [error, setError] = useState('');
  const [enrolling, setEnrolling] = useState(false);
  async function load() {
    setError('');
    try {
      const [cards, dev] = await Promise.all([api<CardsResponse>(`/api/admin/customers/${makh}/rfid-cards`),
        api<{ devices: string[] }>('/api/admin/rfid/devices')]);
      setData(cards); setDevices(dev.devices);
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { void load(); }, [makh]); // eslint-disable-line react-hooks/exhaustive-deps

  function change(card: RfidCardRow, status: RfidStatus, title: string, content: string, danger = false) {
    modal.confirm({ title, content, okText: 'Xác nhận', cancelText: 'Quay lại', okButtonProps: { danger }, autoFocusButton: 'cancel',
      onOk: async () => { try { const r = await patch<{ msg: string }>(`/api/admin/rfid-cards/${card.id}`, { status }); message.success(r.msg); await load(); }
        catch (e) { message.error((e as Error).message); } } });
  }
  if (error) return <Alert type="error" showIcon message={error} action={<Button size="small" onClick={() => void load()}>Thử lại</Button>} />;
  if (!data || !devices) return <Skeleton active />;
  const current = data.current;
  return <>
    {!devices.length && <Alert type="info" showIcon className="section-title" message="Chưa cấu hình đầu đọc RFID (IOT_DEVICE_KEYS). Vẫn có thể nhập UID thủ công." />}
    {current ? <Descriptions column={1} size="small" items={[
      { key: 'uid', label: 'UID', children: <code>{current.uid}</code> },
      { key: 'status', label: 'Trạng thái', children: <Tag color={rfidStatus[current.status].color}>{rfidStatus[current.status].label}</Tag> },
      { key: 'since', label: 'Gán lúc', children: when(current.created_at) },
      { key: 'used', label: 'Quét gần nhất', children: when(current.last_used_at) }]} />
      : <Empty description="Khách chưa có thẻ RFID" />}
    <Space wrap className="section-title">
      <Button type="primary" onClick={() => setEnrolling(true)}>{current ? 'Đổi thẻ' : 'Gán thẻ'}</Button>
      {current?.status === 'active' && <Button onClick={() => change(current, 'locked', 'Khóa thẻ tạm thời?', 'Thẻ không check-in được cho đến khi mở khóa.')}>Khóa thẻ</Button>}
      {current?.status === 'locked' && <Button onClick={() => change(current, 'active', 'Mở khóa thẻ?', 'Khách dùng lại được thẻ để check-in.')}>Mở khóa</Button>}
      {current && <Button danger onClick={() => change(current, 'lost', 'Báo mất thẻ?', 'Thẻ bị vô hiệu vĩnh viễn. Gán thẻ mới cho khách nếu cần.', true)}>Báo mất</Button>}
      {current && <Button danger onClick={() => change(current, 'revoked', 'Gỡ thẻ khỏi khách?', 'Thẻ không còn gắn với khách này và có thể gán cho khách khác.', true)}>Gỡ thẻ</Button>}
    </Space>
    {data.cards.length > (current ? 1 : 0) && <><h3 className="section-title">Lịch sử thẻ</h3>
      <ul className="history-list">{data.cards.filter(c => c.id !== current?.id).map(c => <li key={c.id}>
        <div><code>{c.uid}</code><div className="muted">Gán {when(c.created_at)}{c.revoked_at ? ` · ngừng ${when(c.revoked_at)}` : ''}</div></div>
        <Tag color={rfidStatus[c.status].color}>{rfidStatus[c.status].label}</Tag></li>)}</ul></>}
    {enrolling && <EnrollDialog makh={makh} devices={devices} replacing={!!current} onClose={() => { setEnrolling(false); void load(); }}
      onDone={() => { setEnrolling(false); void load(); }} />}
  </>;
}
