/** @odoo-module **/

import { Component } from "@odoo/owl";
export class ComponentAvailabilityPopover extends Component {
    static template = "bista_so_component_availability.ComponentAvailabilityPopover";
    static props = {
        data: Object,
        close: Function,
        openBomOverview: Function,
    };

    onOpenBomOverview() {
        this.props.openBomOverview();
        this.props.close();
    }
}
