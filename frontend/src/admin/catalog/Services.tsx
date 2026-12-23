import { useEffect, useState } from 'react';
import { Alert, App, Button, Card, Descriptions, Drawer, Empty, Form, Input, InputNumber, Pagination, Result, Select, Space, Statistic, Switch, Table, Tag } from 'antd';
import { api } from '../../api';
import { ResourceState, useResource } from '../../components';
import { useQuery } from '../../router';
import type { Me } from '../../types';
import { fold, vnd } from '../booking/model';
import { imageError, serviceImage } from './model';
import type { CatalogService, Category } from './model';
import '../booking/booking.css';
import { DeleteCatalogButton, FilePick } from './ui';
import './catalog.css';
import { ServiceDiscounts, toApiRules, toFormRules } from './ServiceDiscounts';
import type { DiscountFormRule } from './ServiceDiscounts';
import { CategoryEditor } from './CategoryEditor';

const PAGE = 10;
type FormValues = { tendv: string; gia: number; thoiluong?: number | null; category_id?: number | null; commission_percent?: number | null;
  commission_fixed?: number | null; mota?: string; post_care_instructions?: string; health_advice?: string; active: boolean; discount_rules?: DiscountFormRule[] };
const statusTag = (s: CatalogService) => <Tag color={s.active ? 'green' : 'default'}>{s.active ? 'Đang hoạt động' : 'Ngừng hoạt động'}</Tag>;

