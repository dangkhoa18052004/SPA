import { useEffect, useRef, useState } from 'react';
import { Alert, App, Badge, Button, Card, Collapse, Empty, Input, Pagination, Result, Select, Space } from 'antd';
import { ApiError, api, post, put } from '../../api';
import { ResourceState, useResource } from '../../components';
import { useQuery, isPlainClick, navigate } from '../../router';
import type { Me } from '../../types';
import { useChatConversations } from '../../chat-state';
import { fold, vnd } from '../booking/model';
import { reconcileMessage, richMessage, utcDate } from './model';
import type { ChatMessage, Conversation } from './model';
import { BookingDrawer } from '../booking/BookingDrawer';
import type { AdminService } from '../booking/model';
import './care.css';
import '../booking/booking.css';

type Saved = { text: string; pending?: { text: string; baseline: number[] } };
function read(key: string): Saved { try { const v = JSON.parse(sessionStorage.getItem(key) || '{}'); return v && typeof v.text === 'string' ? v : { text: '' }; } catch { return { text: '' }; } }
function write(key: string, value: Saved) { try { sessionStorage.setItem(key, JSON.stringify(value)); } catch { /* A storage limit must not interrupt sending. */ } }
function MessageContent({ text, onBook, bookingBusy }: { text: string; onBook?: (serviceId: number) => void; bookingBusy: boolean }) {
  const rich = richMessage(text);
  const serviceId = 'serviceId' in rich ? rich.serviceId : undefined;
  return <>{rich.image && <img src={rich.image} alt={'name' in rich ? rich.name : 'Ảnh trong tin nhắn'} loading="lazy" onError={e => { e.currentTarget.style.display = 'none'; }} />}{'name' in rich && <><p><b>{rich.name}</b><br />{vnd(rich.price!)} · {rich.duration} phút</p>
    {onBook && typeof serviceId === 'number' && Number.isSafeInteger(serviceId) && serviceId > 0 && <Button type="primary" block className="care-message-book" disabled={bookingBusy} onClick={() => onBook(serviceId)}>Đặt lịch ngay</Button>}</>}<span>{rich.text}</span></>;
}
export function Thread({ conversation, me, close, refresh, compact = false }: { conversation: Conversation; me: Me; close: () => void; refresh: () => void; compact?: boolean }) {
  const id = conversation.maht; const key = `binspa-chat-draft:${me.user.id}:${id}`;
  const [saved, setSaved] = useState<Saved>(() => read(key)); const [messages, setMessages] = useState<ChatMessage[]>([]); const [error, setError] = useState('');
  const [loading, setLoading] = useState(true); const [sending, setSending] = useState(false); const [uncertain, setUncertain] = useState(!!saved.pending);
  const [booking, setBooking] = useState<{ serviceId: number; services: AdminService[] } | null>(null);
  const [bookingBusy, setBookingBusy] = useState(false); const [bookingError, setBookingError] = useState('');
  const active = useRef(true); const flight = useRef(false); const box = useRef<HTMLDivElement>(null); const savedRef = useRef(saved);
  const sendLock = useRef(false);
  const messagesRef = useRef<ChatMessage[]>([]);
  const inputId = compact ? 'floating-chat-message-input' : 'chat-message-input';
  const { modal } = App.useApp(); const desk = ['admin', 'manager', 'letan'].includes(me.user.role);
  const canBook = ['admin', 'manager', 'letan', 'staff'].includes(me.user.role) && me.features.admin_booking && !!conversation.makh;
  const canViewCustomer = desk && me.features.admin_booking && !!conversation.makh;
  async function bookService(serviceId: number) {
    if (bookingBusy || !canBook) return;
    setBookingBusy(true); setBookingError('');
    try {
      const data = await api<AdminService[] | { services: AdminService[] }>('/api/admin/services?images=url');
      if (!active.current) return;
      const services = Array.isArray(data) ? data : data.services;
      if (!services.some(service => service.madv === serviceId && service.active !== false)) {
        setBookingError('Dịch vụ này hiện không còn nhận đặt lịch. Vui lòng chọn dịch vụ khác.'); return;
      }
      setBooking({ serviceId, services });
    } catch (e) { if (active.current) setBookingError((e as Error).message); }
    finally { if (active.current) setBookingBusy(false); }
  }
  function persist(next: Saved) { savedRef.current = next; setSaved(next); write(key, next); }
  async function load() {
    if (flight.current || document.visibilityState !== 'visible') return;
    flight.current = true;
    try {
      const cursor = messagesRef.current.reduce((last, m) => Math.max(last, m.matn), 0);
      const data = await api<{ messages: ChatMessage[] }>(`/api/chat/conversations/${id}/messages${cursor ? `?after_id=${cursor}` : ''}`);
      if (!active.current) return;
      const nearBottom = !box.current || box.current.scrollHeight - box.current.scrollTop - box.current.clientHeight < 100;
      const merged = cursor ? [...messagesRef.current, ...data.messages] : data.messages;
      messagesRef.current = merged;
      if (data.messages.length || !cursor) setMessages(merged); setError(''); setLoading(false);
      const pending = savedRef.current.pending;
      if (pending && reconcileMessage(merged, pending.baseline, pending.text, me.user.id).length === 1) {
        persist({ text: '' }); setUncertain(false);
      }
      if (nearBottom) window.setTimeout(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, 50);
      refresh();
    } catch (e) { if (active.current) { setError((e as Error).message); setLoading(false); if (e instanceof ApiError && [401, 403, 404].includes(e.status)) { messagesRef.current = []; setMessages([]); } } } finally { flight.current = false; }
  }
  useEffect(() => {
    active.current = true; void load();
    const resume = () => { if (document.visibilityState === 'visible') void load(); };
    document.addEventListener('visibilitychange', resume);
    const timer = window.setInterval(resume, 5000);
    return () => { active.current = false; window.clearInterval(timer); document.removeEventListener('visibilitychange', resume); };
  }, [id]);
  async function send() {
    const text = (savedRef.current.text || '').trim(); if (!text || sendLock.current || sending || uncertain || loading || error) return;
    sendLock.current = true;
    const pending = { text, baseline: messages.map(m => m.matn) }; persist({ text, pending }); setSending(true);
    try { await post(`/api/chat/conversations/${id}/messages`, { noidung: text }); write(key, { text: '' }); if (active.current) { persist({ text: '' }); setUncertain(false); await load(); } }
    catch (e) {
      // Unknown outcomes are read back first. Never automatically repeat a message POST.
      if (e instanceof ApiError && e.status >= 400 && e.status < 500) {
        write(key, { text }); if (active.current) { persist({ text }); setUncertain(false); setError((e as Error).message); }
      } else if (active.current) { setUncertain(true); setError((e as Error).message); await load(); }
    } finally { sendLock.current = false; if (active.current) setSending(false); }
  }
  return <><Card className="care-chat-thread">
    <div className="care-chat-header">
      <div className="care-chat-header-main">
        <Space wrap><Button className="care-chat-back" onClick={close}>← Danh sách</Button><h2>{canViewCustomer ? <a className="care-chat-customer-link" href={`/admin/customers?view=${conversation.makh}`} onClick={event => {
          if (!isPlainClick(event)) return;
          event.preventDefault();
          navigate(`/admin/customers?view=${conversation.makh}`);
        }}>{conversation.customer_name}</a> : conversation.customer_name}</h2></Space>
        <p className="care-chat-assignee">{conversation.assigned_staff_name ? `Phụ trách: ${conversation.assigned_staff_name}` : 'Hộp thư chăm sóc chung'}</p>
      </div>
      {desk && !compact && <Collapse size="small" className="care-chat-assign" items={[{ key: 'assign', label: 'Thay đổi người phụ trách', children: <Assignment conversation={conversation} refresh={refresh} /> }]} />}
    </div>
    <ResourceState loading={loading} error={error} reload={() => { void load(); }} />
    {bookingError && <Alert type="warning" showIcon message={bookingError} closable onClose={() => setBookingError('')} />}
    <div ref={box} className="care-messages" aria-label="Nội dung hội thoại" aria-live="polite">{messages.map(m => <article key={m.matn} className={`care-message${m.is_from_staff ? ' sent' : ''}`}><MessageContent text={m.noidung} bookingBusy={bookingBusy} onBook={canBook ? serviceId => void bookService(serviceId) : undefined} /><small>{m.is_from_staff ? 'Spa' : 'Khách'} · {utcDate(m.thoigian)}</small></article>)}{!loading && !messages.length && !error && <Empty description="Hội thoại chưa có tin nhắn" />}</div>
    {uncertain && <Alert showIcon type="warning" message="Chưa xác định tin nhắn đã gửi hay chưa" description="Đang đối chiếu lịch sử. Kiểm tra nội dung trước khi gửi thêm để tránh trùng tin." action={<Space direction="vertical"><Button onClick={() => { void load(); }}>Kiểm tra lại</Button><Button onClick={() => modal.confirm({ title: 'Bạn đã kiểm tra lịch sử hội thoại?', content: 'Tin vừa gửi có thể đến trễ. Chỉ tiếp tục soạn sau khi đã kiểm tra; không gửi lại nội dung đã xuất hiện.', okText: 'Đã kiểm tra, tiếp tục soạn', cancelText: 'Chờ kiểm tra thêm', onOk: () => { persist({ text: savedRef.current.text }); setUncertain(false); setError(''); } })}>Tiếp tục soạn sau khi kiểm tra</Button></Space>} />}
    <div className="care-compose"><label htmlFor={inputId}>Tin nhắn cho khách</label><Input.TextArea id={inputId} value={saved.text || ''} disabled={sending || uncertain} autoSize={{ minRows: 1, maxRows: 4 }} maxLength={5000} placeholder="Nhập tin nhắn..." onChange={e => persist({ text: e.target.value })} onKeyDown={event => {
      if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing || event.keyCode === 229) return;
      event.preventDefault();
      if (!event.repeat) void send();
    }} />
      <Button className="care-compose-send" data-testid="chat-send" type="primary" shape="circle" aria-label="Gửi tin nhắn" title="Gửi tin nhắn" loading={sending} disabled={!saved.text?.trim() || uncertain || loading || !!error} onClick={() => { void send(); }} icon={<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><path d="M21.7 2.3a1 1 0 0 0-1.06-.23l-18 7a1 1 0 0 0 .05 1.88l6.68 2.23 2.23 6.68a1 1 0 0 0 1.88.05l7-18a1 1 0 0 0-.23-1.06ZM11.1 12.9l-1.7-.57 8.08-6.81-6.38 7.38Z" /></svg>} />
    </div>
  </Card>
    {booking && <div onKeyDown={event => event.stopPropagation()}><BookingDrawer open services={booking.services} initialCustomer={conversation.makh} initialService={booking.serviceId}
      fixedCustomer={{ makh: conversation.makh!, hoten: conversation.customer_name }}
      onClose={() => setBooking(null)} onCreated={() => { setBooking(null); refresh(); }} /></div>}
  </>;
}
function Assignment({ conversation, refresh }: { conversation: Conversation; refresh: () => void }) {
  const people = useResource<{ items: { manv: number; hoten: string }[] }>('/api/admin/conversations/assignees');
  const [assigned, setAssigned] = useState<number>(); const [busy, setBusy] = useState(false); const { message } = App.useApp();
  async function assign(remove = false) { setBusy(true); try { await put(`/api/admin/conversations/${conversation.maht}/${remove ? 'unassign' : 'assign'}`, remove ? {} : { manv: assigned }); refresh(); message.success(remove ? 'Đã chuyển về hộp thư chung' : 'Đã phân người phụ trách'); } catch (e) { message.error((e as Error).message); } finally { setBusy(false); } }
  return <><ResourceState {...people} /><Space wrap><Select aria-label="Nhân viên nhận hội thoại" placeholder="Chọn kỹ thuật viên" value={assigned} onChange={setAssigned} style={{ minWidth: 180 }} options={(people.data?.items || []).map(p => ({ value: p.manv, label: p.hoten }))} /><Button disabled={!assigned} loading={busy} onClick={() => { void assign(); }}>Giao phụ trách</Button>{conversation.assigned_staff_id && <Button disabled={busy} onClick={() => { void assign(true); }}>Về hộp thư chung</Button>}</Space></>;
}
function Inbox({ me }: { me: Me }) {
  const [q, query] = useQuery(); const r = useChatConversations(me);
  const selectedId = Number(q.get('conversation')); const selected = r.data?.conversations.find(c => c.maht === selectedId);
  const rows = (r.data?.conversations || []).filter(c => (!q.get('unread') || c.unread_count > 0 || c.maht === selectedId) && fold(c.customer_name + ' ' + c.last_message).includes(fold(q.get('q') || '')));
  const [latest, setLatest] = useState<string>();
  const newest = r.data?.conversations[0];
  const stamp = newest ? `${newest.maht}:${newest.last_message_time}` : '';
  useEffect(() => { if (!r.data) return; if (latest !== undefined && latest !== stamp && Number(q.get('page')) > 1) query({ page: 1 }); setLatest(stamp); }, [stamp]);
  const page = Math.min(Math.max(1, Number(q.get('page')) || 1), Math.max(1, Math.ceil(rows.length / 15))); const visible = rows.slice((page - 1) * 15, page * 15);
  return <><div className="page-heading"><h1>Tin nhắn khách hàng</h1><p>Chọn hội thoại để đọc và trả lời khách.</p></div>
    {!r.data && <ResourceState {...r} />}{r.error && r.data && <Alert type="error" message={r.error} action={<Button onClick={r.reload}>Thử lại</Button>} />}
    <div className={`care-chat-grid${selected ? ' has-selection' : ''}`}><Card className="care-chat-sidebar"><div className="care-list"><Input.Search aria-label="Tìm hội thoại" key={q.get('q')} defaultValue={q.get('q') || ''} placeholder="Tên khách hoặc tin nhắn" enterButton="Tìm" onSearch={value => query({ q: value, page: 1 })} /><Select aria-label="Lọc hội thoại" value={q.get('unread') || ''} options={[{ value: '', label: 'Tất cả hội thoại' }, { value: '1', label: 'Có tin chưa đọc' }]} onChange={unread => query({ unread, page: 1 })} />
      <div className="care-conversations">{visible.map(c => <button className={`care-conversation${c.unread_count ? ' is-unread' : ''}`} key={c.maht} aria-current={selectedId === c.maht ? 'page' : undefined} onClick={() => query({ conversation: c.maht })}><span className="care-conversation-avatar" aria-hidden="true">{c.customer_name?.charAt(0) || 'K'}</span><span className="care-conversation-name">{c.customer_name}</span> <Badge count={c.unread_count} overflowCount={99} /><p>{c.last_message || 'Chưa có tin nhắn'}</p><small>{utcDate(c.last_message_time)}</small></button>)}{!r.loading && !r.error && !rows.length && <Empty description="Không có hội thoại phù hợp" />}</div>{rows.length > 0 && <Pagination simple current={page} total={rows.length} pageSize={15} showSizeChanger={false} onChange={page => query({ page })} />}</div></Card>
      {selected ? <Thread key={selected.maht} conversation={selected} me={me} close={() => query({ conversation: null })} refresh={r.reload} /> : <Card className="care-chat-thread"><Empty description={selectedId ? 'Hội thoại không tồn tại hoặc bạn không còn quyền xem' : 'Chọn khách ở danh sách bên cạnh'} /></Card>}
    </div>
  </>;
}
export default function Chat({ me }: { me: Me }) {
  return ['admin', 'manager', 'letan', 'staff'].includes(me.user.role) ? <Inbox me={me} /> : <Result status="403" title="Bạn không có quyền xem tin nhắn" extra={<Button href="/admin/dashboard">Về tổng quan</Button>} />;
}
