// Disposable preview only. Camera is a synthetic canvas stream; all captures are clicks.
async page => {
  const context = await page.context().browser().newContext();
  page = await context.newPage();
  const base = 'https://192.168.1.160:5078', checks = [], errors = [], failures = [], http = [], consoleErrors = [], posts = [];
  const assert = (ok,message) => { if (!ok) throw Error(message); };
  page.on('pageerror',e => errors.push(e.message));
  page.on('requestfailed',r => failures.push(r.url()));
  page.on('console',m => { if(m.type()==='error') consoleErrors.push(m.text()); });
  page.on('response',r => { if(r.status()>=400) http.push({url:r.url(),status:r.status()}); });
  page.on('request',r => { if (r.method()==='POST' && r.url().endsWith('/api/me/skin-analyses')) posts.push(r.url()); });
  let chooserFiles = [];
  page.on('filechooser',f => f.setFiles(chooserFiles));
  await page.addInitScript(() => {
    window.synthetic = {stopped:0,calls:0,modelRequests:0};
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async () => {
      window.synthetic.calls++;
      const c = document.createElement('canvas'); c.width=800;c.height=960;
      const x = c.getContext('2d');x.fillStyle='#bd8873';x.fillRect(0,0,400,960);x.fillStyle='#83ae91';x.fillRect(400,0,400,960);
      const stream=c.captureStream(15),track=stream.getVideoTracks()[0],stop=track.stop.bind(track);
      track.stop=()=>{window.synthetic.stopped++;stop();}; window.synthetic.track=track; return stream;
    }});
    const Worker = window.Worker;
    window.Worker = class extends Worker { constructor(...args) { window.synthetic.modelRequests++;super(...args); } };
  });
  await page.goto(base+'/__preview/session?customer=1');
  await page.locator('#btnStartCameraMode').waitFor();
  assert(await page.locator('#photoTray .tray-item').count()===0,'Empty page must not invent three angle placeholders');
  assert(await page.locator('#btnToggleAutoCapture,#countdownBadge,#angleBtns').count()===0,'Automatic capture controls still exist');
  await page.locator('#btnStartCameraMode').click();
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='ready');
  for (const [width,height] of [[360,640],[390,844],[667,375],[768,1024],[1440,900]]) {
    await page.setViewportSize({width,height}); await page.waitForTimeout(350);
    const boxes=await page.evaluate(()=>{
      const box=id=>document.getElementById(id).getBoundingClientRect().toJSON();
      return {shutter:box('shutterBtn'),stage:box('cameraStage'),panel:box('cameraPanel'),scroll:document.documentElement.scrollWidth};
    });
    assert(boxes.scroll<=width,`Horizontal overflow ${width}`);
    if(width<768) {
      assert(boxes.shutter.top>=boxes.stage.bottom && boxes.shutter.top-boxes.stage.bottom<20,'Shutter separated from viewfinder');
      assert(boxes.shutter.top>=0 && boxes.shutter.bottom<=height,`Shutter requires scrolling at ${width}x${height}`);
      assert(await page.locator('.mobile-bottom-nav').isHidden(),'Bottom nav overlaps capture screen');
    }
    await page.screenshot({path:`.playwright-cli/skin-manual-camera-${width}.png`,fullPage:width>=768});
    checks.push(`camera visible shutter ${width}x${height}`);
  }
  await page.setViewportSize({width:390,height:844});
  await page.waitForTimeout(5200);
  assert(await page.locator('#photoTray img').count()===0,'Camera captured without a click');
  assert(await page.evaluate(()=>window.synthetic.modelRequests)===0,'Manual camera loaded face recognition');
  await page.evaluate(()=>window.synthetic.track.dispatchEvent(new Event('ended')));
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='error');
  assert(await page.locator('#shutterBtn').isDisabled(),'Stream error did not lock shutter');
  await page.locator('#cameraRetry').click();
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='ready');
  checks.push('no automatic images or recognition downloads');
  await page.evaluate(()=>{
    const original=HTMLCanvasElement.prototype.toBlob;
    HTMLCanvasElement.prototype.toBlob=function(callback){HTMLCanvasElement.prototype.toBlob=original;callback(null);};
  });
  await page.locator('#shutterBtn').click();
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='ready');
  assert(await page.locator('#photoTray img').count()===0,'Null blob added an image');
  await page.locator('#shutterBtn').click();
  await page.waitForFunction(()=>document.querySelectorAll('#photoTray img').length===1);
  await page.locator('#cameraReview').click();
  assert(await page.locator('#cameraPanel').isHidden(),'Review did not exit camera');
  assert(await page.locator('.tray-badge').innerText()==='Ảnh 1','Camera photo was assigned an angle');
  const oldUrl=await page.locator('#photoTray img').getAttribute('src');
  await page.locator('[data-retake]').click();
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='ready');
  await page.locator('#cameraClose').click();
  assert(await page.locator('#photoTray img').getAttribute('src')===oldUrl,'Cancelling retake destroyed original photo');
  await page.locator('[data-retake]').click();
  await page.waitForFunction(()=>document.querySelector('#cameraPanel').dataset.state==='ready');
  await page.locator('#shutterBtn').click();
  await page.locator('#cameraPanel').waitFor({state:'hidden'});
  assert(await page.locator('#photoTray img').count()===1,'Retake duplicated image');
  assert(await page.locator('#photoTray img').getAttribute('src')!==oldUrl,'Retake did not replace original');
  checks.push('blob failure; explicit capture; review; cancel and replace single image');
  await page.locator('[data-del]').click();
  const encoded=await page.evaluate(()=>{const c=document.createElement('canvas');c.width=600;c.height=720;const x=c.getContext('2d');x.fillStyle='#b78d73';x.fillRect(0,0,600,720);return c.toDataURL('image/jpeg').split(',')[1];});
  const file=name=>({name,mimeType:'image/jpeg',buffer:Buffer.from(encoded,'base64')});
  chooserFiles = [file('holiday.jpg'),file('selfie.jpg')];
  await page.locator('#btnStartUploadMode').click();
  await page.waitForFunction(()=>document.querySelectorAll('#photoTray img').length===2);
  chooserFiles = [];
  assert((await page.locator('.tray-badge').allTextContents()).join('|')==='Ảnh 1|Ảnh 2','Upload order invented face angles');
  assert((await page.locator('[data-photo-angle]').first().inputValue())==='','Uploaded photo angle must be unset');
  await page.locator('[data-photo-angle]').nth(1).selectOption('Nghiêng phải');
  const firstUrl=await page.locator('#photoTray img').first().getAttribute('src');
  chooserFiles = [file('replacement.jpg')];
  await page.locator('[data-replace]').nth(1).click();
  await page.waitForFunction(()=>document.querySelectorAll('.tray-filename')[1].textContent==='replacement.jpg');
  chooserFiles = [];
  assert(await page.locator('#photoTray img').count()===2,'Replacement appended instead of replacing');
  assert(await page.locator('#photoTray img').first().getAttribute('src')===firstUrl,'Replacement changed the wrong image');
  assert(await page.locator('[data-photo-angle]').nth(1).inputValue()==='Nghiêng phải','Explicit user angle was lost');
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));
  await page.screenshot({path:'.playwright-cli/skin-manual-upload-390.png',fullPage:true});
  assert(await page.locator('#btnAnalyze').isDisabled(),'Submit without consent allowed');
  await page.locator('#skinConsent').check();assert(posts.length===0,'Checking consent submitted photos');
  await page.route('**/api/me/skin-analyses',async route=>{
    if(route.request().method()==='POST') await route.fulfill({status:503,json:{message:'Synthetic API failure'}});
    else await route.continue();
  });
  await page.locator('#btnAnalyze').click();
  await page.waitForFunction(()=>document.querySelector('#skinStatus').textContent.includes('Synthetic API failure'));
  await page.unroute('**/api/me/skin-analyses');
  await page.locator('#btnAnalyze').click();
  await page.locator('#skinResultCard').waitFor({state:'visible'});
  await page.locator('#recsGrid .rec-card').first().waitFor();
  const labels=await page.locator('#switcherPills button').allTextContents();
  assert(labels[0].includes('Ảnh 1') && labels[1].includes('Nghiêng phải'),'Results lost generic label or explicit angle');
  assert(!labels.join(' ').includes('Chính diện'),'Results invented frontal label');
  assert(posts.length===3,'Unexpected analysis count');
  const savedLabels=await page.evaluate(async()=>{
    const response=await window.CustomerAuth.fetch('/api/me/skin-analyses');
    return (await response.json()).data.map(row=>row.angle);
  });
  assert(savedLabels.includes('Ảnh 1') && savedLabels.includes('Nghiêng phải'),'API did not preserve labels');
  await page.locator('#btnToggleHistory').click();await page.locator('#historyList [data-open]').first().waitFor();
  assert(!(await page.locator('#historyList').innerText()).includes('Chính diện'),'History invented frontal angle');
  checks.push('free uploads; optional user angles; correct replacement; consent; API retry; matching result/history labels');
  await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));await page.waitForTimeout(350);
  await page.screenshot({path:'.playwright-cli/skin-manual-results-390.png',fullPage:true});
  assert(errors.length===0,errors.join(';'));
  assert(failures.length===0,failures.join(';'));
  assert(consoleErrors.every(e=>e.includes('503')),consoleErrors.join(';'));
  assert(http.length===1 && http[0].status===503,JSON.stringify(http));
  const report = {checks,errors,failures,http,syntheticCamera:true};
  console.log(JSON.stringify(report));
  await context.close();
  return report;
}
