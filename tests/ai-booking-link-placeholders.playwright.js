// Disposable server: python tests/ai_spa_advice_preview.py --port 5079
async page => {
  const base='http://127.0.0.1:5079',errors=[],failed=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>failed.push(r.url()));
  await page.goto(base+'/services');
  await page.evaluate(()=>{for(const key of Object.keys(localStorage))if(key.startsWith('binspa.ai.history'))localStorage.removeItem(key);});
  await page.reload();
  const reply='Với ngân sách 500.000đ, bạn có thể tham khảo:\n1. **Chăm sóc da mặt cơ bản** (__booking_url_2__) – **250.000đ** (45 phút).\n[Đặt lịch](__booking_url_999__)\n' +
    'Bin Spa hiện đang có dịch vụ giảm giá sau:\\\n• **[Bấm Huyệt Toàn Thân Giúp Cân Bằng Năng Lượng]\\( /services/32)** (90 phút): Giá ưu đãi còn **810.000 đ** (giá gốc 900.000 đ).\\\n\\\nBạn có muốn [Đặt lịch]\\( /appointments/create?service=32) không?';
  await page.route(base+'/api/ai/chat',route=>route.fulfill({json:{success:true,reply,tools_used:[],draft:null}}));
  await page.locator('.ai-fab').waitFor({state:'attached'});
  if(await page.locator('#aiPanel').isHidden())await page.locator('.ai-fab').click();
  await page.locator('[data-form] input').fill('Chăm sóc da trong ngân sách 500.000đ');
  await page.locator('[data-form] button').click();
  await page.waitForFunction(()=>!document.querySelector('[data-form] button').disabled);
  async function check() {
    const model=page.locator('.ai-model').last();
    if((await model.innerText()).includes('booking_url'))throw Error('Placeholder visible');
    if(await model.locator('a[href="/appointments/create"]').count()!==2)throw Error('Missing usable booking links');
    if(await model.locator('strong').first().innerText()!=='Chăm sóc da mặt cơ bản')throw Error('Service formatting changed');
    if(await model.locator('a[href="/services/32"]').innerText()!=='Bấm Huyệt Toàn Thân Giúp Cân Bằng Năng Lượng')throw Error('Escaped service link missing');
    if(await model.locator('a[href="/appointments/create?service=32"]').innerText()!=='Đặt lịch')throw Error('Escaped booking link missing');
    const visible=await model.innerText();
    if(visible.includes('/services/')||visible.includes('/appointments/')||visible.includes('\\')||visible.includes('**'))throw Error('Raw Markdown visible');
  }
  await check();
  await page.reload();await page.locator('.ai-fab').waitFor({state:'attached'});
  if(await page.locator('#aiPanel').isHidden())await page.locator('.ai-fab').click();
  await check();
  await page.locator('[data-history]').click();
  if((await page.locator('[data-history-list]').innerText()).includes('booking_url'))throw Error('Placeholder in history preview');
  if((await page.locator('[data-history-list]').innerText()).includes('/appointments/'))throw Error('Raw link in history preview');
  await page.locator('[data-conversation]').first().click();await check();
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:'.playwright-cli/ai-booking-links-fixed.png'});
  await page.locator('.ai-model a[href="/appointments/create"]').first().click();
  await page.waitForURL(url=>url.pathname==='/appointments/create'||url.pathname==='/auth/login');
  if(errors.length||failed.length)throw Error(JSON.stringify({errors,failed}));
  return {newReply:true,restoredHistory:true,historyPreview:true,bookingLinkClickable:true,errors,failed};
}
