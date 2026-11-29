async page => {
  const base = new URL(page.url()).origin, errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
  const staff=await(await page.request.get(`${base}/__qa/login/admin`)).json();
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(s=>localStorage.setItem('admin_token',s.access_token),staff);
  await page.setViewportSize({width:390,height:844});
  await page.goto(`${base}/admin/services`);
  await page.getByTestId('service-new').click();
  const drawer=page.locator('.ant-drawer-content');
  await drawer.getByLabel('Tên dịch vụ').fill('Giữ nội dung form QA');
  await drawer.getByRole('button',{name:'Thêm danh mục',exact:true}).click();
  const modal=page.locator('.ant-modal-content');
  const category='Danh mục QA '+Date.now();
  await modal.getByLabel('Tên danh mục').fill(category);
  await modal.getByRole('button',{name:'Lưu danh mục',exact:true}).click();
  await modal.waitFor({state:'hidden'});
  assert(await drawer.getByLabel('Tên dịch vụ').inputValue()==='Giữ nội dung form QA','Adding category retains service draft');
  await drawer.getByText(category,{exact:true}).waitFor();
  await drawer.getByRole('button',{name:'Hủy',exact:true}).click();
  await page.locator('.ant-modal-confirm').getByRole('button',{name:'Bỏ thay đổi',exact:true}).click();
  await page.getByLabel('Giá từ',{exact:true}).fill('99999999');
  await page.getByText('0 dịch vụ',{exact:false}).waitFor();
  await page.reload();
  assert(await page.getByLabel('Giá từ',{exact:true}).inputValue()==='99999999','Service filter survives reload');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Mobile catalogue has no overflow');
  await page.goto(`${base}/admin/services?min_price=110000&max_price=130000&min_duration=31&max_duration=33&sort=price_desc&category=1`);
  await page.getByText('1 dịch vụ · Lọc theo giá niêm yết',{exact:false}).waitFor();
  await page.locator('.mobile-cards').getByText('Dịch vụ 03 massage trong tên',{exact:true}).waitFor();
  // A reset in a second tab recovers only the safe booking return path.
  await page.request.get(`${base}/__qa/login/guest`);
  const target='/appointments/create?services=1&date=2026-12-01&time=10%3A30';
  await page.goto(`${base}/auth/login?redirect=${encodeURIComponent(target)}`);
  await page.getByRole('link',{name:'Quên mật khẩu?'}).click();
  await page.locator('#identifier').fill('customer@example.com');
  await page.locator('#forgotPasswordForm button[type=submit]').click();
  await page.waitForURL(/\/auth\/reset-password/);
  const mailbox=await(await page.request.get(`${base}/__qa/outbox?to=customer%40example.com`)).json();
  const otp=mailbox.messages.at(-1).body.match(/\b\d{6}\b/)[0];
  const second=await page.context().newPage();
  try {
    await second.goto(`${base}/auth/reset-password`);
    await second.locator('#token').fill(otp);
    await second.locator('#matkhau').fill('NewPass#123');
    await second.locator('#confirm_password').fill('NewPass#123');
    await second.locator('#resetPasswordForm button[type=submit]').click();
    await second.waitForURL(/\/auth\/login\?redirect=/);
    assert(new URL(second.url()).searchParams.get('redirect')===target,'Second-tab reset retains booking return path');
    await second.locator('#taikhoan').fill('customer_test');
    await second.locator('#matkhau').fill('NewPass#123');
    await second.locator('#loginForm button[type=submit]').click();
    await second.waitForURL(/\/appointments\/create/);
    await second.locator('[data-slot="10:30"][aria-pressed="true"]').waitFor();
    assert(await second.getByTestId('booking-date').inputValue()==='2026-12-01','Login revalidates and restores the booking selection');
  } finally {await second.close();}
  assert(!errors.length,JSON.stringify(errors));
  return {category:'added inline; form retained',filter:'retained after reload; mobile fits',reset:'new tab keeps safe return path',errors};
}
