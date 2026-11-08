// Setup: python tests/master_ui_preview.py --port 5127 --all-ui --discounts
// Disposable SQLite fixture only. Never save a promotion on the business DB.
async page => {
  const base='http://127.0.0.1:5127';
  const fixture=await (await page.request.get(base+'/__qa/ping')).json();
  if(fixture.environment!=='isolated-sqlite' || !fixture.discounts) throw new Error('Wrong fixture');
  const id=fixture.discounts.service_id;
  const auth=await (await page.request.get(base+'/__qa/login/admin')).json();
  const headers={Authorization:'Bearer '+auth.access_token};
  await page.request.put(base+`/api/admin/services/${id}`,{headers,form:{discount_rules:'[]'}});
  await page.route('**/favicon.ico',r=>r.fulfill({status:204,body:''}));
  const errors=[],failed=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  await page.goto(base+'/admin/login');
  await page.evaluate(a=>localStorage.setItem('admin_token',a.access_token),auth);
  await page.setViewportSize({width:1440,height:1000});
  await page.goto(base+'/admin/services');
  const search=page.getByRole('searchbox',{name:'Tìm dịch vụ'});
  await search.fill('Dịch vụ A ưu đãi');await search.press('Enter');
  const edit=async()=>{
    await page.getByRole('row').filter({hasText:'Dịch vụ A ưu đãi'}).getByRole('button',{name:'Sửa',exact:true}).click();
    await page.getByRole('button',{name:'Thêm chương trình giảm giá',exact:true}).waitFor();
  };
  const save=async()=>{
    const pending=page.waitForResponse(r=>r.url()===base+`/api/admin/services/${id}` && r.request().method()==='PUT');
    await page.getByTestId('service-save').click();
    const response=await pending;if(response.status()!==200)throw new Error(await response.text());
    await page.locator('.ant-drawer-content').waitFor({state:'hidden'});
    const services=await (await page.request.get(base+'/api/admin/services',{headers})).json();
    return services.find(s=>s.madv===id).discount_rules[0];
  };
  await edit();
  await page.getByRole('button',{name:'Thêm chương trình giảm giá',exact:true}).click();
  const toggle=page.locator('#discount_rules_0_has_end');
  if(await toggle.getAttribute('aria-checked')!=='true')throw new Error('New offers must keep bounded default');
  await toggle.click();
  await page.locator('#discount_rules_0_ends_at').waitFor({state:'hidden'});
  let stored=await save();
  if(stored.ends_at!==null)throw new Error('Hidden old end date was submitted');
  await edit();
  if(await toggle.getAttribute('aria-checked')!=='false')throw new Error('Unlimited offer did not reopen correctly');
  await toggle.click();
  const end=page.locator('#discount_rules_0_ends_at');await end.waitFor();
  if(!await end.inputValue())throw new Error('Re-enabling end date did not initialize it');
  const start=await page.locator('#discount_rules_0_starts_at').inputValue();
  const stop=new Date(Date.parse(start+'+07:00')+5*86400000+7*3600000).toISOString().slice(0,16);
  await end.fill(stop);
  stored=await save();
  if(!stored.ends_at.startsWith(stop))throw new Error('Explicit stop date was not preserved');
  await edit();
  if(await toggle.getAttribute('aria-checked')!=='true')throw new Error('Bounded offer did not reopen correctly');
  await toggle.click();
  stored=await save();if(stored.ends_at!==null)throw new Error('Could not remove the stop date again');
  for(const width of [390,1440]){
    await page.setViewportSize({width,height:1000});
    if(width===390){await page.getByRole('button',{name:'Sửa',exact:true}).click();}
    else await edit();
    await page.getByText('Có ngày kết thúc',{exact:true}).scrollIntoViewIfNeeded();
    if(await page.locator('#discount_rules_0_ends_at').count())throw new Error('End-date input remains for an unlimited offer');
    await page.screenshot({path:`output/optional-discount-end-20261108/unlimited-${width}.png`});
    await page.getByRole('button',{name:'Hủy',exact:true}).click();
    await page.locator('.ant-drawer-content').waitFor({state:'hidden'});
  }
  const quote=(await (await page.request.get(base+`/api/services/${id}`)).json()).service;
  if(quote.gia!=='180000.00' || quote.discount_ends_at!==null)throw new Error('Unlimited public price is incorrect');
  if(errors.length || failed.length)throw new Error(JSON.stringify({errors,failed}));
  return {toggleAndReopen:true,explicitStopDate:true,noEndDate:true,widths:[390,1440],consoleErrors:0,failedRequests:0};
}
