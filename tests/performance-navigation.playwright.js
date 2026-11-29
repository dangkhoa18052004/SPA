// Isolated tests/master_ui_preview.py --all-ui. No production mutations.
async page => {
  const base = new URL(page.url()).origin, errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  if (fixture.environment !== 'isolated-sqlite') throw Error('Isolated fixture required');
  const login = await (await page.request.get(`${base}/__qa/login/staff`)).json();
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(a => localStorage.setItem('admin_token', a.access_token), login);
  await page.goto(`${base}/employee/attendance`);
  await page.locator('.employee-nav').waitFor();
  await page.evaluate(() => { window.__navigationProbe = 'same-document'; });
  for (const [href, name] of [['/employee/appointments', 'Lịch hẹn'], ['/employee/income', 'Thu nhập'], ['/employee/schedule', 'Lịch ca']]) {
    await page.locator('.employee-nav').getByRole('link', { name, exact: true }).click();
    await page.waitForURL(`${base}${href}`);
    await page.locator('h1').waitFor();
    if (await page.evaluate(() => window.__navigationProbe) !== 'same-document') throw Error('Full document reload');
  }
  await page.goBack();
  await page.waitForURL(`${base}/employee/income`);
  if (errors.length) throw Error(JSON.stringify(errors));
  return { employeeTabs: 3, fullReloads: 0, historyBack: true, errors };
}
