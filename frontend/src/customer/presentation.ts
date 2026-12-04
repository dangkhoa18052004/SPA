export type InvoiceAmounts = {payable_amount?: string | number; tongtien?: string | number; trangthai?: string};
export function invoiceAmounts(invoice: InvoiceAmounts) {
  const total = Number(invoice.payable_amount ?? invoice.tongtien ?? 0);
  const paid = invoice.trangthai === 'Đã thanh toán' ? total : 0;
  return {total, paid, due: ['Đã thanh toán', 'Đã hủy'].includes(invoice.trangthai || '') ? 0 : total};
}
export function vietnameseDay(value: string) {
  const [year, month, day] = value.slice(0, 10).split('-');
  return `Ngày ${day} tháng ${month} năm ${year}`;
}
export function appointmentTime(value: string) {
  const parsed = new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : value + '+07:00');
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(parsed).map(p => [p.type,p.value]));
  return `${parts.hour}:${parts.minute} · Ngày ${parts.day} tháng ${parts.month} năm ${parts.year}`;
}
