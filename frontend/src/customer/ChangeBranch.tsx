import { useEffect, useState } from 'react';
import { Alert, App, Button, Drawer, Form, Select, Space, Spin } from 'antd';
import { customerApi } from './api';
import { appointmentTime } from './presentation';

type Location = { id: number; name: string; address: string; map_url: string; hours?: string };
export type BranchBooking = { malh: number; ngaygio: string; branch_id?: number | null; branch_name?: string; branch_address?: string | null; branch_map_url?: string | null };

export function AppointmentLocation({ booking }: { booking: BranchBooking }) {
  const text = [booking.branch_name || 'Chưa gắn cơ sở', booking.branch_address].filter(Boolean).join(' · ');
  return <span>{booking.branch_map_url ? <a href={booking.branch_map_url} target="_blank" rel="noopener noreferrer">{text}</a> : text}</span>;
}

export default function ChangeBranch({ booking, onClose, onSaved }: { booking?: BranchBooking; onClose: () => void; onSaved: () => void }) {
  const [locations, setLocations] = useState<Location[]>([]);
  const [target, setTarget] = useState<number>();
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const { message } = App.useApp();
  useEffect(() => {
    if (!booking) return;
    const controller = new AbortController();
    setTarget(undefined); setError(''); setLocations([]); setLoading(true);
    customerApi<{ branches: Location[] }>('/api/appointments/branches', { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setLocations(data.branches); })
      .catch(e => { if (!controller.signal.aborted) setError(e.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [booking?.malh]);
  const location = locations.find(item => item.id === target);
  async function save() {
    if (!booking || !target || busy) return;
    setBusy(true); setError('');
    try {
      await customerApi(`/api/appointments/${booking.malh}/branch`, { method: 'PUT', body: JSON.stringify({ branch_id: target }) });
      message.success(`Đã chuyển lịch hẹn sang ${location?.name || 'cơ sở mới'}.`);
      onSaved();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return <Drawer title={booking ? `Đổi cơ sở · Lịch hẹn #${booking.malh}` : 'Đổi cơ sở'} open={!!booking} width={520}
    maskClosable={!busy} onClose={() => { if (!busy) onClose(); }}
    footer={<Space><Button disabled={busy} onClick={onClose}>Giữ cơ sở hiện tại</Button><Button type="primary" loading={busy} disabled={!location || location.id === booking?.branch_id || loading} onClick={save}>Xác nhận đổi cơ sở</Button></Space>}>
    {booking && <><p><strong>{appointmentTime(booking.ngaygio)}</strong></p><p>Cơ sở hiện tại: <AppointmentLocation booking={booking} /></p>
      <Alert type="info" showIcon message="Giữ nguyên giờ hẹn và dịch vụ. Nhân viên phục vụ được cập nhật theo cơ sở mới." />
      {error && <Alert style={{ marginTop: 16 }} type="error" showIcon message={error} role="alert" />}
      {loading ? <Spin style={{ marginTop: 16 }} /> : <Form style={{ marginTop: 16, display: 'block' }} layout="vertical" disabled={busy}>
        <Form.Item label="Cơ sở mới" required><Select aria-label="Cơ sở mới" placeholder="Chọn cơ sở" value={target} onChange={setTarget}
          options={locations.map(item => ({ value: item.id, label: `${item.name} · ${item.address}`, disabled: item.id === booking.branch_id }))} /></Form.Item>
        {location && <><p><a href={location.map_url} target="_blank" rel="noopener noreferrer">{location.name} · {location.address}</a></p>{location.hours && <p>{location.hours}</p>}</>}
      </Form>}</>}
  </Drawer>;
}
