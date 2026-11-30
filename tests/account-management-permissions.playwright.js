// Run against tests/master_ui_preview.py after the frontend build:
// playwright-cli goto http://127.0.0.1:5097/__qa/ping
// playwright-cli run-code --filename=tests/account-management-permissions.playwright.js
async page => {
  const base = new URL(page.url()).origin;
  const errors = [], failedRequests = [], checks = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => failedRequests.push(request.url()));
  page.on('response', response => {
    if (response.url().includes('/api/') && response.status() >= 400) {
      failedRequests.push(`${response.status()} ${response.url()}`);
    }
  });
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  const login = async role => {
    await page.goto(base + '/__qa/ping');
    await page.evaluate(async role => {
      localStorage.clear();
      const response = await fetch('/api/auth/login/staff', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ taikhoan: role === 'admin' ? 'admin_test' : 'qa_manager', matkhau: 'password' }),
      });
      const account = await response.json();
      if (!response.ok) throw new Error('Fixture login failed');
      localStorage.setItem('admin_token', account.access_token);
      localStorage.setItem('admin_role', account.user.role);
      localStorage.setItem('admin_user', JSON.stringify(account.user));
    }, role);
  };

  for (const role of ['manager', 'admin']) {
    await login(role);
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 960 });
      await page.goto(base + '/admin/customers?q=' + encodeURIComponent('Khách hàng Test'));
      const row = page.locator(width === 1440 ? 'tr[data-row-key="1"]' : '.mobile-cards .small-card').filter({ hasText: 'Khách hàng Test' });
      await row.waitFor({ state: 'visible' });
      assert(await row.getByRole('button', { name: 'Sửa', exact: true }).count() === (role === 'admin' ? 1 : 0), `${role}: edit permission`);
      assert(await row.getByRole('button', { name: 'Khóa', exact: true }).count() === (role === 'admin' ? 1 : 0), `${role}: lock permission`);
      assert(await page.getByRole('button', { name: '+ Thêm khách hàng', exact: true }).isVisible(), `${role}: add customer retained`);
      await row.getByRole('button', { name: 'Hồ sơ', exact: true }).click();
      const profile = page.locator('.ant-drawer-open');
      await profile.locator('.profile-head').waitFor();
      assert(await profile.getByRole('button', { name: 'Sửa thông tin', exact: true }).count() === (role === 'admin' ? 1 : 0), `${role}: profile edit permission`);
      checks.push(`${role} customer permissions at ${width}px`);
    }
  }

  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto(base + '/admin/staff');
  const staffRow = page.locator('tr[data-row-key="1"]');
  await staffRow.getByRole('button', { name: 'Sửa', exact: true }).click();
  const form = page.locator('.ant-drawer-open');
  const password = form.getByLabel('Mật khẩu mới', { exact: true });
  await password.waitFor({ state: 'visible' });
  assert(await password.inputValue() === '', 'Password is never prefilled');
  await form.getByLabel('Họ tên', { exact: true }).fill('Nhân viên giữ mật khẩu');
  await page.getByTestId('staff-save').click();
  await form.waitFor({ state: 'hidden' });
  const loginStaff = candidate => page.evaluate(async matkhau => {
    const response = await fetch('/api/auth/login/staff', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ taikhoan: 'staff_test', matkhau }),
    });
    return response.status;
  }, candidate);
  assert(await loginStaff('password') === 200, 'Blank password preserves existing login');
  checks.push('Blank password preserves existing password');

  await staffRow.getByRole('button', { name: 'Sửa', exact: true }).click();
  await password.fill('short');
  await page.getByTestId('staff-save').click();
  await form.getByText('Ít nhất 6 ký tự', { exact: true }).waitFor();
  checks.push('Short password rejected in form');
  await password.fill('new-browser-password');
  await page.getByTestId('staff-save').click();
  await form.waitFor({ state: 'hidden' });
  assert(await loginStaff('new-browser-password') === 200, 'New password works after admin save');
  checks.push('Admin saves new password and employee can log in');
  assert(errors.length === 0, errors.join('\n'));
  assert(failedRequests.length === 0, failedRequests.join('\n'));
  return { checks, errors, failedRequests };
}
