// Isolated fixture: python tests/master_ui_preview.py --all-ui --port 5089.
async page => {
  const base = new URL(page.url()).origin;
  const fixture = await (await page.request.get(base + '/__qa/ping')).json();
  if (fixture.environment !== 'isolated-sqlite') throw new Error('Use the isolated fixture');
  await page.evaluate(async () => {
    const login = await (await fetch('/__qa/login/admin')).json();
    localStorage.setItem('admin_token', login.access_token); localStorage.setItem('admin_role', 'admin');
  });
  const errors = [], checks = [];
  page.on('pageerror', error => errors.push(error.message));
  let records = [];
  await page.route('**/api/analytics/revenue-timeseries?**', route => route.fulfill({ json: { records } }));
  const row = (date, revenue) => ({ date, revenue, service_revenue: revenue, package_revenue: 0 });
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const kind of ['single', 'multiple', 'zero', 'days']) {
      records = kind === 'single' ? [row('2026-11', 1000000)]
        : kind === 'multiple' ? [row('2025-12', 5000000), row('2026-01', 3000000), row('2026-02', 4000000)]
        : kind === 'zero' ? [row('2026-11', 0)]
        : Array.from({ length: 29 }, (_, i) => row(`2026-11-${String(i + 1).padStart(2, '0')}`, (i + 1) * 100000));
      const group = kind === 'days' ? 'day' : 'month';
      const range = kind === 'multiple' ? 'from=2025-12-01&to=2026-02-28' : 'from=2026-11-01&to=2026-11-29';
      await page.goto(`${base}/admin/dashboard?group=${group}&${range}`);
      const card = page.locator('.ant-card').filter({ has: page.getByText(group === 'month' ? 'Thực thu theo tháng' : 'Thực thu theo ngày', { exact: true }) });
      await card.waitFor();
      if (kind === 'zero') {
        await card.getByText('Chưa có thực thu trong khoảng ngày này', { exact: true }).waitFor();
        if (await card.locator('.revenue-bar-fill').count()) throw new Error('Zero revenue must not draw a positive bar');
      } else {
        await card.locator('.revenue-bar-fill').first().waitFor();
        const fills = card.locator('.revenue-bar-fill');
        if (await fills.count() !== records.length) throw new Error('Missing periods');
        for (let i = 0; i < records.length; i++) {
          if ((await fills.nth(i).boundingBox()).width > 41) throw new Error('Revenue bar stretches across the chart');
        }
        if (kind === 'single') {
          await card.getByText('11/2026', { exact: true }).waitFor();
          const text = await card.locator('.revenue-bar-value').innerText();
          if (text.replace(/\D/g, '') !== '1000000') throw new Error('Single month amount is not visible');
          await card.screenshot({ path: `.test-tmp/revenue-single-${width}.png` });
        }
        if (kind === 'multiple') {
          const labels = await card.locator('.revenue-bar small').allTextContents();
          if (labels.join(',') !== '12/2025,01/2026,02/2026') throw new Error('Month/year labels are ambiguous');
          const heights = await fills.evaluateAll(items => items.map(item => item.getBoundingClientRect().height));
          if (Math.abs(heights[1] / heights[0] - .6) > .01) throw new Error('Relative revenue heights changed');
          for (const label of await card.locator('.revenue-bar small').all()) if (!await label.isVisible()) throw new Error('Month label hidden on mobile');
        }
      }
      if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Chart overflows the page');
      checks.push({ width, kind });
    }
  }
  if (errors.length) throw new Error(errors.join('; '));
  return { checks, pageErrors: errors };
}
