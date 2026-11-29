// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Lab Test", {
	setup(frm) {
		frm.set_query("template", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		const colors = { Ordered: "blue", "Sample Collected": "orange", Completed: "green", Cancelled: "red" };
		if (!frm.is_new()) frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status]);

		if (frm.doc.docstatus === 0 && frm.doc.status === "Ordered" && !frm.is_new()) {
			frm.add_custom_button(__("Collect Sample"), () => frm.call("collect_sample").then(() => frm.reload_doc())).addClass(
				"btn-primary"
			);
		}
		if (frm.doc.has_abnormal_result) {
			frm.dashboard.set_headline_alert(__("This report has results outside the normal range."), "red");
		}
		frm.fields_dict.results.grid.wrapper.find(".grid-add-row").hide();
	},
});

frappe.ui.form.on("Lab Test Result", {
	result_value(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const v = parseFloat(row.result_value);
		let flag = "";
		if (!isNaN(v)) {
			if (row.min_value && v < row.min_value) flag = "Low";
			else if (row.max_value && v > row.max_value) flag = "High";
			else flag = "Normal";
		}
		frappe.model.set_value(cdt, cdn, "flag", flag);
	},
});
