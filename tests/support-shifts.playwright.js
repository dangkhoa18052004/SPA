// Run on the disposable branch_ui_preview.py --all-ui fixture.
async page => {
  const base = new URL(page.url()).origin;
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  check((await (await page.request.get(base + '/__qa/ping')).json()).environment === 'isolated-sqlite', 'Expected QA fixture');
  const failures = [];
  page.on('requestfailed', r => { if (r.failure()?.errorText !== 'net::ERR_ABORTED') failures.push(r.url()); });
  page.on('response', r => { if (r.status() >= 400) failures.push(r.status() + ' ' + r.url()); });
  page.on('pageerror', e => failures.push(e.message));
  page.on('console', m => { if (m.type() === 'error') failures.push(m.text()); });
  const admin = await (await page.request.get(base + '/__qa/login/admin')).json();
  await page.evaluate(token => localStorage.setItem('admin_token', token), admin.access_token);
  await page.setViewportSize({width: 1440, height: 1000});
  await page.goto(base + '/admin/staff');
  await page.getByRole('button', {name: 'Thao tác khác cho Nhân viên cơ sở A'}).first().click();
  await page.getByText('Điều động hỗ trợ', {exact: true}).click();
  const panel = page.getByRole('dialog');
  const target = panel.getByRole('combobox');
  await target.click();
  await target.press('Enter');
  const day = new Date(Date.now() + 8 * 86400000).toLocaleDateString('en-GB', {timeZone: 'Asia/Ho_Chi_Minh'});
  const date = panel.locator('#from_date');
  await date.fill(day);
  await date.press('Enter');
  await panel.locator('#allowance').fill('50000');
  await panel.locator('#reason').fill('Hỗ trợ khách buổi chiều');
  await panel.getByText('Tạo ca hỗ trợ').click();
  await panel.getByText('Sắp tới').first().waitFor({timeout: 6000});
  await page.setViewportSize({width: 390, height: 844});
  await panel.getByText('Hủy ca', {exact: true}).first().click();
  await page.locator('.ant-popconfirm').getByText('Hủy ca', {exact: true}).click();
  await panel.getByText('Đã hủy', {exact: true}).first().waitFor({timeout: 5000});
  check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Mobile overflow');
  check(!failures.length, failures.join('\n'));
  return 'Created and cancelled support shift, desktop and mobile';
}
