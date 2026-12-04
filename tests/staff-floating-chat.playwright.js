// Disposable fixture: python tests/master_ui_preview.py --all-ui --port 5088
async page => {
  const base='http://127.0.0.1:5088',errors=[],failed=[],checks=[];
  const assert=(value,message)=>{if(!value)throw Error(message);};
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  await page.goto(base+'/__qa/ping');
  await page.evaluate(async()=>{
    localStorage.clear();
    const result=await(await fetch('/__qa/login/admin')).json();
    localStorage.setItem('admin_token',result.access_token);
    localStorage.setItem('admin_role',result.role);
    const headers={Authorization:'Bearer '+result.access_token};
    const data=await(await fetch('/api/chat/conversations',{headers})).json();
    for(const row of data.conversations.filter(c=>![16,17].includes(c.maht)))
      await fetch(`/api/chat/conversations/${row.maht}/messages`,{headers});
    for(const id of [16,17]) {
      const customer=await(await fetch('/__qa/customer-token/'+id)).json();
      await fetch(`/api/chat/conversations/${id}/messages`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+customer.access_token},body:JSON.stringify({noidung:'Tin chưa đọc kiểm thử'})});
    }
  });
  await page.setViewportSize({width:1440,height:960});
  let reads=0;
  page.on('request',r=>{if(/\/messages$/.test(r.url())&&r.method()==='GET')reads++;});
  await page.goto(base+'/admin/services');
  const trigger=page.locator('.staff-chat-trigger');
  await page.locator('.staff-chat-badge .ant-badge-count').filter({hasText:'2'}).waitFor();
  await trigger.click();
  await page.locator('.staff-chat-conversation').first().waitFor();
  assert(reads===0,'Opening list marked conversations read');
  assert(await page.locator('.staff-chat-conversation').count()===17,'Missing customers');
  await page.getByRole('textbox',{name:'Tìm khách trong hộp chat'}).fill('Khách chat 16');
  await page.locator('.staff-chat-conversation').click();
  await page.locator('#floating-chat-message-input').waitFor();
  await page.locator('.staff-chat-badge .ant-badge-count').filter({hasText:'1'}).waitFor();
  await page.locator('#floating-chat-message-input').fill('Trả lời từ hộp chat nổi');
  await page.locator('.staff-chat-panel [data-testid=chat-send]').click();
  await page.waitForFunction(()=>document.querySelector('#floating-chat-message-input')?.value==='');
  await page.waitForFunction(()=>document.querySelector('.staff-chat-panel .care-messages')?.textContent.includes('Trả lời từ hộp chat nổi'));
  checks.push('Two unread customers despite 101 unread messages; only selected thread marked read; reply sent');
  await page.locator('#floating-chat-message-input').fill('Bản nháp khi chuyển trang');
  await page.getByRole('button',{name:'Đóng hộp chat'}).click();
  await page.locator('.admin-sidebar a[href="/admin/packages"]').click();
  await trigger.click();
  assert(await page.locator('#floating-chat-message-input').inputValue()==='Bản nháp khi chuyển trang','Draft lost on navigation');
  await page.getByRole('button',{name:'Đóng hộp chat'}).click();
  // A second customer sends while staff is on a catalog page.
  await page.evaluate(async()=>{
    const data=await(await fetch('/__qa/customer-token/15')).json();
    await fetch('/api/chat/conversations/15/messages',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+data.access_token},body:JSON.stringify({noidung:'Tin mới khi đang ở trang gói dịch vụ'})});
  });
  await page.waitForFunction(()=>document.querySelector('.staff-chat-badge .ant-badge-count')?.textContent==='2',null,{timeout:15000});
  await trigger.click();
  await page.locator('.staff-chat-panel .care-chat-back').click();
  await page.getByRole('textbox',{name:'Tìm khách trong hộp chat'}).fill('');
  assert((await page.locator('.staff-chat-conversation').first().innerText()).includes('Khách chat 15'),'Newest customer not first');
  await page.screenshot({path:'.playwright-cli/staff-chat-list-desktop.png'});
  await page.locator('.staff-chat-conversation').first().click();
  await page.locator('#floating-chat-message-input').waitFor();
  await page.waitForFunction(()=>document.querySelector('.staff-chat-panel .care-messages')?.textContent.includes('Tin mới khi đang ở trang gói dịch vụ'));
  await page.screenshot({path:'.playwright-cli/staff-chat-thread-desktop.png'});
  for(const width of [390,768]) {
    await page.setViewportSize({width,height:900});
    await page.waitForTimeout(300);
    assert(await page.locator('.staff-chat-panel').evaluate(e=>e.getBoundingClientRect().left>=0 && e.getBoundingClientRect().right<=innerWidth),'Chat extends beyond viewport');
    assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),'Page overflows');
    await page.screenshot({path:`.playwright-cli/staff-chat-thread-${width}.png`});
  }
  await page.setViewportSize({width:1440,height:960});
  await page.getByRole('link',{name:'Xem toàn bộ tin nhắn'}).click();
  await page.locator('#chat-message-input').waitFor();
  assert(new URL(page.url()).searchParams.get('conversation')==='15','Full inbox lost selection');
  checks.push('Navigation retains drafts; background polling finds incoming messages; desktop/tablet/mobile; full inbox deep link');
  // Simulate an unread-list server error; a retry must recover and retain the thread data.
  let fail=true;
  await page.route(base+'/api/chat/conversations',route=>fail?route.fulfill({status:503,json:{message:'Lỗi kết nối kiểm thử'}}):route.continue());
  await page.evaluate(()=>window.dispatchEvent(new Event('online')));
  await page.getByText('Lỗi kết nối kiểm thử',{exact:true}).first().waitFor();
  fail=false;
  await page.getByRole('button',{name:'Thử lại',exact:true}).first().click();
  await page.waitForFunction(()=>!document.body.textContent.includes('Lỗi kết nối kiểm thử'));
  await page.unroute(base+'/api/chat/conversations');
  checks.push('Failed list recovers without losing messages');
  await page.goto(base+'/employee/attendance');
  await trigger.waitFor();
  await page.goto(base+'/admin/profile');await trigger.waitFor();
  // Staff receives only conversations assigned to them.
  await page.evaluate(async()=>{
    const result=await(await fetch('/__qa/login/staff')).json();
    localStorage.setItem('admin_token',result.access_token);localStorage.setItem('admin_role',result.role);
  });
  // The full inbox has its own thread UI; verify the floating widget on the profile page.
  await page.goto(base+'/admin/profile');await trigger.click();
  await page.locator('.staff-chat-conversation').first().waitFor();
  assert(!(await page.locator('.staff-chat-conversations').innerText()).includes('Khách chat 17'),'Unassigned customer exposed to staff');
  assert(errors.length===0,JSON.stringify(errors));assert(failed.length===0,JSON.stringify(failed));
  return {checks,errors,failed};
}
