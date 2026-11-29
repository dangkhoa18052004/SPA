async page => {
  const base = new URL(page.url()).origin, errors = [], failed = [], checks = [];
  const assert = (ok, message) => { if (!ok) throw Error(message); };
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && !r.url().endsWith('/api/auth/restore-session')) failed.push(`${r.status()} ${r.url()}`); });
  const staff = await (await page.request.get(`${base}/__qa/login/admin`)).json();
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(s => localStorage.setItem('admin_token', s.access_token), staff);
  for (const width of [1440,1280,1024,390,320]) {
    await page.setViewportSize({width,height:960});
    await page.goto(`${base}/admin/services`);
    await page.getByLabel('Phút đến',{exact:true}).waitFor();
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Admin fits '+width);
    const duration = await page.getByLabel('Phút đến',{exact:true}).boundingBox();
    const clear = await page.getByRole('button',{name:'Xóa bộ lọc',exact:true}).boundingBox();
    if(width>=1024) assert(Math.abs(duration.y-clear.y)<8,'Clear shares duration row '+width);
    if(width===1440) await page.locator('#service-results').screenshot({path:'.playwright-cli/catalog-admin-filters.png'});
    await page.getByRole('button',{name:'Quản lý danh mục',exact:true}).click();
    const manager=page.locator('.category-manager');
    await manager.getByLabel('Tìm danh mục').fill('không tồn tại QA');
    await manager.getByText('Không tìm thấy danh mục phù hợp',{exact:true}).waitFor();
    await manager.getByLabel('Tìm danh mục').fill('Chăm sóc cơ thể');
    await manager.getByRole('button',{name:'Xem dịch vụ',exact:true}).click();
    await manager.waitFor({state:'hidden'});
    await page.waitForFunction(()=>document.getElementById('service-results').getBoundingClientRect().top<150);
    assert(new URL(page.url()).searchParams.get('category')==='2','Category filter selected');
    checks.push({admin:width,clearSameRow:true,categoryNavigation:true});
  }
  // Fifty categories must occupy the same compact control in both public layouts.
  await page.route('**/api/services/categories', route=>route.fulfill({json:{success:true,categories:Array.from({length:50},(_,i)=>({id:i+1,slug:i===0?'acne':`category-${i}`,name:`Danh mục chăm sóc ${i+1}`,service_count:i===0?12:0}))}}));
  for(const legacy of [false,true]) for(const width of [1440,768,390,320]) {
    await page.setViewportSize({width,height:960});
    await page.goto(`${base}/services${legacy?'?ui=legacy':''}`);
    const select=page.getByRole('combobox',{name:'Danh mục dịch vụ',exact:true});
    await select.locator('option[value="category-49"]').waitFor({state:'attached'});
    await page.waitForFunction(()=>document.getElementById('servicesGrid').getAttribute('aria-busy')==='false');
    assert(await select.locator('option').count()===51,'All 50 categories available');
    const metrics=await page.evaluate(()=>{
      const rect=s=>document.querySelector(s).getBoundingClientRect();
      return {overflow:document.documentElement.scrollWidth>innerWidth,gap:rect('#catalogResultCount').top-rect('.filter-controls').bottom,categoryHeight:rect('#catalogCategories').height};
    });
    assert(!metrics.overflow,'Customer fits '+width);
    assert(metrics.gap<=60,'Compact filter-result spacing '+JSON.stringify(metrics));
    assert(metrics.categoryHeight<70,'50 categories keep one control');
    if(!legacy && [1440,390].includes(width)) await page.screenshot({path:`.playwright-cli/catalog-customer-${width}.png`,fullPage:true});
    await select.selectOption('acne');
    await page.waitForFunction(()=>document.getElementById('servicesGrid').getAttribute('aria-busy')==='false');
    assert(await page.locator('#servicesGrid .service-card').count()>0,'Category filters actual services');
    await select.selectOption('category-49');
    await page.locator('#noResults').waitFor({state:'visible'});
    checks.push({legacy,width,...metrics});
  }
  assert(!errors.length,JSON.stringify(errors));
  assert(!failed.length,JSON.stringify(failed));
  return {checks,errors,failed};
}
