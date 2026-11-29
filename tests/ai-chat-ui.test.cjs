const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync('app/static/js/ai_chat.js', 'utf8').replace("document.addEventListener('DOMContentLoaded'", "window.testPost=post;window.testFormat=format;window.testStore=store;window.testScope=setScope;document.addEventListener('DOMContentLoaded'");
const storage = () => { const values = new Map(); return {getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key)}; };
function setup(fetch, persistent = storage(), session = storage()) {
    const state = {calls: [], cleared: 0};
    const context = {window: {}, crypto: require('node:crypto').webcrypto, sessionStorage: session, localStorage: persistent,
        document: {addEventListener: () => {}}, Intl, AbortController,
        setTimeout: () => 1, clearTimeout: () => state.cleared++,
        fetch: async (...args) => { state.calls.push(args); return fetch(...args); }};
    vm.runInNewContext(code, context);
    return {...state, state, post: context.window.testPost, format: context.window.testFormat,
        store: context.window.testStore, setScope: context.window.testScope};
}

test('conversation survives a new browser session and remains isolated between accounts without jobs', () => {
    const persistent = storage(), a = {conversation_scope:'customer-a',conversation_kind:'customer',chat_jobs:false};
    const first = setup(null,persistent); first.setScope(a);
    first.store.save([{role:'user',text:'Chọn gói massage',draft:{draft_id:'owned'}}]);
    const reopened = setup(null,persistent); reopened.setScope(a);
    assert.equal(reopened.store.load()[0].text,'Chọn gói massage');
    reopened.setScope({...a,conversation_scope:'customer-b'}); assert.equal(reopened.store.load().length,0);
    reopened.setScope({conversation_scope:'visitor',conversation_kind:'anonymous'}); assert.equal(reopened.store.load().length,0);
    reopened.setScope(a); assert.equal(reopened.store.load()[0].draft.draft_id,'owned');
});

test('anonymous history survives an expired session cookie without mixing with customer history', () => {
    const persistent = storage(), first = setup(null,persistent);
    first.setScope({conversation_scope:'old-cookie',conversation_kind:'anonymous'});
    first.store.save([{role:'model',text:'Dịch vụ massage'}]);
    const reopened=setup(null,persistent);reopened.setScope({conversation_scope:'new-cookie',conversation_kind:'anonymous'});
    assert.equal(reopened.store.load()[0].text,'Dịch vụ massage');
});

test('scoped session history migrates, new chat keeps old thread, and selection survives reopening', () => {
    const session=storage(),persistent=storage();session.setItem('binspa.ai.history.owner',JSON.stringify([{role:'user',text:'Tin cũ'}]));
    const first=setup(null,persistent,session);first.setScope({conversation_scope:'owner',conversation_kind:'customer'});
    assert.equal(first.store.load()[0].text,'Tin cũ');
    const oldId=first.store.current().id;
    first.store.create();
    assert.equal(first.store.load().length,0);
    first.store.save([{role:'user',text:'Tin mới'}]);
    assert.equal(first.store.list().length,2);
    assert.equal(first.store.select(oldId)[0].text,'Tin cũ');
    const reopened=setup(null,persistent);reopened.setScope({conversation_scope:'owner',conversation_kind:'customer'});
    assert.equal(reopened.store.load()[0].text,'Tin cũ');
    assert.equal(reopened.store.list().length,2);
});

test('creating empty chats does not duplicate history and draft updates stay in their original conversation', () => {
    const s=setup();s.store.load();s.store.create();s.store.create();
    assert.equal(s.store.list().length,0);
    s.store.save([{role:'user',text:'Đặt massage'},{role:'model',text:'Bản nháp',draft:{draft_id:'draft-a'}}]);
    const original=s.store.current().id;s.store.create();s.store.save([{role:'user',text:'Mua gói'}]);
    const active=s.store.current().id;
    s.store.updateDraft(original,'draft-a',{confirmed_appointment_id:23});
    assert.equal(s.store.current().id,active);assert.equal(s.store.load()[0].text,'Mua gói');
    assert.equal(s.store.select(original)[1].draft.confirmed_appointment_id,23);
    assert.equal(s.store.select('missing'),null);
});

test('previous persistent single-conversation format migrates with draft state intact', () => {
    const persistent=storage();persistent.setItem('binspa.ai.history.owner',JSON.stringify([
        {role:'user',text:'Lịch sử trước đây'},
        {role:'model',text:'Đã xác nhận',draft:{draft_id:'old',confirmed_appointment_id:11}}
    ]));
    const s=setup(null,persistent);s.setScope({conversation_kind:'customer',conversation_scope:'owner'});
    assert.equal(s.store.load().length,2);const id=s.store.current().id;
    s.store.create();s.store.save([{role:'user',text:'Hộp thoại mới'}]);
    assert.equal(s.store.select(id)[1].draft.confirmed_appointment_id,11);
    assert.equal(s.store.list().length,2);
});

test('two open tabs keep their selected conversation when another tab starts a new chat', () => {
    const persistent=storage(), a=setup(null,persistent);
    a.store.save([{role:'user',text:'Cuộc A'}]);const idA=a.store.current().id;
    const b=setup(null,persistent);b.store.load();b.store.create();
    b.store.save([{role:'user',text:'Cuộc B'}]);const idB=b.store.current().id;
    a.store.save([...a.store.load(),{role:'model',text:'Trả lời A'}]);
    assert.equal(a.store.current().id,idA);assert.equal(b.store.current().id,idB);
    b.store.save([...b.store.load(),{role:'model',text:'Trả lời B'}]);
    assert.equal(a.store.load()[1].text,'Trả lời A');assert.equal(b.store.load()[1].text,'Trả lời B');
    assert.equal(a.store.list().length,2);
});

