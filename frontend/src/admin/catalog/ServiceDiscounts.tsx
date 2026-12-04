import { Alert, Button, Card, Form, Input, InputNumber, Select, Space, Switch } from 'antd';
import { useResource, ResourceState } from '../../components';
import DateInput from '../../DateInput';

export type DiscountRule = { percent: string | number; starts_at: string; ends_at: string | null; tier_codes: string[] | null };
export type DiscountFormRule = DiscountRule & { audience: 'all' | 'tiers'; has_end?: boolean; duration_days?: number };
export const vietnamNow = () => new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 16);
export function afterDays(start: string, days: number) {
  const instant = Date.parse(start + '+07:00');
  return Number.isFinite(instant) && days > 0 ? new Date(instant + days * 86400000 + 7 * 3600000).toISOString().slice(0, 16) : '';
}
export const toFormRules = (rules: DiscountRule[]): DiscountFormRule[] => rules.map(r => ({...r,
  starts_at: r.starts_at.slice(0, 16), ends_at: r.ends_at?.slice(0, 16) ?? null, has_end: r.ends_at != null,
  audience: r.tier_codes === null ? 'all' : 'tiers'}));
export const toApiRules = (rules: DiscountFormRule[] = []): DiscountRule[] => rules.map(r => ({
  percent: r.percent, starts_at: r.starts_at, ends_at: r.has_end === false ? null : r.ends_at,
  tier_codes: r.audience === 'all' ? null : r.tier_codes || []}));

export function ServiceDiscounts() {
  const form = Form.useFormInstance();
  const tiers = useResource<{policy: {tiers: {code: string; name: string}[]}}>('/api/admin/loyalty/tiers');
  const recalculate = (name: number) => {
    const row = form.getFieldValue(['discount_rules', name]) as DiscountFormRule;
    if (row.has_end !== false && row.duration_days && row.starts_at) form.setFieldValue(['discount_rules', name, 'ends_at'], afterDays(row.starts_at, row.duration_days));
  };
  return <fieldset className="catalog-fieldset"><legend>Giảm giá dịch vụ</legend>
    <p className="muted">Thời gian theo giờ Việt Nam. Khách giữ giá lúc đặt lịch và được dùng thêm voucher/điểm. Nếu nhiều chương trình cùng áp dụng, lấy mức giảm cao nhất.</p>
    <Form.List name="discount_rules">{(fields, {add, remove}) => <>
      {fields.map(({key, name}) => <Card key={key} size="small" style={{marginBottom: 12}} title={`Chương trình ${name + 1}`}
        extra={<Button danger type="text" onClick={() => remove(name)}>Bỏ chương trình</Button>}>
        <div className="form-grid">
          <Form.Item name={[name, 'percent']} label="Giảm (%)" rules={[{required: true}]} extra="Từ 0,01% đến 99,99%."><InputNumber min={0.01} max={99.99} precision={2} style={{width:'100%'}} /></Form.Item>
          <Form.Item name={[name, 'audience']} label="Áp dụng cho" rules={[{required:true}]}><Select options={[{value:'all',label:'Tất cả khách hàng'},{value:'tiers',label:'Chỉ hạng được chọn'}]} /></Form.Item>
        </div>
        <Form.Item noStyle shouldUpdate>{() => form.getFieldValue(['discount_rules', name, 'audience']) === 'tiers' && <>
          <ResourceState {...tiers} />
          <Form.Item name={[name, 'tier_codes']} label="Hạng được hưởng" rules={[{required:true,type:'array',min:1,message:'Chọn ít nhất một hạng'}]}
            extra="Chỉ đúng hạng này được thấy và hưởng ưu đãi; hạng cao hơn không tự được áp dụng.">
            <Select mode="multiple" loading={tiers.loading} options={(tiers.data?.policy.tiers || []).map(t => ({value:t.code,label:t.name}))} /></Form.Item>
        </>}</Form.Item>
        <Form.Item name={[name, 'starts_at']} label="Bắt đầu" rules={[{required:true}]}><DateInput type="datetime-local" onChange={() => recalculate(name)} /></Form.Item>
        <Form.Item name={[name,'has_end']} label="Có ngày kết thúc" valuePropName="checked"
          extra="Tắt để giảm giá không giới hạn thời gian, cho đến khi bạn bỏ chương trình.">
          <Switch onChange={enabled => {
            if (enabled && !form.getFieldValue(['discount_rules',name,'ends_at'])) {
              const start = form.getFieldValue(['discount_rules',name,'starts_at']);
              form.setFieldValue(['discount_rules',name,'duration_days'],10);
              form.setFieldValue(['discount_rules',name,'ends_at'],afterDays(start,10));
            }
          }} /></Form.Item>
        <Form.Item noStyle shouldUpdate>{() => form.getFieldValue(['discount_rules',name,'has_end']) !== false && <Space align="start" wrap>
          <Form.Item name={[name,'duration_days']} label="Giảm trong bao nhiêu ngày"><InputNumber min={1} max={3650} precision={0} onChange={() => recalculate(name)} /></Form.Item>
          <Form.Item name={[name,'ends_at']} label="Kết thúc" rules={[{required:true}]}><DateInput type="datetime-local" onChange={() => form.setFieldValue(['discount_rules',name,'duration_days'],undefined)} /></Form.Item>
        </Space>}</Form.Item>
      </Card>)}
      <Button onClick={() => {const start = vietnamNow(); add({percent:10,audience:'all',tier_codes:null,starts_at:start,has_end:true,duration_days:10,ends_at:afterDays(start,10)});}}>Thêm chương trình giảm giá</Button>
    </>}</Form.List>
    {tiers.error && <Alert type="warning" message="Chưa tải được hạng thành viên" description="Bạn vẫn có thể cấu hình giảm giá cho tất cả khách hàng; tải lại trước khi chọn ưu đãi theo hạng." />}
  </fieldset>;
}
