const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
function setup(response) {
    const calls = [], values = new Map([['access_token', 'test-token']]);
    const context = {
        window: {fetch: async (path, options) => {
            calls.push({path, options});
            return path === '/api/auth/restore-session'
                ? new Response(JSON.stringify({success:true,access_token:'restored'})) : response.clone();
        }}, Headers, URL, console,
        localStorage: {getItem:k=>values.get(k), setItem:(k,v)=>values.set(k,v), removeItem:k=>values.delete(k)}
    };
    vm.runInNewContext(fs.readFileSync('app/static/js/customers/auth-session.js', 'utf8'), context);
    return {auth:context.window.CustomerAuth,calls,values};
}
test('validation 422 never restores the session or replays a POST', async () => {
    const s = setup(new Response(JSON.stringify({success:false,message:'Invalid data'}), {status:422}));
    const response = await s.auth.fetch('/api/test', {method:'POST'});
    assert.equal(response.status,422);
    assert.equal(s.calls.length,1);
    assert.equal(s.values.get('access_token'),'test-token');
});

test('logout blocks a late restore and survives a reload until explicit login', async () => {
    const values = new Map(); let resolve;
    const window = {fetch: () => new Promise(r => resolve = r)};
    const context = {window, Headers, URL, console,
        localStorage: {getItem:k=>values.get(k), setItem:(k,v)=>values.set(k,v), removeItem:k=>values.delete(k)}};
    const source = fs.readFileSync('app/static/js/customers/auth-session.js', 'utf8');
    vm.runInNewContext(source, context);
    const pending = window.CustomerAuth.restoreAccessToken();
    values.set('customer_logged_out', '1');
    window.CustomerAuth.clearLocalSession();
    resolve(new Response(JSON.stringify({success:true, access_token:'late'})));
    assert.equal(await pending, null);
    assert.equal(values.has('access_token'), false);
    vm.runInNewContext(source, context);
    assert.equal(await window.CustomerAuth.restoreAccessToken(true), null);
    window.CustomerAuth.storeLogin({access_token:'new'});
    assert.equal(await window.CustomerAuth.restoreAccessToken(), 'new');
});
test('malformed JWT restores and retries only once, including a failed retry', async () => {
    const s = setup(new Response(JSON.stringify({msg:'Not enough segments'}), {status:422}));
    await s.auth.fetch('/api/test');
    assert.deepEqual(s.calls.map(c=>c.path), ['/api/test','/api/auth/restore-session','/api/test']);
});
test('401 restores at most once; arbitrary msg 422 does not trigger authentication', async () => {
    const s = setup(new Response(JSON.stringify({msg:'Expired'}), {status:401}));
    await s.auth.fetch('/api/test');
    assert.equal(s.calls.length,3);
    assert.equal(await s.auth.isAuthFailure(new Response(JSON.stringify({msg:'Invalid appointment'}), {status:422})),false);
});
test('wrong current password stays a form error and does not replay the mutation', async () => {
    const s = setup(new Response(JSON.stringify({success:false,message:'Wrong current password'}), {status:401}));
    await s.auth.fetch('/api/profile/change-password', {method:'PUT'});
    assert.equal(s.calls.length,1);
    assert.equal(s.values.get('access_token'),'test-token');
});

test('a revoked or disabled session uses the explicit expiry code', async () => {
    const s = setup(new Response(JSON.stringify({success:false,code:'session_expired',message:'Session revoked'}), {status:403}));
    await s.auth.fetch('/api/test');
    assert.equal(s.calls.length,3);
    assert.equal(await s.auth.isAuthFailure(new Response(JSON.stringify({success:false,message:'Forbidden'}), {status:403})),false);
});
test('a guest page asks the server for a session once; a forced restore still asks', async () => {
    const calls = [], values = new Map();
    const context = {window: {fetch: async path => { calls.push(path); return new Response(JSON.stringify({success:path !== '/api/auth/restore-session'}), {status:path === '/api/auth/restore-session' ? 401 : 200}); }},
        Headers, URL, console, localStorage: {getItem:k=>values.get(k), setItem:(k,v)=>values.set(k,v), removeItem:k=>values.delete(k)}};
    vm.runInNewContext(fs.readFileSync('app/static/js/customers/auth-session.js', 'utf8'), context);
    const auth = context.window.CustomerAuth;
    assert.equal(await auth.restoreAccessToken(), null);
    assert.equal(await auth.restoreAccessToken(), null);
    await auth.fetch('/api/public');
    assert.deepEqual(calls, ['/api/auth/restore-session', '/api/public']);
    assert.equal(await auth.restoreAccessToken(true), null);
    assert.equal(calls.filter(p => p === '/api/auth/restore-session').length, 2);
});
