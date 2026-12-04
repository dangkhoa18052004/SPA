// Server owns persisted categories, filtering, ranking and opt-in pagination.
let currentCategory='all',catalogPage=1,catalogRequest=0,catalogController,catalogTimer;
let catalogLanguage=localStorage.getItem('spa_lang')==='en'?'en':'vi';
const catalogRanges=['min_price','max_price','min_duration','max_duration'];
const catalogEsc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const catalogFetch=(url,options)=>window.CustomerAuth?window.CustomerAuth.fetch(url,options):fetch(url,options);
document.addEventListener('DOMContentLoaded',()=>{
    setupCatalogFilterDrawer();
    restoreCatalogFilters();loadCategories();loadAllServices();
    initSkinRecommendationsBanner();
    document.getElementById('searchInput').addEventListener('input',()=>{
        clearTimeout(catalogTimer);catalogController?.abort();++catalogRequest;
        catalogTimer=setTimeout(()=>filterServices(),300);
    });
    document.querySelectorAll('[data-catalog-range]').forEach(i=>i.addEventListener('change',()=>filterServices()));
});
function setupCatalogFilterDrawer(){
    const group=document.querySelector('.catalog-range-grid'),desktop=document.querySelector('.catalog-advanced'),mobile=document.getElementById('catalogMobileRanges'),dialog=document.getElementById('catalogFilterDialog');
    const media=window.matchMedia('(max-width: 639px)');
    const sync=()=>{if(dialog.open)dialog.close();(media.matches?mobile:desktop).append(group);};
    sync();media.addEventListener('change',sync);
}
window.addEventListener('popstate',()=>{clearTimeout(catalogTimer);restoreCatalogFilters();loadAllServices();});
window.addEventListener('spa:languagechange',()=>{const language=window.CustomerLanguage?.get()||'vi';if(language===catalogLanguage)return;catalogLanguage=language;if(document.getElementById('servicesGrid'))loadAllServices();});
function restoreCatalogFilters(){
    const p=new URLSearchParams(location.search);currentCategory=p.get('category')||'all';catalogPage=Math.max(1,Number(p.get('page'))||1);
    document.getElementById('searchInput').value=p.get('search')||'';
    const sort=document.getElementById('sortSelect');sort.value=[...sort.options].some(o=>o.value===p.get('sort'))?p.get('sort'):'default';
    catalogRanges.forEach(k=>{document.getElementById(k).value=p.get(k)||'';});markCatalogCategory();
}
async function loadCategories(){
    const root=document.getElementById('catalogCategories');
    try{
        const r=await catalogFetch('/api/services/categories');if(!r.ok)throw Error();const d=await r.json();
        const select=document.createElement('select');select.id='catalogCategorySelect';select.setAttribute('aria-label','Danh mục dịch vụ');select.onchange=()=>filterByCategory(select.value);
        for(const c of [{slug:'all',name:'Tất cả danh mục'},...d.categories]){
            const option=document.createElement('option');option.value=c.slug;option.textContent=c.name+(c.service_count==null?'':` (${c.service_count})`);select.append(option);
        }root.replaceChildren(select);markCatalogCategory();
    }catch(e){root.innerHTML='<span role="alert">Chưa tải được danh mục.</span><button type="button" class="filter-btn" onclick="loadCategories()">Thử lại</button>';}
}
function markCatalogCategory(){const select=document.getElementById('catalogCategorySelect');if(select)select.value=currentCategory;}
function catalogParams(){
    const p=new URLSearchParams({page:String(catalogPage),per_page:'9'});
    if(window.CustomerLanguage?.get()==='en')p.set('lang','en');
    if(currentCategory!=='all')p.set('category',currentCategory);
    const s=document.getElementById('searchInput').value.trim();if(s)p.set('search',s);
    const sort=document.getElementById('sortSelect').value;if(sort!=='default')p.set('sort',sort);
    catalogRanges.forEach(k=>{const v=document.getElementById(k).value;if(v!=='')p.set(k,v);});return p;
}
function syncCatalogUrl(){
    const p=catalogParams(),url=new URL(location.href);
    for(const k of ['page','per_page','category','search','sort',...catalogRanges])url.searchParams.delete(k);
    p.delete('per_page');if(catalogPage===1)p.delete('page');p.forEach((v,k)=>url.searchParams.set(k,v));
    if(url.href!==location.href)history.pushState(null,'',url.pathname+url.search+url.hash);
}
function filterServices(){catalogPage=1;syncCatalogUrl();return loadAllServices();}
function filterByCategory(c){currentCategory=c;markCatalogCategory();return filterServices();}
function sortServices(){return filterServices();}
function clearServiceFilters(){currentCategory='all';document.getElementById('searchInput').value='';document.getElementById('sortSelect').value='default';catalogRanges.forEach(k=>{document.getElementById(k).value='';});markCatalogCategory();return filterServices();}
async function loadAllServices(){
    const request=++catalogRequest;catalogController?.abort();catalogController=new AbortController();
    const root=document.getElementById('servicesGrid'),count=document.getElementById('catalogResultCount');
    root.setAttribute('aria-busy','true');root.innerHTML=Array.from({length:9},()=>'<div class="service-skeleton" aria-hidden="true"><div class="skeleton-image"></div><div class="skeleton-content">Đang tải…</div></div>').join('');
    document.getElementById('noResults').hidden=true;document.getElementById('catalogPagination').replaceChildren();count.textContent='Đang tải dịch vụ…';
    try{
        const r=await catalogFetch('/api/services?'+catalogParams()+'&images=url',{signal:catalogController.signal}),d=await r.json();if(request!==catalogRequest)return;
        if(!r.ok||!d.success)throw Error(d.message||d.msg||'Không thể tải dịch vụ.');
        if(d.total_pages&&catalogPage>d.total_pages){catalogPage=d.total_pages;syncCatalogUrl();return loadAllServices();}
        displayServices(d.services);document.getElementById('noResults').hidden=d.total!==0;
        const first=d.total?(catalogPage-1)*9+1:0;count.textContent=`Hiển thị ${first}–${first?first+d.services.length-1:0} / ${d.total} dịch vụ`;renderCatalogPagination(d.total_pages);
        document.getElementById('catalogActiveFilters').textContent=[currentCategory!=='all'?`Danh mục: ${document.getElementById('catalogCategorySelect')?.selectedOptions[0]?.textContent||currentCategory}`:'',document.getElementById('sortSelect').value==='discount'?'Dịch vụ đang giảm giá':'',...catalogRanges.filter(k=>document.getElementById(k).value).map(k=>`${document.querySelector('label[for="'+k+'"]').textContent}: ${document.getElementById(k).value}`)].filter(Boolean).join(' · ');
    }catch(e){if(request!==catalogRequest||e.name==='AbortError')return;root.innerHTML=`<div class="catalog-state" role="alert"><p>${catalogEsc(e.message)}</p><button type="button" class="btn btn-outline" onclick="loadAllServices()">Thử lại</button></div>`;count.textContent='Chưa tải được kết quả.';
    }finally{if(request===catalogRequest)root.setAttribute('aria-busy','false');}
}
function displayServices(services){
    const skinRecs = getStoredSkinRecommendations();
    const recommendedIds = skinRecs?.serviceIds || [];
    document.getElementById('servicesGrid').innerHTML=services.map(s=>{
        if(window.CustomerCatalog)return window.CustomerCatalog.serviceCard(s,s.category_name||'Chưa phân loại');
        const id=Number(s.madv),name=catalogEsc(s.tendv);
        const isMatched = recommendedIds.includes(id);
        const skinBadge = isMatched ? `<span class="service-skin-badge"><i class="fas fa-sparkles"></i> Phù hợp với da bạn</span>` : '';
        return `<article class="service-card ${isMatched ? 'is-skin-recommended' : ''}" data-service-id="${id}"><a class="service-image-container" href="/services/${id}" tabindex="-1" aria-hidden="true"><img class="service-image" src="${catalogEsc(s.image_url || (s.anhdichvu ? (s.anhdichvu.startsWith('data:image/') ? s.anhdichvu : 'data:image/jpeg;base64,'+s.anhdichvu) : '/static/images/service-placeholder.svg'))}" alt="" width="640" height="480" loading="lazy" onerror="this.onerror=null;this.src='/static/images/service-placeholder.svg'"></a><div class="service-content">${skinBadge}<span class="service-category">${catalogEsc(s.category_name||'Chưa phân loại')}</span><h3 class="service-name"><a href="/services/${id}">${name}</a></h3><p class="service-description">${catalogEsc(s.mota)}</p><div class="service-meta"><span class="service-price">${s.regular_price ? `<del class="service-original-price">${formatPrice(s.regular_price)}</del> ` : ''}${formatPrice(s.gia)}</span><span>${Number(s.thoiluong)||0} phút</span></div><div class="service-actions"><a class="btn btn-primary" href="/appointments/create?service=${id}">Đặt lịch</a><a class="btn btn-outline" href="/services/${id}">Chi tiết</a></div></div></article>`;
    }).join('');
}
function renderCatalogPagination(total){
    const root=document.getElementById('catalogPagination');root.replaceChildren();if(total<=1)return;
    const pages=[1,...Array.from({length:5},(_,i)=>catalogPage+i-2).filter(p=>p>1&&p<total),total];
    const add=(text,p,disabled,current=false)=>{const b=document.createElement('button');b.type='button';b.textContent=text;b.disabled=disabled;b.className='btn btn-outline';if(current)b.setAttribute('aria-current','page');b.onclick=()=>{catalogPage=p;syncCatalogUrl();loadAllServices().then(()=>{const el=document.getElementById('catalogResultCount');el.focus({preventScroll:true});el.scrollIntoView({block:'start',behavior:'instant'});});};root.append(b);};
    add('Trước',catalogPage-1,catalogPage===1);let last=0;
    for(const p of pages){if(p===last)continue;if(last&&p>last+1)root.append(document.createTextNode('…'));add(String(p),p,false,p===catalogPage);last=p;}
    add('Sau',catalogPage+1,catalogPage===total);
}
function viewServiceDetail(id){location.href=`/services/${Number(id)}`;}
function formatPrice(v){return v==null?'Liên hệ':new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND'}).format(Number(v));}

function getStoredSkinRecommendations() {
    try {
        const customerId = window.CustomerAuth?.getCustomerId?.();
        if (!customerId) return null;
        const raw = localStorage.getItem('binspa_skin_recommendations');
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (parsed.customerId !== customerId || !Number.isFinite(parsed.timestamp) || Date.now() - parsed.timestamp > 7 * 24 * 3600 * 1000) {
            localStorage.removeItem('binspa_skin_recommendations');
            return null;
        }
        return parsed;
    } catch (_) { return null; }
}

function clearSkinRecommendationsBanner() {
    const section = document.getElementById('skinRecsBannerSection');
    if (section) section.hidden = true;
    const grid = document.getElementById('skinRecsCatalogGrid');
    if (grid) grid.innerHTML = '';
    const summary = document.getElementById('skinRecsCatalogSummary');
    if (summary) summary.textContent = '';
    document.querySelectorAll('.service-skin-badge').forEach(badge => badge.remove());
    document.querySelectorAll('.is-skin-recommended').forEach(card => card.classList.remove('is-skin-recommended'));
}
window.addEventListener('customer-session-cleared', clearSkinRecommendationsBanner);
window.addEventListener('storage', event => {
    if (['customer_logged_out', 'access_token', 'binspa_skin_recommendations'].includes(event.key) || event.key === null) clearSkinRecommendationsBanner();
});
window.addEventListener('pageshow', () => {
    if (!getStoredSkinRecommendations()) clearSkinRecommendationsBanner();
});

async function initSkinRecommendationsBanner() {
    clearSkinRecommendationsBanner();
    await window.CustomerAuth?.restoreAccessToken?.();
    const data = getStoredSkinRecommendations();
    const section = document.getElementById('skinRecsBannerSection');
    const grid = document.getElementById('skinRecsCatalogGrid');
    const summary = document.getElementById('skinRecsCatalogSummary');
    if (!section || !grid || !data || !Array.isArray(data.recommendations) || data.recommendations.length === 0) {
        if (section) section.hidden = true;
        return;
    }

    section.hidden = false;
    if (summary && data.summary) summary.textContent = data.summary;
    grid.innerHTML = data.recommendations.map(s => {
        const id = Number(s.madv);
        return `
            <div class="skin-recs-catalog-item">
                <span class="catalog-item-badge"><i class="fas fa-sparkles"></i> Phù hợp với da bạn</span>
                <h4>${catalogEsc(s.tendv)}</h4>
                <div class="catalog-item-meta">
                    <span class="catalog-item-price">${formatPrice(s.gia)}</span>
                    <span>· ${Number(s.thoiluong) || 60} phút</span>
                </div>
                <p class="catalog-item-reason">${catalogEsc(s.reason)}</p>
                <div class="catalog-item-actions">
                    <a class="btn btn-outline" href="/services/${id}">Chi tiết</a>
                    <a class="btn btn-primary" href="/appointments/create?service=${id}">Đặt lịch ngay</a>
                </div>
            </div>
        `;
    }).join('');
}
