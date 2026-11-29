// Run with master_ui_preview.py --all-ui --staff-workflows.
async page => {
  const base=new URL(page.url()).origin, errors=[], failed=[];
  const assert=(ok,message)=>{if(!ok)throw Error(message);};
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error' && !m.text().includes('401') && !m.text().includes('404'))errors.push(m.text());});
  page.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=500)failed.push(r.url());});
  const auth=await(await page.request.get(`${base}/__qa/login/admin`)).json();
  const headers={Authorization:`Bearer ${auth.access_token}`};
  await page.goto(`${base}/__qa/ping`);
  await page.evaluate(a=>{localStorage.clear();localStorage.setItem('admin_token',a.access_token);},auth);
  for(const width of [1440,390]) {
    await page.setViewportSize({width,height:960});
    await page.goto(`${base}/admin/reviews`);
    const card=page.locator('[data-testid^="review-"]').first();
    const verified=card.locator('.review-statuses').getByText('Đã sử dụng dịch vụ',{exact:true});
    const visible=card.locator('.review-statuses').getByText('Đang công khai',{exact:true});
    await verified.waitFor();await visible.waitFor();
    const first=await verified.boundingBox(),second=await visible.boundingBox();
    assert(first.y+first.height<=second.y && Math.abs(first.x-second.x)<2,'Statuses vertically stacked without overlap');
    await card.screenshot({path:`.playwright-cli/review-statuses-${width}.png`,animations:'disabled'});
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth);
  }
  // HTTP intranet pages can expose getRandomValues but no randomUUID.
  await page.addInitScript(()=>Object.defineProperty(crypto,'randomUUID',{value:undefined,configurable:true}));
  await page.goto(`${base}/admin/package-sales`);
  await page.locator('.mobile-cards').getByRole('button',{name:'Tặng thêm dịch vụ',exact:true}).first().click();
  const modal=page.getByRole('dialog').filter({hasText:'Tặng dịch vụ'});
  await modal.getByRole('combobox',{name:'Dịch vụ tặng',exact:true}).click();
  await page.getByTitle('Dịch vụ 01 massage trong tên',{exact:true}).click();
  await modal.getByLabel('Số buổi',{exact:true}).fill('2');
  const gift=page.waitForResponse(r=>r.request().method()==='POST'&&r.url().includes('/gifts'));
  await modal.getByRole('button',{name:'Xác nhận tặng',exact:true}).click();
  const granted=await gift;
  assert(granted.status()===201,'Gift submits without native randomUUID');
  assert(/^[a-f0-9-]{36}$/.test(granted.request().headers()['idempotency-key']),'Fallback operation key sent');
  const body=await granted.json();
  assert(body.treatment.items.some(i=>i.source_type==='gift'&&i.total_sessions===2),'Two gifted sessions persisted');
  await modal.waitFor({state:'hidden'});
  assert(await page.getByText('Trang chưa tải được',{exact:true}).count()===0,'No render crash');
  const name=`Cơ sở xóa QA ${Date.now()}`;
  const branch=await(await page.request.post(`${base}/api/admin/branches`,{headers,data:{name,address:'QA',reason:'Kiểm thử xóa cơ sở',policy:{}}})).json();
  await page.goto(`${base}/admin/operations/branches`);
  const branchCard=page.locator('.ant-card').filter({has:page.getByRole('heading',{name,exact:true})});
  await branchCard.getByRole('button',{name:`Xóa ${name}`,exact:true}).click();
  await page.locator('.ant-modal-confirm').getByRole('button',{name:'Hủy',exact:true}).click();
  await branchCard.waitFor();
  await branchCard.getByRole('button',{name:`Xóa ${name}`,exact:true}).click();
  await page.locator('.ant-modal-confirm').getByRole('button',{name:'Xóa',exact:true}).click();
  await branchCard.waitFor({state:'detached'});
  const branches=await(await page.request.get(`${base}/api/admin/branches`,{headers})).json();
  assert(!branches.items.some(b=>b.id===branch.id),'Removed branch absent');
  assert(!errors.length,JSON.stringify(errors));assert(!failed.length,JSON.stringify(failed));
  return {statusesStacked:true,noOverlap:true,giftOnHttp:true,giftSaved:true,branchCancel:true,branchRemoved:true,errors,failed};
}
