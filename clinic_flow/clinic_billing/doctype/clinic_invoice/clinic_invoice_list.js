frappe.listview_settings["Clinic Invoice"] = {
	add_fields: ["status", "outstanding_amount"],
	get_indicator(doc) {
		const map = { Draft: "red", Unpaid: "orange", "Partly Paid": "yellow", Paid: "green", Cancelled: "gray" };
		return [__(doc.status), map[doc.status], `status,=,${doc.status}`];
	},
};
