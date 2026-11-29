frappe.listview_settings["Lab Test"] = {
	add_fields: ["status", "has_abnormal_result"],
	get_indicator(doc) {
		if (doc.status === "Completed" && doc.has_abnormal_result) return [__("Abnormal"), "red", "has_abnormal_result,=,1"];
		const map = { Ordered: "blue", "Sample Collected": "orange", Completed: "green", Cancelled: "gray" };
		return [__(doc.status), map[doc.status], `status,=,${doc.status}`];
	},
};
