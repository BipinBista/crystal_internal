/** @odoo-module **/

/**
 * Pin/unpin with immediate UI update (store insert + chatterPinnedMessages refetch).
 * @param {import("models").Message} message
 * @param {"action_pin_message"|"action_unpin_message"} method
 */
export async function applyChatterPinToggle(message, method) {
    const store = message.store;
    const thread = message.thread;
    const data = await store.env.services.orm.silent.call("mail.message", method, [[message.id]]);
    if (data) {
        store.insert(data);
    }
    if (thread?.fetchThreadData) {
        await thread.fetchThreadData(["chatterPinnedMessages"]);
    }
}