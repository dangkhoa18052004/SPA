// Confirmed labels and tentative broad groups remain distinct; scores stay internal.
(function (root) {
    const TOP_POINTS = 5, PAGE_SIZE = 20;
    // melasma / atrophic_scar / hypertrophic_scar come from the 8-class C3 engine.
    const TYPE_LABELS = {closed_comedo: 'Mụn đầu trắng', open_comedo: 'Mụn đầu đen', papule: 'Mụn sẩn viêm', pustule: 'Mụn mủ', nodule: 'Mụn bọc',
        melasma: 'Nám', atrophic_scar: 'Sẹo lõm', hypertrophic_scar: 'Sẹo lồi'};
    const TYPE_GROUPS = {closed_comedo: 'non_inflammatory', open_comedo: 'non_inflammatory', papule: 'inflammatory', pustule: 'inflammatory', nodule: 'inflammatory',
        melasma: 'pigmentation', atrophic_scar: 'scar', hypertrophic_scar: 'scar'};
    const GROUPS = {
        inflammatory: {name: 'Mụn viêm', color: '#b74343', badgeClass: 'is-inflamed'},
        non_inflammatory: {name: 'Mụn không viêm', color: '#986410', badgeClass: 'is-clogged'},
        pigmentation: {name: 'Nám / tăng sắc tố', color: '#6f4f8f', badgeClass: 'is-pigment'},
        scar: {name: 'Sẹo', color: '#3f6680', badgeClass: 'is-scar'},
    };
    const isProbability = p => typeof p === 'number' && Number.isFinite(p) && p >= 0 && p <= 1;
    function describeLesion(lesion) {
        const validScore = isProbability(lesion.probability);
        const typed = lesion.reliable === true && !!TYPE_LABELS[lesion.type] && validScore;
        const declaredGroup = GROUPS[lesion.group] && lesion.tier !== 'C' ? lesion.group : null;
        // A tentative subtype can suggest a broad group, including tier C guesses.
        // Never use its type score as a confirmed group probability.
        const guessType = TYPE_GROUPS[lesion.guess_type] && isProbability(lesion.guess_probability) ? lesion.guess_type : null;
        const uncertainType = !typed && lesion.tier !== 'C' && validScore && TYPE_GROUPS[lesion.type] ? lesion.type : null;
        const suggestedGroup = TYPE_GROUPS[guessType || uncertainType];
        const group = typed ? TYPE_GROUPS[lesion.type] : declaredGroup || suggestedGroup;
        const style = GROUPS[group] || {color: '#657168', badgeClass: 'is-unknown'};
        if (typed) return {...style, name: TYPE_LABELS[lesion.type], confidence: lesion.probability, scope: 'type',
            note: group === 'pigmentation' ? 'Đã nhận diện vùng nám' : group === 'scar' ? 'Đã nhận diện sẹo' : 'Đã nhận diện loại mụn'};
        if (group) return {...style, name: style.name, confidence: declaredGroup && validScore ? lesion.probability : null,
            rankingScore: guessType ? lesion.guess_probability : uncertainType ? lesion.probability : null,
            scope: 'group', note: declaredGroup ? 'Chưa xác định rõ loại mụn' : 'Phân nhóm tham khảo, chưa rõ loại'};
        return {...style, name: 'Chưa rõ nhóm mụn', confidence: null, scope: 'unknown', note: 'Chưa đủ dữ liệu để phân loại'};
    }
    function sortDetail(lesions) {
        const ranked = lesions.map(lesion => {
            const info = describeLesion(lesion);
            return {lesion, level: info.confidence !== null ? 2 : info.scope === 'group' ? 1 : 0,
                score: info.confidence ?? info.rankingScore ?? -1};
        });
        ranked.sort((a,b) => b.level - a.level || b.score - a.score || a.lesion.id - b.lesion.id);
        return ranked.map(row => row.lesion);
    }
    const topPoints = (lesions, limit = TOP_POINTS) => sortDetail(lesions).slice(0,limit);
    const hasBox = lesion => Array.isArray(lesion.bbox) && lesion.bbox.length === 4 && lesion.bbox.every(Number.isFinite) && lesion.bbox[2] > lesion.bbox[0] && lesion.bbox[3] > lesion.bbox[1];
    function visiblePoints(data, view = {}) {
        const lesions = data.lesions || [];
        const points = (view.showAll ? sortDetail(lesions) : topPoints(lesions)).filter(hasBox);
        const selected = lesions.find(lesion => lesion.id === view.selectedId && hasBox(lesion));
        if (selected && !points.includes(selected)) points.push(selected);
        return points;
    }
    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }
    root.SkinAnalysisView = {TOP_POINTS,PAGE_SIZE,isProbability,describeLesion,sortDetail,topPoints,hasBox,visiblePoints,escapeHtml};
})(typeof window !== 'undefined' ? window : globalThis);
