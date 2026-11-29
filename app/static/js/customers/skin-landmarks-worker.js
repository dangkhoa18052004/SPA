// Inference stays off the UI thread. No camera image is sent to the model host.
let detector;
self.onmessage = async ({data}) => {
    try {
        if (data.type === 'init') {
            // Classic worker: MediaPipe's WASM loader uses importScripts internally.
            const {FaceLandmarker, FilesetResolver} = await import('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21/vision_bundle.mjs');
            const files = await FilesetResolver.forVisionTasks('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21/wasm');
            detector = await FaceLandmarker.createFromOptions(files, {
                baseOptions: {modelAssetPath: 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task', delegate: 'CPU'},
                runningMode: 'VIDEO', numFaces: 2, minFaceDetectionConfidence: .65, minFacePresenceConfidence: .65,
            });
            self.postMessage({ready: true});
        } else {
            const result = detector.detectForVideo(data.bitmap, data.time);
            self.postMessage({faces: result.faceLandmarks});
        }
    } catch (err) {
        self.postMessage({error: true, reason: String(err.message || err)});
    } finally {
        data.bitmap?.close();
    }
};
