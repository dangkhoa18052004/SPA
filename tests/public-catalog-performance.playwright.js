// Disposable fixture: tests/master_ui_preview.py --all-ui. Does not benchmark or mutate production.
async page => {
  const base = new URL(page.url()).origin, errors = [], failed = [], calls = [];
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment === 'isolated-sqlite', 'Disposable fixture required');
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && !r.url().includes('/api/auth/restore-session')) failed.push(`${r.status()} ${r.url()}`); });
  page.on('request', r => { const u = new URL(r.url()); if (u.origin === base && u.pathname === '/api/services') calls.push(u.search); });
  // A synthetic photo exercises the real upload, image endpoint and cache without using a person's photo.
  const admin = await (await page.request.get(`${base}/__qa/login/admin`)).json();
  await page.goto(`${base}/__qa/ping`);
  const png = await page.evaluate(() => {
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = 96;
    const ctx = canvas.getContext('2d'); ctx.fillStyle = '#16675b'; ctx.fillRect(0, 0, 96, 96);
    return canvas.toDataURL('image/png').split(',')[1];
  });
  const upload = await page.request.put(`${base}/api/admin/services/1`, {
    headers: { Authorization: `Bearer ${admin.access_token}` },
    multipart: { anhdichvu: { name: 'qa-service.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') } },
  });
  assert(upload.ok(), 'Synthetic service photo saved');
  const auth = await (await page.request.get(`${base}/__qa/login/customer`)).json();
  await page.evaluate(a => { localStorage.clear(); localStorage.setItem('access_token', a.access_token); }, auth);
  const homeResponse = page.waitForResponse(r => new URL(r.url()).pathname === '/api/services');
  await page.goto(`${base}/`);
  const response = await homeResponse, home = await response.json(), homeBytes = new TextEncoder().encode(await response.text()).length;
  await page.locator('#servicesGrid .service-card').nth(5).waitFor();
  assert(calls.length === 1 && calls[0].includes('per_page=6') && calls[0].includes('images=url'), 'Only six lightweight services requested at startup');
  assert(home.services.length === 6 && home.services.every(s => s.anhdichvu === null), 'No image blobs in startup JSON');
  assert(homeBytes < 15000, `Startup JSON bounded: ${homeBytes}`);
  const photo = page.locator('#servicesGrid img[src="/api/services/1/image?width=480"]');
  await photo.scrollIntoViewIfNeeded();
  await page.waitForFunction(() => { const img = document.querySelector('#servicesGrid img[src="/api/services/1/image?width=480"]'); return img?.complete && img.naturalWidth > 0; });
  await page.locator('#chatFloat').click();
  await page.locator('#chatInput').waitFor({ state: 'visible' });
  const beforePicker = calls.length;
  await page.getByRole('button', { name: 'Chọn dịch vụ', exact: true }).click();
  await page.locator('.service-picker-item').nth(24).waitFor();
  assert(calls.length === beforePicker + 1 && calls.at(-1) === '?images=url', 'Picker loads on demand');
  await page.locator('#servicePicker button').click();
  await page.getByRole('button', { name: 'Chọn dịch vụ', exact: true }).click();
  await page.locator('.service-picker-item').nth(24).waitFor();
  assert(calls.length === beforePicker + 1, 'Reopening picker reuses its result');
  await page.locator('#servicePicker').screenshot({ path: '.playwright-cli/catalog-picker-light.png' });
  const sent = page.waitForResponse(r => /\/api\/chat\/conversations\/\d+\/messages$/.test(new URL(r.url()).pathname) && r.request().method() === 'POST');
  await page.locator('.service-picker-item').first().click();
  const message = await sent;
  assert(message.ok() && message.request().postDataJSON().noidung.includes('/api/services/1/image'), 'Shared service card retains the lightweight image URL');
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 960 });
    await page.goto(`${base}/services`);
    await page.locator('.service-card').nth(8).waitFor();
    assert(calls.at(-1).includes('per_page=9') && calls.at(-1).includes('images=url'), 'Catalogue uses lightweight paged API');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Catalogue fits');
    await page.screenshot({ path: `.playwright-cli/catalog-light-${width}.png` });
  }
  await page.goto(`${base}/appointments/create?service=1`);
  await page.locator('.booking-service-image[src="/api/services/1/image?width=480"]').waitFor();
  assert(calls.at(-1) === '?images=url', 'Booking catalogue has no embedded image blobs');
  assert(!errors.length, JSON.stringify(errors)); assert(!failed.length, JSON.stringify(failed));
  return { homeRequests: 1, homeServices: home.services.length, homeJsonBytes: homeBytes,
    pickerLazy: true, pickerReused: true, cardSent: true, catalogueAndBookingImages: true, errors, failed };
}
