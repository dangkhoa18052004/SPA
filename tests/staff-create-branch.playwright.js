async page => {
  const check=(ok,message)=>{if(!ok)throw new Error(message);};
  check((await(await page.request.get('http://127.0.0.1:5098/__qa/ping')).json()).environment==='isolated-sqlite','Use isolated fixture only');
  const login=await(await page.request.get('http://127.0.0.1:5098/__qa/login/admin')).json();
  await page.evaluate(token=>localStorage.setItem('admin_token',token),login.access_token);
  const errors=[],failed=[],bad=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  page.on('response',r=>{if(r.url().includes('/api/')&&r.status()>=400)bad.push({url:r.url(),status:r.status()});});
  await page.setViewportSize({width:1440,height:1000});
  await page.goto('http://127.0.0.1:5098/admin/staff');
  const created=[];
  for(const role of ['staff','manager']){
    await page.getByTestId('staff-new').click();
    const drawer=page.getByRole('dialog');
    await drawer.getByLabel(/Họ tên/).fill(role==='manager'?'Quản lý chọn cơ sở':'Nhân viên chọn cơ sở');
    await drawer.getByLabel(/Tài khoản đăng nhập/).fill(`qa_create_${role}_${Date.now()}`);
    await drawer.getByLabel(/^Mật khẩu/).fill('Qa-create-staff-2026!');
    await drawer.getByRole('combobox',{name:'Chức vụ',exact:true}).press('ArrowDown');
    await page.locator('.ant-select-dropdown:visible .ant-select-item-option-content').filter({hasText:'Kỹ thuật viên'}).click();
    if(role==='manager'){
      await drawer.getByRole('combobox',{name:'Vai trò',exact:true}).press('ArrowDown');
      await page.locator('.ant-select-dropdown:visible .ant-select-item-option-content').getByText('Quản lý',{exact:true}).click();
    }
    await page.getByTestId('staff-save').click();
    await drawer.getByText('Chọn cơ sở cho nhân viên',{exact:true}).waitFor();
    await drawer.getByRole('combobox',{name:'Cơ sở của nhân viên',exact:true}).press('ArrowDown');
    await page.locator('.ant-select-dropdown:visible .ant-select-item-option-content').getByText('Bin Spa · Cơ sở B · 236 Lê Văn Sỹ',{exact:true}).click();
    if(role==='manager')await page.setViewportSize({width:390,height:844});
    await drawer.locator('.ant-drawer-body').evaluate(e=>e.scrollTop=0);
    await page.waitForTimeout(350);
    await page.screenshot({path:`output/ui-review/staff-create-branch-${role==='manager'?'mobile':'desktop'}.png`});
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'No page overflow');
    const posted=page.waitForResponse(r=>r.url().endsWith('/api/admin/staff/add')&&r.request().method()==='POST');
    await page.getByTestId('staff-save').click();
    const response=await posted;const data=await response.json();
    check(response.status()===201,JSON.stringify(data));
    check(data.branch_id===2,'Selected branch is saved with the new account');
    await drawer.waitFor({state:'hidden'});
    const list=await(await page.request.get('http://127.0.0.1:5098/api/admin/staff/list-all',{headers:{Authorization:'Bearer '+login.access_token}})).json();
    const saved=list.find(p=>p.manv===data.manv);
    check(saved.branches.length===1&&saved.branches[0].id===2,'New staff belongs to exactly the selected branch');
    check(saved.branches[0].can_manage===(role==='manager'),'Manager automatically gets management rights');
    created.push({role,branch_id:saved.branches[0].id,can_manage:saved.branches[0].can_manage});
  }
  check(errors.length===0&&failed.length===0&&bad.length===0,JSON.stringify({errors,failed,bad}));
  return {requiredBranch:true,created,desktopAndMobile:true,errors,failed,bad};
}
