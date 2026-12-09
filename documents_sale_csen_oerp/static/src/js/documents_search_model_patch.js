/** @odoo-module **/

import { DocumentsSearchModel } from "@documents/views/search/documents_search_model";
import { patch } from "@web/core/utils/patch";
import { csenConsumePendingFolderNavigation } from "@documents_sale_csen_oerp/js/documents_search_navigation";

let lastCsenJumpFolderId = null;

patch(DocumentsSearchModel.prototype, {
    async csenNavigateToFolder(folderId, ancestorIds) {
        lastCsenJumpFolderId = null;
        await this._csenOpenFolderInPanel(folderId, ancestorIds);
    },
    /**
     * @override
     */
    async _notify() {
        await super._notify(...arguments);
        const pending = csenConsumePendingFolderNavigation();
        if (pending.folderId) {
            await this._csenOpenFolderInPanel(pending.folderId, pending.ancestorIds);
            return;
        }
        await this._csenJumpToSaleFolderFromSearch();
    },

    _csenGetNameSearchValue() {
        for (const queryElem of this.query) {
            const searchItem = this.searchItems[queryElem.searchItemId];
            if (searchItem?.type === "field" && searchItem.fieldName === "name") {
                const value =
                    queryElem.value ??
                    queryElem.searchItemValue ??
                    queryElem.autocompleteValue?.value;
                if (typeof value === "string" && value.trim()) {
                    return value.trim();
                }
            }
        }
        return null;
    },

    async _csenOpenFolderInPanel(folderId, ancestorIds) {
        if (!folderId || folderId === lastCsenJumpFolderId) {
            return;
        }
        let ancestors = ancestorIds;
        if (!ancestors || !ancestors.length) {
            const nav = await this.orm.call("documents.document", "documents_folder_navigation", [
                folderId,
            ]);
            if (!nav) {
                return;
            }
            ancestors = nav.ancestor_ids;
        }
        lastCsenJumpFolderId = folderId;
        await this._reloadSearchPanel(true);
        const sections = this.getSections();
        if (!sections.length) {
            return;
        }
        const sectionId = sections[0].id;
        if (this.env.documentsView?.bus) {
            for (const ancestorId of ancestors) {
                this.env.documentsView.bus.trigger("documents-expand-folder", {
                    folderId: ancestorId,
                });
            }
        }
        this.toggleCategoryValue(sectionId, folderId);
    },

    async _csenJumpToSaleFolderFromSearch() {
        const term = this._csenGetNameSearchValue();
        if (!term) {
            return;
        }
        const folderId = await this.orm.call(
            "documents.document",
            "documents_jump_target_for_name",
            [term]
        );
        if (!folderId || folderId === lastCsenJumpFolderId) {
            return;
        }
        await this._csenOpenFolderInPanel(folderId);
    },
});