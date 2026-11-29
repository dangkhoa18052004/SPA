// Run against python tests/master_ui_preview.py --all-ui --port 5088.
async page => {
  const base='http://127.0.0.1:5088',errors=[],failed=[],checks=[];
  const assert=(condition,message)=>{if(!condition)throw Error(message);};
  page.on('pageerror',error=>errors.push(error.message));
  page.on('requestfailed',request=>{if(request.failure()?.errorText!=='net::ERR_ABORTED')failed.push(request.url());});
  async function login(role) {
    await page.goto(base+'/__qa/ping');
    await page.evaluate(async role=>{
      localStorage.clear();
      const result=await(await fetch('/__qa/login/'+role)).json();
      localStorage.setItem(role==='customer'?'access_token':'admin_token',result.access_token);
      if(role!=='customer')localStorage.setItem('admin_role',result.role);
    },role);
  }
  await login('customer');
  await page.route(base+'/api/ai/status',route=>route.fulfill({json:{configured:true,enabled:true,booking_enabled:false}}));
  await page.goto(base+'/services');await page.locator('.ai-fab').waitFor();
  for(const width of [360,390,640,767,768,769,800,900,901,1024,1440]) {
    await page.setViewportSize({width,height:900});
    await page.waitForTimeout(150);
    const result=await page.evaluate(()=>{
      const ai=document.querySelector('.ai-fab'),human=document.querySelector('#chatFloat');
      const a=ai.getBoundingClientRect(),h=human.getBoundingClientRect();
      const overlap=a.left<h.right&&a.right>h.left&&a.top<h.bottom&&a.bottom>h.top;
      const humanClickable=human.contains(document.elementFromPoint(h.x+h.width/2,h.y+h.height/2));
      return {overlap,humanClickable,ai:a.toJSON(),human:h.toJSON()};
    });
    assert(!result.overlap&&result.humanClickable,'Chat buttons overlap or intercept clicks at '+width+': '+JSON.stringify(result));
    await page.locator('#chatFloat').click();await page.locator('#chatBox.show').waitFor();
    await page.locator('#chatBox .chat-close').click();
    await page.locator('.ai-fab').click();await page.locator('.ai-panel:not([hidden])').waitFor();
    await page.locator('.ai-icon-btn[data-close]').click();
    if([390,800].includes(width))await page.screenshot({path:`.playwright-cli/customer-chat-buttons-${width}.png`});
    checks.push({width,buttonsClickable:true});
  }
  await page.unroute(base+'/api/ai/status');
  await login('admin');await page.setViewportSize({width:1440,height:960});
  await page.goto(base+'/employee/attendance');
  await page.locator('.staff-chat-trigger').click();
  await page.locator('.staff-chat-conversation').first().click();
  await page.locator('#floating-chat-message-input').waitFor();
  let sends=0;
  await page.route(base+'/api/chat/conversations/*/messages',async route=>{
    if(route.request().method()==='POST')sends++;
    await route.continue();
  });
  async function checkKeyboard(selector) {
    const input=page.locator(selector);
    await page.waitForFunction(selector=>!document.querySelector(selector)?.disabled,selector);
    const before=sends;
    await input.fill('');await input.press('Enter');
    await input.fill('Dòng đầu');await input.press('Shift+Enter');await input.press('n');
    assert((await input.inputValue()).includes('\n'),'Shift+Enter failed to insert newline');
    await input.evaluate(e=>{
      e.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true,cancelable:true}));
      e.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:229,bubbles:true,cancelable:true}));
      e.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',repeat:true,bubbles:true,cancelable:true}));
    });
    assert(sends===before,'Empty, composition, Shift+Enter or held Enter sent a message');
    const text='Tin gửi bằng Enter '+selector;
    await input.fill(text);await input.press('Enter');
    await page.waitForFunction(selector=>document.querySelector(selector)?.value==='',selector);
    await page.waitForFunction(text=>[...document.querySelectorAll('.care-message')].some(e=>e.textContent.includes(text)),text);
    assert(sends===before+1,'Enter did not send exactly one message');
  }
  await checkKeyboard('#floating-chat-message-input');
  await page.getByRole('link',{name:'Xem toàn bộ tin nhắn'}).click();
  await page.locator('#chat-message-input').waitFor();
  await checkKeyboard('#chat-message-input');
  assert(errors.length===0,JSON.stringify(errors));assert(failed.length===0,JSON.stringify(failed));
  return {checks,enterSentExactlyOnceIn:['floating chat','full inbox'],sends,errors,failed};
}
