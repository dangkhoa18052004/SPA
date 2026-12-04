import React, { useEffect, useRef, useState } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { Alert, App, Button, ConfigProvider, Descriptions, Drawer, Empty, Form, Input, Pagination, Select, Space, Table, Tag } from 'antd';
import viVN from 'antd/locale/vi_VN';
import enUS from 'antd/locale/en_US';
import { customerApi } from './api';
import { appointmentStatus, appointmentStatusLabels as appointmentLabels } from '../appointment-status';
import { customerTheme } from './theme';
import { price } from './catalog';
import { appointmentTime, invoiceAmounts } from './presentation';
import ChangeBranch, { AppointmentLocation, type BranchBooking } from './ChangeBranch';

export type Profile = {hoten: string; sdt: string; diachi: string; email: string};
type Invoice = {mahd: number; services?: string[]; ngaylap: string; tongtien: string; payable_amount?: string; original_total?: string; reward_discount?: string; loyalty_discount?: string; trangthai: string; chitiet?: {tendv: string; soluong: number; dongia: string; thanhtien: string}[]};
type Appointment = BranchBooking & {dichvu: string; nhanvien?: string; ghichu?: string; trangthai: string; trangthai_vi?: string; can_cancel: boolean; can_change_services: boolean; can_change_branch?: boolean; can_review?: boolean; invoice?: Invoice; review?: unknown};
type AppointmentPage = {page:number;page_size:number;total:number;status:string;scope?:string};
export type Bridge = {setProfile: (p: Profile) => void; showSection: (section: string) => void; appointments: (rows: Appointment[], page?:AppointmentPage) => void; invoices: (rows: Invoice[]) => void; error: (section: 'appointments'|'invoices', message: string) => void};
declare global {
  interface Window {
    CustomerAccount?: Bridge;
    loadUserProfile: () => Promise<void>;
    loadUserAppointments: (page?:number,status?:string,scope?:string) => Promise<void>;
    loadUserInvoices: () => Promise<void>;
    switchSection: (name: string) => void;
    cancelAppointment: (id: number, confirmed?: boolean) => Promise<void>;
    openChangeServices: (id: number) => Promise<void>;
    openReviewModal: (id: number) => void;
  }
}
const roots = new Map<string, Root>();
const theme = customerTheme();
let profile: Profile | undefined;
function AccountLanguage({children}: {children: React.ReactNode}) {
  const [language, setLanguage] = useState(() => window.CustomerLanguage?.get() || 'vi');
  useEffect(() => {
    const update = () => setLanguage(window.CustomerLanguage?.get() || 'vi');
    window.addEventListener('spa:languagechange', update);
    return () => window.removeEventListener('spa:languagechange', update);
  }, []);
  return <ConfigProvider theme={theme} locale={language === 'en' ? enUS : viVN}><App>{children}</App></ConfigProvider>;
}
function render(id: string, content: React.ReactNode, list = false) {
  const node = document.getElementById(id);
  if (!node) return;
  let root = roots.get(id);
  if (!root) { root = createRoot(node); roots.set(id, root); }
  const app = <AccountLanguage>{content}</AccountLanguage>;
  root.render(list ? <li className="customer-react-list-item">{app}</li> : app);
}
function EditProfile({user}: {user: Profile}) {
  const [form] = Form.useForm();
  const [status, setStatus] = useState<{type:'success'|'error'; text:string}>();
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  useEffect(() => { form.setFieldsValue(user); }, [form, user]);
  return <Form form={form} layout="vertical" onFinish={async values => {
    if (lock.current) return;
    lock.current = true; setBusy(true); setStatus(undefined);
    try {
      await customerApi('/api/profile/update', {method:'PUT',body:JSON.stringify(values)});
      await window.loadUserProfile(); setStatus({type:'success',text:'Đã lưu thông tin của bạn.'});
    } catch (error) { setStatus({type:'error',text:(error as Error).message}); }
    finally {lock.current=false;setBusy(false);}
  }}>
    {status && <Alert type={status.type} message={status.text} showIcon role="status" />}
    <Form.Item label="Họ và tên" name="hoten" rules={[{required:true,message:'Vui lòng nhập họ và tên.'}]}><Input autoComplete="name" /></Form.Item>
    <Form.Item label="Số điện thoại" name="sdt"><Input type="tel" autoComplete="tel" /></Form.Item>
    <Form.Item label="Địa chỉ" name="diachi"><Input autoComplete="street-address" /></Form.Item>
    <Space wrap><Button type="primary" htmlType="submit" loading={busy}>Lưu thay đổi</Button><Button disabled={busy} onClick={()=>window.switchSection('info')}>Quay lại tài khoản</Button></Space>
  </Form>;
}
function PasswordForm() {
  const [form] = Form.useForm();
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [status,setStatus] = useState<{type:'success'|'error';text:string}>();
  return <Form form={form} layout="vertical" onFinish={async values=>{
    if(lock.current)return;lock.current=true;setBusy(true);setStatus(undefined);
    try {
      // A wrong current password is a business 401, not an expired JWT.
      const response=await window.CustomerAuth.fetch('/api/profile/change-password',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({matkhau_cu:values.old,matkhau_moi:values.password})});
      const result=await response.json();
      if(!response.ok||!result.success)throw new Error(result.message||result.msg||'Chưa đổi được mật khẩu.');
      form.resetFields();window.CustomerAuth.redirectToLogin('Đã đổi mật khẩu. Vui lòng đăng nhập lại.');
    }catch(error){setStatus({type:'error',text:(error as Error).message});}
    finally{lock.current=false;setBusy(false);}
  }}>
    {status&&<Alert type={status.type} message={status.text} showIcon role="status"/>}
    <Form.Item name="old" label="Mật khẩu hiện tại" rules={[{required:true,message:'Vui lòng nhập mật khẩu hiện tại.'}]}><Input.Password autoComplete="current-password"/></Form.Item>
    <Form.Item name="password" label="Mật khẩu mới" rules={[{required:true,message:'Vui lòng nhập mật khẩu mới.'},{min:12,max:128,message:'Mật khẩu từ 12 đến 128 ký tự.'}]}><Input.Password autoComplete="new-password"/></Form.Item>
    <Form.Item name="confirm" label="Nhập lại mật khẩu mới" dependencies={['password']} rules={[{required:true,message:'Vui lòng nhập lại mật khẩu.'},({getFieldValue})=>({validator:(_,v)=>v===getFieldValue('password')?Promise.resolve():Promise.reject(new Error('Mật khẩu chưa khớp.'))})]}><Input.Password autoComplete="new-password"/></Form.Item>
    <Button type="primary" htmlType="submit" loading={busy}>Đổi mật khẩu</Button>
  </Form>;
}
function useMobile(maxWidth = 767) {
  const [mobile,setMobile]=useState(()=>matchMedia(`(max-width:${maxWidth}px)`).matches);
  useEffect(()=>{const media=matchMedia(`(max-width:${maxWidth}px)`);const update=()=>setMobile(media.matches);media.addEventListener('change',update);return()=>media.removeEventListener('change',update);},[maxWidth]);
  return mobile;
}
const date=appointmentTime;
function Appointments({rows,page}:{rows:Appointment[];page?:AppointmentPage}) {
  const [filter,setFilter]=useState('all');
  const [error,setError]=useState('');
  const [detail,setDetail]=useState<Appointment>();
  const [changingBranch,setChangingBranch]=useState<Appointment>();
  const {modal}=App.useApp();
  const mobile=useMobile();
  const visible=page?rows:rows.filter(row=>filter==='all'||appointmentStatus(row.trangthai)===filter);
  const status=(row:Appointment)=><Tag>{appointmentLabels[appointmentStatus(row.trangthai)]||row.trangthai_vi||'Không xác định'}</Tag>;
  const actions=(row:Appointment)=><Space wrap>
    <Button onClick={()=>setDetail(row)}>Chi tiết</Button>
    {row.can_change_services&&<Button onClick={()=>window.openChangeServices(row.malh)}>Đổi dịch vụ</Button>}
    {row.can_change_branch&&<Button onClick={()=>setChangingBranch(row)}>Đổi cơ sở</Button>}
    {row.invoice?.trangthai==='Chưa thanh toán'&&['pending','confirmed'].includes(row.trangthai)&&<Button onClick={()=>{setError('');void window.LoyaltyPayment.openCustomerInvoice(row.invoice!.mahd).catch(e=>setError(e.message));}}>Thanh toán</Button>}
    {row.trangthai==='completed'&&<Button onClick={()=>window.openReviewModal(row.malh)}>Đánh giá</Button>}
    {row.can_cancel&&<Button danger onClick={()=>modal.confirm({title:'Hủy lịch hẹn này?',content:'Spa sẽ cập nhật lịch hẹn và hoàn lượt gói đang giữ theo điều kiện của lịch.',okText:'Hủy lịch',cancelText:'Giữ lịch',okButtonProps:{danger:true},onOk:()=>window.cancelAppointment(row.malh,true)})}>Hủy lịch</Button>}
  </Space>;
  return <>
    <div className="account-appointment-tabs" role="group" aria-label="Nhóm lịch hẹn">{[['all','Tất cả lịch hẹn'],['upcoming','Sắp tới'],['history','Lịch sử']].map(([value,label])=><Button key={value} type={(page?.scope || 'all') === value ? 'primary' : 'default'} aria-pressed={(page?.scope || 'all') === value} onClick={()=>void window.loadUserAppointments(1,'all',value)}>{label}</Button>)}</div>
    <Space className="customer-account-toolbar" wrap><label htmlFor="appointment-filter">Trạng thái</label><Select id="appointment-filter" aria-label="Trạng thái lịch hẹn" value={page?.status||filter} onChange={value=>{setFilter(value);if(page)void window.loadUserAppointments(1,value,page.scope || 'all');}} options={[{value:'all',label:'Tất cả trạng thái'},...Object.entries(appointmentLabels).map(([value,label])=>({value,label}))]}/><Button onClick={()=>window.loadUserAppointments()}>Tải lại</Button></Space>
    <p className="account-appointment-results" role="status" data-testid="appointment-results">{page ? `Hiển thị ${page.total ? (page.page - 1) * page.page_size + 1 : 0}–${Math.min(page.page * page.page_size,page.total)} / ${page.total} lịch hẹn` : `${visible.length} lịch hẹn`} · {page?.scope === 'upcoming' ? 'Sắp tới' : page?.scope === 'history' ? 'Lịch sử' : 'Tất cả lịch hẹn'}</p>
    {error&&<Alert type="error" message={error} role="alert"/>}
    {mobile?<div className="customer-account-cards">{visible.length?visible.map(row=><article key={row.malh}><h3>{row.dichvu||`Lịch hẹn #${row.malh}`}</h3>{status(row)}<p>{date(row.ngaygio)}</p><p><AppointmentLocation booking={row}/></p><p>Lịch hẹn #{row.malh} · {row.nhanvien||'Spa sắp xếp'}</p>{actions(row)}</article>):<Empty description="Không có lịch hẹn phù hợp"/>}</div>:
    <Table rowKey="malh" dataSource={visible} pagination={page?false:{pageSize:8,hideOnSinglePage:true}} scroll={{x:640}} columns={[{title:'Dịch vụ / thời gian',key:'service',render:(_,row)=><><strong>{row.dichvu}</strong><p>{date(row.ngaygio)}</p><p><AppointmentLocation booking={row}/></p><small>Lịch hẹn #{row.malh} · {row.nhanvien||'Spa sắp xếp'}</small></>},{title:'Trạng thái',key:'status',render:(_,row)=>status(row)},{title:'Thao tác',key:'actions',render:(_,row)=>actions(row)}]}/>}
    {page&&page.total>page.page_size&&<Pagination current={page.page} pageSize={page.page_size} total={page.total} showSizeChanger={false} onChange={value=>void window.loadUserAppointments(value,page.status,page.scope || 'all')}/>}
    <Drawer title={detail?`Lịch hẹn #${detail.malh}`:'Chi tiết lịch hẹn'} open={!!detail} onClose={()=>setDetail(undefined)} width={520}>
      {detail&&<Descriptions column={1} items={[{key:'service',label:'Dịch vụ',children:detail.dichvu},{key:'date',label:'Thời gian',children:date(detail.ngaygio)},{key:'branch',label:'Cơ sở',children:<AppointmentLocation booking={detail}/>},{key:'staff',label:'Nhân viên',children:detail.nhanvien||'Spa sắp xếp'},{key:'status',label:'Trạng thái',children:status(detail)},{key:'note',label:'Ghi chú',children:detail.ghichu||'Không có'}]}/>}
    </Drawer>
    <ChangeBranch booking={changingBranch} onClose={()=>setChangingBranch(undefined)} onSaved={()=>{setChangingBranch(undefined);setDetail(undefined);void window.loadUserAppointments(page?.page || 1,page?.status || filter,page?.scope || 'all');}} />
  </>;
}
function InvoiceTotals({invoice}:{invoice:Invoice}) {
  const {total,paid,due}=invoiceAmounts(invoice);
  return <dl className="invoice-totals"><div><dt>Tổng thanh toán</dt><dd>{price(total)}</dd></div><div><dt>Đã trả</dt><dd>{price(paid)}</dd></div><div><dt>Còn phải trả</dt><dd><strong>{price(due)}</strong></dd></div></dl>;
}
function Invoices({rows}:{rows:Invoice[]}) {
  const [filter,setFilter]=useState('all');
  const [detail,setDetail]=useState<Invoice>();
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  const compact=useMobile(1199);
  const request=useRef<AbortController>();
  useEffect(()=>()=>request.current?.abort(),[]);
  const view=async(id:number)=>{request.current?.abort();const controller=new AbortController();request.current=controller;setLoading(true);setError('');try{const data=await customerApi<Invoice>(`/api/payment/invoices/${id}`,{signal:controller.signal});if(!controller.signal.aborted)setDetail(data);}catch(e){if(!controller.signal.aborted)setError((e as Error).message);}finally{if(request.current===controller)setLoading(false);}};
  const actions=(row:Invoice)=><Space wrap><Button onClick={()=>view(row.mahd)}>Chi tiết</Button>{row.trangthai==='Chưa thanh toán'&&<Button type="primary" onClick={()=>window.LoyaltyPayment.openCustomerInvoice(row.mahd).catch(e=>setError(e.message))}>Tiếp tục thanh toán</Button>}</Space>;
  const visible=rows.filter(row=>filter==='all'||row.trangthai===filter);
  return <>
    <Space className="customer-account-toolbar" wrap><label htmlFor="invoice-filter">Trạng thái</label><Select id="invoice-filter" value={filter} onChange={setFilter} options={[{value:'all',label:'Tất cả'},...['Chưa thanh toán','Đã thanh toán','Đã hủy'].map(value=>({value,label:value}))]}/><Button onClick={()=>window.loadUserInvoices()}>Tải lại</Button></Space>
    {error&&<Alert type="error" message={error} role="alert"/>}{loading&&<p role="status">Đang tải chi tiết hóa đơn…</p>}
    {compact?<div className="customer-account-cards customer-invoice-cards">{visible.length?visible.map(row=><article key={row.mahd}><h3>{row.services?.join(', ') || `Hóa đơn #${row.mahd}`}</h3><p>{date(row.ngaylap)}</p><Tag>{row.trangthai}</Tag><p className="invoice-reference">Hóa đơn #{row.mahd}</p><InvoiceTotals invoice={row}/>{actions(row)}</article>):<Empty description="Chưa có hóa đơn phù hợp"/>}</div>:
    <Table className="customer-invoice-table" rowKey="mahd" tableLayout="fixed" dataSource={visible} pagination={{pageSize:8,hideOnSinglePage:true}} columns={[{title:'Dịch vụ / hóa đơn',key:'invoice',width:'23%',render:(_,row)=><><strong>{row.services?.join(', ') || `Hóa đơn #${row.mahd}`}</strong><p>{date(row.ngaylap)}</p><small>Hóa đơn #{row.mahd}</small></>},{title:'Thanh toán',key:'amount',width:'31%',render:(_,row)=><InvoiceTotals invoice={row}/>},{title:'Trạng thái',dataIndex:'trangthai',width:'19%',render:value=><Tag>{value}</Tag>},{title:'Thao tác',key:'actions',width:'27%',render:(_,row)=>actions(row)}]}/>}
    <Drawer title={detail?`Hóa đơn #${detail.mahd}`:'Chi tiết hóa đơn'} open={!!detail} onClose={()=>setDetail(undefined)} width={520}>
      {detail&&<><Descriptions column={1} items={[{key:'status',label:'Trạng thái',children:detail.trangthai},{key:'total',label:'Tạm tính',children:price(detail.original_total??detail.tongtien)},{key:'voucher',label:'Giảm bằng voucher',children:price(detail.reward_discount??0)},{key:'points',label:'Giảm bằng điểm',children:price(detail.loyalty_discount??0)},{key:'total-due',label:'Tổng thanh toán',children:price(invoiceAmounts(detail).total)},{key:'paid',label:'Đã trả',children:price(invoiceAmounts(detail).paid)},{key:'due',label:'Còn phải trả',children:<strong>{price(invoiceAmounts(detail).due)}</strong>}]}/>{detail.chitiet?.map((line,i)=><p key={i}>{line.tendv} · {line.soluong} × {price(line.dongia)}</p>)}</>}
    </Drawer>
  </>;
}
export const customerAccount: Bridge={
  setProfile(user){profile=user;if(document.getElementById('edit-section')?.classList.contains('active'))this.showSection('edit');},
  showSection(section){if(section==='edit'&&profile)render('customer-edit-root',<EditProfile user={profile}/>);if(section==='password')render('customer-password-root',<PasswordForm/>);},
  appointments(rows,page){render('appointmentsList',<Appointments rows={rows} page={page}/>,true);},
  invoices(rows){render('invoicesList',<Invoices rows={rows}/>,true);},
  error(section,message){render(section==='appointments'?'appointmentsList':'invoicesList',<Alert type="error" message={message} action={<Button onClick={()=>section==='appointments'?window.loadUserAppointments():window.loadUserInvoices()}>Thử lại</Button>}/>,true);},
};
window.addEventListener('pagehide',()=>{roots.forEach(root=>root.unmount());roots.clear();});
