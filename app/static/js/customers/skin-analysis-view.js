// Soi da bằng AI: các hàm thuần chọn điểm, nhóm trạng thái (viêm/bít tắc), phân vùng khuôn mặt và kiểm tra ánh sáng.
(function (root) {
    const TOP_POINTS = 8;
    const PAGE_SIZE = 20;

    const isProbability = (p) => typeof p === 'number' && Number.isFinite(p) && p >= 0 && p <= 1;

    // Sắp xếp chi tiết: điểm hợp lệ giảm dần, điểm chưa rõ nằm cuối, giữ id gốc
    function sortDetail(lesions) {
        const score = (l) => (isProbability(l.probability) ? l.probability : -1);
        return lesions.slice().sort((a, b) => score(b) - score(a) || a.id - b.id);
    }

    function topPoints(lesions, limit = TOP_POINTS) {
        return sortDetail(lesions).slice(0, limit);
    }

    function visiblePoints(data, view) {
        const lesions = data.lesions || [];
        const drawable = lesions.filter((l) => l.bbox);
        let points;
        if (view.showAll) points = sortDetail(drawable);
        else points = topPoints(lesions).filter((l) => l.bbox);
        const selected = drawable.find((l) => l.id === view.selectedId);
        if (selected && !points.includes(selected)) points = points.concat(selected);
        return points;
    }

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, (c) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
        })[c]);
    }

    // Phân loại trực quan: 2 nhóm chính (Viêm vs Bít tắc), tránh phô điểm yếu AI
    function classifyGroup(lesion) {
        const code = (lesion.type || lesion.group || lesion.guess_type || '').toLowerCase();
        if (['papule', 'pustule', 'nodule', 'inflammatory'].includes(code)) {
            return {
                key: 'inflamed',
                name: 'Điểm sưng viêm / nhạy cảm',
                color: '#d94343',
                badgeClass: 'is-inflamed',
                action: 'Làm dịu & kháng khuẩn'
            };
        }
        if (['closed_comedo', 'open_comedo', 'non_inflammatory'].includes(code)) {
            return {
                key: 'clogged',
                name: 'Điểm bít tắc / mụn cám, mụn ẩn',
                color: '#e68a00',
                badgeClass: 'is-clogged',
                action: 'Làm sạch sâu & thanh lọc'
            };
        }
        if (code.includes('melasma') || code.includes('pigment')) {
            return {
                key: 'pigment',
                name: 'Vùng sắc tố / tàn nhang',
                color: '#8b5a2b',
                badgeClass: 'is-pigment',
                action: 'Làm mờ thâm nám'
            };
        }
        if (code.includes('scar')) {
            return {
                key: 'scar',
                name: 'Vùng sẹo / tổn thương da',
                color: '#7b4397',
                badgeClass: 'is-scar',
                action: 'Tái tạo phục hồi'
            };
        }
        return {
            key: 'clogged',
            name: 'Điểm bít tắc bã nhờn',
            color: '#e68a00',
            badgeClass: 'is-clogged',
            action: 'Làm sạch sâu'
        };
    }

    // Tính toán phân bổ theo vùng khuôn mặt (Zone Breakdown)
    function analyzeZones(lesions, imageSize) {
        const [w, h] = imageSize && imageSize.length === 2 ? imageSize : [1000, 1200];
        let tZoneCount = 0;
        let uZoneCount = 0;

        for (const l of lesions) {
            if (!l.bbox || l.bbox.length < 4) {
                tZoneCount++;
                continue;
            }
            const [x1, y1, x2, y2] = l.bbox;
            const cx = (x1 + x2) / 2;
            const cy = (y1 + y2) / 2;

            // Vùng chữ T: Nửa trên mặt (trán, y < 0.45h) hoặc dọc sống mũi & cằm (0.32w < cx < 0.68w)
            if (cy < h * 0.45 || (cx > w * 0.32 && cx < w * 0.68)) {
                tZoneCount++;
            } else {
                uZoneCount++;
            }
        }

        return {
            tZone: {
                count: tZoneCount,
                status: tZoneCount > 8 ? 'Độ bít tắc cao' : tZoneCount > 3 ? 'Có bít tắc vừa' : 'Tương đối sạch',
            },
            uZone: {
                count: uZoneCount,
                status: uZoneCount > 6 ? 'Nhạy cảm / dễ kích ứng' : uZoneCount > 2 ? 'Có điểm kích ứng nhẹ' : 'Khỏe mạnh',
            }
        };
    }

    // Đo độ sáng từ dữ liệu RGBA của canvas nhỏ (64x64)
    function calculateLuminance(imageData) {
        const data = imageData.data;
        let sum = 0;
        const totalPixels = data.length / 4;
        for (let i = 0; i < data.length; i += 4) {
            // Chuẩn Rec. 601 Luma
            sum += (0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]);
        }
        return sum / totalPixels;
    }

    root.SkinAnalysisView = {
        TOP_POINTS,
        PAGE_SIZE,
        isProbability,
        sortDetail,
        topPoints,
        visiblePoints,
        escapeHtml,
        classifyGroup,
        analyzeZones,
        calculateLuminance,
    };
})(typeof window !== 'undefined' ? window : globalThis);
