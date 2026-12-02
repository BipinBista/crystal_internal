/** @odoo-module **/

import { rpc } from "@web/core/network/rpc";
import { Mutex } from "@web/core/utils/concurrency";
import { patch } from "@web/core/utils/patch";
import { documentsClientThumbnailService } from "@documents/views/helper/documents_client_thumbnail_service";
import { getDocumentsVideoThumbnail } from "@bista_attachment_media_preview/js/video_thumbnail_utils";

const THUMBNAIL_WIDTH = 200;
const THUMBNAIL_HEIGHT = 140;

patch(documentsClientThumbnailService, {
    start(env) {
        const base = super.start(...arguments);
        const videoMutex = new Mutex();
        const origEnqueue = base.enqueueRecords.bind(base);

        base.enqueueRecords = (records) => {
            const def = origEnqueue(records);
            if (env.isSmall) {
                return def;
            }
            for (const record of records) {
                if (record.data.thumbnail_status !== "client_generated") {
                    continue;
                }
                const mt = record.data.mimetype || "";
                if (!mt.startsWith("video/")) {
                    continue;
                }
                videoMutex.exec(async () => {
                    const { thumbnail } = await getDocumentsVideoThumbnail(
                        record,
                        THUMBNAIL_WIDTH,
                        THUMBNAIL_HEIGHT
                    );
                    if (thumbnail === undefined) {
                        return;
                    }
                    await rpc(`/documents/document/${record.resId}/update_thumbnail`, {
                        thumbnail,
                    });
                    record.data.thumbnail_status = thumbnail ? "present" : "error";
                });
            }
            return def;
        };
        return base;
    },
});
