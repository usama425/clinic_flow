// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Low Stock Medications"] = {
	filters: [{ fieldname: "show_all", label: __("Show All Medications"), fieldtype: "Check", default: 0 }],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "stock_qty" && data && data.stock_qty <= 0) {
			value = `<span style="color: var(--red-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
