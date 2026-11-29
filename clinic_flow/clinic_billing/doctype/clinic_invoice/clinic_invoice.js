// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Clinic Invoice", {
	refresh(frm) {
		const colors = { Draft: "red", Unpaid: "orange", "Partly Paid": "yellow", Paid: "green", Cancelled: "gray" };
		if (!frm.is_new()) frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status]);

		if (frm.doc.docstatus === 1 && frm.doc.outstanding_amount > 0) {
			frm.add_custom_button(__("Record Payment"), () => {
				frappe.prompt(
					[
						{ fieldname: "amount", fieldtype: "Currency", label: __("Amount"), default: frm.doc.outstanding_amount, reqd: 1 },
						{
							fieldname: "mode_of_payment",
							fieldtype: "Select",
							label: __("Mode of Payment"),
							options: "Cash\nCard\nBank Transfer\nOnline",
							default: "Cash",
							reqd: 1,
						},
						{ fieldname: "reference_no", fieldtype: "Data", label: __("Reference No"), depends_on: "eval:doc.mode_of_payment!='Cash'" },
					],
					(v) => frm.call("record_payment", v).then(() => frm.reload_doc()),
					__("Record Payment"),
					__("Save Payment")
				);
			}).addClass("btn-primary");
		}
	},
	discount_percentage: (frm) => calculate_totals(frm),
	items_remove: (frm) => calculate_totals(frm),
});

frappe.ui.form.on("Clinic Invoice Item", {
	qty: (frm, cdt, cdn) => update_row(frm, cdt, cdn),
	rate: (frm, cdt, cdn) => update_row(frm, cdt, cdn),
});

function update_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
	calculate_totals(frm);
}

function calculate_totals(frm) {
	const total = (frm.doc.items || []).reduce((sum, r) => sum + flt(r.qty) * flt(r.rate), 0);
	const discount = (total * flt(frm.doc.discount_percentage)) / 100;
	frm.set_value({
		total,
		discount_amount: discount,
		grand_total: total - discount,
		outstanding_amount: total - discount - flt(frm.doc.paid_amount),
	});
}
