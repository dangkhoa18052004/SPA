/** A failed mutation stays ambiguous until a successful server read. */
export async function paymentOutcome<T extends { trangthai: string }>(read: () => Promise<T>) {
  try {
    const invoice = await read();
    return { state: invoice.trangthai === 'Đã thanh toán' ? 'paid' as const : 'unpaid' as const, invoice };
  } catch { return { state: 'unknown' as const }; }
}
