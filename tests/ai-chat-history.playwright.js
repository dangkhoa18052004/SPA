// Disposable advice preview on port 5079; provider responses are simulated.
async page => {
  const browser = page.context().browser();
  let context = await browser.newContext();
  const errors = [], failures = [], httpErrors = [], consoleErrors = [], checks = [];
  const attach = async () => {
    page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    page.on('requestfailed', r => failures.push(r.url()));
    page.on('response', r => {if (r.status() >= 400) httpErrors.push({url:r.url(),status:r.status()});});
    page.on('console', m => {if (m.type() === 'error') consoleErrors.push({text:m.text(),url:m.location().url});});
  };
  const assert = (ok, message) => {if (!ok) throw Error(message);};
  const base = 'http://127.0.0.1:5079';
  const open = async () => {
    await page.locator('.ai-fab').waitFor({state:'attached'});
    if (await page.locator('#aiPanel').isHidden()) await page.locator('.ai-fab').click();
  };
  const ask = async text => {
    await page.locator('[data-form] input').fill(text);
    const request = page.waitForRequest(r => r.url().endsWith('/api/ai/chat') && r.method() === 'POST');
    await page.locator('[data-form] button').click();
    const payload = (await request).postDataJSON();
    await page.waitForFunction(() => !document.querySelector('[data-form] button').disabled);
    return payload;
  };
  await attach();
  await page.goto(base + '/__preview/session'); await open();
  await ask('Dịch vụ nào đang giảm giá?');
  assert((await page.locator('[data-log]').innerText()).includes('270.000đ'), 'Guest answer missing');
  await page.locator('[data-close]').click(); await open();
  assert(await page.locator('.ai-user').count() === 1, 'Closing panel lost messages');
  await page.close(); await attach(); await page.goto(base + '/services'); await open();
  assert(await page.locator('.ai-user').count() === 1, 'Closing tab lost messages');
  checks.push('close/reopen panel and tab preserves history');
  // Fresh browser session with only persistent localStorage; session cookies are absent.
  let state = await context.storageState(); state.cookies = [];
  await context.close(); context = await browser.newContext({storageState: state}); await attach();
  await page.goto(base + '/services'); await open();
  assert((await page.locator('[data-log]').innerText()).includes('270.000đ'), 'New session lost guest history');
  let payload = await ask('Tư vấn gói liệu trình cho tôi');
  assert(payload.history.some(h => h.role === 'user' && h.text === 'Dịch vụ nào đang giảm giá?'), 'AI did not receive previous context');
  checks.push('new browser session retains anonymous history and sends context to AI');
  const oldTitle = await page.locator('[data-thread-title]').innerText();
  await page.locator('[data-reset]').click();
  assert(await page.locator('.ai-user').count() === 0, 'New conversation retained old messages');
  payload = await ask('Địa chỉ spa?');
  assert(payload.history.length === 0, 'New conversation sent another conversation context');
  await page.locator('[data-history]').click();
  assert(await page.locator('[data-conversation]').count() === 2, 'Previous conversation not listed');
  await page.getByRole('button', {name: oldTitle, exact:false}).click();
  assert(await page.locator('.ai-user').count() === 2, 'Could not reopen old conversation');
  payload = await ask('Tư vấn tiếp gói liệu trình');
  assert(payload.history.some(h => h.text === 'Tư vấn gói liệu trình cho tôi') && !payload.history.some(h => h.text === 'Địa chỉ spa?'), 'Selected conversation context was mixed');
  await page.reload(); await open();
  assert(await page.locator('.ai-user').count() === 3, 'Reload lost selected conversation');
  await page.locator('[data-history]').click();
  for (const width of [360,390,768,1440]) {
    await page.setViewportSize({width,height:900});
    const box=await page.locator('#aiPanel').boundingBox();
    assert(box.x >= 0 && box.x + box.width <= width + 1, 'History panel overflows screen');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Page overflows');
    await page.screenshot({path:`.playwright-cli/ai-conversations-${width}.png`});
  }
  await page.getByRole('button', {name:'Quay lại cuộc trò chuyện',exact:true}).click();
  checks.push('create new conversation, browse history, resume the right context, responsive history at 360/390/768/1440');
  await page.goto(base + '/__preview/session?customer=1'); await open();
  assert(await page.locator('.ai-user').count() === 0, 'Guest history leaked to member');
  await ask('Dịch vụ nào đang giảm giá?');
  assert((await page.locator('[data-log]').innerText()).includes('240.000đ'), 'Member answer missing');
  state = await context.storageState(); state.cookies = [];
  for (const origin of state.origins) origin.localStorage = origin.localStorage.filter(item => !['access_token','user_info'].includes(item.name));
  await context.close(); context = await browser.newContext({storageState: state}); await attach();
  await page.goto(base + '/__preview/session?customer=1'); await open();
  assert((await page.locator('[data-log]').innerText()).includes('240.000đ'), 'Member history missing after login again');
  payload = await ask('Địa chỉ spa?');
  assert(payload.history.some(h => h.role === 'model' && h.text.includes('240.000đ')), 'Member follow-up lost context');
  checks.push('member history survives fresh login and stays separate from guest');
  await page.locator('[data-reset]').click(); await page.reload(); await open();
  assert(await page.locator('.ai-user').count() === 0, 'Reset did not persist');
  await page.evaluate(() => window.CustomerAuth.clearLocalSession());
  await page.goto(base + '/__preview/session'); await open();
  assert(await page.locator('.ai-user').count() === 3, 'New member conversation changed guest history');
  await page.locator('[data-history]').click();
  assert(await page.locator('[data-conversation]').count() === 2, 'Guest conversations were lost');
  checks.push('new conversation preserves archived conversations and remains separate between accounts');
  // Queue transport stays bound to the correct saved conversation after a reload.
  let queued, ready = false;
  await context.route('**/api/ai/status', async route => {
    const response = await route.fetch(); const json = await response.json();
    await route.fulfill({response,json:{...json,chat_jobs:true}});
  });
  await context.route('**/api/ai/chat/jobs', async route => {
    queued = route.request().postDataJSON();
    await route.fulfill({json:{success:true,status:'PENDING',request_id:queued.request_id}});
  });
  await context.route('**/api/ai/chat/jobs/*', async route => {
    await route.fulfill({json:{success:true,status:ready?'SUCCEEDED':'PENDING',request_id:queued.request_id,
      result:ready?{reply:'Phản hồi nền của cuộc trò chuyện mới',draft:null}:null}});
  });
  await page.reload(); await open(); await page.locator('[data-reset]').click();
  await page.locator('[data-form] input').fill('Câu hỏi xử lý nền');
  await page.locator('[data-form] button').click();
  await page.waitForFunction(() => document.querySelector('.ai-progress')?.textContent.includes('có thể chuyển trang'));
  assert(queued.history.length === 0, 'Queued question used old thread context');
  ready = true; await page.reload(); await open();
  await page.waitForFunction(() => document.querySelector('[data-log]').textContent.includes('Phản hồi nền của cuộc trò chuyện mới'));
  await page.locator('[data-history]').click();
  assert(await page.locator('[data-conversation]').count() === 3, 'Queued result was not saved as its own conversation');
  await page.getByRole('button',{name:oldTitle,exact:false}).click();
  assert(!(await page.locator('[data-log]').innerText()).includes('Phản hồi nền'), 'Queue result leaked into the selected old thread');
  checks.push('pending background answer resumes in the correct conversation after navigation');
  assert(!errors.length, JSON.stringify(errors)); assert(!failures.length, JSON.stringify(failures));
  const unexpectedHttp = httpErrors.filter(r => !(r.status === 401 && r.url.endsWith('/api/auth/restore-session')));
  const unexpectedConsole = consoleErrors.filter(m => !m.url.endsWith('/api/auth/restore-session'));
  assert(!unexpectedHttp.length, JSON.stringify(unexpectedHttp)); assert(!unexpectedConsole.length, JSON.stringify(unexpectedConsole));
  await context.close(); return {checks, errors, failures, unexpectedHttp, unexpectedConsole, fakeProvider: true};
}
