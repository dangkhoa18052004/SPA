// Run with playwright-cli -s=skin-logout run-code --filename=tests/skin-recommendations-logout.playwright.js
async page => {
    const origin = 'http://127.0.0.1:5000';
    const errors = [], failed = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('requestfailed', request => failed.push(request.url()));
    const seed = async (customer = null, owner = 'customer:1') => page.evaluate(({customer,owner}) => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user_info');
        localStorage.setItem('customer_logged_out','1');
        if (customer) {
            localStorage.removeItem('customer_logged_out');
            const payload = btoa(JSON.stringify({sub:customer,exp:Date.now()/1000+3600}));
            localStorage.setItem('access_token',`header.${payload}.signature`);
        }
        localStorage.setItem('binspa_skin_recommendations',JSON.stringify({customerId:owner,timestamp:Date.now(),
            summary:'Test private skin summary',serviceIds:[1],recommendations:[{madv:1,tendv:'Test private recommendation',gia:100000,thoiluong:60,reason:'Test private reason'}]}));
    }, {customer,owner});
    const hidden = async () => {
        await page.waitForFunction(()=>document.getElementById('skinRecsBannerSection').hidden);
        if (await page.locator('#skinRecsCatalogGrid').innerText()) throw Error('Private recommendation still in DOM');
    };

    // Real guest catalog with leftover data from before the fix.
    await page.goto(origin+'/services');
    await seed();
    await page.reload();
    await page.waitForFunction(()=>document.querySelectorAll('#servicesGrid .service-card').length>0);
    await hidden();
    await page.screenshot({path:'.playwright-cli/skin-recommendations-logged-out.png',fullPage:true});

    // Isolate account-switch/logout UI behavior using synthetic API responses.
    await page.route(origin+'/api/**',async route=>{
        const path=new URL(route.request().url()).pathname;
        let data={success:true};
        if(path==='/api/profile')data.user={makh:1,hoten:'Test customer'};
        if(path==='/api/services/categories')data.categories=[];
        if(path==='/api/services')Object.assign(data,{services:[{madv:1,tendv:'Test service',gia:100000,thoiluong:60}],total:1,total_pages:1});
        if(path==='/api/chat/conversations')data.conversations=[];
        await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(data)});
    });
    await seed('customer:1');await page.reload();
    await page.locator('#skinRecsBannerSection').waitFor({state:'visible'});
    if(!await page.locator('#skinRecsCatalogGrid').innerText().then(t=>t.includes('Test private recommendation'))) throw Error('Owner recommendation missing');
    await page.evaluate(()=>window.CustomerAuth.logout());
    await page.waitForURL(origin+'/');
    if(await page.evaluate(()=>localStorage.getItem('binspa_skin_recommendations')))throw Error('Logout retained cache');
    await page.goto(origin+'/services');await hidden();
    await page.goBack();await page.goForward();await hidden();

    await seed('customer:2','customer:1');await page.reload();await hidden();
    await seed('customer:1');await page.reload();
    await page.locator('#skinRecsBannerSection').waitFor({state:'visible'});
    const other=await page.context().newPage();
    await other.goto(origin+'/services');
    await other.evaluate(()=>window.CustomerAuth.logout());
    await page.waitForFunction(()=>!localStorage.getItem('access_token'));
    await hidden();await other.close();
    if(errors.length||failed.length)throw Error(JSON.stringify({errors,failed}));
    console.log(JSON.stringify({passed:['real guest with stale cache','owner visibility (mock API)','logout and cache removal','back/forward','different account','cross-tab logout'],pageErrors:errors,failedRequests:failed}));
}
