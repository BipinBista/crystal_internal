/** @odoo-module **/

/**
 * Capture a JPEG thumbnail from a video URL (same-origin /documents/content or /web/content).
 * @returns {Promise<{thumbnail: string|false|undefined}>}
 */
export async function getVideoThumbnailFromUrl(videoUrl, width, height) {
    const video = document.createElement("video");
    video.crossOrigin = "anonymous";
    video.muted = true;
    video.playsInline = true;
    video.preload = "auto";
    video.src = videoUrl;

    try {
        await new Promise((resolve, reject) => {
            const onError = () => reject(new Error("video load failed"));
            video.onloadeddata = resolve;
            video.onerror = onError;
        });
        const targetTime =
            Number.isFinite(video.duration) && video.duration > 0
                ? Math.min(1, video.duration * 0.05)
                : 0;
        video.currentTime = targetTime;
        await new Promise((resolve, reject) => {
            const timer = setTimeout(resolve, 4000);
            video.onseeked = () => {
                clearTimeout(timer);
                resolve();
            };
            video.onerror = () => {
                clearTimeout(timer);
                reject(new Error("video seek failed"));
            };
        });

        const vw = video.videoWidth || 640;
        const vh = video.videoHeight || 360;
        const scale = Math.min(width / vw, height / vh, 1);
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(vw * scale));
        canvas.height = Math.max(1, Math.round(vh * scale));
        canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
        const thumbnail = canvas
            .toDataURL("image/jpeg", 0.85)
            .replace("data:image/jpeg;base64,", "");
        return { thumbnail };
    } catch (_e) {
        return { thumbnail: false };
    } finally {
        video.removeAttribute("src");
        video.load();
        video.remove();
    }
}

export async function getDocumentsVideoThumbnail(record, width, height) {
    const url = `/documents/content/${encodeURIComponent(record.data.access_token)}`;
    return getVideoThumbnailFromUrl(url, width, height);
}
