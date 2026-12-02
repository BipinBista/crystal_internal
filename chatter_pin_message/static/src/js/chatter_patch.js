/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { Chatter } from "@mail/chatter/web_portal/chatter";
import { applyChatterPinToggle } from "@chatter_pin_message/js/chatter_pin_store";

patch(Chatter.prototype, {
    get requestList() {
        return [...super.requestList, "chatterPinnedMessages"];
    },

    get chatterPinnedMessages() {
        return this.state.thread?.chatterPinnedMessages ?? [];
    },

    async onClickPinnedMessage(message) {
        await this.messageHighlight?.highlightMessage(message, this.state.thread);
    },

    async onUnpinPinnedMessage(ev, message) {
        ev.stopPropagation();
        await applyChatterPinToggle(message, "action_unpin_message");
    },
});