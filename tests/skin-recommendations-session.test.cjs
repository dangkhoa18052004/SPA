const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const KEY = 'binspa_skin_recommendations';
const token = (sub = 'customer:1', exp = Date.now() / 1000 + 3600) =>
    `header.${Buffer.from(JSON.stringify({sub, exp})).toString('base64url')}.signature`;
const recommendation = (customerId = 'customer:1') => ({customerId, timestamp:Date.now(),
    recommendations:[{madv:1,tendv:'Private recommendation',reason:'Private summary',gia:100,thoiluong:60}], serviceIds:[1], summary:'Private summary'});

function setup() {
    const values = new Map([['access_token',token()]]), nodes = {}, events = {};
    for (const id of ['skinRecsBannerSection','skinRecsCatalogGrid','skinRecsCatalogSummary'])
        nodes[id] = {hidden:true,innerHTML:'',textContent:''};
    const window = {fetch:async()=>new Response('{}'),
        addEventListener:(name,fn)=>(events[name] ||= []).push(fn),
        dispatchEvent:event=>(events[event.type] || []).forEach(fn=>fn(event)),
        location:{replace() {},reload() {}},setTimeout,clearTimeout};
    const context = {window,Headers,URL,console,Event,AbortController,atob,
        localStorage:{getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)},
        document:{addEventListener(){},getElementById:id=>nodes[id],querySelectorAll:()=>[]}};
    for (const file of ['auth-session','services']) vm.runInNewContext(fs.readFileSync(`app/static/js/customers/${file}.js`,'utf8'),context);
    return {context,window,auth:window.CustomerAuth,values,nodes};
}

test('only the current customer can see their cached recommendation', async()=>{
    const s=setup();s.values.set(KEY,JSON.stringify(recommendation()));
    await s.context.initSkinRecommendationsBanner();
    assert.equal(s.nodes.skinRecsBannerSection.hidden,false);
    assert.match(s.nodes.skinRecsCatalogGrid.innerHTML,/Private recommendation/);
    s.values.set('access_token',token('customer:2'));
    await s.context.initSkinRecommendationsBanner();
    assert.equal(s.nodes.skinRecsBannerSection.hidden,true);
    assert.equal(s.nodes.skinRecsCatalogGrid.innerHTML,'');
    assert.equal(s.values.has(KEY),false);
});

for (const state of ['guest','logged-out','staff','expired','malformed']) test(`${state} cannot read stored skin recommendations`,async()=>{
    const s=setup();s.values.set(KEY,JSON.stringify(recommendation()));
    if(state==='guest')s.values.delete('access_token');
    if(state==='logged-out')s.values.set('customer_logged_out','1');
    if(state==='staff')s.values.set('access_token',token('staff:1'));
    if(state==='expired')s.values.set('access_token',token('customer:1',1));
    if(state==='malformed')s.values.set('access_token','invalid');
    await s.context.initSkinRecommendationsBanner();
    assert.equal(s.context.getStoredSkinRecommendations(),null);
    assert.equal(s.nodes.skinRecsBannerSection.hidden,true);
});

test('legacy cache without an owner and expired cache are discarded',()=>{
    const s=setup();
    for(const data of [{...recommendation(),customerId:undefined},{...recommendation(),timestamp:1}]) {
        s.values.set(KEY,JSON.stringify(data));
        assert.equal(s.context.getStoredSkinRecommendations(),null);
        assert.equal(s.values.has(KEY),false);
    }
});

test('logout clears private content immediately even while the server request is pending',async()=>{
    const s=setup();s.values.set(KEY,JSON.stringify(recommendation()));
    await s.context.initSkinRecommendationsBanner();
    let finish;s.window.fetch=()=>new Promise(resolve=>finish=resolve);
    const pending=s.auth.logout();
    assert.equal(s.values.has(KEY),false);
    assert.equal(s.nodes.skinRecsBannerSection.hidden,true);
    assert.equal(s.nodes.skinRecsCatalogGrid.innerHTML,'');
    assert.equal(s.nodes.skinRecsCatalogSummary.textContent,'');
    finish(new Response('{}'));await pending;
});

test('session invalidation and explicit login discard the previous recommendation',()=>{
    const s=setup();s.values.set(KEY,JSON.stringify(recommendation()));
    s.auth.clearLocalSession();assert.equal(s.values.has(KEY),false);
    s.values.set(KEY,JSON.stringify(recommendation()));
    s.auth.storeLogin({access_token:token('customer:2')});assert.equal(s.values.has(KEY),false);
});

test('cross-tab logout and back navigation clear already rendered private content',async()=>{
    const s=setup();s.values.set(KEY,JSON.stringify(recommendation()));
    await s.context.initSkinRecommendationsBanner();
    s.window.dispatchEvent(Object.assign(new Event('storage'),{key:'customer_logged_out',newValue:'1'}));
    assert.equal(s.nodes.skinRecsCatalogGrid.innerHTML,'');
    s.nodes.skinRecsCatalogGrid.innerHTML='old private content';
    s.window.dispatchEvent(new Event('pageshow'));
    assert.equal(s.nodes.skinRecsCatalogGrid.innerHTML,'');
});

test('recommendation responses arriving after logout cannot repopulate the cache',async()=>{
    const s=setup();const source=fs.readFileSync('app/static/js/customers/skin-analysis.js','utf8');
    const start=source.indexOf('    async function loadGeminiRecommendations(analysisId)');
    const end=source.indexOf('\n    // ==========================================',start);
    let finish, jsonStarted;
    const started = new Promise(resolve=>jsonStarted=resolve);
    Object.assign(s.context,{els:{recsCard:{},recsGrid:{},recsSummary:{}},API:'/api/skin',
        authFetch:async()=>({ok:true,json:()=>new Promise(resolve=>{finish=resolve;jsonStarted();})}),esc:String,price:String});
    vm.runInNewContext(source.slice(start,end),s.context);
    const pending=s.context.loadGeminiRecommendations(1);
    await started;s.auth.clearLocalSession();
    finish({data:recommendation()});await pending;
    assert.equal(s.values.has(KEY),false);
});

test('new recommendations retain their owner, and an empty result removes stale recommendations',async()=>{
    const s=setup();const source=fs.readFileSync('app/static/js/customers/skin-analysis.js','utf8');
    const start=source.indexOf('    async function loadGeminiRecommendations(analysisId)');
    const end=source.indexOf('\n    // ==========================================',start);
    let data=recommendation();
    Object.assign(s.context,{els:{recsCard:{},recsGrid:{},recsSummary:{}},API:'/api/skin',
        authFetch:async()=>({ok:true,json:async()=>({data})}),esc:String,price:String});
    vm.runInNewContext(source.slice(start,end),s.context);
    await s.context.loadGeminiRecommendations(3);
    const saved=JSON.parse(s.values.get(KEY));
    assert.equal(saved.customerId,'customer:1');assert.equal(saved.analysisId,3);
    await s.context.initSkinRecommendationsBanner();
    assert.equal(s.nodes.skinRecsBannerSection.hidden,false);
    data={recommendations:[]};await s.context.loadGeminiRecommendations(4);
    assert.equal(s.values.has(KEY),false);
});
