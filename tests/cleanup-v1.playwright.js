async (page) => {
  // Start tests/master_ui_preview.py --port 5097 --all-ui. No real providers or database.
  const base='http://127.0.0.1:5097', out='output/cleanup-v1-2026-11-07';
  const errors=[], failures=[], checks=[], requests=[];
  const assert=(v,m)=>{if(!v)throw Error(m);};
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failures.push(r.url());});
  await page.goto(base+'/__qa/ping');
  assert((await page.evaluate(async()=>(await(await fetch('/__qa/ping')).json()).environment))==='isolated-sqlite','fixture only');
  for(const width of [390,1440]) {
    await page.setViewportSize({width,height:900});
    for(const path of ['/terms','/privacy']) {
      assert((await page.goto(base+path)).status()===200,'policy available');
      await page.locator('.legal-page').waitFor();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'policy overflow');
      await page.screenshot({path:`${out}/${path.slice(1)}-${width}.png`,fullPage:true});
      checks.push(`${path} ${width}: content and layout`);
    }
  }
  const login=async role=>{
    await page.goto(base+'/__qa/ping');
    await page.evaluate(async role=>{localStorage.clear();const d=await(await fetch('/__qa/login/'+role)).json();
      localStorage.setItem('admin_token',d.access_token);localStorage.setItem('admin_role',d.role);},role);
  };
  const get=path=>page.evaluate(async path=>(await(await fetch(path,{headers:{Authorization:'Bearer '+localStorage.getItem('admin_token')}})).json()),path);
  await login('staff');
  const customers=await get('/api/admin/customers/list');
  assert(customers.length>0,'fixture has customers assigned to technician');
  assert(customers.every(c=>Object.keys(c).every(k=>['makh','hoten','services'].includes(k))),'staff customer privacy');
  const own=await get('/api/me/appointments');
  assert(own.items.length>0,'fixture has technician appointments');
  assert(own.items.every(a=>a.customer_phone===null),'staff appointment privacy');
  checks.push('KTV API exposes names/services and no phone/email/RFID');
  await page.setViewportSize({width:390,height:900});
  await page.goto(base+'/employee/appointments');
  await page.locator('.mobile-cards').getByRole('button',{name:'Xem chi tiết',exact:true}).first().click();
  const staffDetail=page.getByRole('dialog',{name:'Chi tiết lịch hẹn',exact:true});await staffDetail.waitFor();
  await page.evaluate(async()=>Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>undefined))));
  assert(await staffDetail.getByText('Số điện thoại',{exact:true}).count()===0,'staff drawer has no phone row');
  await page.screenshot({path:`${out}/staff-appointment-390.png`});
  checks.push('KTV mobile appointment drawer hides contact row');
  await login('admin');
  const treatment=(await get('/api/admin/packages/treatments')).treatments[0];
  const path=`/api/admin/packages/treatments/${treatment.mathe}`;
  // Add a package belonging to the customer assigned to a different technician.
  const foreign=await page.evaluate(async()=>{
    const call=async(path,method='GET',body)=>{
      const r=await fetch(path,{method,headers:{Authorization:'Bearer '+localStorage.getItem('admin_token'),'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
      if(!r.ok)throw Error('Fixture setup HTTP '+r.status);return r.json();
    };
    const customer=(await call('/api/admin/package-sales/customers?search=0900000099')).customers[0];
    const sale=await call('/api/admin/package-sales','POST',{makh:customer.makh,magoi:1,payment_method:'cash'});
    return (await call(`/api/admin/packages/purchases/${sale.purchase.id}/confirm-payment`,'POST',{cash_received:sale.purchase.payable_amount})).mathe;
  });
  for(const legacy of [false,true]) {
    await login('staff');await page.setViewportSize({width:390,height:900});
    const visible=(await get('/api/admin/packages/treatments')).treatments;
    assert(visible.length>0&&visible.every(t=>t.mathe!==foreign&&t.phone===null),'staff treatment scope and contact privacy');
    const denied=await page.evaluate(async foreign=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('admin_token'),'Content-Type':'application/json'};
      return {read:(await fetch('/api/admin/packages/treatments/'+foreign,{headers})).status,
        gift:(await fetch('/api/admin/packages/treatments/'+foreign+'/gifts',{method:'POST',headers,body:'{}'})).status};
    },foreign);
    assert(denied.read===404&&denied.gift===403,'staff cannot probe another customer or gift through API');
    if(!legacy){
      await page.goto(base+'/employee/account');
      await page.getByRole('link',{name:'Liệu trình khách hàng',exact:true}).click();
      await page.waitForURL(u=>u.pathname==='/admin/packages');
    }
    await page.goto(base+`/admin/packages?tab=treatments&mathe=${treatment.mathe}&gift=1${legacy?'&ui=legacy':''}`);
    if(legacy) {
      await page.locator('#treatmentDetailDialog[open]').waitFor();
      assert(await page.locator('#giftServiceButton,#giftServiceDialog[open]').count()===0,'legacy staff treatment is read-only');
    } else {
      const drawer=page.getByRole('dialog').filter({hasText:`Liệu trình #${treatment.mathe}`});await drawer.waitFor();
      assert(await page.getByRole('button',{name:/^Tặng (dịch vụ|thêm dịch vụ)$/}).count()===0,'React staff has no gift action');
      assert(await page.getByRole('dialog',{name:'Tặng dịch vụ',exact:true}).count()===0,'gift query cannot open form for staff');
    }
    await page.evaluate(async()=>Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>undefined))));
    await page.screenshot({path:`${out}/staff-treatment-${legacy?'legacy':'react'}-390.png`});
    checks.push(`${legacy?'Legacy':'React'} KTV: assigned package visible, other customer hidden, no gift UI/API`);
    await login('letan');
    const before=(await get(path)).treatment.items.length;
    await page.goto(base+`/admin/packages?tab=treatments&mathe=${treatment.mathe}&gift=1${legacy?'&ui=legacy':''}`);
    if(legacy) {
      const modal=page.locator('#giftServiceDialog');await modal.waitFor();
      await modal.locator('[name=madv]').selectOption({index:0});
      await modal.getByRole('button',{name:'Xác nhận tặng',exact:true}).click();
      await modal.waitFor({state:'hidden'});
    } else {
      const modal=page.getByRole('dialog',{name:'Tặng dịch vụ',exact:true});await modal.waitFor();
      await modal.getByRole('combobox',{name:'Dịch vụ tặng',exact:true}).click();
      await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option').first().click();
      await modal.getByRole('button',{name:'Xác nhận tặng',exact:true}).click();await modal.waitFor({state:'hidden'});
    }
    assert((await get(path)).treatment.items.length===before+1,'reception gifts exactly once');
    checks.push(`${legacy?'Legacy':'React'} reception can open treatment and gift a service`);
  }
  await login('admin');
  const giftRoute='**/api/admin/packages/treatments/*/gifts';
  for(const legacy of [false,true]) {
    const before=(await get(path)).treatment.items.length;
    let lose=true;
    const offset=requests.length;
    await page.route(giftRoute,async route=>{
      requests.push({key:route.request().headers()['idempotency-key'],body:route.request().postData()});
      if(lose){lose=false;await route.fetch();await route.fulfill({status:502,contentType:'application/json',body:'{"message":"QA lost response"}'});}
      else await route.continue();
    });
    try {
      await page.setViewportSize({width:legacy?1440:390,height:900});
      await page.goto(base+`/admin/packages?tab=treatments&mathe=${treatment.mathe}&gift=1${legacy?'&ui=legacy':''}`);
      if(legacy) {
        const modal=page.locator('#giftServiceDialog');await modal.waitFor();
        await modal.locator('[name=madv]').selectOption({index:0});
        await modal.getByRole('button',{name:'Xác nhận tặng',exact:true}).click();
        const retry=modal.getByRole('button',{name:'Thử lại cùng yêu cầu',exact:true});await retry.waitFor();
        await retry.click();await modal.waitFor({state:'hidden'});
      } else {
        const modal=page.getByRole('dialog',{name:'Tặng dịch vụ',exact:true});await modal.waitFor();
        const select=modal.getByRole('combobox',{name:'Dịch vụ tặng',exact:true});await select.click();
        await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden) .ant-select-item-option').first().click();
        await modal.getByRole('button',{name:'Xác nhận tặng',exact:true}).click();
        const retry=modal.getByRole('button',{name:'Thử lại cùng yêu cầu',exact:true});await retry.waitFor();
        await page.locator('.ant-select-dropdown:not(.ant-select-dropdown-hidden)').waitFor({state:'hidden'});
        await page.screenshot({path:`${out}/gift-retry-react-390.png`});
        await retry.click();await modal.waitFor({state:'hidden'});
      }
      const pair=requests.slice(offset);
      assert(pair.length===2&&!!pair[0].key&&pair[0].key===pair[1].key&&pair[0].body===pair[1].body,'retry preserves key and payload');
      assert((await get(path)).treatment.items.length===before+1,'lost committed response creates one gift');
      checks.push(`${legacy?'Legacy':'React'} lost-response retry: same key/payload, exactly one gift`);
    }finally{await page.unroute(giftRoute);}
  }
  assert(errors.length===0,'page errors: '+errors.join(';'));
  assert(failures.length===0,'unexpected request failures');
  return {checks,errors,failures,giftPostCount:requests.length};
}
