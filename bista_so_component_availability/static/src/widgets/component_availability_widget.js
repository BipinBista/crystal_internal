/** @odoo-module **/

import { Component, onWillStart, onWillUpdateProps, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { usePopover } from "@web/core/popover/popover_hook";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { _t } from "@web/core/l10n/translation";
import { ComponentAvailabilityPopover } from "../components/component_availability_popover";

/** Odoo 19 many2one values are { id, display_name }, not [id, name]. */
function m2oId(value) {
    if (!value) {
        return false;
    }
    return Array.isArray(value) ? value[0] : value.id;
}

export class ComponentAvailabilityWidget extends Component {
    static template = "bista_so_component_availability.ComponentAvailabilityWidget";
    static components = { Popover: ComponentAvailabilityPopover };
    static props = { ...standardWidgetProps };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.popover = usePopover(this.constructor.components.Popover, { position: "top" });
        this.anchorRef = useRef("anchor");
        this.state = useState({
            visible: false,
            status: false,
            tooltip: "",
        });
        const refresh = () => this.loadSummary();
        onWillStart(refresh);
        onWillUpdateProps(refresh);
        useEffect(
            () => {
                refresh();
            },
            () => {
                const data = this.props.record.data;
                const orderData = this.props.record.model.root?.data;
                return [
                    data.bista_show_components,
                    data.bista_component_status,
                    data.bista_component_tooltip,
                    data.product_id,
                    data.product_uom_qty,
                    data.product_uom_id,
                    data.display_type,
                    orderData?.warehouse_id,
                ];
            }
        );
    }

    get badgeClass() {
        return this.state.status === "in_stock" ? "text-bg-success" : "text-bg-warning";
    }

    get badgeLabel() {
        if (this.state.status === "in_stock") {
            return _t("In stock");
        }
        if (this.state.status === "short") {
            return _t("Short");
        }
        return "";
    }

    _shouldLoad() {
        const data = this.props.record.data;
        return !data.display_type && m2oId(data.product_id);
    }

    _fetchKey() {
        const record = this.props.record;
        const data = record.data;
        const orderData = record.model.root?.data;
        return [
            record.resId || "new",
            m2oId(data.product_id),
            data.product_uom_qty,
            m2oId(data.product_uom_id),
            m2oId(orderData?.warehouse_id),
        ].join("|");
    }

    _applySummaryFromData(data) {
        this.state.visible = Boolean(data?.visible);
        this.state.status = data?.summary?.status || false;
        this.state.tooltip = data?.summary?.tooltip || "";
    }

    async loadSummary() {
        if (!this._shouldLoad()) {
            this.state.visible = false;
            this.state.status = false;
            this.state.tooltip = "";
            this._lastFetchKey = null;
            return;
        }
        const data = this.props.record.data;
        if (data.bista_show_components === true) {
            this.state.visible = true;
            this.state.status = data.bista_component_status || false;
            this.state.tooltip = data.bista_component_tooltip || "";
            return;
        }
        const fetchKey = this._fetchKey();
        if (this._lastFetchKey === fetchKey && this._lastFetchKey !== null) {
            return;
        }
        if (this._lastFetchKey !== fetchKey) {
            this._detailCache = null;
        }
        this._lastFetchKey = fetchKey;
        try {
            const detail = await this.fetchDetailData();
            this._applySummaryFromData(detail);
            if (detail?.visible) {
                this._detailCache = detail;
            }
        } catch {
            this.state.visible = false;
            this.state.status = false;
            this.state.tooltip = "";
            this._detailCache = null;
        }
    }

    async fetchDetailData() {
        const record = this.props.record;
        const data = record.data;
        if (record.resId) {
            return this.orm.call(
                "sale.order.line",
                "get_bista_component_availability_data",
                [[record.resId]]
            );
        }
        const orderRecord = record.model.root;
        return this.orm.call("sale.order.line", "bista_component_availability_preview", [{
            line: {
                product_id: m2oId(data.product_id),
                product_uom_qty: data.product_uom_qty,
                product_uom_id: m2oId(data.product_uom_id),
                display_type: data.display_type,
            },
            order: {
                warehouse_id: m2oId(orderRecord.data.warehouse_id),
                company_id: m2oId(orderRecord.data.company_id),
            },
        }]);
    }

    _popoverAnchor(ev) {
        const fromEvent = ev?.currentTarget;
        if (fromEvent?.isConnected) {
            return fromEvent;
        }
        return this.anchorRef.el;
    }

    async openPopover(ev) {
        ev?.stopPropagation();
        ev?.preventDefault();
        const anchor = this._popoverAnchor(ev);
        if (!anchor) {
            return;
        }
        let detail = this._detailCache;
        if (!detail?.components?.length) {
            detail = await this.fetchDetailData();
            if (detail?.visible) {
                this._detailCache = detail;
            }
        }
        if (!detail?.visible) {
            return;
        }
        const popoverAnchor = anchor.isConnected ? anchor : this.anchorRef.el;
        if (!popoverAnchor) {
            return;
        }
        this.popover.open(popoverAnchor, {
            data: detail,
            close: () => this.popover.close(),
            openBomOverview: () => this.openBomOverview(detail),
        });
    }

    async openBomOverview(detail) {
        const action = detail.bom_overview_action;
        if (action) {
            await this.actionService.doAction(action);
        }
    }
}

export const componentAvailabilityWidget = {
    component: ComponentAvailabilityWidget,
    listViewWidth: 100,
    fieldDependencies: [
        { name: "display_type", type: "selection" },
        { name: "product_id", type: "many2one" },
        { name: "product_uom_qty", type: "float" },
        { name: "product_uom_id", type: "many2one" },
        { name: "bista_show_components", type: "boolean" },
        { name: "bista_component_status", type: "selection" },
        { name: "bista_component_tooltip", type: "char" },
    ],
};

registry.category("view_widgets").add("bista_component_availability", componentAvailabilityWidget);
