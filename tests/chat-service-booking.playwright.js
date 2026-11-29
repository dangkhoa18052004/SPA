// Run against master_ui_preview.py --all-ui. All customers, bookings and providers are disposable.
async page => {
  const base = new URL(page.url()).origin, errors = [], failed = [], checks = [], marker = `QA-${Date.now()}`;
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if (m.type() === 'error' && m.location().url.startsWith(base) && !m.text().includes('401')) errors.push(m.text()); });
  page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && !r.url().includes('/api/auth/restore-session')) failed.push(`${r.status()} ${r.url()}`); });
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment === 'isolated-sqlite', 'Disposable fixture required');
  const login = async role => {
    const auth = await (await page.request.get(`${base}/__qa/login/${role}`)).json();
    await page.goto(`${base}/__qa/ping`);
    await page.evaluate(a => { localStorage.clear(); localStorage.setItem('admin_token', a.access_token); }, auth);
    return { Authorization: `Bearer ${auth.access_token}` };
  };
  const headers = await login('admin');
  const catalog = await (await page.request.get(`${base}/api/admin/services`, { headers })).json();
  const services = (Array.isArray(catalog) ? catalog : catalog.services).filter(s => s.active !== false).slice(0, 2);
  const conversations = (await (await page.request.get(`${base}/api/chat/conversations`, { headers })).json()).conversations;
  for (const id of [1, 16]) {
    const customer = await (await page.request.get(`${base}/__qa/customer-token/${id}`)).json();
    for (const [index, service] of [...services, { madv: 999999, tendv: 'Không còn phục vụ', gia: 1, thoiluong: 30 }].entries()) {
      const response = await page.request.post(`${base}/api/chat/conversations/${id}/messages`, {
        headers: { Authorization: `Bearer ${customer.access_token}` },
        data: { noidung: `[SERVICE_CARD:${service.madv}|${service.tendv}|${service.gia}|${service.thoiluong || 60}|/static/images/default-service.jpg] Xin đặt ${marker} ${index}` },
      });
      assert(response.ok(), 'Service card seeded');
    }
  }
  const day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(Date.now() + 3 * 86400000));
  const existing = await (await page.request.get(`${base}/api/admin/appointments?start_date=${day}&end_date=${day}`, { headers })).json();
  const slots = ['08:00', '10:00', '12:00', '14:00', '16:00'].filter(time => !existing.some(row => row.ngaygio.slice(11, 16) === time));
  for (const test of [
    { role: 'admin', compact: false, width: 1440, conversation: 1, service: 0, time: slots[0] },
    { role: 'letan', compact: true, width: 390, conversation: 16, service: 1 },
    { role: 'manager', compact: false, width: 390, conversation: 1, service: 1 },
    { role: 'staff', compact: true, width: 320, conversation: 16, service: 0, time: slots[1] },
  ]) {
    const actorHeaders = await login(test.role);
    const conversation = conversations.find(c => c.maht === test.conversation), service = services[test.service];
    await page.setViewportSize({ width: test.width, height: 960 });
    if (test.compact) {
      await page.goto(`${base}/admin/services`);
      await page.locator('.staff-chat-trigger').click();
      await page.getByRole('textbox', { name: 'Tìm khách trong hộp chat' }).fill(conversation.customer_name);
      await page.locator('.staff-chat-conversation').filter({ hasText: conversation.customer_name }).click();
    } else await page.goto(`${base}/admin/chat?conversation=${conversation.maht}`);
    const thread = page.locator('.care-chat-thread'), draft = thread.getByRole('textbox', { name: 'Tin nhắn cho khách' });
    await draft.fill(`Bản nháp ${test.role}`);
    await thread.locator('.care-message').filter({ hasText: `Xin đặt ${marker} ${test.service}` }).getByRole('button', { name: 'Đặt lịch ngay', exact: true }).click();
    const drawer = page.getByRole('dialog', { name: 'Tạo lịch hẹn', exact: true });
    await drawer.waitFor();
    await drawer.locator('.ant-select-selection-item').filter({ hasText: conversation.customer_name }).waitFor();
    assert(await drawer.getByRole('combobox', { name: 'Khách hàng', exact: true }).isDisabled(), 'Customer locked to the conversation');
    await drawer.locator('.ant-select-selection-item').filter({ hasText: service.tendv }).waitFor();
    assert((await drawer.getByTestId('booking-quote').innerText()).includes('1 dịch vụ'), 'Exactly the clicked service selected');
    await drawer.screenshot({ path: `.playwright-cli/chat-booking-${test.role}-${test.width}.png` });
    assert(await drawer.evaluate(el => el.getBoundingClientRect().right <= innerWidth && el.scrollWidth <= el.clientWidth), 'Drawer fits');
    if (test.time) {
      await drawer.getByRole('textbox', { name: 'Ngày hẹn', exact: true }).fill(day);
      await drawer.getByRole('combobox', { name: 'Giờ hẹn', exact: true }).fill(test.time);
      await page.locator('.ant-select-dropdown:visible').getByTitle(test.time, { exact: true }).click();
      const created = page.waitForResponse(r => r.url() === `${base}/api/admin/appointments` && r.request().method() === 'POST');
      await drawer.getByTestId('booking-save').click();
      const response = await created;
      assert(response.status() === 201, `Booking created ${test.role}: ${await response.text()}`);
      const sent = response.request().postDataJSON();
      assert(sent.makh === conversation.makh && JSON.stringify(sent.madv_list) === JSON.stringify([service.madv]), 'Exact customer and service submitted');
      const saved = await response.json();
      const detail = (await (await page.request.get(`${base}/api/admin/appointments/${saved.malh}`, { headers: actorHeaders })).json()).appointment;
      assert(detail.khachhang.makh === conversation.makh && detail.services.some(s => s.madv === service.madv), 'Persisted booking has exact customer and service');
    } else {
      if (test.compact) {
        await drawer.getByRole('combobox', { name: 'Dịch vụ', exact: true }).focus();
        await page.keyboard.press('Escape');
        await page.getByRole('button', { name: 'Tiếp tục nhập', exact: true }).click();
        assert(await page.locator('#staff-chat-panel').isVisible(), 'Escape in drawer preserves floating chat');
      }
      await drawer.getByRole('button', { name: 'Hủy', exact: true }).click();
      await page.getByRole('button', { name: 'Bỏ', exact: true }).click();
    }
    await drawer.waitFor({ state: 'hidden' });
    assert(await draft.inputValue() === `Bản nháp ${test.role}`, 'Chat draft preserved');
    await thread.locator('.care-message').filter({ hasText: `Xin đặt ${marker} 2` }).getByRole('button', { name: 'Đặt lịch ngay', exact: true }).click();
    await thread.getByText('Dịch vụ này hiện không còn nhận đặt lịch. Vui lòng chọn dịch vụ khác.', { exact: true }).waitFor();
    assert(await drawer.count() === 0, 'Unavailable service never replaced with another service');
    checks.push(test);
  }
  assert(!errors.length, JSON.stringify(errors)); assert(!failed.length, JSON.stringify(failed));
  return { checks, exactCustomerAndService: true, technicianBookingSaved: true, draftsPreserved: true, unavailableServiceHandled: true, errors, failed };
}
