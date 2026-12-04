async page => {
  const check=(value,message)=>{if(!value)throw new Error(message);};
  check((await(await page.request.get('http://127.0.0.1:5098/__qa/ping')).json()).environment==='isolated-sqlite','Use isolated fixture only');
  const login=async role=>{
    const data=await(await page.request.get(`http://127.0.0.1:5098/__qa/login/${role}`)).json();
    await page.evaluate(token=>localStorage.setItem('admin_token',token),data.access_token);
    return data.access_token;
  };
  const admin=await login('admin');
  const errors=[],failed=[],bad=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  page.on('response',r=>{if(r.url().includes('/api/')&&r.status()>=400)bad.push({url:r.url(),status:r.status()});});
  await page.goto('http://127.0.0.1:5098/admin/staff');
  await page.getByRole('heading',{name:'Nhân viên',exact:true}).waitFor();
  await page.locator('.staff-table .ant-table-tbody tr').first().waitFor();
  const widths=[];
  for(const width of [1591,1440,1280,1112]){
    await page.setViewportSize({width,height:1000});await page.waitForTimeout(350);
    const geometry=await page.evaluate(()=>{
      const filters=document.querySelector('.staff-filters');
      const rects=[...filters.children].map(e=>e.getBoundingClientRect());
      const table=document.querySelector('.staff-table .ant-table-content');
      const buttons=[...document.querySelectorAll('.staff-table .staff-actions button')];
      return {sameRow:Math.max(...rects.map(r=>r.top))-Math.min(...rects.map(r=>r.top))<4,
        tableScroll:table.scrollWidth-table.clientWidth,pageScroll:document.documentElement.scrollWidth-innerWidth,
        clippedButtons:buttons.filter(b=>b.scrollWidth>b.clientWidth+1||b.getBoundingClientRect().right>table.getBoundingClientRect().right+1).length};
    });
    check(geometry.sameRow&&geometry.tableScroll<=1&&geometry.pageScroll<=1&&geometry.clippedButtons===0,JSON.stringify({width,...geometry}));
    widths.push({width,...geometry});
    if(width===1591||width===1112)await page.screenshot({path:`output/ui-review/staff-fixed-${width}.png`});
  }
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(350);
  const mobile=await page.locator('.staff-filter-search').evaluate(e=>{
    const rects=[...e.children].map(c=>c.getBoundingClientRect());
    return {sameRow:Math.abs((rects[0].top+rects[0].bottom)/2-(rects[1].top+rects[1].bottom)/2)<4,overflow:document.documentElement.scrollWidth-innerWidth};
  });
  check(mobile.sameRow&&mobile.overflow<=1,JSON.stringify(mobile));
  await page.screenshot({path:'output/ui-review/staff-fixed-mobile.png'});
  await page.setViewportSize({width:1440,height:1000});
  await page.goto('http://127.0.0.1:5098/admin/operations/branches');
  const branch=page.locator('.ant-card').filter({has:page.getByRole('heading',{name:'Bin Spa · Cơ sở B',exact:true})});
  await branch.getByRole('button',{name:'Phân cơ sở / gắn ca',exact:true}).click();
  check(await page.getByText('Quyền quản lý cơ sở',{exact:true}).count()===0,'No separate manager approval form');
  const input=page.getByRole('combobox',{name:/Chọn nhân viên để phân vào cơ sở/});
  for(const name of ['Nhân viên cơ sở A','Quản lý A','Quản lý B']){
    await input.press('ArrowDown');
    await input.fill(name);
    await page.locator('.ant-select-dropdown:visible .ant-select-item-option-content').filter({hasText:new RegExp('^'+name+' · #')}).click();
  }
  await input.press('Escape');
  await page.getByRole('dialog').getByLabel(/Lý do \/ ghi chú đối soát/).first().fill('Phân lại nhân viên và hai quản lý sang cơ sở B');
  const assigned=page.waitForResponse(r=>r.url().endsWith('/api/admin/branches/2/members')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'Phân nhân viên đã chọn',exact:true}).click();
  const result=await assigned;check(result.status()===200,JSON.stringify(await result.json()));
  await page.keyboard.press('Escape');
  await page.waitForFunction(()=>[...document.querySelectorAll('.ant-card')].some(c=>c.querySelector('h2')?.textContent==='Bin Spa · Cơ sở B'&&c.textContent.includes('Quản lý A')&&c.textContent.includes('Quản lý B')&&c.textContent.includes('Nhân viên cơ sở A')));
  await page.screenshot({path:'output/ui-review/exclusive-branches-managers.png'});
  const auth={Authorization:'Bearer '+admin};
  const staff=await(await page.request.get('http://127.0.0.1:5098/api/admin/staff/list-all',{headers:auth})).json();
  for(const name of ['Nhân viên cơ sở A','Quản lý A','Quản lý B']){
    const person=staff.find(p=>p.hoten===name);
    check(person.branches.length===1&&person.branches[0].id===2,`One branch for ${name}`);
    if(name.startsWith('Quản lý'))check(person.branches[0].can_manage,'Managers automatically manage their assigned branch');
  }
  for(const role of ['manager','manager2']){
    const token=await login(role);
    const me=await(await page.request.get('http://127.0.0.1:5098/api/me/operations',{headers:{Authorization:'Bearer '+token}})).json();
    check(JSON.stringify(me.managed_branch_ids)==='[2]',`Manager branch scope: ${role}`);
    for(const path of ['/admin/shifts','/admin/appointments','/admin/dashboard','/admin/operations/attendance','/admin/reports']){
      await page.goto('http://127.0.0.1:5098'+path);await page.locator('main h1').waitFor();
      check(await page.getByRole('combobox',{name:'Lọc theo cơ sở',exact:true}).count()===0,`No manager branch filter: ${path}`);
    }
  }
  await login('staff');await page.goto('http://127.0.0.1:5098/admin/register-shift');
  await page.locator('main h1').waitFor();
  check(await page.getByRole('combobox',{name:'Lọc theo cơ sở',exact:true}).count()===0,'No employee branch filter');
  const customer=await(await page.request.get('http://127.0.0.1:5098/__qa/login/customer')).json();
  await page.evaluate(token=>localStorage.setItem('access_token',token),customer.access_token);
  await page.goto('http://127.0.0.1:5098/appointments/create');
  await page.getByRole('combobox',{name:'Cơ sở đặt lịch',exact:true}).selectOption('2');
  await page.locator('#booking-service-list button').first().click();
  check(await page.locator('.booking-summary .booking-location').count()===0,'Remove location box only from booking summary');
  check(await page.locator('main .booking-location').count()===1,'Keep branch address in main booking flow');
  await page.screenshot({path:'output/ui-review/booking-summary-without-location.png'});
  check(errors.length===0&&failed.length===0&&bad.length===0,JSON.stringify({errors,failed,bad}));
  return {widths,mobile,exclusiveAssignments:true,twoAutomaticManagers:true,adminOnlyFilter:true,summaryLocationRemoved:true,errors,failed,bad};
}
