async page => {
  const base = new URL(page.url()).origin;
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const errors = [], consoleErrors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if(m.type()==='error' && !m.text().includes('net::ERR_FAILED') && !m.text().includes('status of 401')) consoleErrors.push(m.text()); });
  const login = async role => {
    const data = await (await page.request.get(`${base}/__qa/login/${role}`)).json();
    await page.goto(`${base}/__qa/ping`);
    await page.evaluate(data => { localStorage.setItem('admin_token',data.access_token);localStorage.setItem('admin_role',data.role); }, data);
  };
  await login('admin');
  await page.setViewportSize({width:1440,height:900});
  await page.goto(`${base}/admin/dashboard`);
  await page.getByTestId('business-finance').waitFor();
  const filter = page.getByRole('button',{name:'30 ngày gần nhất',exact:true});
  await filter.scrollIntoViewIfNeeded();
  const before = await page.evaluate(()=>scrollY);
  await filter.click();
  await page.waitForURL(/from=/);
  await page.getByTestId('business-finance').waitFor();
  assert(await page.evaluate(()=>scrollY) >= before-20,'Report filter must retain scroll');
  await page.setViewportSize({width:390,height:844});
  const mobileFilter=page.getByRole('button',{name:'Hôm nay',exact:true});
  await mobileFilter.scrollIntoViewIfNeeded();
  const mobileBefore=await page.evaluate(()=>scrollY);
  await mobileFilter.click();
  assert(await page.evaluate(()=>scrollY)>=mobileBefore-20,'Mobile report filter must retain scroll');
  await page.setViewportSize({width:1440,height:900});
  // Ambiguous payment: neither failed POST nor failed read establishes unpaid.
  const invoice={mahd:1,makh:1,malh:null,khachhang_hoten:'QA payment',tongtien:'500000',payable_amount:'500000',trangthai:'Chưa thanh toán',chitiet:[]};
  let failRead=false, paid=false, writes=0;
  await page.route('**/api/admin/invoices/1',async route=>{
    if(failRead) return route.abort('failed');
    return route.fulfill({json:{...invoice,trangthai:paid?'Đã thanh toán':'Chưa thanh toán'}});
  });
  await page.route('**/api/admin/invoices/1/record-payment',async route=>{writes++; failRead=true;await route.abort('failed');});
  await page.goto(`${base}/admin/invoices`);
  const row=page.locator('tr').filter({hasText:'HD000001'});
  await row.getByRole('button',{name:'Thu tiền',exact:true}).click();
  await page.getByRole('button',{name:'Tiền mặt',exact:true}).click();
  await page.getByRole('button',{name:'Xác nhận đã thu tiền',exact:true}).click();
  await page.getByText(/Chưa xác minh được thanh toán HD000001/).waitFor();
  assert(await page.getByRole('button',{name:'Xác nhận đã thu tiền',exact:true}).count()===0,'Unknown result blocks second payment');
  failRead=false; paid=true;
  await page.getByRole('button',{name:'Kiểm tra lại',exact:true}).click();
  await page.getByText(/Đã xác minh: hóa đơn đã thanh toán/).waitFor();
  assert(writes===1,'Reconciliation must never replay payment');
  await page.unrouteAll({behavior:'wait'});
  // Customer logout clears credentials immediately and blocks cookie restoration offline.
  const customer=await(await page.request.get(`${base}/__qa/login/customer`)).json();
  await page.goto(`${base}/`);
  await page.evaluate(data=>window.CustomerAuth.storeLogin(data),customer);
  await page.reload();
  await page.locator('#userDropdown').getByText('Thông tin cá nhân').waitFor({state:'attached'});
  await page.route('**/api/auth/logout',r=>r.abort('failed'));
  await page.evaluate(()=>{void window.CustomerAuth.logout();});
  await page.waitForURL(base+'/');
  await page.waitForFunction(()=>!!localStorage.getItem('customer_logged_out'));
  assert(await page.evaluate(()=>localStorage.getItem('access_token'))===null,'Logout removes token');
  await page.reload();
  assert(await page.evaluate(()=>window.CustomerAuth.restoreAccessToken(true))===null,'Offline logout survives reload');
  assert(await page.locator('#userDropdown').getByText('Đăng xuất',{exact:true}).count()===0,'Logged-out header has no stale account');
  await login('admin');
  await page.goto(`${base}/admin/dashboard`);
  const other=await page.context().newPage();
  try {
    await other.goto(`${base}/admin/dashboard`);
    await other.locator('.admin-account').waitFor();
    await page.getByRole('button',{name:'Tài khoản',exact:true}).click();
    await page.getByRole('menuitem',{name:'Đăng xuất',exact:true}).click();
    await other.waitForURL(/\/admin\/login/);
    await page.waitForURL(/\/admin\/login/);
    await page.goBack();
    await page.waitForFunction(()=>!document.querySelector('.admin-account'));
    assert(await other.locator('.admin-account').count()===0,'Staff logout synchronizes the other tab');
  } finally {await other.close();}
  assert(errors.length===0,JSON.stringify(errors));
  return {report:'scroll retained',cash:'unknown then verified, one POST',auth:'offline logout survives reload; staff tabs and Back cleared',errors,consoleErrors};
}
