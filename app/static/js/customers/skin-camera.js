(function (root) {
    const Q = root.SkinCaptureQuality;
    const errorText = err => ({
        InsecureContext: 'Camera cần kết nối HTTPS hoặc localhost. HTTP qua địa chỉ IP LAN không được trình duyệt cho phép.',
        Unsupported: 'Trình duyệt này không hỗ trợ mở camera. Hãy dùng Safari/Chrome mới hoặc tải ảnh lên.',
        NotAllowedError: 'Quyền camera bị từ chối. Mở cài đặt quyền của trang, cho phép Camera rồi bấm Thử lại.',
        SecurityError: 'Camera bị chặn bởi cài đặt bảo mật của trình duyệt. Hãy kiểm tra quyền của trang.',
        NotFoundError: 'Không tìm thấy camera. Hãy kết nối camera hoặc tải ảnh lên.',
        NotReadableError: 'Camera đang bận hoặc không thể truy cập. Đóng ứng dụng đang dùng camera rồi thử lại.',
        AbortError: 'Camera bị gián đoạn. Hãy bấm Thử lại.',
        OverconstrainedError: 'Camera không đáp ứng kích thước yêu cầu. Hãy thử lại hoặc chọn camera khác.',
        VideoError: 'Camera chưa phát được hình ảnh. Hãy bấm Thử lại hoặc tải ảnh lên.',
        StreamEnded: 'Camera đã ngắt kết nối. Hãy bấm Thử lại.',
    }[err.name] || 'Không thể mở camera. Hãy thử lại hoặc tải ảnh lên.');
    class SkinCamera {
        constructor({onPhoto, canCapture, onComplete}) {
            this.onPhoto = onPhoto; this.canCapture = canCapture; this.onComplete = onComplete;
            this.video = document.getElementById('skinVideo');
            this.panel = document.getElementById('cameraPanel');
            this.shutter = document.getElementById('shutterBtn');
            this.message = document.getElementById('guideBadge');
            this.session = 0; this.state = 'idle';
            this.setState('idle', 'Bấm Mở camera để bắt đầu.');
        }
        setState(state, message) {
            this.state = state; this.panel.dataset.state = state;
            document.body.classList.toggle('skin-camera-active', !['idle', 'complete'].includes(state));
            this.shutter.disabled = !this.stream || state !== 'ready' || !this.canCapture();
            if (message) this.message.textContent = message;
            document.getElementById('cameraRetry').hidden = !['error', 'idle'].includes(state);
        }
        stop(state = 'idle', message = 'Camera đã dừng. Bấm Thử lại để mở camera.') {
            this.session++; clearTimeout(this.monitor);
            const stream = this.stream; this.stream = null;
            stream?.getTracks().forEach(t => t.stop());
            this.video.pause(); this.video.srcObject = null;
            this.setState(state, message);
        }
        async start() {
            if (['permission', 'initializing', 'ready', 'saving'].includes(this.state)) return;
            this.stop(); const session = this.session;
            try {
                if (!root.isSecureContext) throw {name: 'InsecureContext'};
                if (!navigator.mediaDevices?.getUserMedia) throw {name: 'Unsupported'};
                this.setState('permission', 'Hãy cho phép trang sử dụng camera.');
                const stream = await navigator.mediaDevices.getUserMedia({audio: false, video: {facingMode: 'user', width: {ideal: 1280}, height: {ideal: 960}}});
                if (session !== this.session) { stream.getTracks().forEach(t => t.stop()); return; }
                this.stream = stream;
                stream.getVideoTracks().forEach(t => {
                    t.addEventListener('ended', () => { if (session === this.session) this.fail({name: 'StreamEnded'}); });
                    t.addEventListener('mute', () => { if (session === this.session) this.fail({name: 'AbortError'}); });
                });
                this.setState('initializing', 'Đang khởi tạo hình ảnh camera…');
                this.video.muted = true; this.video.playsInline = true; this.video.srcObject = stream;
                let playbackTimeout;
                try {
                    await Promise.race([this.video.play(), new Promise((_, reject) => { playbackTimeout = setTimeout(() => reject({name: 'VideoError'}), 10000); })]);
                } catch (_) { throw {name: 'VideoError'}; }
                finally { clearTimeout(playbackTimeout); }
                const deadline = performance.now() + 10000;
                while (session === this.session && !this.validFrame()) {
                    if (performance.now() > deadline) throw {name: 'VideoError'};
                    await new Promise(resolve => setTimeout(resolve, 80));
                }
                if (session !== this.session) return;
                this.setState('ready', 'Căn mặt vào khung, giữ máy yên rồi bấm Chụp ảnh.');
                this.monitorFrames(session);
            } catch (err) { if (session === this.session) this.fail(err.name ? err : {name: 'VideoError'}); }
        }
        fail(err) { this.stop('error', errorText(err)); }
        validFrame() { return this.video.readyState >= 2 && this.video.videoWidth > 0 && this.video.videoHeight > 0 && !this.video.paused; }
        monitorFrames(session) {
            if (session !== this.session) return;
            if (this.state === 'ready' && !this.validFrame()) { this.fail({name: 'VideoError'}); return; }
            this.monitor = setTimeout(() => this.monitorFrames(session), 300);
        }
        drawFrame(canvas) {
            const stage = document.getElementById('cameraStage');
            const crop = Q.coverCrop(this.video.videoWidth, this.video.videoHeight, stage.clientWidth / stage.clientHeight);
            canvas.width = Math.min(1600, Math.round(crop.width));
            canvas.height = Math.round(canvas.width * crop.height / crop.width);
            canvas.getContext('2d').drawImage(this.video, crop.x, crop.y, crop.width, crop.height, 0, 0, canvas.width, canvas.height);
        }
        // Capturing is only invoked by the customer's shutter button.
        async capture() {
            if (this.state !== 'ready' || !this.validFrame() || !this.canCapture()) return false;
            const session = this.session;
            this.setState('saving', 'Đang lưu ảnh…');
            try {
                const canvas = document.createElement('canvas'); canvas.width = Math.min(1600, this.video.videoWidth);
                this.drawFrame(canvas); // Save unmirrored; only the live preview uses a mirror.
                const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .93));
                if (session !== this.session) return false;
                if (!blob) throw Error('Không lưu được ảnh. Vui lòng bấm chụp lại.');
                const keepOpen = await this.onPhoto(blob);
                if (session !== this.session) return false;
                if (keepOpen === false || !this.canCapture()) {
                    this.stop('complete', 'Ảnh đã sẵn sàng để xem lại.'); this.onComplete?.();
                } else this.setState('ready', 'Đã thêm ảnh. Chụp tiếp hoặc bấm Xem ảnh để kiểm tra.');
                return true;
            } catch (err) {
                if (session === this.session) { this.setState('ready', err.message || 'Không lưu được ảnh. Hãy thử lại.'); }
                return false;
            }
        }
    }
    root.SkinCamera = SkinCamera;
    root.SkinCameraErrorText = errorText;
})(window);
