/** @odoo-module **/

import { BomOverviewComponent } from "@mrp/components/bom_overview/mrp_bom_overview";
import { patch } from "@web/core/utils/patch";

patch(BomOverviewComponent.prototype, {
    async initBomData() {
        const ctx = this.props.action.context || {};
        if (ctx.default_bom_qty != null) {
            this.state.bomQuantity = ctx.default_bom_qty;
        }
        if (ctx.warehouse_id && this.warehouses?.length) {
            const wh = this.warehouses.find((w) => w.id === ctx.warehouse_id);
            if (wh) {
                this.state.currentWarehouse = wh;
            }
        }
        return super.initBomData(...arguments);
    },
});
