// Run with playwright-cli run-code against master_ui_preview.py --all-ui --booking-journey.
async page => {
  const base = new URL(page.url()).origin;
  const assert = (condition, message) => { if (!condition) throw Error(message); };
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment === 'isolated-sqlite' && fixture.booking_journey, 'Booking journey fixture required');
  const { now, old_booking_id: oldId } = fixture.booking_journey;
  const day = now.slice(0, 10);
  const errors = [], failedRequests = [], unexpectedResponses = [];
  function watch(tab) {
    tab.on('pageerror', error => errors.push(error.message));
    tab.on('requestfailed', request => {
      if (request.url().startsWith(base) && !request.failure()?.errorText.includes('ERR_ABORTED')) failedRequests.push(new URL(request.url()).pathname);
    });
    tab.on('response', response => {
      const url = new URL(response.url());
      if (url.origin === base && response.status() >= 400 && !(
        response.status() === 401 && url.pathname === '/api/auth/restore-session'
        || response.status() === 409 && url.pathname === '/api/appointments/create'
        || response.status() === 404 && url.pathname === '/favicon.ico'
      )) unexpectedResponses.push(`${response.status()} ${url.pathname}`);
    });
  }

  watch(page);
  page.setDefaultTimeout(8000);
  await page.clock.setFixedTime(new Date(now));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.context().clearCookies();
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.goto(`${base}/services/1`);
  await page.getByRole('link', { name: /Đặt lịch ngay/ }).click();
  const slot = time => page.locator(`[data-slot="${time}"]`);
  await slot('10:30').waitFor();
  assert(await page.getByTestId('booking-date').inputValue() === day, 'Guest can see slots immediately from service detail');
  await page.getByRole('button', { name: 'Dịch vụ', exact: true }).click();
  await page.locator('[data-service-id="2"]').click();
  await page.getByTestId('booking-next').click();
  await slot('10:30').click();
  await page.getByRole('link', { name: 'Đăng nhập để tiếp tục' }).click();

  // Real registration and login. The fixture captures the OTP email locally.
  await page.getByRole('link', { name: 'Đăng ký ngay' }).click();
  const stamp = String(Math.floor(Math.random() * 1e7)).padStart(7, '0');
  const account = { hoten: 'Khách thử đặt lịch', email: `booking.${stamp}@example.test`, sdt: `09${stamp}7`, taikhoan: `book${stamp}`, matkhau: 'QaPass#123' };
  for (const [field, value] of Object.entries(account)) await page.locator(`#${field}`).fill(value);
  await page.locator('#confirm_password').fill(account.matkhau);
  await page.locator('input[name=agree_terms]').check();
  await page.locator('#registerForm button[type=submit]').click();
  await page.waitForURL(url => url.pathname === '/auth/verify-otp' && url.searchParams.has('redirect'));
  const outbox = await (await page.request.get(`${base}/__qa/outbox?to=${encodeURIComponent(account.email)}`)).json();
  const otp = outbox.messages.at(-1)?.body.match(/\b\d{6}\b/)?.[0];
  assert(otp, 'Registration sent an OTP to the fixture mailbox');
  for (let i = 0; i < otp.length; i++) await page.locator('.otp-input').nth(i).fill(otp[i]);
  await page.locator('#otpForm button.btn-primary').click();
  await page.waitForURL(url => url.pathname === '/auth/login' && url.searchParams.has('redirect'));
  await page.locator('#taikhoan').fill(account.taikhoan);
  await page.locator('#matkhau').fill(account.matkhau);
  await page.locator('#loginForm button[type=submit]').click();
  await page.waitForURL(url => url.pathname === '/appointments/create' && url.searchParams.get('time') === '10:30');
  await page.locator('[data-slot="10:30"][aria-pressed="true"]').waitFor();
  assert(await page.getByTestId('booking-date').inputValue() === day, 'Login restored the selected day');
  await page.getByTestId('booking-next').click();
  const recap = page.getByTestId('booking-recap');
  await recap.waitFor();
  assert((await recap.innerText()).includes('10:30') && await recap.locator('li').count() === 2, 'Login restored the time and both services');

  // Another customer takes the slot after the review. The actual create API must reject it.
  const browser = page.context().browser();
  const other = await browser.newContext();
  try {
    const token = (await (await other.request.get(`${base}/__qa/login/customer`)).json()).access_token;
    const occupied = await other.request.post(`${base}/api/appointments/create`, {
      headers: { Authorization: `Bearer ${token}` }, data: { madv_list: [1], ngaygio: day + 'T10:30' },
    });
    assert(occupied.status() === 201, 'Another customer booked the first slot');
  } finally { await other.close(); }
  const rejected = page.waitForResponse(r => r.url().endsWith('/api/appointments/create') && r.status() === 409);
  await page.getByTestId('booking-submit').click();
  await rejected;
  await slot('12:00').waitFor();
  assert(await slot('10:30').count() === 0, 'Taken slot disappears when the customer chooses another time');
  const token = await page.evaluate(() => localStorage.getItem('access_token'));
  const appointments = async () => (await (await page.request.get(`${base}/api/appointments/my-appointments`, { headers: { Authorization: `Bearer ${token}` } })).json()).appointments;
  assert((await appointments()).length === 0, 'The rejected submission made no appointment');
  await slot('12:00').click();
  await page.getByTestId('booking-next').click();
  await page.getByTestId('booking-submit').click();
  await page.getByTestId('booking-success').getByText('ĐÃ ĐẶT LỊCH', { exact: true }).waitFor();
  const booked = await appointments();
  assert(booked.length === 1 && booked[0].trangthai === 'confirmed' && booked[0].services.length === 2, 'Exactly one confirmed appointment');
  const id = booked[0].malh;
  const customerStatus = async (label, state) => {
    const list = page.locator('#appointmentsList');
    if (new URL(page.url()).pathname === '/profile') await list.getByRole('button', { name: 'Tải lại' }).click();
    else await page.goto(`${base}/profile#appointments`);
    const card = list.locator('article').filter({ hasText: 'Dịch vụ 01' });
    await card.getByText(label, { exact: true }).waitFor();
    assert((await appointments())[0].trangthai === state, `Customer sees ${state} for the same appointment`);
  };
  await customerStatus('Đã xác nhận', 'confirmed');

  const deskContext = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    const desk = await deskContext.newPage();
    watch(desk);
    desk.setDefaultTimeout(8000);
    await desk.clock.setFixedTime(new Date(now));
    await desk.goto(`${base}/admin/login`);
    await desk.getByLabel('Tài khoản').fill('qa_letan');
    await desk.getByLabel('Mật khẩu').fill('password');
    await desk.getByRole('button', { name: 'Đăng nhập' }).click();
    await desk.waitForURL(url => !url.pathname.endsWith('/login'));
    await desk.goto(`${base}/admin/appointments`);
    const card = desk.locator(`[data-appointment-id="${id}"]`);
    const old = desk.locator(`[data-appointment-id="${oldId}"]`);
    await card.getByText('Đã xác nhận', { exact: true }).waitFor();
    assert(await desk.locator('.booking-filters').getByText('Hôm nay', { exact: true }).isVisible(), 'Reception opens on Hôm nay');
    assert(await old.count() === 0, 'Earlier appointment is hidden by the default range');
    await desk.locator('.booking-filters').getByText('Hôm nay', { exact: true }).click();
    await desk.getByText('Toàn bộ thời gian', { exact: true }).click();
    await old.waitFor();
    await desk.reload();
    await old.waitFor();
    await desk.getByRole('button', { name: 'Xóa bộ lọc' }).click();
    await old.waitFor({ state: 'detached' });

    const more = card.getByRole('button', { name: `Thêm thao tác lịch #${id}` });
    assert(await card.getByRole('button', { name: 'Hủy', exact: true }).count() === 0, 'Secondary actions are grouped');
    await more.click();
    await desk.getByRole('menuitem', { name: 'Đổi dịch vụ' }).waitFor();
    await desk.getByRole('menuitem', { name: 'Xem chi tiết' }).click();
    const detail = desk.getByRole('dialog', { name: `Chi tiết lịch hẹn #${id}` });
    await detail.getByText('Khách thử đặt lịch').waitFor();
    await detail.getByRole('button', { name: 'Close' }).click();
    await detail.waitFor({ state: 'hidden' });
    assert(await desk.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'No mobile page overflow');

    for (const [action, state, label] of [
      ['Check-in', 'in_progress', 'Đang thực hiện'], ['Hoàn thành', 'completed', 'Đã hoàn thành'],
    ]) {
      await card.getByRole('button', { name: new RegExp(`^${action}`) }).click();
      await desk.locator('.ant-modal-confirm').getByRole('button', { name: action, exact: true }).click();
      await desk.locator('.ant-modal-confirm').waitFor({ state: 'hidden' });
      await card.getByText(label, { exact: true }).waitFor();
      await customerStatus(label, state);
    }
    await card.getByText('Chưa thanh toán', { exact: true }).waitFor();
    const createdInvoice = desk.waitForResponse(r => r.url().endsWith(`/appointments/${id}/create-invoice`) && r.ok());
    await card.getByRole('button', { name: 'Tạo hóa đơn' }).click();
    const { invoice_id: invoiceId } = await (await createdInvoice).json();
    const payable = desk.getByTestId('invoice-payable');
    assert((await payable.innerText()).replace(/\D/g, '') === '210000', 'Invoice matches the two booked services');
    await desk.getByRole('button', { name: 'Tiền mặt', exact: true }).click();
    await desk.locator('#cash-received').fill('250000');
    assert((await desk.getByTestId('cash-change').innerText()).includes('40.000'), 'Cash change is 40,000 VND');
    await desk.getByRole('button', { name: 'Xác nhận đã thu tiền' }).click();
    await payable.waitFor({ state: 'hidden' });
    await card.getByText('Đã thanh toán', { exact: true }).waitFor();
    await more.click();
    await desk.getByRole('menuitem', { name: 'Xem hóa đơn' }).click();
    await desk.getByTestId('receipt').getByText('Tiền thối', { exact: true }).waitFor();
    await page.goto(`${base}/profile#invoices`);
    await page.locator('#invoicesList article').filter({ hasText: `Hóa đơn #${invoiceId}` }).getByText('Đã thanh toán', { exact: true }).waitFor();
    const [paid] = await appointments();
    assert(paid.malh === id && paid.trangthai === 'completed' && paid.invoice?.mahd === invoiceId && paid.invoice.trangthai === 'Đã thanh toán', 'Customer and reception agree on the appointment and invoice IDs and states');
    assert(!errors.length && !failedRequests.length && !unexpectedResponses.length, JSON.stringify({ errors, failedRequests, unexpectedResponses }));
    return { appointment: id, invoice: invoiceId, states: ['confirmed', 'in_progress', 'completed'], payment: 'cash', amount: 210000, errors, failedRequests, unexpectedResponses };
  } finally { await deskContext.close(); }
}
