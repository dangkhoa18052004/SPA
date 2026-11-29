// Run against tests/skin_analysis_preview.py; providers and photos are synthetic.
async page => {
    const base = new URL(page.url()).origin, errors = [], failed = [];
    const assert = (ok, message) => { if (!ok) throw new Error(message); };
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => {
        if (m.type() === 'error' && m.location().url.startsWith(base) && !m.text().includes('401')) errors.push(m.text());
    });
    page.on('response', r => {
        if (r.url().startsWith(base) && r.status() >= 400 && !r.url().includes('/api/auth/restore-session')) failed.push(`${r.status()} ${r.url()}`);
    });
    await page.goto(`${base}/__preview/session?customer=1`);
    await page.evaluate(() => localStorage.clear());
    await page.evaluate(() => window.CustomerAuth.restoreAccessToken(true));
    await page.request.get(`${base}/__preview/mode?ai=c3&gemini=ok`);
    const uploaded = await page.evaluate(async () => {
        const canvas = document.createElement('canvas');
        canvas.width = 600; canvas.height = 720;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = '#e8ede5'; ctx.fillRect(0, 0, 600, 720);
        ctx.fillStyle = '#c7a087'; ctx.beginPath(); ctx.ellipse(300, 360, 200, 285, 0, 0, 7); ctx.fill();
        const image = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg'));
        const data = new FormData();
        data.append('image', image, 'synthetic-face.jpg');
        data.append('consent', document.getElementById('skinConsent').value);
        return (await window.CustomerAuth.fetch('/api/me/skin-analyses', { method: 'POST', body: data })).json();
    });
    assert(uploaded.success, 'Synthetic C3 scan saved');
    const result = uploaded.data;
    assert(result.type_counts.atrophic_scar === 7 && result.type_counts.hypertrophic_scar === 2 && result.type_counts.closed_comedo === 3, 'Nine scars and three comedones');
    for (const width of [1440, 390, 320]) {
        await page.setViewportSize({ width, height: 960 });
        await page.goto(`${base}/skin-analysis?analysis=${result.id}`);
        await page.locator('.rec-title').nth(2).waitFor();
        const titles = await page.locator('.rec-title').allTextContents();
        assert(titles[0].includes('sẹo lõm') && titles[1].includes('sẹo lồi') && titles[2].includes('mụn'), `Scar services first ${width}: ${titles}`);
        const text = await page.locator('body').innerText();
        assert(!text.includes('Kết quả từ mô hình AI bản nghiên cứu'), 'Research sentence removed');
        assert(!text.includes('Kết quả phân tích mang tính chất tham khảo'), 'Footer sentence removed');
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `No overflow ${width}`);
        await page.locator('#skinRecs').screenshot({ path: `.playwright-cli/skin-priority-recommendations-${width}.png` });
        await page.locator('#btnViewAllPoints').click();
        await page.locator('[data-select-point]').nth(11).waitFor();
        assert(await page.locator('#points-title').innerText() === 'Tất cả vùng nhận diện', 'Details cover all eight model classes');
        assert(await page.locator('#skinResultNotice').isHidden(), 'No redundant C3 notice');
        await page.locator('#skinResultCard').screenshot({ path: `.playwright-cli/skin-priority-detail-${width}.png` });
    }
    assert(!errors.length, JSON.stringify(errors));
    assert(!failed.length, JSON.stringify(failed));
    return { scars: 9, acne: 3, recommendedScarServices: 2, recommendedAcneServices: 1,
        widths: [1440, 390, 320], removedBothSentences: true, errors, failed };
}