test('history is bounded and invalid or blocked browser storage does not break chat', () => {
    const persistent=storage(),first=setup(null,persistent);
    first.store.save(Array.from({length:250},(_,i)=>({role:'user',text:String(i)})));
    assert.equal(first.store.load().length,200);assert.equal(first.store.load()[0].text,'50');
    persistent.setItem('binspa.ai.history.anonymous','{invalid');assert.equal(first.store.load().length,0);
    const blocked={getItem(){throw Error('blocked');},setItem(){throw Error('blocked');}};
    const fallback=setup(null,blocked);fallback.store.save([{role:'model',text:'Fallback'}]);
    assert.equal(fallback.store.load()[0].text,'Fallback');
    assert.equal(setup(null,blocked,blocked).store.load().length,0);
});

test('service, package and booking advice links are clickable internal destinations', () => {
    const {format} = setup();
    for (const path of ['/services/12','/packages/3','/appointments/create?service=12','/profile#loyalty','/#contact']) {
        assert.ok(format(`[Xem](${path})`).includes(`<a href="${path}">Xem</a>`));
    }
});

test('escaped Markdown and spaced URLs render the service name and booking action, not raw paths', () => {
    const {format} = setup();
    const message = 'Bin Spa hiện đang có dịch vụ giảm giá sau:\\\n' +
        '• **[Bấm Huyệt Toàn Thân Giúp Cân Bằng Năng Lượng]\\( /services/32)** (90 phút): Giá ưu đãi còn **810.000 đ**.\\\n\\\n' +
        'Bạn có muốn [Đặt lịch]\\( /appointments/create?service=32) không?';
    const html = format(message);
    assert.ok(html.includes('<strong><a href="/services/32">Bấm Huyệt Toàn Thân Giúp Cân Bằng Năng Lượng</a></strong>'),html);
    assert.ok(html.includes('<a href="/appointments/create?service=32">Đặt lịch</a>'),html);
    assert.ok(html.includes('<strong>810.000 đ</strong>'),html);
    assert.ok(!html.includes('\\'),html);
    for(const text of ['[Xem]( /services/32 )',String.raw`\[Xem\]\( /services/32 \)`,String.raw`\*\*[Xem]\( /services/32)\*\*`]) {
        assert.ok(format(text).includes('<a href="/services/32">Xem</a>'),text);
    }
});

test('booking placeholders in new or saved replies become usable links without guessing a service ID', () => {
    const {format} = setup();
    for (const text of ['__booking_url_2__','_booking_url_2_',String.raw`\_\_booking\_url\_2\_\_`,'[Đặt lịch](__booking_url_999__)']) {
        const html = format(text);
        assert.ok(html.includes('<a href="/appointments/create">Đặt lịch</a>'),html);
        assert.ok(!html.includes('booking_url'),html);
        assert.ok(!html.includes('?service='),html);
    }
    assert.ok(format('**Chăm sóc da mặt** (__booking_url_2__) – 250.000đ').includes('<strong>Chăm sóc da mặt</strong>'));
});

test('model link formatting never creates scripts, external redirects or arbitrary endpoint links', () => {
    const {format} = setup();
    for (const path of ['javascript:alert(1)','https://evil.example','//evil.example','/api/admin/users','/auth/login?redirect=https%3A%2F%2Fevil.example']) {
        assert.ok(!format(`[Bấm](${path})`).includes('<a '));
        assert.ok(!format(`[Bấm]\\( ${path} )`).includes('<a '));
    }
    const formatted = format('[<img src=x onerror="x">](/services/1)');
    assert.ok(!formatted.includes('<img')); assert.ok(formatted.includes('&lt;img'));
});
test('network failure is explained in Vietnamese and confirmation is never automatically resent', async () => {
    const s = setup(() => { throw new TypeError('Failed to fetch'); });
    await assert.rejects(s.post('/api/ai/booking/confirm', {draft_id:'same-draft'}, true), e => e.status === 0 && e.message.includes('Mất kết nối') && !e.message.includes('Failed to fetch'));
    assert.equal(s.state.calls.length, 1);
    assert.equal(s.state.cleared, 1);
});
test('timeout releases the request and offers the ordinary booking page', async () => {
    const s = setup(() => { const e = new Error(); e.name='AbortError'; throw e; });
    await assert.rejects(s.post('/api/ai/chat', {}), /phản hồi quá lâu/);
    assert.equal(s.state.cleared, 1);
});
test('server errors preserve their message and HTTP status', async () => {
    const s = setup(() => ({ok:false,status:504,json:async()=>({success:false,msg:'Trợ lý đang phản hồi chậm'})}));
    await assert.rejects(s.post('/api/ai/chat', {}), e => e.status===504 && e.message==='Trợ lý đang phản hồi chậm');
});
test('HTML or malformed JSON does not become an empty successful reply', async () => {
    const s = setup(() => ({ok:true,status:200,json:async()=>{throw new SyntaxError('Unexpected token <')}}));
    await assert.rejects(s.post('/api/ai/chat', {}), /phản hồi chưa hợp lệ/);
    assert.equal(s.state.cleared, 1);
});
test('enqueue survives navigation with keepalive and polling uses a read-only GET', async () => {
    const s = setup(() => ({ok:true,status:202,json:async()=>({status:'PENDING'})}));
    await s.post('/api/ai/chat/jobs', {request_id:'stable-id',message:'test'});
    assert.equal(s.state.calls[0][1].keepalive, true);
    await s.post('/api/ai/chat/jobs/stable-id', undefined, true, 'GET');
    assert.equal(s.state.calls[1][1].method, 'GET');
    assert.equal(s.state.calls[1][1].body, undefined);
});
