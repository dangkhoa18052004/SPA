// Disposable fixture: python tests/master_ui_preview.py --all-ui --port 5089.
async page => {
  const base = new URL(page.url()).origin;
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment === 'isolated-sqlite', 'Use the isolated fixture');
  const errors = [], rejections = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => {
    if (response.url().endsWith('/api/me/operations') && response.status() === 422) rejections.push(response.status());
  });
  const login = await (await page.request.get(`${base}/__qa/login/admin`)).json();
  const parts = login.access_token.split('.');
  parts[2] = (parts[2][0] === 'A' ? 'B' : 'A') + parts[2].slice(1);
  const invalid = parts.join('.');
  for (const target of ['/admin/dashboard', '/employee/attendance']) {
    await page.evaluate(token => {
      localStorage.setItem('admin_token', token);
      localStorage.setItem('admin_role', 'admin');
      localStorage.setItem('admin_user', JSON.stringify({ manv: 1 }));
    }, invalid);
    await page.goto(base + target);
    await page.waitForURL(`${base}/admin/login?next=${encodeURIComponent(target)}`);
    await page.getByRole('heading', { name: 'Đăng nhập nhân viên' }).waitFor();
    const cleared = await page.evaluate(() => ['admin_token', 'admin_role', 'admin_user'].every(key => !localStorage.getItem(key)));
    assert(cleared, 'All stale staff credentials are cleared');
    assert(!(await page.locator('body').innerText()).includes('Signature verification failed'), 'Hide the technical token error');
  }
  assert(rejections.length === 2, 'Both portals exercise the real signature verification failure');
  await page.evaluate(result => {
    localStorage.setItem('admin_token', result.access_token);
    localStorage.setItem('admin_role', 'admin');
  }, login);
  await page.goto(`${base}/admin/dashboard`);
  await page.locator('.admin-sidebar').waitFor();
  assert(await page.evaluate(() => !!localStorage.getItem('admin_token')), 'A valid session stays signed in');
  assert(!errors.length, 'No browser exceptions: ' + errors.join('; '));
  return { invalidSignatureRedirects: rejections.length, validSessionKept: true, pageErrors: errors };
}
