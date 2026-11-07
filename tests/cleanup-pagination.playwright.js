async (page) => {
  const base = 'http://127.0.0.1:5097';
  const assert = (value, message) => { if (!value) throw Error(message); };
  const errors = [], failed = [], httpErrors = [], checks = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('requestfailed', r => { if (r.failure()?.errorText !== 'net::ERR_ABORTED') failed.push(r.url()); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 503) httpErrors.push([r.status(), r.url()]); });
  await page.goto(base + '/__qa/ping');
  assert((await page.evaluate(async () => (await (await fetch('/__qa/ping')).json()).environment)) === 'isolated-sqlite', 'disposable fixture');
  await page.evaluate(async () => {
    localStorage.clear();
    const login = await (await fetch('/__qa/login/admin')).json();
    localStorage.setItem('admin_token', login.access_token);
    localStorage.setItem('admin_role', login.role);
  });
  const sample = await page.evaluate(async () => {
    const headers = { Authorization: 'Bearer ' + localStorage.getItem('admin_token') };
    return (await (await fetch('/api/admin/packages/treatments', { headers })).json()).treatments[0];
  });
  assert(sample, 'seed treatment');
  let release, started, slow = false, rejectOnce = false;
  await page.unroute(/\/api\/admin\/packages\/treatments\?/);
  await page.route(/\/api\/admin\/packages\/treatments\?/, async route => {
    const url = new URL(route.request().url());
    if (url.searchParams.has('before_id')) {
      if (rejectOnce) { rejectOnce = false; return route.fulfill({ status: 503, json: { message: 'QA page unavailable' } }); }
      if (slow) { started?.(); await new Promise(resolve => { release = resolve; }); }
      return route.fulfill({ json: { treatments: Array.from({ length: 5 }, (_, i) => ({ ...sample, mathe: 300 - i, customer_name: 'QA Older ' + i })), has_more: false, next_before_id: null } });
    }
    const filtered = !!url.searchParams.get('status');
    return route.fulfill({ json: {
      treatments: filtered ? [{ ...sample, mathe: 42, status: 'cancelled', customer_name: 'QA Filtered' }]
        : Array.from({ length: 200 }, (_, i) => ({ ...sample, mathe: 500 - i, customer_name: 'QA First ' + i })),
      has_more: !filtered, next_before_id: filtered ? null : 301
    } });
  });
  await page.setViewportSize({ width: 390, height: 900 });
  for (const legacy of [false, true]) {
    await page.goto(base + '/admin/packages?tab=treatments' + (legacy ? '&ui=legacy' : ''));
    const more = legacy ? page.locator('#loadMoreTreatments') : page.getByRole('button', { name: 'Xem thêm liệu trình', exact: true });
    await more.waitFor();
    rejectOnce = true;
    await more.click();
    await page.getByText('QA page unavailable', { exact: true }).waitFor();
    assert(await page.getByText('#500 · QA First 0', { exact: true }).count() > 0, 'older-page failure preserves first page');
    await more.click();
    await page.getByText(legacy ? '#296 · QA Older 4' : '#296 · QA Older 4', { exact: true }).waitFor();
    assert(!await more.isVisible(), 'last page hides load-more');
    checks.push((legacy ? 'legacy' : 'React') + ': 200+5 records, retry preserves rows, cursor exhausted');

    await page.goto(base + '/admin/packages?tab=treatments' + (legacy ? '&ui=legacy' : ''));
    await more.waitFor();
    slow = true;
    const pending = new Promise(resolve => { started = resolve; });
    const clicking = more.click();
    await Promise.race([pending, new Promise((_, reject) => setTimeout(() => reject(Error('older request did not start')), 5000))]);
    if (legacy) await page.locator('#treatmentStatusFilter').selectOption('cancelled');
    else {
      await page.getByRole('combobox', { name: 'Trạng thái liệu trình' }).press('Enter');
      await page.getByTitle('Đã hủy', { exact: true }).click();
    }
    await page.getByText('#42 · QA Filtered', { exact: true }).waitFor();
    release(); slow = false;
    await clicking;
    await page.waitForTimeout(200);
    assert(await page.getByText('QA Older 4', { exact: false }).count() === 0, 'stale page cannot mix into changed filter');
    assert(!await more.isVisible(), 'filtered page has no stale cursor');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), '390px no overflow');
    await page.screenshot({ path: 'output/cleanup-v1-2026-11-07/pagination-' + (legacy ? 'legacy' : 'react') + '-390.png', fullPage: true });
    checks.push((legacy ? 'legacy' : 'React') + ': filter resets cursor and rejects late older page');
  }
  await page.unroute(/\/api\/admin\/packages\/treatments\?/);
  assert(errors.length === 0, 'JavaScript errors: ' + JSON.stringify(errors));
  assert(failed.length === 0, 'Failed requests: ' + JSON.stringify(failed));
  assert(httpErrors.length === 0, 'Unexpected HTTP errors: ' + JSON.stringify(httpErrors));
  return { checks, errors, failed, httpErrors };
}
