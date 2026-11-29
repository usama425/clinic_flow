// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Vital Signs", {
	refresh(frm) {
		if (frm.doc.abnormal_flags) {
			frm.dashboard.set_headline_alert(
				frappe.utils.escape_html(frm.doc.abnormal_flags).replace(/\n/g, " · "),
				"orange"
			);
		}
	},
	height_cm: (frm) => update_bmi(frm),
	weight_kg: (frm) => update_bmi(frm),
	bp_systolic: (frm) => update_bp(frm),
	bp_diastolic: (frm) => update_bp(frm),
});

function update_bmi(frm) {
	const { height_cm: h, weight_kg: w } = frm.doc;
	if (!h || !w) return;
	const bmi = Math.round((w / Math.pow(h / 100, 2)) * 10) / 10;
	const cat = bmi < 18.5 ? "Underweight" : bmi < 25 ? "Normal" : bmi < 30 ? "Overweight" : "Obese";
	frm.set_value({ bmi, bmi_category: cat });
}

function update_bp(frm) {
	const { bp_systolic: s, bp_diastolic: d } = frm.doc;
	frm.set_value("blood_pressure", s && d ? `${s}/${d}` : "");
}
