/* Capture geometry uses the unmirrored, object-fit:cover crop. Thresholds are
   acquisition heuristics, not a measure of AI accuracy; calibrate on real phones. */
(function (root) {
    const angles = ['Chính diện', 'Nghiêng trái', 'Nghiêng phải'];
    function coverCrop(w, h, ratio) {
        const width = Math.min(w, h * ratio), height = width / ratio;
        return {x: (w - width) / 2, y: (h - height) / 2, width, height};
    }
    function pose(faces) {
        if (faces.length !== 1) return {ok: false, message: faces.length ? 'Chỉ để một người trong khung hình.' : 'Chưa thấy khuôn mặt. Hãy nhìn vào camera.'};
        const p = faces[0];
        const xs = p.map(v => v.x), ys = p.map(v => v.y);
        const box = {x: Math.min(...xs), y: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys)};
        box.width = box.right - box.x; box.height = box.bottom - box.y;
        const a = p[33], b = p[263], nose = p[1];
        const eyeWidth = Math.abs(b.x - a.x);
        if (eyeWidth < .03) return {ok: false, message: 'Chưa xác định được hướng mặt.'};
        // Positive yaw: nose points to image right, the person's own left.
        const yaw = (nose.x - (a.x + b.x) / 2) / eyeWidth;
        const roll = Math.abs((b.y - a.y) / eyeWidth);
        const pitch = (nose.y - (a.y + b.y) / 2) / box.height;
        const centered = Math.abs((box.x + box.right) / 2 - .5) < .13 && Math.abs((box.y + box.bottom) / 2 - .5) < .14;
        const sized = box.height >= .38 && box.height <= .76 && box.width >= .22 && box.x > .06 && box.right < .94 && box.y > .05 && box.bottom < .95;
        const ok = centered && sized && roll < .2 && pitch > .08 && pitch < .38;
        return {ok, box, yaw, message: !centered ? 'Đưa mặt vào giữa khung oval.' : !sized ? 'Di chuyển để toàn bộ khuôn mặt nằm vừa khung oval.' : 'Giữ đầu thẳng, không cúi hoặc ngửa.'};
    }
    function pixels(image, previous) {
        const {data, width: w, height: h} = image;
        const gray = new Float32Array(w * h);
        let sum = 0, dark = 0, bright = 0, motion = 0, sharpness = 0;
        for (let i = 0; i < gray.length; i++) {
            const v = gray[i] = .299 * data[i * 4] + .587 * data[i * 4 + 1] + .114 * data[i * 4 + 2];
            sum += v; dark += v < 35; bright += v > 242;
            if (previous?.length === gray.length) motion += Math.abs(v - previous[i]);
        }
        for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
            const i = y * w + x, lap = gray[i - 1] + gray[i + 1] + gray[i - w] + gray[i + w] - 4 * gray[i];
            sharpness += lap * lap;
        }
        return {gray, luma: sum / gray.length, dark: dark / gray.length, bright: bright / gray.length,
            sharpness: sharpness / ((w - 2) * (h - 2)), motion: previous ? motion / gray.length : Infinity};
    }
    function evaluate(face, quality, angle, previousBox) {
        if (!face.ok) return {canCapture: false, message: face.message};
        const yaw = face.yaw;
        const angleOk = angle === angles[0] ? Math.abs(yaw) < .12 : angle === angles[1] ? yaw > .18 && yaw < .55 : yaw < -.18 && yaw > -.55;
        let message = 'Giữ yên để tự chụp.';
        if (!angleOk) message = angle === angles[0] ? 'Nhìn thẳng vào camera.' : `Quay nhẹ sang ${angle === angles[1] ? 'TRÁI' : 'PHẢI'} của bạn.`;
        else if (quality.luma < 65 || quality.dark > .28) message = 'Mặt thiếu sáng. Hãy hướng về nguồn sáng dịu.';
        else if (quality.luma > 215 || quality.bright > .18) message = 'Mặt bị chói sáng. Tránh đèn hoặc nắng chiếu trực tiếp.';
        else if (quality.sharpness < 55) message = 'Ảnh còn mờ. Lau ống kính và giữ máy ổn định.';
        else if (!previousBox || Math.abs(face.box.x - previousBox.x) + Math.abs(face.box.y - previousBox.y) > .025 || quality.motion > 12) message = 'Giữ yên khuôn mặt và điện thoại.';
        return {canCapture: message === 'Giữ yên để tự chụp.', message};
    }
    root.SkinCaptureQuality = {angles, coverCrop, pose, pixels, evaluate};
})(typeof window !== 'undefined' ? window : globalThis);
