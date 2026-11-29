// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Prescription", {
	setup(frm) {
		frm.set_query("medication", "items", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		if (frm.doc.allergies) {
			frm.dashboard.set_headline_alert(
				`<b>${__("Allergies")}:</b> ${frappe.utils.escape_html(frm.doc.allergies)}`,
				"red"
			);
		}
		if (frm.doc.docstatus === 1 && frm.doc.dispense_status !== "Dispensed") {
			frm.add_custom_button(__("Dispense"), () => {
				frappe.model.open_mapped_doc({
					method: "clinic_flow.patient_care.doctype.prescription.prescription.make_dispense_entry",
					frm,
				});
			}).addClass("btn-primary");
		}
	},
});

frappe.ui.form.on("Prescription Item", {
	frequency: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
	duration_days: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
	dosage: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
});
