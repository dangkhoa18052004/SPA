import { useState } from 'react';
import { App, Button, Form, Input, Modal, Switch } from 'antd';
import { api } from '../../api';
import type { Category } from './model';

export function CategoryEditor({ category, onClose, onSaved }: { category: Category | 'new' | null; onClose: () => void; onSaved: (c: Category) => void }) {
  const [busy, setBusy] = useState(false);
  const { message } = App.useApp();
  return <Modal className="category-editor" title={category === 'new' ? 'Thêm danh mục' : 'Sửa danh mục'} open={!!category} onCancel={() => { if (!busy) onClose(); }} footer={null} destroyOnHidden closable={!busy} maskClosable={!busy} keyboard={!busy} width={480}>
    <p className="category-editor-intro">Nhóm các dịch vụ để khách dễ tìm và lựa chọn liệu trình phù hợp.</p>
    <Form layout="vertical" disabled={busy} initialValues={category === 'new' ? { active: true } : category || {}} onFinish={async values => {
      if (busy) return; setBusy(true);
      try { const saved = await api<Category>(category === 'new' ? '/api/admin/service-categories' : `/api/admin/service-categories/${(category as Category).id}`,
        { method: category === 'new' ? 'POST' : 'PUT', body: JSON.stringify(values) }); message.success('Đã lưu danh mục'); onSaved(saved); onClose(); }
      catch (e) { message.error((e as Error).message); } finally { setBusy(false); }
    }}>
      <Form.Item name="name" label="Tên danh mục" rules={[{ required: true, whitespace: true, message: 'Nhập tên danh mục' }, { max: 100 }]}><Input maxLength={100} showCount placeholder="Ví dụ: Chăm sóc da mặt" autoFocus /></Form.Item>
      <div className="category-visibility">
        <div><label htmlFor="category-visible">Hiển thị với khách</label><p>Xuất hiện trong bộ lọc trên trang Dịch vụ, kể cả khi chưa có dịch vụ.</p></div>
        <Form.Item name="active" valuePropName="checked" noStyle><Switch id="category-visible" aria-label="Hiển thị với khách" /></Form.Item>
      </div>
      <p className="category-editor-note">Khi ẩn, các dịch vụ và lịch hẹn vẫn được giữ nguyên. Dịch vụ đang mở vẫn xuất hiện ở mục Tất cả.</p>
      <div className="category-editor-actions"><Button onClick={onClose} disabled={busy}>Hủy</Button><Button type="primary" htmlType="submit" loading={busy}>Lưu danh mục</Button></div>
    </Form>
  </Modal>;
}
