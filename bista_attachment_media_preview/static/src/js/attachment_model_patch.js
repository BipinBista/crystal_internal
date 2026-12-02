/** @odoo-module **/

import { Attachment } from "@mail/core/common/attachment_model";
import { fields } from "@mail/core/common/record";
import { assignDefined } from "@mail/utils/common/misc";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";
import { url } from "@web/core/utils/urls";
import { getVideoThumbnailFromUrl } from "@bista_attachment_media_preview/js/video_thumbnail_utils";

function canGenerateClientThumbnail(attachment) {
    return (
        attachment.ownership_token ||
        ((!attachment.thread || attachment.thread.hasWriteAccess) &&
            attachment.store.self.main_user_id?.share === false)
    );
}

patch(Attachment, {
    preview_category: fields.Attr(),
    thumbnail_status: fields.Attr(),

    has_thumbnail: fields.Attr(undefined, {
        onUpdate() {
            if (this.isPdf && !this.has_thumbnail && canGenerateClientThumbnail(this)) {
                this.setPdfThumbnail();
            }
            if (this.isVideo && !this.has_thumbnail && canGenerateClientThumbnail(this)) {
                this.setVideoThumbnail();
            }
        },
    }),

    async setPdfThumbnail() {
        if (this.has_thumbnail) {
            return;
        }
        if (this.preview_category && this.preview_category !== "pdf") {
            return;
        }
        if (this.preview_category === "pdf" && this.thumbnail_status === "pending") {
            return;
        }
        return super.setPdfThumbnail(...arguments);
    },

    async setVideoThumbnail() {
        if (this.has_thumbnail || !this.isVideo) {
            return;
        }
        if (this.preview_category === "video" && this.thumbnail_status === "pending") {
            return;
        }
        const videoUrl = url(
            `/web/content/${this.id}`,
            assignDefined({}, { access_token: this.ownership_token })
        );
        const { thumbnail } = await getVideoThumbnailFromUrl(videoUrl, 180, 110);
        if (!thumbnail || thumbnail === false) {
            return;
        }
        await rpc(
            "/bista_attachment_media_preview/mail/update_thumbnail",
            assignDefined(
                { attachment_id: this.id, thumbnail },
                { access_token: this.ownership_token }
            )
        );
    },
});
