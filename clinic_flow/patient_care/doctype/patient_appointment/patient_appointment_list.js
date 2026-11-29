frappe.listview_settings["Patient Appointment"] = {
	add_fields: ["status", "appointment_date", "appointment_time"],
	get_indicator(doc) {
		const map = {
			Scheduled: "blue",
			"Checked In": "orange",
			"In Consultation": "purple",
			Completed: "green",
			Cancelled: "red",
			"No Show": "gray",
		};
		return [__(doc.status), map[doc.status] || "gray", `status,=,${doc.status}`];
	},
	onload(listview) {
		listview.page.add_inner_button(__("Clinic Queue"), () => frappe.set_route("clinic-queue"));
	},
};
