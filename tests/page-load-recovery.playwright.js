// Run against master_ui_preview.py --all-ui. Missing asset responses are injected only in this browser.
async page => {
  const base = new URL(page.url()).origin, browser = page.context().browser(), results = [];
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  async function session(role) {
    const context = await browser.newContext(), tab = await context.newPage();
    await tab.goto(`${base}/__qa/ping`);
    const auth = await (await tab.request.get(`${base}/__qa/login/${role}`)).json();
    await tab.evaluate(({ auth, role }) => localStorage.setItem(role === 'customer' ? 'access_token' : 'admin_token', auth.access_token), { auth, role });
    return { context, tab };
  }
  for (const test of [
    { name: 'missing-js', path: '/admin/packages', pattern: '**/static/portal/chunks/Packages-*.js', heading: 'Gói dịch vụ' },
    { name: 'missing-css', path: '/admin/reports', pattern: '**/static/portal/assets/Reports-*.css', heading: 'Kinh doanh và vận hành' },
  ]) {
    const { context, tab } = await session('admin');
    try {
      await tab.goto(`${base}/admin/services`);
      if (test.path === '/admin/reports') await tab.locator('.ant-menu-submenu-title').filter({ hasText: 'Báo cáo' }).click();
      await tab.locator(`a[href="${test.path}"]`).first().waitFor();
      let failures = 0, refreshes = 0;
      tab.on('request', r => { if (r.isNavigationRequest() && new URL(r.url()).pathname === test.path) refreshes++; });
      await tab.route(test.pattern, async route => {
        if (refreshes === 0) {
          failures++;
          await route.fulfill({ status: 404, contentType: test.name === 'missing-css' ? 'text/css' : 'text/javascript', body: '' });
        }
        else await route.continue();
      });
      await tab.locator(`a[href="${test.path}"]`).first().click();
      await tab.getByRole('heading', { name: test.heading, exact: true }).waitFor();
      assert(failures >= 1 && refreshes === 1, `${test.name}: failures=${failures}, refreshes=${refreshes}, url=${tab.url()}`);
      assert(await tab.evaluate(() => !!localStorage.getItem('admin_token')), 'Staff login preserved');
      assert(await tab.getByText('Trang chưa tải được', { exact: true }).count() === 0, 'No manual retry required');
      await tab.screenshot({ path: `.playwright-cli/page-load-${test.name}-after.png` });
      results.push({ name: test.name, refreshes, recovered: true });
    } finally { await context.close(); }
  }
  {
    const { context, tab } = await session('customer');
    try {
      let failures = 0, documents = 0;
      tab.on('request', r => { if (r.isNavigationRequest() && new URL(r.url()).pathname === '/profile') documents++; });
      await tab.route('**/static/portal/chunks/account-panels-*.js', async route => {
        if (documents < 2) { failures++; await route.fulfill({ status: 404, contentType: 'text/javascript', body: '' }); }
        else await route.continue();
      });
      await tab.goto(`${base}/profile#appointments`);
      await tab.getByRole('heading', { name: 'Lịch hẹn của tôi', exact: true }).waitFor();
      await tab.locator('#appointments-section .ant-table, #appointments-section .customer-account-cards').first().waitFor();
      assert(failures >= 1 && documents === 2, 'Customer account automatically recovers once');
      assert(new URL(tab.url()).hash === '#appointments', 'Account section preserved');
      assert(await tab.evaluate(() => !!localStorage.getItem('access_token')), 'Customer login preserved');
      assert(await tab.locator('#account-entry-error').count() === 0, 'Customer does not need retry');
      results.push({ name: 'customer-account', recovered: true, sectionPreserved: true });
    } finally { await context.close(); }
  }
  for (const kind of ['persistent-missing-file', 'runtime-error']) {
    const { context, tab } = await session('admin');
    try {
      await tab.goto(`${base}/admin/services`);
      let refreshes = 0;
      tab.on('request', r => { if (r.isNavigationRequest() && new URL(r.url()).pathname === '/admin/packages') refreshes++; });
      await tab.route('**/static/portal/chunks/Packages-*.js', route => route.fulfill({
        status: kind === 'runtime-error' ? 200 : 404, contentType: 'text/javascript',
        body: kind === 'runtime-error' ? 'throw new Error("QA deliberate component error");' : '',
      }));
      await tab.locator('a[href="/admin/packages"]').first().click();
      await tab.getByText('Trang chưa tải được', { exact: true }).waitFor();
      await tab.waitForTimeout(1200);
      assert(refreshes === (kind === 'runtime-error' ? 0 : 1), `${kind}: no reload loop, runtime errors remain visible`);
      assert(await tab.getByRole('button', { name: 'Tải lại', exact: true }).isVisible(), 'Manual retry remains available');
      results.push({ name: kind, refreshes, fallbackVisible: true });
    } finally { await context.close(); }
  }
  return results;
}
