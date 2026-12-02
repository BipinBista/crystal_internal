/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { fields } from "@mail/core/common/record";
import { Thread } from "@mail/core/common/thread_model";

patch(Thread.prototype, {
    setup() {
        super.setup(...arguments);
        this.chatterPinnedMessages = fields.Many("mail.message", {
            sort: (m1, m2) => {
                if (m1.pinned_at === m2.pinned_at) {
                    return m2.id - m1.id;
                }
                return m1.pinned_at < m2.pinned_at ? 1 : -1;
            },
        });
    },
});