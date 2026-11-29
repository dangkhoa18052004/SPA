// Real WASM/model with synthetic blank frames. No hardware camera or face accuracy claim.
async page => {
  const p = await page.context().newPage();
  await p.goto('http://127.0.0.1:5078/skin-analysis');
  const run = async () => p.evaluate(() => new Promise(resolve => {
    const start = performance.now(), durations = [];
    const worker = new Worker('/static/js/customers/skin-landmarks-worker.js');
    const timeout = setTimeout(() => finish({error:'model timed out'}), 30000);
    let frameStart, loadMs;
    function finish(result) { clearTimeout(timeout); worker.terminate(); resolve({...result,loadMs,durations,userAgent:navigator.userAgent}); }
    async function frame() {
      const canvas = new OffscreenCanvas(384,461), ctx = canvas.getContext('2d'); ctx.fillStyle='#b6a797';ctx.fillRect(0,0,384,461);
      const bitmap = await createImageBitmap(canvas); frameStart=performance.now();
      worker.postMessage({bitmap,time:performance.now()},[bitmap]);
    }
    worker.onerror = e => finish({error:e.message});
    worker.onmessage = ({data}) => {
      if (data.error) finish({error:data.reason || 'worker could not initialize or infer'});
      else if (data.ready) { loadMs=performance.now()-start;frame(); }
      else {
        durations.push(performance.now()-frameStart);
        if (data.faces.length) finish({error:'blank frame detected as face'});
        else if (durations.length === 8) finish({ok:true,meanMs:durations.reduce((a,b)=>a+b)/durations.length});
        else frame();
      }
    };
    worker.postMessage({type:'init'});
  }));
  const desktop = await run();
  await p.setViewportSize({width:390,height:844});
  const mobileViewport = await run();
  const report = {desktop,mobileViewport,realPhone:false};
  await p.evaluate(report => localStorage.setItem('skinLandmarkSmokeReport',JSON.stringify(report)),report);
  console.log(JSON.stringify(report));
  await p.close();
  if (!desktop.ok || !mobileViewport.ok) throw Error(JSON.stringify(report));
  return report;
}
