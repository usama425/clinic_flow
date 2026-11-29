// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Doctor", {
	setup(frm) {
		frm.set_query("user", () => ({ filters: { user_type: "System User", enabled: 1 } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Schedule"), () => {
			frappe.new_doc("Doctor Schedule", { doctor: frm.doc.name });
		}, __("Create"));
		frm.add_custom_button(__("Leave"), () => {
			frappe.new_doc("Doctor Leave", { doctor: frm.doc.name });
		}, __("Create"));
		frm.add_custom_button(__("Today's Queue"), () => {
			frappe.route_options = { doctor: frm.doc.name };
			frappe.set_route("clinic-queue");
		}, __("View"));
	},
});
