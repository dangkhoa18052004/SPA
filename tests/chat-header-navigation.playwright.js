// Isolated fixture: python tests/master_ui_preview.py --all-ui --port 5097.
async page => {
  const base = new URL(page.url()).origin;
  const fixture = await (await page.request.get(base + '/__qa/ping')).json();
  if (fixture.environment !== 'isolated-sqlite') throw new Error('Use the isolated fixture');

  const login = async role => {
    await page.evaluate(async r => {
      localStorage.clear();
      const d = await (await fetch('/__qa/login/' + r)).json();
      localStorage.setItem('admin_token', d.access_token);
      localStorage.setItem('admin_role', d.role);
    }, role);
  };

  const errors = [], checks = [];
  page.on('pageerror', error => errors.push(error.message));

  await login('letan');
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(`${base}/admin/chat?conversation=1`);
    const thread = page.locator('.care-chat-thread');
    const header = thread.locator('.care-chat-header');
    await header.waitFor();
    const assign = thread.locator('.care-chat-assign');
    await assign.waitFor();

    const layout = await header.evaluate(el => {
      const h = el.getBoundingClientRect();
      const main = el.querySelector('.care-chat-header-main').getBoundingClientRect();
      const box = el.querySelector('.care-chat-assign').getBoundingClientRect();
      return {
        headerWidth: h.width,
        headerRight: h.right,
        mainLeft: main.left,
        mainTop: main.top,
        assignLeft: box.left,
        assignRight: box.right,
        assignTop: box.top,
        assignWidth: box.width,
        innerWidth: window.innerWidth,
      };
    });
    if (layout.assignRight > layout.headerRight + 2 || layout.assignRight > layout.innerWidth + 1) {
      throw new Error(`Assign control overflows right at ${width}px: ${JSON.stringify(layout)}`);
    }
    if (width === 1280) {
      if (layout.assignLeft <= layout.mainLeft + 100 || Math.abs(layout.assignTop - layout.mainTop) > 12) {
        throw new Error(`Assign control is not aligned top-right at 1280px: ${JSON.stringify(layout)}`);
      }
      if (layout.assignWidth > layout.headerWidth * 0.6) {
        throw new Error(`Assign control still stretches across header at 1280px: ${JSON.stringify(layout)}`);
      }
    }
    await page.screenshot({ path: `.test-tmp/chat-header-${width}.png` });
    if (width === 1280) {
      await assign.locator('.ant-collapse-header').click();
      await thread.getByRole('combobox', { name: 'Nhân viên nhận hội thoại', exact: true }).waitFor();
      await page.screenshot({ path: `.test-tmp/chat-header-expanded-${width}.png` });
    }
    checks.push({ width, layout });
  }

  // Clicking customer name opens that customer's profile in /admin/customers.
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(`${base}/admin/chat?conversation=1`);
  const customerLink = page.locator('.care-chat-thread .care-chat-customer-link');
  await customerLink.waitFor();
  const customerName = (await customerLink.innerText()).trim();
  const href = await customerLink.getAttribute('href');
  if (!href || !/^\/admin\/customers\?view=\d+$/.test(href)) {
    throw new Error(`Unexpected customer link href: ${href}`);
  }
  await customerLink.click();
  await page.waitForURL(url => url.pathname === '/admin/customers' && url.searchParams.has('view'));
  const drawer = page.locator('.ant-drawer-content').filter({ has: page.getByText('Hồ sơ khách hàng', { exact: true }) });
  await drawer.waitFor();
  await drawer.getByRole('heading', { name: customerName }).waitFor();
  checks.push({ navigatedTo: page.url(), customerName });

  // Staff role cannot access /admin/customers, so customer name stays plain text.
  await login('staff');
  await page.goto(`${base}/admin/chat?conversation=16`);
  await page.locator('.care-chat-thread .care-chat-header').waitFor();
  if (await page.locator('.care-chat-thread .care-chat-customer-link').count()) {
    throw new Error('Staff should not get a link to forbidden /admin/customers');
  }
  checks.push({ staffPlainHeading: true });

  if (errors.length) throw new Error(errors.join('; '));
  return { checks, pageErrors: errors };
}
