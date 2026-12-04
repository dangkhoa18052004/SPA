// Run after: python tests/readme_ui_preview.py --port 5098 --all-ui
async page => {
  const base=new URL(page.url()).origin, screens=[], errors=[], failed=[], bad=[];
  const check=(value,message)=>{if(!value)throw Error(message);};
  check((await(await page.request.get(base+'/__qa/ping')).json()).environment==='isolated-sqlite','Only publish synthetic fixture screenshots');
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  page.on('response',r=>{if(r.url().startsWith(base+'/api/')&&r.status()>=400&&r.status()!==401)bad.push({url:r.url(),status:r.status()});});
  const ready=async()=>{
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForFunction(()=>!document.querySelector('.ant-skeleton,.ant-spin-spinning'));
    await page.evaluate(async()=>{await Promise.all([...document.images].filter(e=>e.loading!=='lazy').map(e=>e.decode().catch(()=>{})));});
    await page.waitForTimeout(250);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Horizontal overflow');
  };
  const shot=async name=>{await ready();await page.screenshot({path:'docs/images/readme/'+name});screens.push(name);};
  const login=async role=>{
    const data=await(await page.request.get(base+'/__qa/login/'+role)).json();
    await page.evaluate(({token,key})=>localStorage.setItem(key,token),{token:data.access_token,key:role==='customer'?'access_token':'admin_token'});
  };
  await page.setViewportSize({width:1440,height:1000});
  await page.goto(base+'/');await page.evaluate(()=>localStorage.clear());await page.reload();
  await page.locator('#servicesGrid .service-card').first().waitFor();
  await shot('01-customer-home.png');
  await page.goto(base+'/services');await page.locator('#servicesGrid .service-card').first().waitFor();
  await shot('02-service-catalog.png');
  await login('customer');await page.goto(base+'/appointments/create');
  await page.getByRole('combobox',{name:'Cơ sở đặt lịch',exact:true}).selectOption('2');
  await page.locator('#booking-service-list article button').first().click();await page.getByTestId('booking-next').click();
  const day=new Date(Date.now()+2*86400000).toLocaleDateString('en-CA',{timeZone:'Asia/Ho_Chi_Minh'});
  await page.getByTestId('booking-date').fill(day);await page.locator('[data-slot]').first().waitFor();
  await page.getByTestId('booking-date').click();await shot('03-customer-booking.png');
  await page.goto(base+'/packages/1');await page.locator('.package-card-actions [data-buy]').waitFor();
  await shot('07-package-detail.png');
  await login('admin');
  const adminPages=[['dashboard','04-admin-dashboard.png','.business-appointment,.ant-table-row'],
    ['appointments?range=all','05-admin-appointments.png','.desktop-table .ant-table-row'],
    ['staff','06-branches-and-staff.png','.staff-table .ant-table-row'],
    ['reports','08-business-reports.png','.report-kpis']];
  for(const [path,name,selector] of adminPages){
    await page.goto(base+'/admin/'+path);await page.locator(selector).first().waitFor();
    if(path==='reports'){
      await page.getByRole('textbox',{name:'Báo cáo đến ngày',exact:true}).fill(day.split('-').reverse().join('/'));
      await page.keyboard.press('Enter');
      const updated=page.waitForResponse(r=>r.url().includes('/api/admin/bi/report?')&&new URL(r.url()).searchParams.get('to')===day);
      await page.getByRole('button',{name:'Xem báo cáo',exact:true}).click();await updated;
    }
    await shot(name);
  }
  await page.setViewportSize({width:390,height:844});
  await login('customer');await page.goto(base+'/appointments/create');
  await page.getByRole('combobox',{name:'Cơ sở đặt lịch',exact:true}).selectOption('2');
  await page.locator('#booking-service-list article button').first().click();await page.getByTestId('booking-next').click();
  await page.getByTestId('booking-date').fill(day);await page.locator('[data-slot]').first().waitFor();
  await page.getByTestId('booking-date').click();await shot('09-mobile-booking.png');
  await page.goto(base+'/');await page.locator('#servicesGrid .service-card').first().waitFor();await ready();
  await page.evaluate(()=>{document.documentElement.style.scrollBehavior='auto';scrollTo(0,1200);});await page.waitForTimeout(200);
  const before=await page.evaluate(()=>scrollY),box=await page.locator('#mobileMenuBtn').boundingBox();
  await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
  await page.waitForFunction(()=>document.querySelector('#navMenu').getBoundingClientRect().top===76);
  check(await page.evaluate(y=>scrollY===y,before),'Menu preserves scroll');await shot('10-mobile-navigation.png');
  check(!errors.length&&!failed.length&&!bad.length,JSON.stringify({errors,failed,bad}));
  return {screens,syntheticDataOnly:true,noPurchaseOrBookingSubmitted:true,errors,failed,bad};
}
