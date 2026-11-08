// Setup: python tests/master_ui_preview.py --port 5117 --all-ui
// Disposable SQLite fixture only; never run against the business app.
async page => {
  const base = 'http://127.0.0.1:5117';
  const ping = await page.request.get(base + '/__qa/ping');
  const fixture = await ping.json();
  if (!JSON.stringify(fixture).includes('isolated-sqlite')) throw new Error('Not an isolated fixture');
  // This fixture has no favicon route; it is unrelated to account workflows.
  await page.route('**/favicon.ico', route => route.fulfill({status: 204, body: ''}));
  const errors = [], failed = [], securityRequests = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('requestfailed', r => { if (r.failure()?.errorText !== 'net::ERR_ABORTED') failed.push(r.url()); });
  page.on('request', r => { if (r.url().includes('/api/me/security')) securityRequests.push(r.url()); });
  for (const role of ['admin', 'manager', 'letan', 'staff']) {
    const login = await page.request.get(base + '/__qa/login/' + role);
    const auth = await login.json();
    await page.goto(base + '/admin/login');
    await page.evaluate(({access_token, role}) => {
      localStorage.setItem('admin_token', access_token);
      localStorage.setItem('admin_role', role);
    }, auth);
    for (const width of [390, 1440]) {
      await page.setViewportSize({width, height: 950});
      await page.goto(base + '/admin/profile');
      await page.locator('.profile-head').waitFor();
      if (await page.locator('a[href="/admin/security"]').count()) throw new Error('Security link remains');
      if (/Bảo mật tài khoản|xác minh hai bước/.test(await page.locator('body').innerText())) throw new Error('Security notice remains');
      await page.locator('.admin-account').click();
      await page.getByRole('menuitem', {name: 'Trang cá nhân', exact: true}).waitFor();
      if (await page.getByRole('menuitem', {name: 'Bảo mật tài khoản', exact: true}).count()) throw new Error('Security account menu remains');
      await page.keyboard.press('Escape');
      await page.screenshot({path: `output/retire-staff-security-20261108/profile-${role}-${width}.png`});
    }
    await page.goto(base + '/employee/account');
    await page.getByText('Tài khoản', {exact: true}).first().waitFor();
    await page.locator('main .ant-card').waitFor();
    if (await page.locator('a[href="/admin/security"]').count()) throw new Error('Employee security link remains');
  }
  // Exercise the staff and position screens that used to show verification notices.
  const auth = await (await page.request.get(base + '/__qa/login/admin')).json();
  await page.evaluate(a => localStorage.setItem('admin_token', a.access_token), auth);
  for (const path of ['/admin/staff', '/admin/roles']) {
    await page.goto(base + path);
    await page.locator('.ant-table').waitFor();
    if (/xác minh hai bước|Bảo mật tài khoản/.test(await page.locator('body').innerText())) throw new Error('People notice remains');
  }
  if (errors.length || failed.length || securityRequests.length) throw new Error(JSON.stringify({errors, failed, securityRequests}));
  return {roles: 4, widths: [390, 1440], securityRequests: 0, consoleErrors: 0, failedRequests: 0};
}
