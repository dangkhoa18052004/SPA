// Setup: python tests/master_ui_preview.py --port 5127 --all-ui --discounts
// Only disposable SQLite fixture data; never run against a business server.
async page => {
  const base = 'http://127.0.0.1:5127';
  const ping = await (await page.request.get(base + '/__qa/ping')).json();
  if (ping.environment !== 'isolated-sqlite' || !ping.discounts) throw new Error('Wrong fixture');
  await page.route('**/favicon.ico', r => r.fulfill({status:204,body:''}));
  const auth = await (await page.request.get(base + '/__qa/login/admin')).json();
  const id = ping.discounts.service_id;
  const adminHeaders = {Authorization:'Bearer '+auth.access_token};
  await page.request.put(base + `/api/admin/services/${id}`, {headers:adminHeaders,form:{discount_rules:'[]'}});
  const errors = [], failed = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => {if(m.type()==='error') errors.push(m.text());});
  page.on('requestfailed', r => {if(r.failure()?.errorText !== 'net::ERR_ABORTED') failed.push(r.url());});
  const save = async () => {
    const response = page.waitForResponse(r => r.url()===base+`/api/admin/services/${id}` && r.request().method()==='PUT');
    await page.getByTestId('service-save').click();
    if ((await response).status()!==200) throw new Error('Saving rules failed');
    await page.locator('.ant-drawer-content').waitFor({state:'hidden'});
  };
  const edit = async () => {
    await page.getByRole('row').filter({hasText:'Dịch vụ A ưu đãi'}).getByRole('button',{name:'Sửa',exact:true}).click();
    await page.getByRole('button',{name:'Thêm chương trình giảm giá',exact:true}).waitFor();
  };
  await page.goto(base + '/admin/login');
  await page.setViewportSize({width:1440,height:1000});
  await page.evaluate(a => localStorage.setItem('admin_token',a.access_token),auth);
  await page.goto(base + '/admin/services');
  await page.getByRole('searchbox', {name:'Tìm dịch vụ'}).fill('Dịch vụ A ưu đãi');
  await page.getByRole('searchbox', {name:'Tìm dịch vụ'}).press('Enter');
  await edit();
  await page.getByRole('button',{name:'Thêm chương trình giảm giá',exact:true}).click();
  const start = await page.locator('#discount_rules_0_starts_at').inputValue();
  const end = await page.locator('#discount_rules_0_ends_at').inputValue();
  if (Date.parse(end+'+07:00')-Date.parse(start+'+07:00') !== 10*86400000) throw new Error('Ten-day duration is incorrect');
  await save();
  const quote = async (token) => (await (await page.request.get(base+`/api/services/${id}`, {headers:token?{Authorization:'Bearer '+token}:{}})).json()).service;
  if ((await quote()).gia !== '180000.00') throw new Error('Public discount failed');
  await edit();
  await page.getByRole('button',{name:'Thêm chương trình giảm giá',exact:true}).click();
  await page.locator('#discount_rules_1_percent').fill('20');
  await page.locator('.ant-select').filter({has:page.locator('#discount_rules_1_audience')}).locator('.ant-select-selector').click();
  await page.locator('.ant-select-item-option-content:visible').getByText('Chỉ hạng được chọn',{exact:true}).click();
  await page.locator('.ant-select').filter({has:page.locator('#discount_rules_1_tier_codes')}).locator('.ant-select-selector').click();
  await page.locator('.ant-select-item-option-content:visible').getByText('Vàng',{exact:true}).click();
  await page.keyboard.press('Escape');
  await page.getByText('Giảm giá dịch vụ',{exact:true}).click();
  await page.getByText('Giảm giá dịch vụ',{exact:true}).scrollIntoViewIfNeeded();
  await page.screenshot({path:'output/service-discounts-20261108/admin-rules-1440.png'});
  await save();
  const gold = await (await page.request.get(base+'/__qa/login/customer')).json();
  if ((await quote(gold.access_token)).gia !== '160000.00') throw new Error('Best offer was not selected');
  // Remove the public offer through the same editor: only Gold should benefit now.
  await page.request.get(base+'/__qa/login/admin');
  await edit();
  await page.getByRole('button',{name:'Bỏ chương trình',exact:true}).first().click();
  await save();
  const configured = await (await page.request.get(base+'/api/admin/services', {headers:adminHeaders})).json();
  const rules = configured.find(s => s.madv===id).discount_rules;
  if (rules.length!==1 || JSON.stringify(rules[0].tier_codes)!=='["gold"]') throw new Error('Exact tier was not saved');
  await page.request.get(base+'/__qa/login/guest');
  const guest = await quote();
  if (guest.gia!=='200000.00' || guest.regular_price || guest.discount_percent || guest.discount_rules) throw new Error('Private offer leaked to guest');
  for (const role of ['silver','customer']) {
    await page.goto(base+'/admin/login');
    await page.evaluate(() => {localStorage.clear();sessionStorage.clear();});
    const customer = await (await page.request.get(base+'/__qa/login/'+role)).json();
    const price = await quote(customer.access_token);
    if (price.gia !== (role==='customer'?'160000.00':'200000.00')) throw new Error('Wrong tier price');
    for (const width of [390,1440]) {
      await page.setViewportSize({width,height:950});
      await page.goto(base+`/services/${id}`);
      const shown = page.locator('.service-detail-price');
      await shown.locator('strong').waitFor();
      if ((await shown.locator('del').count()) !== (role==='customer'?1:0)) throw new Error('Old price visibility is incorrect');
      await page.screenshot({path:`output/service-discounts-20261108/${role}-${width}.png`});
    }
  }
  // Freeze the Gold quote through the real booking endpoint, then remove the offer.
  const customer = await (await page.request.get(base+'/__qa/login/customer')).json();
  const headers = {Authorization:'Bearer '+customer.access_token};
  const slots = await (await page.request.get(base+`/api/appointments/available-slots?date=${ping.discounts.day}&madv_list=${id}`,{headers})).json();
  const slot = slots.slots.find(s => s.available);
  if (!slot) throw new Error('Fixture has no available slot');
  const booking = await page.request.post(base+'/api/appointments/create',{headers,data:{madv_list:[id],ngaygio:ping.discounts.day+'T'+slot.time,payment_option:'at_spa',expected_prices:{[id]:'160000.00'}}});
  if (booking.status()!==201) throw new Error('Discounted booking failed: '+await booking.text());
  const malh = (await booking.json()).appointment.malh;
  await page.request.put(base+`/api/admin/services/${id}`,{headers:adminHeaders,form:{discount_rules:'[]'}});
  const appointments = await (await page.request.get(base+'/api/appointments/my-appointments',{headers})).json();
  const items = appointments.appointments || appointments;
  if (items.find(a=>a.malh===malh)?.services.find(s=>s.madv===id)?.gia !== '160000.00') throw new Error('Booked price changed after offer removal');
  await page.request.post(base+`/api/appointments/${malh}/cancel`,{headers,data:{}});
  await page.request.put(base+`/api/admin/services/${id}`,{headers:adminHeaders,form:{discount_rules:JSON.stringify(rules)}});
  if (errors.length || failed.length) throw new Error(JSON.stringify({errors,failed}));
  return {adminEditor:true,tenDays:true,publicAndExactTier:true,privateOfferHidden:true,bookedPriceFrozen:true,widths:[390,1440],consoleErrors:0,failedRequests:0};
}
