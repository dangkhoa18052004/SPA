// Isolated fixture: python tests/master_ui_preview.py --all-ui --port 5097.
async page => {
  const base = new URL(page.url()).origin;
  const fixture = await (await page.request.get(base + '/__qa/ping')).json();
  if (fixture.environment !== 'isolated-sqlite') throw new Error('Use the isolated fixture');
  await page.evaluate(async () => {
    const login = await (await fetch('/__qa/login/admin')).json();
    localStorage.setItem('admin_token', login.access_token);
    localStorage.setItem('admin_role', 'admin');
  });
  const errors = [], checks = [];
  page.on('pageerror', error => errors.push(error.message));

  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(`${base}/admin/customers?view=1`);
    const drawer = page.locator('.ant-drawer-content').filter({ has: page.getByText('Hồ sơ khách hàng', { exact: true }) });
    await drawer.waitFor();
    const section = drawer.locator('section[aria-label="Voucher tặng của khách"]');
    await section.waitFor();

    for (const label of ['Nguồn voucher', 'Trạng thái voucher']) {
      const box = section.getByRole('combobox', { name: label, exact: true });
      const select = box.locator('xpath=ancestor::div[contains(@class,"ant-select")][1]');
      const triggerBox = await select.boundingBox();
      if (!triggerBox || triggerBox.width < 140) {
        throw new Error(`${label} trigger too narrow at ${width}px: ${JSON.stringify(triggerBox)}`);
      }
      await select.click();
      const dropdown = page.locator('.ant-select-dropdown.care-voucher-dropdown:not(.ant-select-dropdown-hidden)').last();
      await dropdown.waitFor();
      await page.waitForTimeout(250);
      const metrics = await dropdown.evaluate(el => {
        const rect = el.getBoundingClientRect();
        const items = [...el.querySelectorAll('.ant-select-item-option-content')].map(node => ({
          text: node.textContent?.trim() || '',
          scrollWidth: node.scrollWidth,
          clientWidth: node.clientWidth,
        }));
        return { width: rect.width, right: rect.right, innerWidth: window.innerWidth, items };
      });
      if (metrics.width < 140) throw new Error(`${label} dropdown too narrow at ${width}px: ${JSON.stringify(metrics)}`);
      if (metrics.right > metrics.innerWidth + 1) throw new Error(`${label} dropdown overflows viewport at ${width}px: ${JSON.stringify(metrics)}`);
      for (const item of metrics.items) {
        if (item.scrollWidth > item.clientWidth + 1) {
          throw new Error(`${label} option truncated at ${width}px: ${JSON.stringify(item)}`);
        }
      }
      if (label === 'Trạng thái voucher') {
        await page.screenshot({ path: `.test-tmp/voucher-filter-${width}.png` });
      }
      await page.keyboard.press('Escape');
      await dropdown.waitFor({ state: 'hidden' });
      checks.push({ width, label, dropdownWidth: metrics.width, optionCount: metrics.items.length });
    }
  }
  if (errors.length) throw new Error(errors.join('; '));
  return { checks, pageErrors: errors };
}
