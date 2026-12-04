import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Alert, Badge, Button, Empty, Input, Spin } from 'antd';
import type { Me } from '../../types';
import { useChatConversations } from '../../chat-state';
import { isPlainClick, navigate } from '../../router';
import { fold } from '../booking/model';
import { richMessage, utcDate } from './model';
import './floating-chat.css';

const Thread = lazy(() => import('./Chat').then(module => ({ default: module.Thread })));

export default function FloatingChat({ me, path }: { me: Me; path: string }) {
  const chat = useChatConversations(me);
  const [open, setOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<number>();
  const [search, setSearch] = useState('');
  const trigger = useRef<HTMLButtonElement>(null);
  const searchInput = useRef<import('antd').InputRef>(null);
  const enabled = me.features.admin_care && ['admin', 'manager', 'letan', 'staff'].includes(me.user.role);
  const selected = chat.data?.conversations.find(row => row.maht === selectedId);
  const rows = (chat.data?.conversations || []).filter(row => fold(row.customer_name + ' ' + row.last_message).includes(fold(search)));
  function close() { setOpen(false); trigger.current?.focus({ preventScroll: true }); }
  useEffect(() => {
    try { sessionStorage.removeItem('binspa_hide_quick_chat'); } catch { /* Old hide preference is no longer used. */ }
    const show = () => setOpen(true);
    window.addEventListener('staff-chat-show', show);
    return () => window.removeEventListener('staff-chat-show', show);
  }, []);
  useEffect(() => { if (open && !selectedId) searchInput.current?.focus({ preventScroll: true }); }, [open, selectedId]);
  useEffect(() => { if (selectedId && chat.data && !selected) setSelectedId(undefined); }, [selectedId, selected, chat.data]);
  if (!enabled || path === '/admin/chat') return null;
  return <div className="staff-chat-widget">
    {open && <section id="staff-chat-panel" className="staff-chat-panel" role="dialog" aria-label="Tin nhắn khách hàng" onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); close(); } }}>
      <header className="staff-chat-heading"><div><h2>Tin nhắn khách hàng</h2><p>{chat.unreadConversations ? `${chat.unreadConversations} hội thoại chưa đọc` : 'Hộp thư chăm sóc khách hàng'}</p></div><Button type="text" onClick={close} aria-label="Đóng hộp chat">✕</Button></header>
      <a className="staff-chat-full" href={selected ? `/admin/chat?conversation=${selected.maht}` : '/admin/chat'} onClick={event => {
        if (!isPlainClick(event)) return;
        event.preventDefault(); close(); navigate(selected ? `/admin/chat?conversation=${selected.maht}` : '/admin/chat');
      }}>Xem toàn bộ tin nhắn ↗</a>
      {selected && path !== '/admin/chat' ? <Suspense fallback={<div className="staff-chat-state"><Spin /></div>}>
        <Thread key={selected.maht} conversation={selected} me={me} compact close={() => setSelectedId(undefined)} refresh={chat.reload} />
      </Suspense> : <>
        <div className="staff-chat-search"><Input ref={searchInput} aria-label="Tìm khách trong hộp chat" placeholder="Tìm khách hoặc tin nhắn" allowClear value={search} onChange={event => setSearch(event.target.value)} /></div>
        {chat.error && <Alert showIcon type="error" message={chat.error} action={<Button onClick={chat.reload}>Thử lại</Button>} />}
        <div className="staff-chat-conversations" aria-label="Danh sách hội thoại">
          {chat.loading && !chat.data ? <div className="staff-chat-state"><Spin /></div> : rows.map(row => <button key={row.maht} className={`staff-chat-conversation${row.unread_count ? ' is-unread' : ''}`} onClick={() => {
            if (path === '/admin/chat') { close(); navigate(`/admin/chat?conversation=${row.maht}`); }
            else setSelectedId(row.maht);
          }}>
            <span className="staff-chat-avatar" aria-hidden="true">{row.customer_name?.charAt(0) || 'K'}</span>
            <span className="staff-chat-preview"><strong>{row.customer_name}</strong><span>{richMessage(row.last_message || '').text || 'Chưa có tin nhắn'}</span><small>{utcDate(row.last_message_time)}</small></span>
            <Badge count={row.unread_count} overflowCount={99} />
          </button>)}
          {!chat.loading && !chat.error && !rows.length && <Empty description={search ? 'Không tìm thấy khách phù hợp' : 'Chưa có hội thoại'} />}
        </div>
      </>}
    </section>}
    <Badge count={chat.unreadConversations} overflowCount={99} className="staff-chat-badge">
      <button ref={trigger} className="staff-chat-trigger" type="button" title="Chat nhanh · Hộp thư trên thanh điều hướng mở toàn màn hình" aria-label={`Chat nhanh, ${chat.unreadConversations} hội thoại chưa đọc`} aria-expanded={open} aria-controls="staff-chat-panel" onClick={() => { if (open) close(); else { setOpen(true); chat.reload(); } }}>
        <svg viewBox="0 0 24 24" width="25" height="25" fill="currentColor" aria-hidden="true"><path d="M12 3C6.5 3 2 6.6 2 11c0 2.2 1.1 4.2 3 5.7L4 21l5-2.3c1 .2 2 .3 3 .3 5.5 0 10-3.6 10-8s-4.5-8-10-8ZM7 12a1 1 0 1 1 0-2 1 1 0 0 1 0 2Zm5 0a1 1 0 1 1 0-2 1 1 0 0 1 0 2Zm5 0a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z" /></svg>
      </button>
    </Badge>
  </div>;
}
