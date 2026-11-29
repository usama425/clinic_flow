// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Pharmacy Stock Entry", {
	setup(frm) {
		frm.set_query("medication", "items", () => ({ filters: { disabled: 0 } }));
		frm.set_query("prescription", () => ({
			filters: { docstatus: 1, dispense_status: ["!=", "Dispensed"] },
		}));
	},
	items_remove: (frm) => set_total(frm),
});

frappe.ui.form.on("Pharmacy Stock Entry Item", {
	medication(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.medication) return;
		frappe.db.get_value("Medication", row.medication, ["rate", "stock_qty"]).then(({ message: m }) => {
			frappe.model.set_value(cdt, cdn, "rate", m.rate);
			if (frm.doc.entry_type === "Dispense" && m.stock_qty <= 0) {
				frappe.show_alert({ message: __("{0} is out of stock", [row.medication]), indicator: "red" });
			}
		});
	},
	qty: (frm, cdt, cdn) => set_amount(frm, cdt, cdn),
	rate: (frm, cdt, cdn) => set_amount(frm, cdt, cdn),
});

function set_amount(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", Math.abs(flt(row.qty)) * flt(row.rate));
	set_total(frm);
}

function set_total(frm) {
	frm.set_value("total_amount", (frm.doc.items || []).reduce((s, r) => s + flt(r.amount), 0));
}
