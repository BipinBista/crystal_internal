/** @odoo-module **/

/** Shared state between search bar selection and documents search model navigation. */
export const csenDocumentsSearchState = {
    pendingFolderId: null,
    pendingAncestorIds: null,
};

export function csenSetPendingFolderNavigation(folderId, ancestorIds) {
    csenDocumentsSearchState.pendingFolderId = folderId;
    csenDocumentsSearchState.pendingAncestorIds = ancestorIds || null;
}

export function csenConsumePendingFolderNavigation() {
    const data = {
        folderId: csenDocumentsSearchState.pendingFolderId,
        ancestorIds: csenDocumentsSearchState.pendingAncestorIds,
    };
    csenDocumentsSearchState.pendingFolderId = null;
    csenDocumentsSearchState.pendingAncestorIds = null;
    return data;
}