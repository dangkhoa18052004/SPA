// Disposable customer_ui_preview.py; keyboard and mobile fallback dialog checks.
async page => {
  const base=new URL(page.url()).origin,errors=[],failed=[],measurements=[];
  const marker=await (await page.request.get(base+'/__qa/ping')).json();
  if(marker.environment!=='isolated-sqlite')throw new Error('Disposable fixture required');
  page.on('pageerror',error=>errors.push(error.message));
  page.on('requestfailed',request=>{if(request.failure()?.errorText!=='net::ERR_ABORTED')failed.push(new URL(request.url()).pathname);});
  await page.goto(base+'/');
  await page.waitForFunction(()=>typeof openQuickView==='function');
  for(const width of [360,390,768,1024,1440]){
    await page.setViewportSize({width,height:960});
    await page.evaluate(()=>{
      let trigger=document.getElementById('qa-quick-trigger');
      if(!trigger){trigger=document.createElement('button');trigger.id='qa-quick-trigger';trigger.textContent='Mở chi tiết kiểm thử';document.querySelector('main')?.prepend(trigger);}
      trigger.focus();
      allServices=[{madv:1,tendv:'Dịch vụ kiểm thử với tên dài để kiểm tra bàn phím và màn hình nhỏ',gia:100000,thoiluong:30,mota:'Nội dung kiểm thử. '.repeat(40),image_url:'/static/images/logo.jpg'}];
      openQuickView(1);
    });
    const dialog=page.getByRole('dialog',{name:'Dịch vụ kiểm thử với tên dài để kiểm tra bàn phím và màn hình nhỏ'});
    await dialog.waitFor();
    await page.waitForFunction(()=>document.activeElement===document.querySelector('#quickViewModal .quick-view-close'));
    if(!await page.getByRole('button',{name:'Đóng chi tiết dịch vụ'}).evaluate(el=>el===document.activeElement)) {
      const state=await page.evaluate(()=>({active:document.activeElement?.outerHTML.slice(0,200),
        modalParent:document.getElementById('quickViewModal').parentElement.tagName,
        inert:[...document.body.children].filter(e=>e.inert).map(e=>e.id||e.tagName),
        closeVisibility:getComputedStyle(document.querySelector('.quick-view-close')).visibility}));
      throw new Error('Initial focus lost '+JSON.stringify(state));
    }
    await page.keyboard.press('Shift+Tab');
    if(!await dialog.locator('a').evaluate(el=>el===document.activeElement))throw new Error('Reverse focus escaped');
    await page.keyboard.press('Tab');
    if(!await page.getByRole('button',{name:'Đóng chi tiết dịch vụ'}).evaluate(el=>el===document.activeElement))throw new Error('Forward focus escaped');
    await page.evaluate(async()=>{
      const animations=document.getElementById('quickViewModal').getAnimations({subtree:true});
      await Promise.all(animations.filter(animation=>animation.effect.getTiming().iterations!==Infinity).map(animation=>animation.finished.catch(()=>{})));
    });
    const measurement=await dialog.evaluate(el=>{const box=el.getBoundingClientRect();return {left:box.left,right:box.right,top:box.top,bottom:box.bottom,viewport:innerWidth,overflow:el.scrollWidth>el.clientWidth};});
    if(measurement.left<0||measurement.right>width||measurement.top<0||measurement.bottom>960||measurement.overflow)throw new Error(JSON.stringify(measurement));
    await page.screenshot({path:`.test-tmp/customer-ui/quick-view-${width}.png`});
    await page.keyboard.press('Escape');
    if(!await page.locator('#qa-quick-trigger').evaluate(el=>el===document.activeElement))throw new Error('Trigger focus not restored');
    if(await page.evaluate(()=>document.body.style.overflow==='hidden'||document.getElementById('qa-quick-trigger').closest('[inert]')!==null))throw new Error('Scroll or background focus remained locked');
    measurements.push({width,...measurement});
  }
  if(errors.length||failed.length)throw new Error(JSON.stringify({errors,failed}));
  return {measurements,keyboard:true,focusRestored:true,errors,failed};
}
