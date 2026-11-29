// Run against master_ui_preview.py --all-ui --discounts only.
async page => {
  const base = new URL(page.url()).origin, errors = [], failed = [];
  const assert = (ok, message) => { if (!ok) throw Error(message); };
  const fixture = await (await page.request.get(`${base}/__qa/ping`)).json();
  assert(fixture.environment==='isolated-sqlite' && fixture.discounts,'Disposable discount fixture required');
  const auth = await (await page.request.get(`${base}/__qa/login/admin`)).json();
  const headers = {Authorization:`Bearer ${auth.access_token}`};
  const id = fixture.discounts.service_id;
  const response = await page.request.put(`${base}/api/admin/services/${id}`,{headers,form:{category_id:'1',discount_rules:JSON.stringify([
    {percent:'20',starts_at:'2020-01-01T00:00:00+07:00',ends_at:null,tier_codes:null}])}});
  assert(response.ok(),'Seed public discount');
  await page.request.get(`${base}/__qa/login/guest`);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=500)failed.push(r.url());});
  const ready=()=>page.waitForFunction(()=>document.getElementById('servicesGrid').getAttribute('aria-busy')==='false');
  for (const width of [1440,390]) {
    await page.setViewportSize({width,height:960});
    await page.goto(`${base}/services`);await ready();
    await page.getByRole('combobox',{name:'Sắp xếp dịch vụ',exact:true}).selectOption('discount');await ready();
    assert(await page.locator('#servicesGrid .service-card').count()===1,'Only discounted service');
    await page.locator('#servicesGrid').getByText('Dịch vụ A ưu đãi',{exact:true}).waitFor();
    await page.locator('#catalogActiveFilters').getByText('Dịch vụ đang giảm giá',{exact:true}).waitFor();
    await page.reload();await ready();
    assert(await page.locator('#sortSelect').inputValue()==='discount','Selection survives reload');
    await page.locator('#catalogCategorySelect').selectOption('acne');await ready();
    assert(await page.locator('#servicesGrid .service-card').count()===1,'Category combines with discount');
    await page.locator('#searchInput').fill('khong-khop');
    await page.locator('#noResults').waitFor({state:'visible'});
    await page.getByRole('button',{name:'Xem tất cả dịch vụ',exact:true}).click();await ready();
    assert(await page.locator('#sortSelect').inputValue()==='default','Clear resets discount filter');
    assert(await page.locator('#servicesGrid .service-card').count()===9,'Full catalog restored');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Viewport fits');
  }
  assert(!errors.length,JSON.stringify(errors));assert(!failed.length,JSON.stringify(failed));
  return {discountOnly:true,reload:true,category:true,search:true,clear:true,desktop:true,mobile:true,errors,failed};
}
