/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { registerMessageAction } from "@mail/core/common/message_actions";
import { applyChatterPinToggle } from "@chatter_pin_message/js/chatter_pin_store";

registerMessageAction("chatter-pin", {
    condition: ({ message, thread }) =>
        thread?.model &&
        thread.model !== "discuss.channel" &&
        thread.model !== "mail.box" &&
        (message.can_chatter_pin || message.can_chatter_unpin),
    icon: "fa fa-thumb-tack",
    name: ({ message }) => (message.pinned_at ? _t("Unpin") : _t("Pin")),
    onSelected: ({ message }) =>
        applyChatterPinToggle(
            message,
            message.pinned_at ? "action_unpin_message" : "action_pin_message"
        ),
    sequence: 66,
});