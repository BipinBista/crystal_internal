/** @odoo-module **/

import { SearchBar } from "@web/search/search_bar/search_bar";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { csenSetPendingFolderNavigation } from "@documents_sale_csen_oerp/js/documents_search_navigation";

let csenNextItemId = 400000;

patch(SearchBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.csenTreeExpanded = new Set();
        this.csenFolderTree = [];
        this.csenLastQuery = "";
    },

  isCsenDocumentsSearch() {
        return this.env.searchModel?.resModel === "documents.document";
    },

    /**
     * @override
     */
    async computeState(options = {}) {
        const query = "query" in options ? options.query : this.state.query;
        const trimmed = (query || "").trim();
        if (!this.isCsenDocumentsSearch() || !trimmed) {
            return super.computeState(...arguments);
        }

        if (this.csenLastQuery !== trimmed) {
            this.csenLastQuery = trimmed;
            this.csenTreeExpanded = new Set();
            this.csenFolderTree = await this.orm.call(
                "documents.document",
                "documents_folder_search_tree",
                [trimmed]
            );
            for (const root of this.csenFolderTree) {
                this.csenTreeExpanded.add(root.folder_id);
                for (const year of root.children || []) {
                    this.csenTreeExpanded.add(year.folder_id);
                    for (const so of year.children || []) {
                        if (so.children?.length) {
                            this.csenTreeExpanded.add(so.folder_id);
                        }
                    }
                }
            }
        }

        this.state.query = query;
        this.inputRef.el.value = query;

        this.items.length = 0;
        this._csenAppendFolderTreeItems(this.csenFolderTree, 0);

        if (!this.items.length) {
            this.items.push({
                id: csenNextItemId++,
                label: _t("No matching Sales Order folders"),
                unselectable: true,
                csenTree: true,
            });
        }

        this.items.push({
            title: _t("Add a custom filter"),
            isAddCustomFilterButton: true,
        });
    },

    _csenAppendFolderTreeItems(nodes, depth) {
        for (const node of nodes || []) {
            const folderId = node.folder_id;
            const hasChildren =
                node.node_type === "folder" && (node.has_children || node.children?.length > 0);
            const isExpanded = hasChildren && this.csenTreeExpanded.has(folderId);

            this.items.push({
                id: csenNextItemId++,
                csenTree: true,
                csenDepth: depth,
                label: node.name,
                csenFolderId: folderId,
                csenDocumentId: node.document_id,
                csenNodeType: node.node_type,
                csenAncestorIds: node.ancestor_ids,
                hasChildren,
                isExpanded,
                unselectable: !folderId && !node.document_id,
            });

            if (node.node_type === "folder" && isExpanded && node.children?.length) {
                this._csenAppendFolderTreeItems(node.children, depth + 1);
            }
        }
    },

    async csenOnTreeCaret(item) {
        const { csenFolderId: folderId, isExpanded, hasChildren } = item;
        if (!hasChildren || !folderId) {
            return;
        }
        if (isExpanded) {
            this.csenTreeExpanded.delete(folderId);
        } else {
            this.csenTreeExpanded.add(folderId);
            const node = this._csenFindTreeNode(folderId);
            if (node?.node_type === "folder" && !(node.children && node.children.length)) {
                const children = await this.orm.call(
                    "documents.document",
                    "documents_folder_tree_children",
                    [folderId, this.csenLastQuery]
                );
                node.children = children;
                node.has_children = children.length > 0;
            }
        }
        await this.computeState({ query: this.state.query });
        this.inputDropdownState.open();
    },

    _csenFindTreeNode(folderId, nodes = this.csenFolderTree) {
        for (const node of nodes || []) {
            if (node.folder_id === folderId) {
                return node;
            }
            const found = this._csenFindTreeNode(folderId, node.children);
            if (found) {
                return found;
            }
        }
        return null;
    },

    /**
     * @override
     */
    selectItem(item) {
        if (item.csenTree) {
            if (item.csenNodeType === "folder" && item.csenFolderId) {
                csenSetPendingFolderNavigation(item.csenFolderId, item.csenAncestorIds);
                this.inputDropdownState.close();
                this.resetState();
                if (typeof this.env.searchModel.csenNavigateToFolder === "function") {
                    this.env.searchModel.csenNavigateToFolder(
                        item.csenFolderId,
                        item.csenAncestorIds
                    );
                } else {
                    this.env.searchModel.trigger("update");
                }
                return;
            }
            if (item.csenNodeType === "document" && item.csenFolderId) {
                csenSetPendingFolderNavigation(item.csenFolderId, item.csenAncestorIds);
                this.inputDropdownState.close();
                this.resetState();
                if (typeof this.env.searchModel.csenNavigateToFolder === "function") {
                    this.env.searchModel.csenNavigateToFolder(item.csenFolderId, item.csenAncestorIds);
                }
                return;
            }
            if (item.unselectable) {
                return;
            }
        }
        return super.selectItem(...arguments);
    },
});