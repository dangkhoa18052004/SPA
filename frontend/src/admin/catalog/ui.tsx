import { useRef, useState } from 'react';
import { App, Button } from 'antd';
import type { ButtonProps } from 'antd';
import { isPlainClick, navigate } from '../../router';
import { api } from '../../api';

export function DeleteCatalogButton({ url, name, description, onDeleted, size = 'small' }: {
  url: string; name: string; description: string; onDeleted: () => void; size?: ButtonProps['size'];
}) {
  const { modal, message } = App.useApp();
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  return <Button type="text" size={size} loading={busy} aria-label={`Xóa ${name}`} onClick={() => {
    const dialog = modal.confirm({
      title: `Xóa “${name}”?`, content: description, okText: 'Xóa', cancelText: 'Hủy', okButtonProps: { danger: true },
      onOk: async () => {
        if (pending.current) return;
        pending.current = true; setBusy(true);
        dialog.update({ cancelButtonProps: { disabled: true }, keyboard: false, closable: false });
        try {
          const result = await api<{ msg?: string; message?: string }>(url, { method: 'DELETE' });
          message.success(result.msg || result.message || 'Đã xóa'); onDeleted();
        } catch (e) { message.error((e as Error).message); }
        finally { pending.current = false; setBusy(false); }
      },
    });
  }}>Xóa</Button>;
}

/** Real link styled as an antd button; plain clicks stay in the app, new-tab clicks work as usual. */
export function AppLink({ href, children, type, size }: { href: string; children: React.ReactNode; type?: ButtonProps['type']; size?: ButtonProps['size'] }) {
  return <Button href={href} type={type} size={size} onClick={e => { if (isPlainClick(e)) { e.preventDefault(); navigate(href); } }}>{children}</Button>;
}

/** Button that opens a hidden file input (keyboard and screen-reader friendly). */
export function FilePick({ accept, label, onPick }: { accept: string; label: string; onPick: (file?: File) => void }) {
  const input = useRef<HTMLInputElement>(null);
  return <>
    <Button onClick={() => input.current?.click()}>Chọn ảnh</Button>
    <input ref={input} type="file" accept={accept} aria-label={label} style={{ display: 'none' }}
      onChange={e => { onPick(e.target.files?.[0]); e.target.value = ''; }} />
  </>;
}