function ServiceForm({ editing, categories, onClose, onSaved, reloadCategories }: { editing: CatalogService | 'new' | null; categories: Category[]; onClose: () => void; onSaved: () => void; reloadCategories: () => void }) {
  const [addingCategory, setAddingCategory] = useState(false);
  const [form] = Form.useForm<FormValues>();
  const { message, modal } = App.useApp();
  const [busy, setBusy] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const isNew = editing === 'new';
  const current = editing && editing !== 'new' ? editing : null;
  useEffect(() => { setFile(null); setPreview(current ? (current.image_url || current.anhdichvu ? serviceImage(current) : '') : ''); }, [editing]);
  function close() {
    if (busy) return;
    if (!form.isFieldsTouched() && !file) { onClose(); return; }
    modal.confirm({ title: 'Bỏ các thay đổi chưa lưu?', okText: 'Bỏ thay đổi', cancelText: 'Tiếp tục sửa', onOk: onClose });
  }
  function pick(selected?: File) {
    if (!selected) return;
    const error = imageError(selected, ['image/jpeg', 'image/png']);
    if (error) { message.error(error); return; }
    setFile(selected); setPreview(URL.createObjectURL(selected));
  }
  async function save(values: FormValues) {
    setBusy(true);
    const body = new FormData();
    body.append('tendv', values.tendv.trim()); body.append('gia', String(values.gia));
    body.append('discount_rules', JSON.stringify(toApiRules(values.discount_rules)));
    if (values.thoiluong) body.append('thoiluong', String(values.thoiluong));
    body.append('category_id', values.category_id ? String(values.category_id) : '');
    body.append('mota', values.mota?.trim() || ''); body.append('post_care_instructions', values.post_care_instructions?.trim() || '');
    body.append('health_advice', values.health_advice?.trim() || '');
    body.append('commission_percent', values.commission_percent == null ? '' : String(values.commission_percent));
    body.append('commission_fixed', values.commission_fixed == null ? '' : String(values.commission_fixed));
    body.append('active', String(values.active));
    if (file) body.append('anhdichvu', file);
    try {
      const result = await api<{ msg: string; madv?: number }>(isNew ? '/api/admin/services' : `/api/admin/services/${current!.madv}`, { method: isNew ? 'POST' : 'PUT', body });
      // New services start active on the server; apply "inactive" right after when chosen.
      if (isNew && !values.active && result.madv) {
        const status = new FormData(); status.append('active', 'false');
        await api(`/api/admin/services/${result.madv}`, { method: 'PUT', body: status });
      }
      message.success(result.msg); onSaved();
    } catch (e) { message.error((e as Error).message); } finally { setBusy(false); }
  }
  const initial: Partial<FormValues> = current ? { tendv: current.tendv, gia: Number(current.gia), thoiluong: current.thoiluong, category_id: current.category_id,
    commission_percent: current.commission_percent == null ? null : Number(current.commission_percent),
    commission_fixed: current.commission_fixed == null ? null : Number(current.commission_fixed), mota: current.mota || '',
    post_care_instructions: current.post_care_instructions || '', health_advice: current.health_advice || '', active: current.active,
    discount_rules: toFormRules(current.discount_rules || []) } : { active: true, thoiluong: 60, discount_rules: [] };
  return <Drawer open={editing !== null} onClose={close} width={600} destroyOnHidden maskClosable={!busy} title={isNew ? 'Thêm dịch vụ' : `Sửa dịch vụ #${current?.madv}`}
    footer={<Space><Button onClick={close} disabled={busy}>Hủy</Button><Button type="primary" loading={busy} onClick={() => form.submit()} data-testid="service-save">Lưu</Button></Space>}>
    <Form form={form} layout="vertical" initialValues={initial} onFinish={save} disabled={busy}>
      <Form.Item label="Hình ảnh" extra="JPG hoặc PNG, tối đa 5 MB.">
        <div className="catalog-image-field">
          <img src={preview || '/static/images/default-service.jpg'} alt="" />
          <FilePick accept="image/jpeg,image/png" label="Ảnh dịch vụ" onPick={pick} />
        </div>
      </Form.Item>
      <Form.Item label="Tên dịch vụ" name="tendv" rules={[{ required: true, whitespace: true, message: 'Nhập tên dịch vụ' }, { max: 200 }]}><Input /></Form.Item>
      <div className="form-grid">
        <Form.Item label="Giá (VNĐ)" name="gia" rules={[{ required: true, message: 'Nhập giá' }]}>
          <InputNumber<number> min={0} step={1000} precision={0} style={{ width: "100%" }} formatter={v => `${v}`.replace(/\B(?=(\d{3})+(?!\d))/g, '.')} parser={v => Number((v || '').replace(/\./g, ''))} /></Form.Item>
        <Form.Item label="Thời lượng (phút)" name="thoiluong"><InputNumber min={0} max={1440} precision={0} style={{ width: '100%' }} /></Form.Item>
      </div>
      <Form.Item label="Danh mục" name="category_id" extra="Dùng để đề xuất dịch vụ phù hợp cho từng khách hàng.">
        <Select allowClear aria-label="Danh mục dịch vụ" placeholder="Chưa phân loại" options={categories.filter(c => c.active !== false || c.id === current?.category_id).map(c => ({ value: c.id, label: c.name + (c.active === false ? ' (ẩn)' : '') }))} /></Form.Item>
      <Button onClick={() => setAddingCategory(true)}>Thêm danh mục</Button>
      <CategoryEditor category={addingCategory ? 'new' : null} onClose={() => setAddingCategory(false)} onSaved={c => { reloadCategories(); form.setFieldValue('category_id', c.id); }} />
      <details className="compact-help"><summary>Giảm giá và hoa hồng</summary><ServiceDiscounts />
      <fieldset className="catalog-fieldset"><legend>Hoa hồng kỹ thuật viên</legend>
        <div className="form-grid">
          <Form.Item label="Theo % giá dịch vụ" name="commission_percent"><InputNumber min={0} max={100} step={0.5} style={{ width: '100%' }} /></Form.Item>
          <Form.Item label="Hoặc số tiền cố định / lượt" name="commission_fixed"><InputNumber min={0} step={1000} precision={0} style={{ width: '100%' }} /></Form.Item>
        </div>
        <p className="muted">Số tiền cố định được ưu tiên nếu nhập cả hai; để trống cả hai là không có hoa hồng. Thay đổi chỉ áp dụng cho lịch hoàn thành sau khi lưu.</p>
      </fieldset></details>
      <Form.Item label="Mô tả" name="mota"><Input.TextArea rows={3} /></Form.Item>
      <Form.Item label="Lời khuyên sức khỏe" name="health_advice" rules={[{ max: 2000 }]}
        extra="Hiện ở trang chi tiết dịch vụ; trợ lý AI đọc khi tư vấn và khi khách khai tình trạng sức khỏe. Ví dụ: Không phù hợp với người đang mang thai hoặc cho con bú; người dị ứng tinh dầu cần báo trước.">
        <Input.TextArea rows={3} maxLength={2000} showCount placeholder="Bỏ trống nếu dịch vụ không có lưu ý riêng" /></Form.Item>
      <details className="compact-help"><summary>Dặn dò sau dịch vụ</summary><Form.Item label="Dặn dò sau dịch vụ" name="post_care_instructions" extra="Dùng cho tin nhắn chăm sóc tự động sau khi khách hoàn thành dịch vụ." rules={[{ max: 10000 }]}>
        <Input.TextArea rows={3} maxLength={10000} /></Form.Item></details>
      <Form.Item label="Đang mở dịch vụ" name="active" valuePropName="checked"><Switch /></Form.Item>
    </Form>
  </Drawer>;
}

