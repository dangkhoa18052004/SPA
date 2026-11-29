// Current customer result UI. Real preview API plus deterministic mixed-confidence fixtures.
async page => {
  const context=await page.context().browser().newContext(); page=await context.newPage();
  const base='https://192.168.1.160:5078', checks=[], errors=[], failures=[], http=[], consoleErrors=[];
  const assert=(ok,message)=>{if(!ok)throw Error(message);};
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>failures.push(r.url()));
  page.on('response',r=>{if(r.status()>=400)http.push({url:r.url(),status:r.status()});});
  page.on('console',m=>{if(m.type()==='error')consoleErrors.push(m.text());});
  let uploadFiles=[];page.on('filechooser',f=>f.setFiles(uploadFiles));
  await page.goto(base+'/__preview/session?customer=1');
  const encoded=await page.evaluate(()=>{
    const c=document.createElement('canvas');c.width=600;c.height=720;const x=c.getContext('2d');
    x.fillStyle='#e8ede5';x.fillRect(0,0,600,720);x.fillStyle='#c7a087';x.beginPath();x.ellipse(300,360,200,285,0,0,7);x.fill();
    x.fillStyle='#5e4d43';for(const px of [225,375]){x.beginPath();x.ellipse(px,280,24,10,0,0,7);x.fill();}
    x.strokeStyle='#946f5d';x.lineWidth=4;x.beginPath();x.moveTo(300,310);x.lineTo(280,410);x.lineTo(310,415);x.stroke();
    x.beginPath();x.ellipse(300,490,45,8,0,0,7);x.stroke();
    return c.toDataURL('image/jpeg').split(',')[1];
  });
  await page.route('**/__skin-result-synthetic.jpg',r=>r.fulfill({contentType:'image/jpeg',body:Buffer.from(encoded,'base64')}));
  // Verify the real legacy/tiered adapter output can flow through upload -> result -> detail -> overview.
  await page.evaluate(()=>fetch('/__preview/mode?ai=tiered&gemini=ok'));
  uploadFiles=[{name:'synthetic-face.jpg',mimeType:'image/jpeg',buffer:Buffer.from(encoded,'base64')}];
  await page.locator('#btnStartUploadMode').click();await page.locator('#photoTray img').waitFor();uploadFiles=[];
  await page.locator('#skinConsent').check();
  const response=page.waitForResponse(r=>r.url().endsWith('/api/me/skin-analyses')&&r.request().method()==='POST');
  await page.locator('#btnAnalyze').click();const actual=(await(await response).json()).data;
  await page.locator('#skinResultCard').waitFor({state:'visible'});
  assert(await page.locator('[data-select-point]').count()===5,'Real API overview must show five lesions');
  assert(await page.locator('[data-pin]').count()===5,'Real API image must show five matching markers');
  assert(!/%|độ tin cậy|điểm tin cậy/i.test(await page.locator('#skinResultCard').innerText()),'Real result exposed confidence or benchmark percentages');
  await page.locator('#btnViewAllPoints').click();
  await page.waitForFunction(n=>document.querySelectorAll('[data-select-point]').length===n,actual.lesions.length);
  assert(await page.locator('[data-pin]').count()===actual.lesions.length,'Detail did not show all actual points');
  await page.locator('#btnBackOverview').click();
  await page.waitForFunction(()=>document.querySelectorAll('[data-select-point]').length===5);
  assert(page.url().includes('?analysis='),'Back link lost overview analysis');
  checks.push('real tiered API; five overview lesions; full detail; back to selected overview');
  await page.evaluate(()=>fetch('/__preview/mode?ai=ok&gemini=ok'));
  await page.goto(base+'/skin-analysis');
  uploadFiles=[{name:'legacy-uncertain.jpg',mimeType:'image/jpeg',buffer:Buffer.from(encoded,'base64')}];
  await page.locator('#btnStartUploadMode').click();await page.locator('#photoTray img').waitFor();uploadFiles=[];
  await page.locator('#skinConsent').check();await page.locator('#btnAnalyze').click();
  await page.locator('#skinResultCard').waitFor({state:'visible'});await page.locator('#btnViewAllPoints').click();
  await page.waitForFunction(()=>document.querySelectorAll('[data-select-point]').length===14);
  assert(!(await page.locator('#focusPointsList').innerText()).includes('Chưa rõ nhóm mụn'),'Legacy uncertain predictions were lost before rendering');
  assert((await page.locator('#focusPointsList').innerText()).includes('Phân nhóm tham khảo'),'Legacy uncertainty was incorrectly promoted to a confirmed classification');
  checks.push('real legacy adapter preserves uncertain top-1 as tentative broad groups');
  // Stub only recommendation output so mixed fixture navigation does not consume provider budget.
  await page.route('**/api/me/skin-analyses/*/recommendations',r=>r.fulfill({json:{success:true,data:{summary:'Gợi ý kiểm thử.',recommendations:[]}}}));
  const typed=(id,type,probability)=>({id,type,probability,reliable:true,tier:'A',bbox:[165+(id%4)*65,340+Math.floor(id/4)*65,183+(id%4)*65,358+Math.floor(id/4)*65]});
  const mixed=[typed(1,'closed_comedo',.83),{...typed(2,null,.92),reliable:false,tier:'B',group:'inflammatory',guess_type:'pustule',guess_probability:.99},typed(3,'pustule',.98),
    {...typed(4,null,.999),tier:'C',reliable:false,guess_type:'pustule',guess_probability:.999},typed(5,'open_comedo',.96),
    {...typed(6,null,.89),tier:'B',reliable:false,group:'non_inflammatory'},typed(7,'papule',.85),typed(8,'nodule',.91),{...typed(9,null,null),tier:'C',reliable:false}];
  const fixtures=new Map();
  const fixture=(id,lesions)=>({id,angle:'Ảnh kiểm thử',status:'ok',image_size:[600,720],image_url:'/__skin-result-synthetic.jpg',lesions,related_photos:[],reasons:[]});
  fixtures.set(900,fixture(900,mixed));
  const many=Array.from({length:137},(_,i)=>typed(i+1,['papule','open_comedo','pustule'][i%3],.5+(i%50)/100));
  fixtures.set(901,fixture(901,many));fixtures.set(902,fixture(902,[]));
  fixtures.set(903,fixture(903,[{id:1,type:null,probability:null,tier:'C',reliable:false,bbox:[150,300,170,320]}]));
  fixtures.set(904,fixture(904,[['open_comedo',.8],['closed_comedo',.75],['pustule',.95],['papule',.9],['nodule',.6]].map(([guess_type,guess_probability],i)=>({...typed(i+1,null,null),tier:'C',reliable:false,guess_type,guess_probability}))));
  await page.route('**/api/me/skin-analyses/*',async route=>{
    const match=route.request().url().match(/\/skin-analyses\/(\d+)$/), data=match&&fixtures.get(Number(match[1]));
    if(data)await route.fulfill({json:{success:true,data}});else await route.fallback();
  });
  await page.goto(base+'/skin-analysis?analysis=900');await page.locator('#skinResultCard').waitFor({state:'visible'});
  const shown=()=>page.locator('[data-select-point]').evaluateAll(nodes=>nodes.map(n=>Number(n.dataset.selectPoint)));
  assert((await shown()).join() === '3,5,2,8,6','Confidence order incorrect or guessed subtype promoted');
  assert((await page.locator('[data-pin]').evaluateAll(nodes=>nodes.map(n=>Number(n.dataset.pin)))).join()==='3,5,2,8,6','Image/list mismatch');
  const names=await page.locator('.focus-point-copy strong').allTextContents();
  assert(names.join('|')==='Mụn mủ|Mụn đầu đen|Mụn viêm|Mụn bọc|Mụn không viêm',names.join('|'));
  assert(await page.locator('.focus-confidence,.skin-confidence-note').count()===0,'Confidence UI must be removed');
  assert(!/%|độ tin cậy|điểm tin cậy/i.test(await page.locator('#skinResultCard').innerText()),'Overview exposed confidence');
  assert(await page.locator('#skinOverview,.zone-breakdown-card,#zoneTDesc,#zoneUDesc,.overview-summary-callout').count()===0,'Old generic summary/zone cards still exist');
  assert((await page.locator('#skinPinSvg text').allTextContents()).join()==='1,2,3,4,5','Marker rank numbers incorrect');
  const pin=page.locator('[data-pin="2"]'), before=await pin.boundingBox();
  await page.locator('[data-select-point="2"]').click();
  assert(await pin.getAttribute('class').then(c=>c.includes('is-selected')),'List selection did not highlight marker');
  const after=await pin.boundingBox();
  assert(Math.abs((before.x+before.width/2)-(after.x+after.width/2))<1,'Selected marker moved away from lesion');
  for(const width of [360,390,768,1440]){
    await page.setViewportSize({width,height:960});await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));await page.waitForTimeout(350);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`Overview overflow ${width}`);
    await page.screenshot({path:`.playwright-cli/skin-lesions-overview-${width}.png`,fullPage:true});
  }
  checks.push('specific acne names; group-only fallbacks; confidence order; five matching numbered markers; old cards removed; four responsive widths');
  await page.locator('#btnViewAllPoints').click();await page.waitForFunction(()=>document.querySelectorAll('[data-select-point]').length===9);
  assert((await shown()).join()==='3,5,2,8,6,7,1,4,9','Detail order differs from overview');
  assert(!/%|độ tin cậy|điểm tin cậy/i.test(await page.locator('#skinResultCard').innerText()),'Detail exposed confidence');
  assert((await page.locator('[data-select-point="4"] .focus-point-copy strong').innerText())==='Mụn viêm','Tier C subtype guess did not become a broad group');
  assert((await page.locator('[data-select-point="4"]').innerText()).includes('Phân nhóm tham khảo'),'Tentative group must remain marked as tentative');
  await page.locator('[data-pin="9"]').click();assert(await page.locator('[data-select-point="9"]').getAttribute('aria-pressed')==='true','Image selection did not update row');
  await page.setViewportSize({width:390,height:960});await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));await page.waitForTimeout(350);
  await page.screenshot({path:'.playwright-cli/skin-lesions-detail-390.png',fullPage:true});
  await page.goto(base+'/skin-analysis/901');await page.waitForFunction(()=>document.querySelectorAll('[data-select-point]').length===20);
  const first=await page.locator('[data-select-point]').count();assert(first===20,'Detail initial page size is wrong');
  await page.locator('#btnMorePoints').click();
  assert(await page.locator('[data-select-point]').count()===40,'Show more did not append the next page');
  // Selecting a late marker must expose its row, rather than leave a hidden selection.
  await page.locator('[data-pin="1"]').click();
  assert(await page.locator('[data-select-point="1"]').getAttribute('aria-pressed')==='true','Late marker did not reveal its list page');
  while(await page.locator('#btnMorePoints').isVisible())await page.locator('#btnMorePoints').click();
  assert(await page.locator('[data-select-point]').count()===137,'Not all details are reachable');
  assert(new Set(await shown()).size===137,'Detail duplicated IDs');
  checks.push('full details; neutral unknowns; marker/list selection; 137-point pagination');
  await page.goto(base+'/skin-analysis?analysis=902');await page.locator('#skinResultCard').waitFor({state:'visible'});
  assert(await page.locator('[data-select-point],[data-pin]').count()===0,'Empty result rendered fake lesions');
  assert(await page.locator('#btnViewAllPoints').isHidden(),'Empty result shows detail action');
  assert(!(await page.locator('#skinResultCard').innerText()).match(/Da tương đối sạch|Khỏe mạnh|Mật độ nhẹ|kháng khuẩn/),'Empty result made unsupported claims');
  await page.screenshot({path:'.playwright-cli/skin-lesions-empty-390.png',fullPage:true});
  await page.goto(base+'/skin-analysis?analysis=903');await page.locator('[data-select-point]').waitFor();
  assert((await page.locator('.focus-point-copy strong').innerText())==='Chưa rõ nhóm mụn','Unknown promoted to non-inflammatory');
  assert(await page.locator('.focus-confidence strong').count()===0,'Unknown confidence fabricated');
  assert((await page.locator('#skinResultSummary').innerText()).includes('1/1'),'Fewer than five display count wrong');
  assert(!/%|độ tin cậy|điểm tin cậy/i.test(await page.locator('#skinResultCard').innerText()),'Unknown-only result exposed confidence');
  await page.goto(base+'/skin-analysis?analysis=904');await page.locator('[data-select-point]').first().waitFor();
  assert((await shown()).join()==='3,4,1,2,5','Tentative groups do not follow internal ordering');
  assert((await page.locator('.focus-point-copy strong').allTextContents()).join('|')==='Mụn viêm|Mụn viêm|Mụn không viêm|Mụn không viêm|Mụn viêm','Tentative types were not reduced to broad groups');
  assert(!/%|độ tin cậy|điểm tin cậy/i.test(await page.locator('#skinResultCard').innerText()),'Tentative groups exposed scores');
  await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));await page.waitForTimeout(350);
  await page.screenshot({path:'.playwright-cli/skin-tentative-groups-390.png',fullPage:true});
  checks.push('empty and fewer-than-five results; no healthy-skin claims or fabricated group/score');
  assert(errors.length===0,errors.join('; '));assert(failures.length===0,failures.join('; '));
  assert(http.length===0,JSON.stringify(http));assert(consoleErrors.length===0,consoleErrors.join('; '));
  const report={checks,errors,failures,http,syntheticImages:true};console.log(JSON.stringify(report));await context.close();return report;
}
