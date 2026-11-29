// Run against tests/customer_ui_preview.py --new-ui --port 5080.
async page => {
  const base=new URL(page.url()).origin, errors=[], failed=[], measurements=[];
  page.on('pageerror', e=>errors.push(e.message));
  page.on('requestfailed', r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
  await page.request.get(base+'/__preview/session?customer=1');
  const measure=()=>{
    const r=document.querySelector('.profile-sidebar').getBoundingClientRect();
    return {x:r.x,y:r.y,width:r.width,height:r.height,scrollY};
  };
  for(const width of [1440,1024,390]) {
    await page.setViewportSize({width,height:900});
    await page.goto(base+'/profile?drawer-check='+width+'#appointments');
    const button=page.getByRole('button',{name:'Chi tiết',exact:true}).first();
    await button.waitFor();
    await page.waitForFunction(()=>document.querySelector('#userName')?.textContent !== 'Đang tải…');
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForTimeout(300);
    await button.scrollIntoViewIfNeeded();
    await page.evaluate(()=>window.scrollTo(0,140));
    const before=await page.evaluate(measure);
    if(width===1440)await page.screenshot({path:'.test-tmp/customer-ui-treatments/appointments-before.png'});
    await button.click();
    await page.locator('.ant-drawer-open').waitFor();
    await page.waitForTimeout(400);
    const after=await page.evaluate(measure);
    for(const key of ['x','y','width','height','scrollY'])if(Math.abs(before[key]-after[key])>1)throw Error(`Sidebar shifted at ${width}: ${JSON.stringify({before,after})}`);
    await page.mouse.move(20,400);await page.mouse.wheel(0,300);await page.waitForTimeout(100);
    if(await page.evaluate(()=>scrollY)!==after.scrollY)throw Error('Background scroll is not locked');
    if(width===1440)await page.screenshot({path:'.test-tmp/customer-ui-treatments/appointments-detail.png'});
    await page.locator('.ant-drawer-close').click();
    await page.waitForTimeout(400);
    const closed=await page.evaluate(measure);
    for(const key of ['x','y','width','height','scrollY'])if(Math.abs(before[key]-closed[key])>1)throw Error(`Sidebar shifted after close at ${width}`);
    measurements.push({width,before,after,closed});
  }
  if(errors.length||failed.length)throw Error(JSON.stringify({errors,failed}));
  return {measurements,errors,failed};
}