/** Service catalogue: same /api/admin/services as before; only roles the API allows can edit. */
function ServiceList() {
  const [query, setQuery] = useQuery();
  const resource = useResource<CatalogService[]>('/api/admin/services?images=url');
  const categoriesResource = useResource<{ categories: Category[] }>('/api/admin/service-categories?include_hidden=1');
  const [categoryEditor, setCategoryEditor] = useState<Category | 'new' | null>(null);
  const [managingCategories, setManagingCategories] = useState(false);
  const [categorySearch, setCategorySearch] = useState('');
  const categories = categoriesResource.data?.categories || [];
  const status = query.get('status') || '';
  const category = query.get('category') || '';
  const search = query.get('q') || '';
  const page = Math.max(1, Number(query.get('page')) || 1);
  const [draft, setDraft] = useState(search);
  useEffect(() => setDraft(search), [search]);
  const [editing, setEditing] = useState<CatalogService | 'new' | null>(null);
  const [viewing, setViewing] = useState<CatalogService | null>(null);
  const all = resource.data || [];
  const tokens = fold(search).split(/\s+/).filter(Boolean);
  const rows = all.filter(s => (!status || String(s.active) === status) && (!category || (category === 'none' ? !s.category_id : String(s.category_id) === category))
    && tokens.every(t => fold(`${s.madv} ${s.tendv} ${s.mota || ''}`).includes(t))).sort((a, b) => Number(b.active) - Number(a.active) || a.tendv.localeCompare(b.tendv, 'vi'));
  const minPrice = query.get('min_price'), maxPrice = query.get('max_price'), minDuration = query.get('min_duration'), maxDuration = query.get('max_duration');
  const sort = query.get('sort') || 'name';
  const invalid = [minPrice, maxPrice, minDuration, maxDuration].some(v => v !== null && (!Number.isFinite(Number(v)) || Number(v) < 0))
    || (minPrice !== null && maxPrice !== null && Number(minPrice) > Number(maxPrice)) || (minDuration !== null && maxDuration !== null && Number(minDuration) > Number(maxDuration));
  const filtered = invalid ? [] : rows.filter(s => (minPrice === null || Number(s.gia) >= Number(minPrice)) && (maxPrice === null || Number(s.gia) <= Number(maxPrice))
    && (minDuration === null || (s.thoiluong || 0) >= Number(minDuration)) && (maxDuration === null || (s.thoiluong || 0) <= Number(maxDuration)))
    .sort((a,b) => sort === 'price' ? Number(a.gia)-Number(b.gia) : sort === 'price_desc' ? Number(b.gia)-Number(a.gia) : sort === 'duration' ? (a.thoiluong || 0)-(b.thoiluong || 0) : a.tendv.localeCompare(b.tendv, 'vi'));
  const currentPage = Math.min(page, Math.max(1, Math.ceil(filtered.length / PAGE)));
  const pageRows = filtered.slice((currentPage - 1) * PAGE, currentPage * PAGE);
  const categoryName = (id: number | null) => categories.find(c => c.id === id)?.name || 'Chưa phân loại';
  const deleteService = (s: CatalogService) => <DeleteCatalogButton url={`/api/admin/services/${s.madv}?permanent=1`} name={s.tendv}
    description="Xóa vĩnh viễn dịch vụ này. Chỉ xóa được khi dịch vụ chưa được sử dụng trong lịch hẹn, hóa đơn, gói hoặc dữ liệu liên quan." onDeleted={() => { setViewing(null); resource.reload(); }} />;
  const actions = (s: CatalogService) => <Space wrap size={6}><Button size="small" onClick={() => setViewing(s)}>Chi tiết dịch vụ</Button><Button size="small" onClick={() => setEditing(s)}>Sửa</Button>{deleteService(s)}</Space>;
  const active = !!(status || category || search || minPrice || maxPrice || minDuration || maxDuration || sort !== 'name');
  return <>
    <div className="page-heading section-toolbar">
      <div><span className="eyebrow">DANH MỤC</span><h1>Dịch vụ</h1><p>Giá, thời lượng, ảnh, hoa hồng và nội dung chăm sóc sau dịch vụ.</p></div>
      <Space wrap><Button onClick={() => setManagingCategories(true)}>Quản lý danh mục</Button><Button type="primary" onClick={() => setEditing('new')} data-testid="service-new">+ Thêm dịch vụ</Button></Space>
    </div>
    <p className="stats-scope">Tổng toàn bộ · không thay đổi theo bộ lọc</p><div className="appointment-summary admin-stats">
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Tổng dịch vụ" value={resource.data ? all.length : '…'} /></Card>
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Đang hoạt động" value={resource.data ? all.filter(s => s.active).length : '…'} /></Card>
      <Card><Statistic groupSeparator="." decimalSeparator="," title="Chưa có dặn dò sau dịch vụ" value={resource.data ? all.filter(s => s.active && !s.post_care_instructions).length : '…'} /></Card>
    </div>
    <Card className="section-title service-results" id="service-results" tabIndex={-1}>
      <div className="service-filter-main">
        <Select aria-label="Trạng thái dịch vụ" value={status} onChange={v => setQuery({ status: v || null, page: null })}
          options={[{ value: '', label: 'Tất cả trạng thái' }, { value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }]} />
        <Select aria-label="Lọc theo danh mục" value={category} onChange={v => setQuery({ category: v || null, page: null })}
          options={[{ value: '', label: 'Tất cả danh mục' }, { value: 'none', label: 'Chưa phân loại' }, ...categories.map(c => ({ value: String(c.id), label: c.name }))]} />
        <Input.Search aria-label="Tìm dịch vụ" placeholder="Tên, mô tả, mã dịch vụ" allowClear value={draft}
          onChange={e => { setDraft(e.target.value); if (!e.target.value) setQuery({ q: null, page: null }, true); }} onSearch={v => setQuery({ q: v.trim() || null, page: null })} />
      </div>
      <div className="service-filter-ranges">
        {(['min_price', 'max_price', 'min_duration', 'max_duration'] as const).map((key, i) => <InputNumber key={key} min={0} precision={0} aria-label={['Giá từ', 'Giá đến', 'Phút từ', 'Phút đến'][i]} placeholder={['Giá từ', 'Giá đến', 'Phút từ', 'Phút đến'][i]} value={query.get(key) === null ? null : Number(query.get(key))} onChange={v => setQuery({ [key]: v, page: null })} />)}
        <Select aria-label="Sắp xếp dịch vụ" value={sort} onChange={v => setQuery({sort:v,page:null})} options={[{value:'name',label:'Tên A–Z'},{value:'price',label:'Giá tăng dần'},{value:'price_desc',label:'Giá giảm dần'},{value:'duration',label:'Thời lượng tăng dần'}]} />
        <Button disabled={!active} onClick={() => setQuery({ status: null, category: null, q: null, page: null, min_price:null,max_price:null,min_duration:null,max_duration:null,sort:null })}>Xóa bộ lọc</Button>
      </div>
      <p className="muted section-title" aria-live="polite">{filtered.length} dịch vụ · Lọc theo giá niêm yết{active ? ' · đang lọc' : ''}</p>
      {invalid && <Alert type="warning" message="Khoảng lọc không hợp lệ: nhập số không âm, giá trị từ không lớn hơn giá trị đến." />}
      <ResourceState {...resource} />
      {!resource.loading && !resource.error && (!filtered.length ? <Empty description="Không tìm thấy dịch vụ" /> : <>
        <div className="desktop-table"><Table rowKey="madv" dataSource={pageRows} pagination={false} columns={[
          { title: 'Dịch vụ', render: (_: unknown, s: CatalogService) => <Space><img className="catalog-thumb" src={serviceImage(s)} alt="" /><span><strong>{s.tendv}</strong><div className="muted">#{s.madv} · {categoryName(s.category_id)}</div></span></Space> },
          { title: 'Giá', align: 'right' as const, render: (_: unknown, s: CatalogService) => vnd(s.gia) },
          { title: 'Thời lượng', render: (_: unknown, s: CatalogService) => s.thoiluong ? `${s.thoiluong} phút` : '—' },
          { title: 'Hoa hồng', render: (_: unknown, s: CatalogService) => s.commission_fixed ? vnd(s.commission_fixed) : s.commission_percent ? `${Number(s.commission_percent)}%` : '—' },
          { title: 'Trạng thái', render: (_: unknown, s: CatalogService) => statusTag(s) }, { title: 'Thao tác', render: (_: unknown, s: CatalogService) => actions(s) }]} /></div>
        <div className="mobile-cards">{pageRows.map(s => <Card key={s.madv} className="small-card"><div className="card-head"><Space><img className="catalog-thumb" src={serviceImage(s)} alt="" /><h2>{s.tendv}</h2></Space>{statusTag(s)}</div>
          <p>{vnd(s.gia)} · {s.thoiluong ? `${s.thoiluong} phút` : '—'} · {categoryName(s.category_id)}</p>{actions(s)}</Card>)}</div>
        {filtered.length > PAGE && <Pagination className="pager" current={currentPage} pageSize={PAGE} total={filtered.length} showSizeChanger={false} onChange={n => setQuery({ page: n > 1 ? n : null })} />}
      </>)}
    </Card>
    <Drawer open={!!viewing} onClose={() => setViewing(null)} width={520} title={viewing?.tendv} destroyOnHidden
      extra={viewing && <Space><Button onClick={() => { setEditing(viewing); setViewing(null); }}>Sửa</Button>{deleteService(viewing)}</Space>}>
      {viewing && <><img className="catalog-hero" src={serviceImage(viewing)} alt="" />
        <Descriptions column={1} size="small" items={[{ key: 'id', label: 'Mã', children: `#${viewing.madv}` }, { key: 'price', label: 'Giá', children: vnd(viewing.gia) },
          { key: 'dur', label: 'Thời lượng', children: viewing.thoiluong ? `${viewing.thoiluong} phút` : '—' }, { key: 'cat', label: 'Danh mục', children: categoryName(viewing.category_id) },
          { key: 'status', label: 'Trạng thái', children: statusTag(viewing) }]} />
        <h3 className="section-title">Mô tả</h3><p className="pre-wrap">{viewing.mota || 'Chưa có mô tả.'}</p>
        <h3>Lời khuyên sức khỏe</h3><p className="pre-wrap">{viewing.health_advice || 'Chưa có lời khuyên.'}</p>
        <h3>Dặn dò sau dịch vụ</h3><p className="pre-wrap">{viewing.post_care_instructions || 'Chưa có hướng dẫn.'}</p></>}
    </Drawer>
    <ServiceForm key={editing === 'new' ? 'new' : editing?.madv ?? 'none'} editing={editing} categories={categories} onClose={() => setEditing(null)}
      reloadCategories={categoriesResource.reload}
      onSaved={() => { setEditing(null); resource.reload(); }} />
    <Drawer title="Quản lý danh mục dịch vụ" open={managingCategories} onClose={() => setManagingCategories(false)} width={1040}>
    <div className="category-manager">
      <div className="category-manager-heading">
        <div><h2>Danh mục dịch vụ</h2><p>Phân nhóm dịch vụ và quản lý danh mục hiển thị với khách hàng.</p></div>
        <Button type="primary" onClick={() => setCategoryEditor('new')}>Thêm danh mục</Button>
      </div>
      <Input.Search className="category-search" aria-label="Tìm danh mục" placeholder="Tìm danh mục theo tên" allowClear value={categorySearch} onChange={e => setCategorySearch(e.target.value)} />
      <ResourceState {...categoriesResource} />
      {!categoriesResource.loading && !categoriesResource.error && <>
        <div className="category-summary"><span><strong>{categories.length}</strong> danh mục</span><span><i aria-hidden="true" />{categories.filter(c => c.active !== false).length} đang hiển thị</span><span>{categories.filter(c => c.active === false).length} đang ẩn</span></div>
        {categories.length ? <div className="category-grid">{categories.filter(c => fold(c.name).includes(fold(categorySearch))).map(c => {
          const services = all.filter(s => s.category_id === c.id);
          return <article className={`category-card${c.active === false ? ' is-hidden' : ''}`} key={c.id}>
            <div className="category-card-heading"><span className="category-card-icon" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" /></svg></span><Tag color={c.active === false ? 'default' : 'green'}>{c.active === false ? 'Đang ẩn' : 'Hiển thị với khách'}</Tag></div>
            <h3>{c.name}</h3>
            <p className="category-card-count">{resource.loading || resource.error ? 'Chưa tải được số dịch vụ' : <><strong>{services.length}</strong> dịch vụ <span>· {services.filter(s => s.active).length} đang mở</span></>}</p>
            <div className="category-card-actions"><Button onClick={() => {
              setQuery({ category: String(c.id), status: null, q: null, page: null, min_price: null, max_price: null, min_duration: null, max_duration: null });
              setManagingCategories(false);
              requestAnimationFrame(() => { const results = document.getElementById('service-results'); results?.focus({ preventScroll: true }); results?.scrollIntoView({ block: 'start', behavior: 'instant' }); });
            }}>Xem dịch vụ</Button><Button type="text" aria-label={`Sửa danh mục ${c.name}`} onClick={() => setCategoryEditor(c)}>Chỉnh sửa</Button>
            <DeleteCatalogButton url={`/api/admin/service-categories/${c.id}`} name={c.name} description="Xóa vĩnh viễn danh mục này. Các dịch vụ bên trong được giữ nguyên và chuyển về Chưa phân loại. Lịch hẹn không bị ảnh hưởng."
              onDeleted={() => { categoriesResource.reload(); resource.reload(); if (category === String(c.id)) setQuery({ category: null, page: null }); }} />
            </div>
          </article>;
        })}</div> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Chưa có danh mục. Thêm danh mục đầu tiên để phân nhóm dịch vụ." />}
        {categories.length > 0 && !categories.some(c => fold(c.name).includes(fold(categorySearch))) && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Không tìm thấy danh mục phù hợp" />}
      </>}
    </div>
    </Drawer>
    <CategoryEditor key={categoryEditor === 'new' ? 'new' : categoryEditor?.id || 'none'} category={categoryEditor} onClose={() => setCategoryEditor(null)} onSaved={categoriesResource.reload} />
  </>;
}

export default function Services({ me }: { me: Me }) {
  if (!['admin', 'manager'].includes(me.user.role)) return <Result status="403" title="Không có quyền quản lý dịch vụ" extra={<Button href="/admin/dashboard">Về tổng quan</Button>} />;
  return <ServiceList />;
}
