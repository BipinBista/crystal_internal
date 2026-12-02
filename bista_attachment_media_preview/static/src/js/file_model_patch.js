/** @odoo-module **/

import { FileModelMixin } from "@web/core/file_viewer/file_model";
import { patch } from "@web/core/utils/patch";
import { url } from "@web/core/utils/urls";

const MODEL3D_EXT = new Set(["stl", "obj", "dae", "fbx", "stp", "step"]);
const VIDEO_MIMETYPES = [
    "audio/mpeg",
    "video/x-matroska",
    "video/mp4",
    "video/webm",
    "video/quicktime",
    "video/x-msvideo",
    "video/mpeg",
];

patch(FileModelMixin, {
    get extensionFromName() {
        if (!this.name || !this.name.includes(".")) {
            return "";
        }
        return this.name.split(".").pop().toLowerCase();
    },

    get isModel3d() {
        if (this.preview_category === "model3d") {
            return true;
        }
        return MODEL3D_EXT.has(this.extensionFromName);
    },

    get isSvg() {
        return this.mimetype === "image/svg+xml" || this.extensionFromName === "svg";
    },

    get isAdobeIllustrator() {
        const ext = this.extensionFromName;
        return ext === "ai" || (this.mimetype || "").includes("illustrator");
    },

    get isPdfLike() {
        return this.isPdf || (this.isAdobeIllustrator && this.mimetype === "application/pdf");
    },

    get isVideo() {
        if (VIDEO_MIMETYPES.includes(this.mimetype)) {
            return true;
        }
        return super.isVideo;
    },

    get isViewable() {
        return (
            super.isViewable ||
            this.isModel3d ||
            this.isSvg ||
            (this.isAdobeIllustrator && this.isPdfLike)
        );
    },

    get defaultSource() {
        if (this.isModel3d) {
            const token =
                this.raw_access_token || this.access_token || this.ownership_token;
            const params = token ? { access_token: token } : {};
            return url(`/attachment_media_preview/3d/${this.id}`, params);
        }
        if (this.isAdobeIllustrator && !this.isPdf) {
            return url(this.urlRoute, this.urlQueryParams);
        }
        return super.defaultSource;
    },
});
