import { useEffect, useState } from 'react';
import { Alert, App, Button, Empty, Modal, Select, Skeleton, Space } from 'antd';
import { api, ApiError, post } from '../../api';
import { dateTime } from './model';
import type { AppointmentDetail } from './model';

type Candidate = { manv: number; hoten: string; chuyenmon: string | null; appointment_count: number };

/**
 * Reassigns the technician (e.g. the booked one is absent today). Only staff with a shift covering the
 * slot and no overlapping booking are offered; the server re-checks that plus the appointment status.
 * Commission follows whoever is assigned when the appointment is completed.
 */
export function ChangeStaff({ malh, onClose, onSaved }: { malh: number | null; onClose: () => void; onSaved: () => void }) {
  const { message } = App.useApp();
  const [detail, setDetail] = useState<AppointmentDetail>();
  const [candidates, setCandidates] = useState<Candidate[]>();
  const [pick, setPick] = useState<number>();
  const [error, setError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    setDetail(undefined); setCandidates(undefined); setPick(undefined); setError(''); setSaveError('');
    if (malh === null) return;
    (async () => {
      try {
        const apt = (await api<{ appointment: AppointmentDetail }>(`/api/admin/appointments/${malh}`)).appointment;
        if (!active) return;
        setDetail(apt);
        const query = new URLSearchParams({ ngaygio: apt.ngaygio.slice(0, 16), madv_list: apt.services.map(s => s.madv).join(',') });
        if (apt.branch_id) query.set('branch_id', String(apt.branch_id));
        const r = await api<{ available_staff: Candidate[] }>(`/api/admin/staff/available?${query}`);
        if (active) setCandidates(r.available_staff.filter(s => s.manv !== apt.nhanvien?.manv));
      } catch (e) { if (active) setError((e as Error).message); }
    })();
    return () => { active = false; };
  }, [malh]);

  async function save() {
    if (malh === null || pick === undefined || busy) return;
    setBusy(true); setSaveError('');
    try {
      const r = await post<{ msg: string }>(`/api/admin/appointments/${malh}/assign`, { manv: pick });
      message.success(r.msg); onSaved(); onClose();
    } catch (e) {
      const err = e as ApiError;
      const conflicts = (err.data?.conflicts || []) as { ngaygio?: string; ketthuc?: string; dichvu?: string }[];
      setSaveError(err.message + (conflicts.length ? ` Trùng: ${conflicts.map(c => `${c.ngaygio || ''}–${c.ketthuc || ''} ${c.dichvu || ''}`).join('; ')}` : ''));
    } finally { setBusy(false); }
  }

  return <Modal open={malh !== null} onCancel={() => { if (!busy) onClose(); }} maskClosable={!busy} destroyOnHidden
    title={malh !== null ? `Đổi nhân viên – lịch #${malh}` : ''}
    footer={<Space><Button onClick={onClose} disabled={busy}>Quay lại</Button>
      <Button type="primary" onClick={save} loading={busy} disabled={pick === undefined}>Đổi nhân viên</Button></Space>}>
    {error ? <Alert type="error" showIcon message={error} /> : !detail || !candidates ? <Skeleton active /> : <>
      <p className="muted">{detail.khachhang?.hoten || 'Khách'} · {dateTime(detail.ngaygio)} · {detail.services.map(s => s.tendv).join(', ') || 'Không có dịch vụ'}</p>
      <p>Đang phụ trách: <strong>{detail.nhanvien?.hoten || 'Chưa gán'}</strong></p>
      {candidates.length ? <Select aria-label="Nhân viên mới" style={{ width: '100%' }} placeholder="Chọn nhân viên thay thế" value={pick} onChange={setPick}
        options={candidates.map(s => ({ value: s.manv, label: `${s.hoten} · ${s.chuyenmon || 'Nhân viên'} · ${s.appointment_count} lịch trong ngày` }))} />
        : <Empty description="Không có nhân viên nào có ca và rảnh trong khung giờ này" />}
      <Alert className="section-title" type="info" showIcon
        message="Hoa hồng dịch vụ sẽ tính cho nhân viên được gán lúc bấm Hoàn thành." />
      {saveError && <Alert className="section-title" type="error" showIcon message={saveError} />}
    </>}
  </Modal>;
}
