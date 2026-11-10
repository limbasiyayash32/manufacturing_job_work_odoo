/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class ManufacturingJobWorkDashboard extends Component {
    static template = "manufacturing_job_work.Dashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            data: {
                total_mo: 0,
                draft_mo: 0,
                progress_mo: 0,
                done_mo: 0,
                cancel_mo: 0,
                total_jw: 0,
                draft_jw: 0,
                progress_jw: 0,
                completed_jw: 0,
                cancelled_jw: 0,
                material_sent_count: 0,
                material_received_count: 0,
                total_scrap_qty: 0,
                recent_jw: [],
                recent_mo: [],
            },
        });

        onWillStart(async () => {
            await this.loadData();
        });
    }

    async loadData() {
        try {
            const data = await this.orm.call("job.work.order", "get_dashboard_data", []);
            this.state.data = data;
        } catch (error) {
            console.error("Failed to load dashboard data:", error);
        }
    }

    openAction(resModel, domain) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: domain,
            target: "current",
        });
    }

    openRecord(resModel, resId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            res_id: resId,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("manufacturing_job_work_dashboard", ManufacturingJobWorkDashboard);
