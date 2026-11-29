// tests/ai_spa_advice_preview.py on 5079: real read tools, deterministic fake provider.
async page => {
  const context=await page.context().browser().newContext();page=await context.newPage();
  const base='http://127.0.0.1:5079',errors=[],failures=[],http=[],checks=[],writes=[];
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>failures.push(r.url()));
  page.on('response',r=>{if(r.status()>=400)http.push({url:r.url(),status:r.status()});});
  page.on('request',r=>{if(r.method()==='POST'&&/\/booking\/confirm|\/purchase|\/api\/appointments/.test(r.url()))writes.push(r.url());});
  const assert=(ok,message)=>{if(!ok)throw Error(message);};
  const open=async()=>{await page.locator('.ai-fab').waitFor({state:'attached'});if(await page.locator('#aiPanel').isHidden())await page.locator('.ai-fab').click();};
  const ask=async question=>{
    const response=page.waitForResponse(r=>r.url().endsWith('/api/ai/chat')&&r.request().method()==='POST');
    if(question==='quick-promo')await page.getByRole('button',{name:'Ưu đãi hôm nay',exact:true}).click();
    else {await page.locator('[data-form] input').fill(question);await page.locator('[data-form] button').click();}
    const body=await(await response).json();assert(body.success,'Chat did not succeed');
    await page.waitForFunction(()=>!document.querySelector('[data-form] button').disabled);
    return body;
  };
  await page.goto(base+'/__preview/session');await open();
  assert(await page.locator('.ai-head strong').innerText()==='Trợ lý Bin Spa','Old booking-only title remains');
  assert(await page.locator('[data-quick] button').count()===5,'Advice shortcuts missing');
  const anonymous=await ask('quick-promo');
  assert(anonymous.tools_used.join()==='get_current_promotions_tool','Shortcut did not call promotion tool');
  assert(anonymous.reply.includes('270.000đ'),'Anonymous did not get public promotion');
  assert(await page.locator('.ai-model a[href="/services/1"]').count()===1,'Service link did not become clickable');
  assert(await page.locator('.ai-model a[href="/appointments/create?service=1"]').count()===1,'Booking link missing');
  await page.locator('.ai-model a[href="/services/1"]').click();await page.waitForURL('**/services/1');
  await open();assert((await page.locator('[data-log]').innerText()).includes('270.000đ'),'Advice did not survive navigation');
  checks.push('visitor public discount; shortcut; safe service/booking links; history survives navigation');
  await page.goto(base+'/__preview/session?customer=1');
  await page.evaluate(()=>{for(const key of Object.keys(sessionStorage))if(key.startsWith('binspa.ai.history'))sessionStorage.removeItem(key);});
  await page.reload();await open();
  const member=await ask('Dịch vụ nào đang giảm giá?');
  assert(member.reply.includes('240.000đ'),'Member promotion did not match customer tier');
  const pack=await ask('Tư vấn gói liệu trình cho tôi');
  assert(pack.tools_used.join()==='get_packages_tool','Package advice did not read package data');
  assert(pack.reply.includes('1.300.000đ')&&pack.reply.includes('5 buổi')&&pack.reply.includes('6 tháng'),'Package facts missing');
  assert(pack.reply.includes('1.200.000đ'),'Comparison ignored discounted single services');
  assert(await page.locator('.ai-model a[href="/packages/1"]').count()===1,'Package link missing');
  checks.push('member-specific discount; package price/sessions/expiry; current single-service comparison');
  for(const width of [360,390,768,1440]){
    await page.setViewportSize({width,height:900});await page.waitForTimeout(350);
    const box=await page.locator('#aiPanel').boundingBox();
    assert(box.x>=0&&box.x+box.width<=width+1,'Advice panel overflows viewport');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`Page overflow ${width}`);
    await page.screenshot({path:`.playwright-cli/ai-spa-advice-${width}.png`});
  }
  await page.locator('.ai-model a[href="/packages/1"]').click();await page.waitForURL('**/packages/1');
  await open();const contact=await ask('Địa chỉ và giờ mở cửa của spa?');
  assert(contact.tools_used.join()==='get_spa_information_tool','Contact tool not used');
  assert(contact.reply.includes('038 782 9152')&&contact.reply.includes('Lê Văn Sỹ'),'Published contact information missing');
  const loyalty=await ask('Tư vấn điểm thành viên');
  assert(loyalty.tools_used.join()==='get_loyalty_information_tool','Loyalty tool missing');
  assert(await page.locator('.ai-model a[href="/profile#loyalty"]').count()===1,'Membership link missing');
  checks.push('responsive advice panel at 360/390/768/1440; package deep link; shared contact and loyalty information');
  await page.route('**/api/ai/chat',r=>r.fulfill({json:{success:true,reply:'[Xem gói](/packages/1) [Không an toàn](javascript:alert(1)) <img src=x onerror=alert(1)>',draft:null,tools_used:[]}}));
  await ask('Kiểm thử định dạng liên kết');
  const last=page.locator('.ai-model').last();
  assert(await last.locator('a').count()===1,'Untrusted link became clickable');
  assert(await last.locator('img,script').count()===0,'Model output injected HTML');
  assert(writes.length===0,'Advice triggered a purchase/booking');
  assert(errors.length===0,errors.join('; '));assert(failures.length===0,failures.join('; '));
  const unexpected=http.filter(r=>!(r.status===401&&r.url.endsWith('/api/auth/restore-session')));
  assert(unexpected.length===0,JSON.stringify(unexpected));
  const report={checks,errors,failures,expectedGuestAuth:http.filter(r=>r.status===401).length,writes,fakeProvider:true};
  console.log(JSON.stringify(report));await context.close();return report;
}
