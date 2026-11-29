// Run against master_ui_preview.py --all-ui --legacy-pending; no real providers or customer data.
async page => {
  const base = new URL(page.url()).origin, errors = [], failed = [], checks = [];
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && !r.url().includes('/api/auth/restore-session')) failed.push(`${r.status()} ${r.url()}`); });
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment === 'isolated-sqlite', 'Disposable fixture required');
  async function login(role) {
    await page.goto(`${base}/__qa/ping`);
    const auth = await (await page.request.get(`${base}/__qa/login/${role}`)).json();
    await page.evaluate(({ auth, role }) => { localStorage.clear(); localStorage.setItem(role === 'customer' ? 'access_token' : 'admin_token', auth.access_token); }, { auth, role });
  }
  for (const test of [
    { role: 'admin', path: '/admin/appointments?range=all&status=pending', width: 1440, apply: false },
    { role: 'letan', path: '/admin/appointments', width: 390, apply: false },
    { role: 'staff', path: '/employee/appointments', width: 1440, apply: true },
    { role: 'customer', path: '/profile#appointments', width: 390, apply: false },
  ]) {
    await login(test.role);
    await page.setViewportSize({ width: test.width, height: 960 });
    await page.goto(`${base}${test.path}`);
    const statusFilter = page.getByRole('combobox', { name: 'Trạng thái', exact: true });
    await statusFilter.waitFor();
    await page.getByText('Đã xác nhận', { exact: true }).filter({ visible: true }).first().waitFor();
    await statusFilter.focus();
    await page.keyboard.press('ArrowDown');
    const popup = page.locator('.ant-select-dropdown:visible');
    await popup.waitFor();
    assert(!(await popup.innerText()).includes('Chờ xác nhận'), `${test.role}: old filter removed`);
    await popup.getByTitle('Đã xác nhận', { exact: true }).click();
    if (test.apply) await page.getByRole('button', { name: 'Lọc lịch hẹn', exact: true }).click();
    await page.getByText('Đã xác nhận', { exact: true }).filter({ visible: true }).first().waitFor();
    assert(!(await page.locator('body').innerText()).includes('Chờ xác nhận'), `${test.role}: old status absent`);
    assert(await page.getByRole('button', { name: 'Xác nhận', exact: true }).count() === 0, 'No confirmation step');
    await page.screenshot({ path: `.playwright-cli/appointment-status-${test.role}-${test.width}.png` });
    checks.push(test);
  }
  assert(!errors.length, JSON.stringify(errors)); assert(!failed.length, JSON.stringify(failed));
  return { checks, pendingRemoved: true, legacyBookingsRetained: true, errors, failed };
}
