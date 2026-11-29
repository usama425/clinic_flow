frappe.listview_settings["Medication"] = {
	add_fields: ["stock_qty", "reorder_level", "disabled"],
	get_indicator(doc) {
		if (doc.disabled) return [__("Disabled"), "gray", "disabled,=,1"];
		if (doc.stock_qty <= 0) return [__("Out of Stock"), "red", "stock_qty,<=,0"];
		if (doc.stock_qty <= doc.reorder_level) return [__("Low Stock"), "orange"];
		return [__("In Stock"), "green", "stock_qty,>,0"];
	},
};
