// Isolated fixture: python tests/master_ui_preview.py --port 5098 --all-ui
async page=>{
 const check=(v,m)=>{if(!v)throw Error(m);},base=new URL(page.url()).origin;
 check((await(await page.request.get(base+'/__qa/ping')).json()).environment==='isolated-sqlite','Fixture only');
 const errors=[],failed=[],checks=[];page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url());});
 const tapMenu=async()=>{const box=await page.locator('#mobileMenuBtn').boundingBox();check(box&&box.y>=0&&box.y+box.height<=844,'Menu button stays in viewport');await page.mouse.click(box.x+box.width/2,box.y+box.height/2);};
 const state=()=>page.evaluate(()=>{const n=document.querySelector('#navbar').getBoundingClientRect(),m=document.querySelector('#navMenu').getBoundingClientRect();return {y:scrollY,navTop:n.top,navBottom:n.bottom,menuTop:m.top,menuBottom:m.bottom,expanded:document.querySelector('#mobileMenuBtn').getAttribute('aria-expanded'),overflow:document.documentElement.scrollWidth>innerWidth};});
 for(const width of [360,390,768,900]){
  await page.setViewportSize({width,height:844});
  for(const path of ['/','/packages/1']){
   await page.goto(base+path);await page.waitForFunction(()=>document.readyState==='complete'&&typeof initDropdowns==='function');
   await page.locator(path==='/'?'#servicesGrid .service-card':'#packageList .package-card').first().waitFor();
   await page.evaluate(()=>document.fonts.ready);
   await page.waitForTimeout(500);
   await page.evaluate(()=>{document.documentElement.style.scrollBehavior='auto';document.body.style.scrollBehavior='auto';window.scrollTo(0,Math.min(1200,document.documentElement.scrollHeight-innerHeight-100));});
   await page.waitForTimeout(400);
   const before=await state();check(before.y>200,'Scrolled before opening');
   await tapMenu();await page.waitForTimeout(350);
   const open=await state();
   check(open.expanded==='true'&&Math.abs(open.navTop)<2&&open.menuTop>=open.navBottom-1&&open.menuBottom<=844,JSON.stringify({width,path,before,open}));
   check(Math.abs(before.y-open.y)<3,JSON.stringify({width,path,before,open,jump:true}));
   check(!open.overflow,'No horizontal overflow');
   await page.screenshot({path:`output/ui-review/mobile-menu-fixed-${width}-${path==='/'?'home':'package'}.png`});
   await page.keyboard.press('Escape');await page.waitForTimeout(100);const closed=await state();
   check(closed.expanded==='false'&&Math.abs(closed.y-before.y)<3,'Escape closes without scrolling');
   await page.locator('#mobileMenuBtn').evaluate(e=>e.focus({preventScroll:true}));
   await page.keyboard.press('Enter');await page.waitForTimeout(200);
   check(await page.locator('#navMenu a').first().evaluate(e=>document.activeElement===e),'Keyboard opens and focuses first link');
   await page.keyboard.press('Escape');
   check(await page.locator('#mobileMenuBtn').evaluate(e=>document.activeElement===e),'Escape restores button focus');
   check(Math.abs((await state()).y-before.y)<3,'Keyboard open/close preserves scroll');
   await tapMenu();await page.waitForTimeout(250);
   await page.locator('#navMenu a[href="/services"]').click();
   await page.waitForURL(base+'/services');await page.locator('#servicesGrid .service-card').first().waitFor();
   check(await page.locator('#mobileMenuBtn').getAttribute('aria-expanded')==='false','Menu closes after navigation');
   checks.push({width,path,before,open,closed,navigated:true});
  }
 }
 check(!errors.length&&!failed.length,JSON.stringify({errors,failed}));return {checks,errors,failed};
}
