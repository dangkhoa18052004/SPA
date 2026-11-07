import { useState } from 'react';
import { Button, Card, Empty, Input, Select, Space, Statistic, Table, Tag } from 'antd';
import { ResourceState, useResource } from './components';
import type { Me } from './types';
import DashboardDetails from './admin/care/DashboardDetails';

type Appointment = { malh: number; ngaygio: string; khachhang_hoten: string; dichvu_ten: string;
  nhanvien_hoten?: string; trangthai: string; trangthai_vi: string };
const today = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
const time = (value: string) => value.slice(11, 16);
const color: Record<string, string> = { pending: 'gold', confirmed: 'blue', in_progress: 'cyan', completed: 'green', cancelled: 'default' };

function DailySchedule({ role, employeePortal }: { role: string; employeePortal?: boolean }) {
  const staff = role === 'staff';
  const resource = useResource<{ appointments: Appointment[] }>(`/api/dashboard/appointments/${staff ? 'my-schedule-today' : 'today'}`);
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const rows = resource.data?.appointments || [];
  const pending = rows.filter(r => r.trangthai === 'pending').length;
  const progress = rows.filter(r => r.trangthai === 'in_progress').length;
  const visible = rows.filter(r => (!status || r.trangthai === status) && `${r.khachhang_hoten} ${r.dichvu_ten} ${r.nhanvien_hoten || ''}`.toLocaleLowerCase('vi').includes(search.toLocaleLowerCase('vi')));
  const href = staff ? employeePortal ? '/employee/appointments' : '/admin/appointments' : '/admin/appointments';
  const detailHref = (row: Appointment) => `${href}?view=${row.malh}`;
  const badge = (row: Appointment) => <Tag color={color[row.trangthai]}>{row.trangthai_vi}</Tag>;
  return <section><div className="section-toolbar"><h2>{staff ? 'Lịch khách của tôi hôm nay' : 'Lịch hẹn hôm nay'}</h2><Space wrap><Button onClick={resource.reload}>Làm mới</Button><Button href={href}>Xem tất cả lịch hẹn</Button></Space></div>
    <ResourceState {...resource} />
    {!resource.loading && !resource.error && <>
      <div className="appointment-summary"><Card><Statistic title="Tổng lịch hôm nay" value={rows.length} /></Card><Card><Statistic title="Chờ xác nhận" value={pending} /></Card><Card><Statistic title="Đang phục vụ" value={progress} /></Card></div>
      <Card className="business-revenue"><div className="business-filters"><Input aria-label="Tìm lịch hẹn" placeholder="Tìm khách, dịch vụ…" allowClear value={search} onChange={e => setSearch(e.target.value)} />
        <Select aria-label="Trạng thái lịch hẹn" value={status} onChange={setStatus} options={[{ value: '', label: 'Tất cả trạng thái' }, { value: 'pending', label: 'Chờ xác nhận' }, { value: 'confirmed', label: 'Đã xác nhận' }, { value: 'in_progress', label: 'Đang phục vụ' }, { value: 'completed', label: 'Hoàn thành' }, { value: 'cancelled', label: 'Đã hủy' }]} />
        <Button onClick={() => { setSearch(''); setStatus(''); }}>Xóa bộ lọc</Button></div>
        {visible.length ? <><div className="desktop-table"><Table rowKey="malh" dataSource={visible} pagination={{ pageSize: 10, showSizeChanger: false }} columns={[
          { title: 'Giờ', dataIndex: 'ngaygio', render: time, width: 80 }, { title: 'Khách hàng', dataIndex: 'khachhang_hoten' }, { title: 'Dịch vụ', dataIndex: 'dichvu_ten' },
          ...(!staff ? [{ title: 'Nhân viên', dataIndex: 'nhanvien_hoten' }] : []), { title: 'Trạng thái', render: (_: unknown, row: Appointment) => badge(row) },
          { title: 'Thao tác', render: (_: unknown, row: Appointment) => <Button href={detailHref(row)}>Mở lịch hẹn</Button> }]} /></div>
          <div className="mobile-cards">{visible.map(row => <article className="business-appointment" key={row.malh}><div className="card-head"><strong>{time(row.ngaygio)} · #{row.malh}</strong>{badge(row)}</div><h3>{row.khachhang_hoten}</h3><p>{row.dichvu_ten}</p>{!staff && <p className="muted">{row.nhanvien_hoten || 'Chưa phân công'}</p>}<Button href={detailHref(row)}>Mở lịch hẹn</Button></article>)}</div>
        </> : <Empty description={rows.length ? 'Không có lịch khớp bộ lọc' : 'Hôm nay chưa có lịch hẹn'} />}
      </Card></>}
  </section>;
}

export default function BusinessDashboard({ me }: { me: Me }) {
  const finance = ['admin', 'manager'].includes(me.user.role);
  const frontDesk = me.user.role === 'letan';
  const internal = finance || frontDesk;
  const employeePortal = me.features.employee_portal;
  return <><div className="page-heading"><span className="eyebrow">{today().split('-').reverse().join('/')}</span><h1>Tổng quan công việc</h1><p>{finance ? 'Lịch phục vụ và kết quả kinh doanh của spa.' : frontDesk ? 'Theo dõi lịch khách để chuẩn bị đón tiếp.' : 'Các lịch khách đã được phân công cho bạn.'}</p></div>
      <Space wrap className="business-shortcuts"><Button type="primary" href={internal ? '/admin/appointments' : employeePortal ? '/employee/appointments' : '/admin/appointments'}>{internal ? 'Quản lý lịch hẹn' : 'Lịch hẹn của tôi'}</Button>
        {employeePortal && <Button href="/employee/attendance">Chấm công hôm nay</Button>}{finance && employeePortal && <Button href="/admin/operations/attendance">Duyệt công</Button>}
        {internal && <Button href="/admin/package-sales">Bán gói tại quầy</Button>}</Space>
      <DailySchedule role={me.user.role} employeePortal={employeePortal} />{finance && <DashboardDetails />}
    </>;
}
