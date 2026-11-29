const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
function harness() {
    const nodes = new Map(), timers = new Map(); let serial = 0, stops = 0, requests = 0;
    const element = () => ({dataset: {}, hidden: false, disabled: false, textContent: '', classList: {add() {}, remove() {}, toggle() {}}, setAttribute() {}});
    const video = Object.assign(element(), {readyState: 4, videoWidth: 1280, videoHeight: 960, paused: true,
        async play() { this.paused = false; }, pause() { this.paused = true; }});
    nodes.set('skinVideo', video); nodes.set('cameraStage', {clientWidth: 400, clientHeight: 480});
    const track = {stop() { stops++; }, addEventListener(name, fn) { this[name] = fn; }};
    const stream = {getTracks: () => [track], getVideoTracks: () => [track]};
    let blobCallback;
    const context = {
        performance: {now: () => 100}, isSecureContext: true,
        navigator: {mediaDevices: {getUserMedia: async () => { requests++; return stream; }}},
        setTimeout(fn) { timers.set(++serial, fn); return serial; }, clearTimeout(id) { timers.delete(id); },
        Worker: class { postMessage() {} terminate() {} },
        document: {body: element(), getElementById(id) { if (!nodes.has(id)) nodes.set(id, element()); return nodes.get(id); }, querySelectorAll: () => [],
            createElement: () => ({width: 0, height: 0, getContext: () => ({drawImage() {}}), toBlob: fn => { blobCallback = fn; }})},
    };
    context.window = context;
    vm.runInNewContext(fs.readFileSync('app/static/js/customers/skin-capture-quality.js', 'utf8'), context);
    vm.runInNewContext(fs.readFileSync('app/static/js/customers/skin-camera.js', 'utf8'), context);
    const photos = []; const cam = new context.SkinCamera({onPhoto: async blob => { photos.push(blob); return photos.length < 3; }, canCapture: () => photos.length < 3});
    return {cam, context, nodes, video, stream, track, photos, timers, blob: value => blobCallback(value), stops: () => stops, requests: () => requests, Q: context.SkinCaptureQuality};
}
test('camera stays closed until user starts; duplicate opening requests are coalesced', async () => {
    const h = harness(); assert.equal(h.requests(), 0); assert.equal(h.cam.shutter.disabled, true);
    await Promise.all([h.cam.start(), h.cam.start()]); assert.equal(h.requests(), 1); assert.equal(h.cam.state, 'ready');
    h.cam.stop(); assert.equal(h.stops(), 1); assert.equal(h.video.srcObject, null); assert.equal(h.cam.shutter.disabled, true);
});
test('insecure context, unsupported camera and named failures never permit capture', async () => {
    for (const name of ['InsecureContext', 'Unsupported', 'NotAllowedError', 'NotFoundError', 'NotReadableError', 'OverconstrainedError', 'VideoError']) {
        const h = harness();
        if (name === 'InsecureContext') h.context.isSecureContext = false;
        else if (name === 'Unsupported') h.context.navigator.mediaDevices = undefined;
        else if (name === 'VideoError') h.video.play = async () => { throw {name}; };
        else h.context.navigator.mediaDevices.getUserMedia = async () => { throw {name}; };
        await h.cam.start(); assert.equal(h.cam.state, 'error', name); assert.equal(h.cam.shutter.disabled, true);
        assert.equal(await h.cam.capture(), false);
        assert.ok(h.cam.message.textContent.length > 20);
    }
});
test('late permission response after leaving camera is stopped and cannot reopen video', async () => {
    const h = harness(); let resolve;
    h.context.navigator.mediaDevices.getUserMedia = () => new Promise(r => { resolve = r; });
    const opening = h.cam.start(); h.cam.stop(); resolve(h.stream); await opening;
    assert.equal(h.stops(), 1); assert.equal(h.cam.state, 'idle'); assert.equal(h.video.srcObject, null);
});
test('stream ended or muted clears timers, video, ready state and capture', async () => {
    for (const event of ['ended', 'mute']) {
        const h = harness(); await h.cam.start(); h.track[event]();
        assert.equal(h.cam.state, 'error'); assert.equal(h.cam.shutter.disabled, true);
    }
});
test('video with no decoded dimensions never becomes ready', async () => {
    const h = harness(); h.video.videoWidth = 0;
    const opening = h.cam.start(); await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
    assert.equal(h.cam.state, 'initializing'); assert.equal(h.cam.shutter.disabled, true);
    assert.equal(await h.cam.capture(), false); h.cam.stop();
    for (const callback of [...h.timers.values()]) callback();
    await opening; assert.equal(h.cam.state, 'idle');
});
test('manual capture waits for blob, rejects duplicates and stops after three photos', async () => {
    const h = harness(); await h.cam.start();
    let capture = h.cam.capture(); assert.equal(h.cam.state, 'saving');
    assert.equal(await h.cam.capture(), false);
    h.blob(null); assert.equal(await capture, false); assert.equal(h.photos.length, 0);
    for (let i = 0; i < 3; i++) {
        capture = h.cam.capture(); assert.equal(h.photos.length, i);
        h.blob({index: i}); assert.equal(await capture, true); assert.equal(h.photos[i].index, i);
    }
    assert.equal(h.cam.state, 'complete'); assert.equal(h.cam.shutter.disabled, true); assert.equal(h.stops(), 1);
});
test('idle monitoring can never capture or load a recognition worker', async () => {
    const h = harness(); let workers = 0; h.context.Worker = class { constructor() { workers++; } };
    await h.cam.start();
    for (let i = 0; i < 12; i++) {
        const callback = h.timers.get(h.cam.monitor); callback();
    }
    assert.equal(h.photos.length, 0); assert.equal(workers, 0); assert.equal(h.cam.state, 'ready');
    assert.equal(h.cam.beginCountdown, undefined); assert.equal(h.cam.toggleAuto, undefined);
});
test('leaving camera discards a late blob without replacing any existing image', async () => {
    const h = harness(); await h.cam.start(); const capture = h.cam.capture(); h.cam.stop(); h.blob({});
    assert.equal(await capture, false); assert.equal(h.photos.length, 0);
});
test('single-photo replacement can complete without forcing a three-angle sequence', async () => {
    const h = harness(); let complete = 0;
    h.cam.onPhoto = async blob => { h.photos.push(blob); return false; };
    h.cam.onComplete = () => complete++;
    await h.cam.start(); const capture = h.cam.capture(); h.blob({});
    assert.equal(await capture, true); assert.equal(h.photos.length, 1); assert.equal(complete, 1);
    assert.equal(h.cam.state, 'complete');
});
test('capacity blocks further images even if the shutter is called directly', async () => {
    const h = harness(); await h.cam.start(); h.cam.canCapture = () => false;
    assert.equal(await h.cam.capture(), false); assert.equal(h.photos.length, 0);
});
test('cover crop agrees with 5:6 viewfinder without mirroring saved coordinates', () => {
    const {Q} = harness(); const c = Q.coverCrop(1280, 960, 5/6);
    assert.equal(c.x, 240); assert.equal(c.width, 800); assert.equal(c.y, 0); assert.equal(c.height, 960);
});
test('landmarks, not skin colour, determine exactly one face and subject-relative yaw', () => {
    const {Q} = harness(); assert.equal(Q.pose([]).ok, false); assert.equal(Q.pose([[], []]).ok, false);
    const points = Array.from({length: 478}, () => ({x: .5, y: .5}));
    points[0] = {x: .25, y: .2}; points[2] = {x: .75, y: .8};
    points[33] = {x: .38, y: .4}; points[263] = {x: .62, y: .4}; points[1] = {x: .5, y: .52};
    const q = {luma: 130, dark: 0, bright: 0, sharpness: 100, motion: 0};
    for (const [i, x] of [[0, .5], [1, .58], [2, .42]]) {
        points[1].x = x; const face = Q.pose([points]); assert.equal(face.ok, true);
        assert.equal(Q.evaluate(face, q, Q.angles[i], face.box).canCapture, true);
        assert.equal(Q.evaluate(face, q, Q.angles[(i+1)%3], face.box).canCapture, false);
        for (const bad of [{luma: 20}, {bright: .4}, {sharpness: 1}, {motion: 30}]) {
            assert.equal(Q.evaluate(face, {...q, ...bad}, Q.angles[i], face.box).canCapture, false);
        }
    }
});
test('uniform skin-coloured or bright pixels are never proof of a face or a sharp image', () => {
    const {Q} = harness(); const data = new Uint8ClampedArray(96*96*4).fill(160);
    const q = Q.pixels({data, width: 96, height: 96}); assert.equal(q.sharpness, 0);
    assert.equal(Q.evaluate(Q.pose([]), q, Q.angles[0]).canCapture, false);
});
