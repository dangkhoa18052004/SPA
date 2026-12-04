(() => {
    'use strict';
    // Select the page's existing API family; a staff login never changes a customer page.
    const isAdmin = () => document.querySelector('[data-package-page="admin"]') !== null;
    const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const price = value => new Intl.NumberFormat('vi-VN', {style:'currency',currency:'VND'}).format(Number(value));
    const date = value => value ? new Date(value).toLocaleDateString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : '';
    const status = value => ({active:'Đang hoạt động', used_up:'Đã dùng hết', expired:'Hết hạn',cancelled:'Đã hủy',pending:'Chờ thanh toán',paid:'Đã thanh toán',failed:'Thất bại',reserved:'Đang giữ',consumed:'Đã sử dụng',released:'Đã trả lại'}[value] || value);
    async function api(url, method='GET', data) {
        const form = typeof FormData !== 'undefined' && data instanceof FormData;
        const headers = form ? {} : {'Content-Type':'application/json'};
        const fetcher = window.CustomerAuth ? window.CustomerAuth.fetch.bind(window.CustomerAuth) : fetch;
        const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),20000);
        try{
        const response = await fetcher(url,{method,headers,signal:controller.signal, ...(data ? {body:form ? data : JSON.stringify(data)} : {})});
        const contentType = response.headers.get('content-type') || '';
        if (!contentType.toLowerCase().includes('application/json')) {
            console.error('Package API expected JSON:', url, response.status, contentType);
            throw new Error('Không thể tải dữ liệu. Vui lòng thử lại.');
        }
        let result;
        try {
            result = await response.json();
        } catch (error) {
            console.error('Package API returned invalid JSON:', url, response.status);
            throw new Error('Không thể tải dữ liệu. Vui lòng thử lại.');
        }
        if (!response.ok) throw Object.assign(new Error(result.message || result.msg || 'Không thể tải dữ liệu'), {status: response.status});
        return result;
        }finally{clearTimeout(timeout);}
    }
    function message(text) { const el=document.getElementById('packageMessage'); if(el) el.textContent=text; }
    const validity = months => months == null ? 'Vô thời hạn' : `${months} tháng từ khi kích hoạt`;
    const cover = p => `<img class="package-cover" src="${esc(p.image_url || '/static/images/default-package.svg')}" alt="${esc(p.tengoi)}" loading="lazy" onerror="this.onerror=null;this.src='/static/images/default-package.svg'">`;
    const isGift = item => item.is_gift === true || (item.package_unit_value != null && Number(item.package_unit_value) === 0);
    const benefitLabel = p => p.items?.some(isGift) ? 'Tổng giá trị ưu đãi' : 'Tiết kiệm';
    const packageHtml = (p, saleBadge = '', actions = '') => {
        const gifts = p.items.filter(isGift), giftValue = gifts.reduce((sum, item) => sum + Number(item.regular_unit_price_snapshot) * item.total_sessions, 0);
        return `<article class="package-panel package-card">${cover(p)}<div class="package-card-body">${saleBadge}<span class="package-badge">${Number(p.savings)>0?benefitLabel(p)+' '+price(p.savings):validity(p.validity_months)}</span><h3>${esc(p.tengoi)}</h3><p class="package-description">${esc(p.mota)}</p>
        <ul class="package-service-list">${p.items.map(item => `<li><span>${esc(item.tendv)}</span><strong>${item.total_sessions} buổi${isGift(item) ? ' · Quà tặng 0đ' : ''}</strong><small>Giá lẻ: ${price(item.regular_unit_price_snapshot)}/buổi${isGift(item) ? ' · Miễn phí trong gói' : item.package_unit_value != null ? ` · Giá trong gói: ${price(item.package_unit_value)}/buổi` : ''}</small></li>`).join('')}</ul>
        <p class="package-retail">Giá lẻ ${gifts.length ? 'dịch vụ và quà tặng' : 'tổng'}: ${price(p.regular_total)}</p><p class="package-price">${price(p.giagoi)}</p>
        ${Number(p.savings)>0?`<p class="package-saving">${benefitLabel(p)}: ${price(p.savings)}</p>`:''}
        ${gifts.length ? `<p class="package-benefit-breakdown">Giảm giá dịch vụ: ${price(Math.max(0, Number(p.regular_total) - giftValue - Number(p.giagoi)))} · Giá trị quà tặng: ${price(giftValue)}. Quà tặng không được phân bổ vào số tiền phải trả.</p>` : ''}
        <p class="package-validity">${validity(p.validity_months)}</p>${actions}</div></article>`;
    };
    let pollTimer, pollCount=0;
    async function showPayment(purchase) {
        const panel=document.getElementById('packagePayment');
        if (!panel) return;
        panel.classList.remove('package-hidden');
        const dialog=document.getElementById('packagePaymentDialog');
        if(dialog && !dialog.open) dialog.showModal();
        if (purchase.status==='paid') {
            panel.innerHTML='<h2>Thanh toán thành công</h2><p>Liệu trình của bạn đã được kích hoạt.</p>'+(window.LoyaltyPayment?LoyaltyPayment.summary(purchase):'')+(!isAdmin()?'<a class="btn btn-primary" href="/profile#treatments">Liệu trình của tôi</a>':'');
            clearInterval(pollTimer); document.dispatchEvent(new CustomEvent('package:paid',{detail:purchase})); return;
        }
        if (purchase.status !== 'pending') {
            clearInterval(pollTimer);
            panel.innerHTML=`<h2>${esc(status(purchase.status))}</h2><p>Yêu cầu mua gói này không còn chờ thanh toán.</p>`+(!isAdmin()?'<a class="btn btn-outline" href="/packages">Xem gói dịch vụ</a>':'');
            return;
        }
        const payment=purchase.payment;
        const payable=purchase.payable_amount ?? purchase.amount;
        const zero=Number(payable)===0;
        panel.innerHTML=`<h2>${esc(purchase.tengoi)} · PKG${purchase.id}</h2><p>${esc(status(purchase.status))}</p>`+
            (window.LoyaltyPayment?'<div data-package-loyalty></div>':`<p>${price(payable)}</p>`)+
            (zero ? '<button type="button" class="btn btn-primary" data-pay-points>Thanh toán bằng điểm</button>' :
            payment ? `<button type="button" class="btn btn-primary" data-reveal-qr>Tiếp tục thanh toán VietQR</button><div data-package-qr hidden><img src="${esc(payment.qrCodeUrl)}" alt="Mã VietQR thanh toán gói"><p>${esc(payment.account_name)} · ${esc(payment.account_no)} · ${esc(payment.bank_id)}</p><p>Nội dung chuyển khoản: <strong>${esc(payment.description)}</strong></p><p>Chuyển đúng ${price(payment.amount)}. Liệu trình chỉ kích hoạt khi ngân hàng xác nhận.</p></div>` :
            purchase.payment_method==='vietqr'?'<p>VietQR tạm thời chưa khả dụng. Vui lòng liên hệ cửa hàng.</p>':
            isAdmin()?`<form data-package-cash><label>Số tiền khách đưa<input type="number" min="${esc(payable)}" step="1" value="${esc(payable)}" required></label><p data-cash-change></p><button type="submit" class="btn btn-primary">Xác nhận đã nhận tiền</button></form>`:'<p>Vui lòng đến quầy thanh toán. Nhân viên xác nhận đã nhận tiền để kích hoạt liệu trình.</p>')+
            '<button type="button" class="btn btn-secondary" id="checkPackagePayment">Kiểm tra thanh toán</button>';
        const endpoint=isAdmin()?`/api/admin/package-sales/${purchase.id}/status`:`/api/packages/purchases/${purchase.id}/status`;
        const base=isAdmin()?`/api/admin/packages/purchases/${purchase.id}`:`/api/packages/purchases/${purchase.id}`;
        const reload=async()=>{const result=await api(endpoint);if(!dialog||dialog.open)return showPayment(result.purchase);};
        const reveal=panel.querySelector('[data-reveal-qr]');
        if(reveal) reveal.onclick=()=>{panel.querySelector('[data-package-qr]').hidden=false;reveal.hidden=true;};
        const pointButton=panel.querySelector('[data-pay-points]');
        if(pointButton) pointButton.onclick=async()=>{pointButton.disabled=true;try{await api(base+'/pay-points','POST',{});await reload();}catch(e){message(e.message);pointButton.disabled=false;}};
        const cashForm=panel.querySelector('[data-package-cash]');
        if(cashForm){
            const input=cashForm.querySelector('input');
            input.oninput=()=>cashForm.querySelector('[data-cash-change]').textContent='Tiền thối: '+price(Math.max(0,Number(input.value)-Number(payable)));
            cashForm.onsubmit=async e=>{e.preventDefault();const b=cashForm.querySelector('button');b.disabled=true;try{await api(base+'/confirm-payment','POST',{cash_received:input.value});await reload();}catch(error){message(error.message);b.disabled=false;}};
        }
        document.getElementById('checkPackagePayment').onclick=()=>api(endpoint).then(r=>{
            if (!dialog || dialog.open) return showPayment(r.purchase);
        }).catch(e=>message(e.message));
        clearInterval(pollTimer);pollCount=0;
        pollTimer=setInterval(async()=>{
            if(++pollCount>60){clearInterval(pollTimer);panel.insertAdjacentHTML('beforeend','<p>Đã dừng chờ tự động. Bạn có thể kiểm tra lại thanh toán.</p>');return;}
            try{const r=await api(endpoint);if(dialog && !dialog.open)return;if(r.purchase.status!=='pending')await showPayment(r.purchase);}
            catch(e){clearInterval(pollTimer);message(e.message);}
        },5000);
        if(window.LoyaltyPayment) await LoyaltyPayment.mount(panel.querySelector('[data-package-loyalty]'),base,purchase.makh,reload);
    }
    // Đăng nhập = có access token. Phiên server còn nhưng mất token (hết hạn, xóa storage) → khôi phục từ phiên,
    // tránh vòng lặp: hiện hộp đăng nhập → /auth/login thấy phiên hợp lệ → trả về trang gói mà không mua được.
    async function customerLoggedIn() {
        const auth=window.CustomerAuth;
        let token=auth?auth.getAccessToken():localStorage.getItem('access_token');
        if(!token && auth) token=await auth.restoreAccessToken();
        return !!token;
    }
    // Giống trang đặt lịch: yêu cầu đăng nhập, sau đó quay lại trang gói và tiếp tục mua đúng gói đã chọn.
    function requireLogin(id) {
        const page=document.querySelector('[data-package-page="customer"]');
        const modal=document.getElementById('packageLoginModal');
        if(!modal){location.href='/auth/login';return;}
        const back=new URL(location.href);back.searchParams.set('buy',id);
        modal.querySelector('[data-login-link]').href=`${page.dataset.loginUrl||'/auth/login'}?redirect=${encodeURIComponent(back.pathname+back.search)}`;
        modal.hidden=false;
        modal.querySelector('[data-login-link]').focus();
        const close=()=>{modal.hidden=true;document.removeEventListener('keydown',onKey);};
        const onKey=e=>{if(e.key==='Escape')close();};
        document.addEventListener('keydown',onKey);
        modal.querySelector('[data-login-close]').onclick=close;
        modal.onclick=e=>{if(e.target===modal)close();};
    }
    const buyingPackages=new Set();
    const purchaseMarkerKey=id=>{
        let owner='';try{owner=JSON.parse(atob((window.CustomerAuth?.getAccessToken()||localStorage.getItem('access_token')||'').split('.')[1])).sub;}catch(e){/* Authentication is checked separately. */}
        return `binspa.pending-package-purchase:${owner}:${id}`;
    };
    async function reconcilePurchase(id){
        const key=purchaseMarkerKey(id),raw=sessionStorage.getItem(key);if(!raw)return false;
        const marker=JSON.parse(raw);
        const data=await api('/api/packages/my-purchases');
        const matches=data.purchases.filter(p=>Number(p.magoi)===id&&!marker.before.includes(p.id));
        if(matches.length===1){await showPayment(matches[0]);sessionStorage.removeItem(key);message('Đã tìm thấy đơn mua trước đó. Không tạo thêm đơn.');return true;}
        message(matches.length?'Có nhiều đơn phù hợp. Vui lòng đối chiếu tại Liệu trình của tôi trước khi mua thêm.':'Chưa xác định kết quả mua gói. Bấm Mua gói để kiểm tra lại; hệ thống sẽ không gửi lại yêu cầu mua.');
        return false;
    }
    async function buy(id) {
        if(buyingPackages.has(id))return;
        buyingPackages.add(id);
        let sent=false,key,reconciling=false;
        try {
            if(!(await customerLoggedIn())) return requireLogin(id);
            key=purchaseMarkerKey(id);
            if(sessionStorage.getItem(key)){reconciling=true;await reconcilePurchase(id);return;}
            const before=await api('/api/packages/my-purchases');
            sessionStorage.setItem(key,JSON.stringify({before:before.purchases.map(p=>p.id)}));
            // Khách mua online chỉ thanh toán VietQR (bán tiền mặt do nhân viên tạo tại quầy).
            sent=true;
            const branch=document.getElementById('packageBranch');
            if(branch&&!branch.value){sessionStorage.removeItem(key);sent=false;message('Vui lòng chọn cơ sở mua gói.');branch.focus();return;}
            const result=await api(`/api/packages/${id}/purchase`,'POST',{payment_method:'vietqr',...(branch?{branch_id:Number(branch.value)}:{})});
            await showPayment(result.purchase);
            sessionStorage.removeItem(key);
        } catch(e){
            if(reconciling||sent&&(!e.status||e.status>=500)){
                try{await reconcilePurchase(id);}catch(error){message('Chưa xác minh được đơn mua. Bấm Mua gói để kiểm tra lại trước khi tạo yêu cầu mới.');}
                return;
            }
            if(key)sessionStorage.removeItem(key);
            if(/đăng nhập|token|401/i.test(e.message)) return requireLogin(id);
            message(e.message);
        } finally {buyingPackages.delete(id);}
    }
    // Short listing cards; the existing full renderer remains for detail/admin.
    function packageSummaryHtml(p) {
        const items=p.items||[], sessions=items.reduce((sum,i)=>sum+Number(i.total_sessions||0),0);
        return `<article class="package-panel package-card">${cover(p)}<div class="package-card-body"><h3>${esc(p.tengoi)}</h3><p class="package-description">${esc(p.mota)}</p><p>${items.length} dịch vụ · ${sessions} lượt</p><ul class="package-preview">${items.slice(0,3).map(i=>`<li>${esc(i.tendv)}</li>`).join('')}${items.length>3?`<li>+${items.length-3} dịch vụ khác</li>`:''}</ul><p class="package-price">${price(p.giagoi)}</p>${Number(p.savings)>0?`<p class="package-saving">${benefitLabel(p)} ${price(p.savings)}</p>`:''}<p class="package-validity">${validity(p.validity_months)}</p></div>`;
    }
    let packageCatalogTimer;
    async function loadCustomerPackages() {
        const page=document.querySelector('[data-package-page="customer"]');
        const id=page.dataset.packageId;
        let catalogLoaded=false;
        try {
            const options=await api('/api/packages/payment-options');
            const result=await api(id?`/api/packages/${id}`:'/api/packages');
            const packages=(result.packages || [result.package]).filter(p=>p.active && p.customer_sale_enabled);
            if (id && packages.length) window.CustomerRecommendations?.track('view_package', {magoi: Number(id)});
            const root=document.getElementById('packageList');
            const card=p=>{
                const actions=`<div class="package-card-actions">${!id?`<a class="btn btn-secondary" href="/packages/${p.magoi}">Xem chi tiết</a>`:''}<p class="package-pay-method"><i class="fas fa-qrcode" aria-hidden="true"></i> Thanh toán chuyển khoản VietQR</p>${options.vietqr_available?`<button type="button" class="btn btn-primary" data-buy="${p.magoi}">Mua gói</button>`:'<button type="button" class="btn btn-primary" disabled title="VietQR đang tạm ngưng">Tạm ngưng bán online</button>'}</div>`;
                return id ? packageHtml(p, '', actions) : packageSummaryHtml(p)+actions+'</article>';
            };
            const bindBuy=()=>root.querySelectorAll('[data-buy]').forEach(b=>b.onclick=()=>{b.disabled=true;buy(Number(b.dataset.buy)).finally(()=>b.disabled=false);});
            if(id){
                root.innerHTML=packages.length?packages.map(card).join(''):'Chưa có gói dịch vụ đang bán.';bindBuy();
            }else{
                const search=document.getElementById('packageSearch'),sort=document.getElementById('packageSort');
                let current=1;
                function restore(){const p=new URLSearchParams(location.search);search.value=p.get('search')||'';sort.value=[...sort.options].some(o=>o.value===p.get('sort'))?p.get('sort'):'default';current=Math.max(1,Math.floor(Number(p.get('page'))||1));}
                function sync(){const u=new URL(location.href);for(const [k,v,f] of [['search',search.value.trim(),''],['sort',sort.value,'default'],['page',String(current),'1']]){v===f?u.searchParams.delete(k):u.searchParams.set(k,v);}if(u.href!==location.href)history.pushState(null,'',u.pathname+u.search+u.hash);}
                function render(){
                    const term=search.value.trim().toLocaleLowerCase('vi');
                    const text=value=>window.CustomerLanguage?.t(value||'')||value||'';
                    const rows=packages.filter(p=>!term||[p.tengoi,p.mota,...p.items.map(i=>i.tendv)].flatMap(value=>[value,text(value)]).join(' ').toLocaleLowerCase('vi').includes(term));
                    const locale=window.CustomerLanguage?.get()==='en'?'en':'vi';
                    const comparators={'price-asc':(a,b)=>Number(a.giagoi)-Number(b.giagoi)||a.magoi-b.magoi,'price-desc':(a,b)=>Number(b.giagoi)-Number(a.giagoi)||a.magoi-b.magoi,'name-asc':(a,b)=>text(a.tengoi).localeCompare(text(b.tengoi),locale)||a.magoi-b.magoi,'name-desc':(a,b)=>text(b.tengoi).localeCompare(text(a.tengoi),locale)||a.magoi-b.magoi};
                    if(comparators[sort.value])rows.sort(comparators[sort.value]);
                    const total=rows.length,pages=Math.ceil(total/9);current=Math.min(current,pages||1);
                    root.innerHTML=total?rows.slice((current-1)*9,current*9).map(card).join(''):'<div class="package-empty" role="status">Không tìm thấy gói dịch vụ. Hãy thử xóa bộ lọc.</div>';bindBuy();
                    document.getElementById('packageResultCount').textContent=`Hiển thị ${total?(current-1)*9+1:0}–${Math.min(current*9,total)} / ${total} gói`;
                    const nav=document.getElementById('packagePagination');nav.replaceChildren();
                    if(pages>1){
                        const add=(label,target,disabled,active)=>{const b=document.createElement('button');b.type='button';b.className='btn btn-outline';b.textContent=label;b.disabled=disabled;if(active)b.setAttribute('aria-current','page');b.onclick=()=>{current=target;render();sync();const c=document.getElementById('packageResultCount');c.focus({preventScroll:true});c.scrollIntoView({block:'start',behavior:'instant'});};nav.append(b);};
                        add('Trước',current-1,current===1);let previous=0;
                        for(const p of [...new Set([1,...Array.from({length:5},(_,i)=>current+i-2).filter(n=>n>1&&n<pages),pages])]){if(previous&&p>previous+1)nav.append(document.createTextNode('…'));add(String(p),p,false,p===current);previous=p;}
                        add('Sau',current+1,current===pages);
                    }
                }
                const update=()=>{current=1;render();sync();};
                search.oninput=()=>{clearTimeout(packageCatalogTimer);packageCatalogTimer=setTimeout(update,300);};sort.onchange=update;
                window.addEventListener('spa:languagechange',render);
                document.getElementById('packageClear').onclick=()=>{clearTimeout(packageCatalogTimer);search.value='';sort.value='default';update();};
                window.addEventListener('popstate',()=>{clearTimeout(packageCatalogTimer);restore();render();});restore();render();
            }
            catalogLoaded=true;
            if(id&&sessionStorage.getItem(purchaseMarkerKey(Number(id))))await reconcilePurchase(Number(id));
            // Vừa đăng nhập xong từ hộp "Vui lòng đăng nhập": tiếp tục mua gói đã chọn.
            const resume=Number(new URLSearchParams(location.search).get('buy'));
            if(resume>0 && packages.some(p=>p.magoi===resume) && await customerLoggedIn()){
                const resumedUrl=new URL(location.href);resumedUrl.searchParams.delete('buy');
                history.replaceState(null,'',resumedUrl.pathname+resumedUrl.search+resumedUrl.hash);
                await buy(resume);
            }
            const pending=new URLSearchParams(location.search).get('purchase');
            if(pending) await showPayment((await api(`/api/packages/purchases/${Number(pending)}`)).purchase);
        } catch(e){message(e.message);if(!catalogLoaded){const root=document.getElementById('packageList');root.innerHTML='<div class="package-empty" role="alert">Chưa tải được gói dịch vụ. <button type="button" class="btn btn-outline" data-retry-packages>Thử lại</button></div>';root.querySelector('[data-retry-packages]').onclick=()=>{message('');loadCustomerPackages();};}}
    }


    function bindPurchaseCancellation(root, refresh) {
        root.querySelectorAll('[data-cancel-purchase]').forEach(button => button.onclick = () => {
            if (document.getElementById('packageCancelDialog')) return;
            const id = Number(button.dataset.cancelPurchase);
            const dialog = document.createElement('dialog');
            dialog.id = 'packageCancelDialog';
            dialog.className = 'package-dialog package-cancel-dialog';
            dialog.setAttribute('aria-labelledby', 'packageCancelTitle');
            dialog.innerHTML = `<h3 id="packageCancelTitle">Hủy mua gói?</h3><p>${esc(button.dataset.purchaseName)}</p><p>Điểm và voucher đang giữ sẽ được trả lại theo trạng thái còn hiệu lực.</p><p>Chỉ hủy khi bạn chưa chuyển khoản. Nếu đã chuyển khoản, vui lòng liên hệ spa để đối soát.</p><p data-cancel-error role="alert"></p><div class="package-cancel-actions"><button type="button" class="btn btn-outline" data-keep>Giữ lại</button><button type="button" class="btn package-cancel-danger" data-confirm-cancel>Hủy mua gói</button></div>`;
            document.body.append(dialog);
            const confirm = dialog.querySelector('[data-confirm-cancel]');
            const keep = dialog.querySelector('[data-keep]');
            let pending = false;
            button.disabled = true;
            dialog.addEventListener('cancel', event => { if (pending) event.preventDefault(); });
            dialog.addEventListener('close', () => { dialog.remove(); button.disabled = false; if (button.isConnected) button.focus(); });
            keep.onclick = () => dialog.close();
            confirm.onclick = async () => {
                if (pending) return;
                pending = true; confirm.disabled = true; keep.disabled = true;
                dialog.querySelector('[data-cancel-error]').textContent = '';
                try {
                    await api(`/api/packages/purchases/${id}/cancel`, 'POST');
                    await refresh();
                    const notice = document.getElementById('packagePurchaseStatus');
                    if (notice) notice.textContent = 'Đã hủy yêu cầu mua gói.';
                    dialog.close();
                } catch (error) {
                    dialog.querySelector('[data-cancel-error]').textContent = error.message;
                    // A payment may have completed while the confirmation was open.
                    if (error.status === 400) await refresh();
                } finally { pending = false; confirm.disabled = false; keep.disabled = false; }
            };
            dialog.showModal();
            keep.focus();
        });
    }
    let treatmentLoadVersion = 0;
    async function loadCustomerTreatments(list, view) {
        const version = ++treatmentLoadVersion;
        const purchases = document.getElementById('myPackagePurchases');
        const current = () => version === treatmentLoadVersion && list.isConnected;
        async function loadPurchases() {
            if (!purchases || !current()) return;
            purchases.hidden = false;
            purchases.setAttribute('aria-busy', 'true');
            purchases.innerHTML = view.loading('Đang kiểm tra gói chờ thanh toán…');
            try {
                const result = await api('/api/packages/my-purchases');
                if (!current()) return;
                purchases.innerHTML = view.purchases(result.purchases);
                purchases.hidden = !purchases.innerHTML;
                bindPurchaseCancellation(purchases, loadPurchases);
            } catch (error) {
                if (!current()) return;
                purchases.innerHTML = view.error('Chưa tải được gói chờ thanh toán. ' + error.message, 'purchases');
                purchases.querySelector('[data-retry-purchases]').onclick = loadPurchases;
            } finally { if (current()) purchases.setAttribute('aria-busy', 'false'); }
        }
        async function loadList() {
            list.setAttribute('aria-busy', 'true');
            list.innerHTML = view.loading();
            try {
                const result = await api('/api/packages/my-treatments');
                if (!current()) return;
                list.innerHTML = result.treatments.length ? result.treatments.map(view.card).join('') : view.empty();
                list.querySelectorAll('[data-treatment-detail]').forEach(button => button.onclick = () => {
                    const id = Number(button.dataset.treatmentDetail);
                    const dialog = document.createElement('dialog');
                    dialog.className = 'customer-treatment-dialog';
                    dialog.setAttribute('aria-labelledby', 'treatment-dialog-title');
                    dialog.innerHTML = `<header class="customer-treatment-dialog-heading"><h2 id="treatment-dialog-title">Chi tiết liệu trình</h2><button type="button" class="btn btn-outline" data-close-detail aria-label="Đóng chi tiết liệu trình">Đóng</button></header><div data-treatment-content></div>`;
                    document.body.append(dialog);
                    const content = dialog.querySelector('[data-treatment-content]');
                    let loading = false;
                    async function loadDetail() {
                        if (loading) return;
                        loading = true;
                        content.setAttribute('aria-busy', 'true');
                        content.innerHTML = view.loading('Đang tải chi tiết liệu trình…');
                        try {
                            const detail = await api('/api/packages/my-treatments/' + id);
                            if (dialog.isConnected && current()) content.innerHTML = view.detail(detail.treatment);
                        } catch (error) {
                            if (dialog.isConnected) {
                                content.innerHTML = view.error('Chưa tải được chi tiết liệu trình. ' + error.message) + '<button type="button" class="btn btn-outline" data-retry-detail>Thử lại</button>';
                                content.querySelector('[data-retry-detail]').onclick = loadDetail;
                            }
                        } finally { loading = false; content.setAttribute('aria-busy', 'false'); }
                    }
                    dialog.querySelector('[data-close-detail]').onclick = () => dialog.close();
                    dialog.addEventListener('close', () => { dialog.remove(); if (button.isConnected) button.focus({preventScroll:true}); });
                    dialog.showModal();
                    void loadDetail();
                });
            } catch (error) {
                if (!current()) return;
                list.innerHTML = view.error(error.message, 'treatments');
                list.querySelector('[data-retry-treatments]').onclick = loadTreatments;
            } finally { if (current()) list.setAttribute('aria-busy', 'false'); }
        }
        // A pending-purchase failure must not erase usable treatment cards.
        await Promise.all([loadList(), loadPurchases()]);
    }
    async function loadTreatments() {
        const list=document.getElementById('myTreatments'); if(!list)return;
        return loadCustomerTreatments(list, window.CustomerTreatments);
    }



    document.addEventListener('DOMContentLoaded',()=>{
        if(document.querySelector('[data-package-page="customer"]'))loadCustomerPackages();
        const close=document.getElementById('closePackagePayment');if(close){
            const dialog=document.getElementById('packagePaymentDialog');
            close.onclick=()=>dialog.close();
            dialog.addEventListener('close',()=>{if(!dialog.open)clearInterval(pollTimer);});
        }
    });
    window.PackageCare={api,showPayment,packageHtml,esc,price,status,validity,loadTreatments};
})();
