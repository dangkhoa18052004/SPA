// Run on tests/master_ui_preview.py --all-ui. The visual viewport mock models
// an iOS keyboard that changes visible height/offset without resizing the page.
async page => {
  const base = new URL(page.url()).origin;
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  const fixture = await (await page.request.get(base + '/__qa/ping')).json();
  assert(fixture.environment === 'isolated-sqlite', 'Use the isolated fixture');
  const errors = [], failures = [], checks = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => {
    if (!request.failure()?.errorText.includes('ERR_ABORTED')) failures.push(request.url());
  });
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.request.get(base + '/__qa/login/guest');
  await page.route('**/api/ai/status', route => route.fulfill({ json: {
    configured: true, chat_jobs: false, conversation_kind: 'anonymous', conversation_scope: 'mobile-qa'
  } }));
  await page.route('**/api/appointments/available-slots?**', route => route.fulfill({ json: {
    success: true, date: new URL(route.request().url()).searchParams.get('date'), duration_minutes: 30,
    day_status: 'open', slots: [{ time: '10:00', available: true }], suggestions: []
  } }));
  await page.addInitScript(() => {
    const viewport = new EventTarget();
    let visibleHeight;
    Object.assign(viewport, { offsetTop: 0, offsetLeft: 0, scale: 1 });
    Object.defineProperties(viewport, {
      width: { get: () => innerWidth }, height: { get: () => visibleHeight ?? innerHeight }
    });
    Object.defineProperty(window, 'visualViewport', { configurable: true, value: viewport });
    window.__qaViewport = (height, top, event = 'resize') => {
      visibleHeight = height;
      viewport.offsetTop = top;
      viewport.dispatchEvent(new Event(event));
    };
    localStorage.setItem('binspa.ai.history.anonymous', JSON.stringify(Array.from({ length: 12 }, (_, i) => ({
      role: i % 2 ? 'model' : 'user', text: 'Nội dung tư vấn chăm sóc da để kiểm tra cuộn tin nhắn trên điện thoại. '.repeat(3)
    }))));
  });
  for (const width of [320, 360, 390, 430, 768]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + '/');
    await page.locator('.ai-fab').click();
    assert(!await page.locator('.ai-input input').evaluate(input => document.activeElement === input), 'Opening mobile chat does not force the keyboard');
    const panel = page.locator('.ai-panel');
    await page.waitForFunction(() => document.body.classList.contains('ai-chat-open'));
    assert(await page.locator('.mobile-bottom-nav').evaluate(nav => getComputedStyle(nav).visibility === 'hidden'), 'Hide page navigation behind chat');
    const full = await panel.boundingBox();
    assert(full.x >= 0 && full.x + full.width <= width + 1 && full.height <= 844, 'Full chat fits phone');
    await page.locator('.ai-input input').fill('Tôi muốn tư vấn chăm sóc da');
    await page.evaluate(() => window.__qaViewport(320, 140));
    await page.waitForFunction(() => Math.abs(document.querySelector('.ai-panel').getBoundingClientRect().height - 320) < 1);
    for (const selector of ['.ai-head', '[data-close]', '.ai-input', '.ai-input button']) {
      const box = await page.locator(selector).boundingBox();
      assert(box.y >= 139 && box.y + box.height <= 461 && box.x >= 0 && box.x + box.width <= width + 1, `Keyboard keeps ${selector} visible at ${width}px`);
    }
    assert(await page.locator('.ai-log').evaluate(log => log.clientHeight > 0 && log.scrollHeight > log.clientHeight), 'Messages scroll inside remaining space');
    assert(await page.locator('.ai-input input').evaluate(input => parseFloat(getComputedStyle(input).fontSize) >= 16), 'Input avoids iOS focus zoom');
    const send = await page.locator('.ai-input button').boundingBox();
    assert(send.width >= 44 && send.height >= 44, 'Send target stays usable');
    if (width === 390) await page.screenshot({ path: '.test-tmp/mobile-chat-keyboard-fixed.png' });
    await page.evaluate(() => window.__qaViewport(320, 200, 'scroll'));
    await page.waitForFunction(() => Math.abs(document.querySelector('.ai-panel').getBoundingClientRect().top - 200) < 1);
    await page.evaluate(() => window.__qaViewport(844, 0));
    await page.waitForFunction(() => document.querySelector('.ai-panel').getBoundingClientRect().height > 800);
    await page.locator('[data-close]').click();
    assert(!await page.evaluate(() => document.body.classList.contains('ai-chat-open')), 'Closing releases the page');
    assert(await page.locator('.mobile-bottom-nav').evaluate(nav => getComputedStyle(nav).visibility !== 'hidden'), 'Closing restores navigation');
    await page.goto(base + '/appointments/create?service=1');
    const date = page.getByTestId('booking-date');
    await date.waitFor();
    await date.fill('2099-01-07');
    assert(await date.inputValue() === '2099-01-07', 'Native date value remains editable');
    const boxes = await date.evaluate(input => ({
      field: input.getBoundingClientRect().toJSON(), control: input.parentElement.getBoundingClientRect().toJSON(),
      padding: getComputedStyle(input).paddingInline, card: input.closest('.bg-card').getBoundingClientRect().toJSON()
    }));
    assert(boxes.field.right <= boxes.control.right + 1 && boxes.control.right <= width && boxes.field.left >= boxes.control.left, 'Date stays inside its wrapper');
    assert(parseFloat(boxes.padding) === 0, 'No inline padding on native iOS date input');
    assert(!await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), 'Booking has no horizontal overflow');
    await page.getByRole('button', { name: '10:00', exact: true }).click();
    if (width < 768) {
      const fab = await page.locator('.ai-fab').boundingBox();
      const actions = await page.locator('.booking-actions').boundingBox();
      const summary = await page.locator('.booking-mobile-summary').boundingBox();
      assert(fab.y >= actions.y + actions.height || fab.y + fab.height <= actions.y, 'AI launcher does not cover booking actions');
      assert(fab.y >= summary.y && fab.y + fab.height <= summary.y + summary.height, 'AI launcher stays in the reserved bottom bar');
    }
    if (width === 390) {
      await date.scrollIntoViewIfNeeded();
      await page.screenshot({ path: '.test-tmp/mobile-booking-date-fixed.png' });
    }
    await page.locator('.ai-fab').click();
    assert(await page.locator('.booking-mobile-summary').evaluate(bar => getComputedStyle(bar).visibility === 'hidden') || width >= 768, 'Booking bar does not cover chat');
    await page.locator('[data-close]').click();
    checks.push({ width, keyboard: true, dateContained: true });
  }
  await page.setViewportSize({ width: 844, height: 390 });
  await page.goto(base + '/');
  await page.locator('.ai-fab').click();
  await page.locator('.ai-input input').fill('Tư vấn khi xoay ngang');
  await page.evaluate(() => window.__qaViewport(180, 40));
  await page.waitForFunction(() => document.querySelector('.ai-panel').getBoundingClientRect().height === 180);
  for (const selector of ['[data-close]', '.ai-input']) {
    const box = await page.locator(selector).boundingBox();
    assert(box.y >= 39 && box.y + box.height <= 221, 'Landscape keyboard keeps controls visible');
  }
  await page.locator('[data-close]').click();
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(base + '/');
  await page.locator('.ai-fab').click();
  assert(!await page.evaluate(() => document.body.classList.contains('ai-chat-open')), 'Desktop page stays unlocked');
  assert((await page.locator('.ai-panel').boundingBox()).width === 380, 'Desktop retains its floating panel');
  assert(!errors.length && !failures.length, JSON.stringify({ errors, failures }));
  return { checks, landscapeKeyboard: true, desktop: true, pageErrors: errors, failedRequests: failures };
}
