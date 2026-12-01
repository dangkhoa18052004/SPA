// Real auth forms against synthetic loopback data. Mail is captured in fixture memory.
async page => {
  const base=new URL(page.url()).origin,errors=[],checks=[];
  const marker=await (await page.request.get(base+'/__qa/ping')).json();
  if(marker.environment!=='isolated-sqlite'||marker.fixture!=='customer-ui')throw new Error('Disposable fixture required');
  page.on('pageerror',error=>errors.push(error.message));
  const email='qa-auth@example.test',phone='0908888999',username='qa-auth-test';
  const original='register-password-123',changed='reset-password-456';
  const code=async()=>{
    const response=await page.request.get(base+'/__qa/auth-code?email='+encodeURIComponent(email));
    if(!response.ok())throw new Error('Synthetic mail not captured');
    return (await response.json()).code;
  };
  await page.goto(base+'/auth/register');
  // Step 1: the phone decides the path; a new phone opens the normal form with the phone locked.
  await page.locator('#check_sdt').fill(phone);
  await page.getByRole('button',{name:/Tiếp tục/}).click();
  await page.locator('#registerForm').waitFor();
  if(await page.locator('#sdt').inputValue()!==phone||!await page.locator('#sdt').evaluate(el=>el.readOnly))throw new Error('Register phone not carried/locked');
  for(const [name,value] of Object.entries({hoten:'Khách xác thực giả lập',email,taikhoan:username,matkhau:original,confirm_password:original}))await page.locator(`#registerForm [name="${name}"]`).fill(value);
  await page.locator('#registerForm [name="agree_terms"]').check();
  await page.getByRole('button',{name:/Đăng ký/}).click();
  await page.waitForURL(/\/auth\/verify-otp/);
  const otp=await code();
  if(await page.locator('#otpEmailInput').inputValue()!==email)throw new Error('OTP target email lost');
  for(let index=0;index<6;index++)await page.locator('.otp-input').nth(index).fill(otp[index]);
  await page.getByRole('button',{name:'Xác thực',exact:true}).click();
  await page.waitForURL(/\/auth\/login/);
  await page.locator('#taikhoan').fill(username);await page.locator('#matkhau').fill(original);
  await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();
  await page.waitForURL(url=>url.pathname==='/');
  const oldToken=await page.evaluate(()=>localStorage.getItem('access_token'));
  if(!oldToken)throw new Error('Activated account did not log in');
  checks.push('Register, email-bound OTP activation and login');
  await page.goto(base+'/auth/forgot-password');
  await page.locator('#identifier').fill(phone);
  await page.getByRole('button',{name:/Gửi mã khôi phục/}).click();
  await page.waitForURL(/\/auth\/reset-password/);
  if(await page.locator('[name="identifier"]').inputValue()!==phone)throw new Error('Phone reset target lost');
  await page.locator('#token').fill(await code());
  await page.locator('#matkhau').fill(changed);await page.locator('#confirm_password').fill(changed);
  await page.getByRole('button',{name:/Lưu mật khẩu mới/}).click();
  await page.waitForURL(/\/auth\/login/);
  if(await page.evaluate(()=>localStorage.getItem('access_token')))throw new Error('Reset retained old cached credentials');
  const revoked=await page.request.get(base+'/api/profile',{headers:{Authorization:'Bearer '+oldToken}});
  if(revoked.status()!==401)throw new Error('Reset did not revoke the old JWT');
  await page.locator('#taikhoan').fill(username);await page.locator('#matkhau').fill(changed);
  await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();
  await page.waitForURL(url=>url.pathname==='/');
  checks.push('Forgot by phone preserves target, reset consumes code, clears cache and revokes old JWT; new password logs in');

  // Existing phone with an account: guided to login / forgot password, no form.
  await page.goto(base+'/auth/register');
  await page.locator('#check_sdt').fill(phone);
  await page.getByRole('button',{name:/Tiếp tục/}).click();
  await page.locator('#accountExistsStep').waitFor();
  if(!await page.locator('#existsForgotLink').isVisible()||await page.locator('#registerForm').isVisible())throw new Error('Existing account not routed to login');
  checks.push('Existing account phone is routed to login / forgot password');

  // Counter profile without account: phone check opens the prefilled form, then email OTP activates the same record.
  const counterPhone='0907777666',counterEmail='qa-counter@example.test',counterPassword='counter-password-789';
  const counter=await (await page.request.post(base+'/__qa/counter-profile',{data:{sdt:counterPhone,hoten:'Khách quầy giả lập'}})).json();
  await page.locator('[data-restart-register]:visible').first().click();
  await page.locator('#check_sdt').fill(counterPhone);
  await page.getByRole('button',{name:/Tiếp tục/}).click();
  await page.locator('#activationForm').waitFor();
  if(await page.locator('#act_hoten').inputValue()!=='Khách quầy giả lập')throw new Error('Verified name not prefilled');
  if(await page.locator('#act_sdt').inputValue()!==counterPhone||!await page.locator('#act_sdt').evaluate(el=>el.readOnly))throw new Error('Activation phone not locked');
  await page.locator('#act_hoten').fill('Khách quầy đã sửa tên');
  await page.locator('#act_email').fill(email);  // already used by the account above
  await page.locator('#act_matkhau').fill(counterPassword);await page.locator('#act_confirm').fill(counterPassword);
  await page.locator('#activationForm [name="agree_terms"]').check();
  await page.getByRole('button',{name:/Tạo tài khoản/}).click();
  await page.getByText(/Email đã được sử dụng/).waitFor();
  await page.locator('#act_email').fill(counterEmail);
  await page.getByRole('button',{name:/Tạo tài khoản/}).click();
  await page.waitForURL(/\/auth\/activate\/verify-otp/);
  if(await page.locator('#otpEmailInput').count())throw new Error('Activation OTP page must not ask for an email');
  const counterOtp=(await (await page.request.get(base+'/__qa/auth-code?email='+encodeURIComponent(counterEmail))).json()).code;
  const wrong=counterOtp==='000000'?'111111':'000000';
  for(let index=0;index<6;index++)await page.locator('.otp-input').nth(index).fill(wrong[index]);
  await page.getByRole('button',{name:'Xác thực',exact:true}).click();
  await page.locator('.alert-error').waitFor();
  for(let index=0;index<6;index++)await page.locator('.otp-input').nth(index).fill(counterOtp[index]);
  await page.getByRole('button',{name:'Xác thực',exact:true}).click();
  await page.waitForURL(/\/auth\/login/);
  await page.locator('#taikhoan').fill(counterPhone);await page.locator('#matkhau').fill(counterPassword);
  await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();
  await page.waitForURL(url=>url.pathname==='/');
  const me=await page.evaluate(()=>JSON.parse(localStorage.getItem('user_info')||'null'));
  if(!me||me.makh!==counter.makh)throw new Error('Activation did not keep the counter customer id');
  checks.push('Counter profile: prefilled name, locked phone, duplicate email refused, wrong OTP refused, same makh logs in');
  if(errors.length)throw new Error(JSON.stringify(errors));
  return {checks,errors,providers:'captured synthetic mail only'};
}
