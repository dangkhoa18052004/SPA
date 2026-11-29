async page => {
  const base=new URL(page.url()).origin,errors=[],failed=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(!r.failure()?.errorText.includes('ERR_ABORTED'))failed.push(r.url());});
  const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
  const staff=await(await page.request.get(`${base}/__qa/login/admin`)).json();
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(s=>localStorage.setItem('admin_token',s.access_token),staff);
  await page.setViewportSize({width:1440,height:900});
  await page.goto(`${base}/admin/operations/payroll`);
  await page.getByLabel('Tháng lương').fill('2026-10');
  await page.getByRole('button',{name:'Tính lương',exact:true}).click();
  const drawer=page.locator('.ant-drawer-content');
  await drawer.getByText('Bản nháp',{exact:true}).waitFor();
  await drawer.getByRole('button',{name:'Điều chỉnh',exact:true}).click();
  const modal=page.locator('.ant-modal-content');
  await modal.getByLabel('Thưởng/phụ cấp thêm').fill('50000');
  await modal.getByLabel('Lý do / ghi chú đối soát').fill('Thưởng đối soát QA');
  await modal.getByRole('button',{name:'Lưu điều chỉnh',exact:true}).click();
  await modal.waitFor({state:'hidden'});
  await drawer.getByText('850.000 ₫',{exact:true}).waitFor();
  await page.keyboard.press('Escape');
  await drawer.waitFor({state:'hidden'});
  const decide=async name=>{
    await page.getByRole('button',{name,exact:true}).click();
    await modal.getByLabel('Lý do / ghi chú đối soát').fill('Đối soát lương tháng QA');
    await modal.getByRole('button',{name:'Xác nhận',exact:true}).click();
    await modal.waitFor({state:'hidden'});
  };
  await decide('Chốt bảng lương');
  await page.getByText('Đã chốt',{exact:true}).waitFor();
  await decide('Mở lại để chỉnh sửa');
  await page.getByText('Bản nháp',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Tính lương',exact:true}).click();
  await drawer.getByText('850.000 ₫',{exact:true}).waitFor();
  await page.keyboard.press('Escape'); await drawer.waitFor({state:'hidden'});
  await decide('Chốt bảng lương');
  await page.getByText('Đã chốt',{exact:true}).waitFor();
  const employeeContext=await page.context().browser().newContext();
  try{
    const employee=await employeeContext.newPage();
    employee.on('pageerror',e=>errors.push(e.message));
    const token=await(await employee.request.get(`${base}/__qa/login/staff`)).json();
    await employee.goto(`${base}/__qa/ping`);
    await employee.evaluate(s=>localStorage.setItem('admin_token',s.access_token),token);
    await employee.goto(`${base}/employee/income`);
    await employee.getByRole('button',{name:'Xem phiếu lương',exact:true}).click();
    await employee.locator('.ant-drawer-content').getByText('850.000 ₫',{exact:true}).waitFor();
  }finally{await employeeContext.close();}
  assert(!errors.length,JSON.stringify(errors)); assert(!failed.length,JSON.stringify(failed));
  return {monthly:'calculate, adjust, finalize, reopen, recalculate, finalize',payslip:850000,errors,failed};
}
