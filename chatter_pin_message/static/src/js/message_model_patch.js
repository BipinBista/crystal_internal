/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { Message } from "@mail/core/common/message_model";
import { fields } from "@mail/core/common/record";
import { htmlToTextContentInline } from "@mail/utils/common/format";
import { applyChatterPinToggle } from "@chatter_pin_message/js/chatter_pin_store";

patch(Message.prototype, {
    setup() {
        super.setup(...arguments);
        this.pinned_by_id = fields.One("res.users");
        this.can_chatter_pin = fields.Attr(false);
        this.can_chatter_unpin = fields.Attr(false);
        this.previewText = fields.Attr("", {
            compute() {
                const text = htmlToTextContentInline(this.body)?.trim() ?? "";
                if (text.length <= 160) {
                    return text;
                }
                return `${text.slice(0, 157)}\u2026`;
            },
        });
        this.dateShort = fields.Attr("", {
            compute() {
                return this.date?.toLocaleString({ month: "short", day: "numeric" }) ?? "";
            },
        });
    },

    async chatterPin() {
        await applyChatterPinToggle(this, "action_pin_message");
    },

    async chatterUnpin() {
        await applyChatterPinToggle(this, "action_unpin_message");
    },
});