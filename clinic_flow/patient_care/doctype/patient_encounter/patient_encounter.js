// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Patient Encounter", {
	setup(frm) {
		frm.set_query("appointment", () => ({
			filters: { patient: frm.doc.patient, status: ["in", ["Checked In", "In Consultation"]] },
		}));
		frm.set_query("vital_signs", () => ({ filters: { patient: frm.doc.patient } }));
		frm.set_query("medication", "medications", () => ({ filters: { disabled: 0 } }));
		frm.set_query("lab_test_template", "lab_tests", () => ({ filters: { disabled: 0 } }));
	},

	refresh(frm) {
		if (frm.doc.allergies) {
			frm.dashboard.set_headline_alert(
				`<b>${__("Allergies")}:</b> ${frappe.utils.escape_html(frm.doc.allergies)}`,
				"red"
			);
		}
		if (frm.doc.patient) {
			frm.add_custom_button(__("Patient History"), () => clinic_flow.show_patient_history(frm.doc.patient));
		}
		if (frm.doc.docstatus === 1) {
			if (frm.doc.prescription) {
				frm.add_custom_button(__("Prescription"), () => frappe.set_route("Form", "Prescription", frm.doc.prescription), __("View"));
			}
			if (frm.doc.follow_up_date) {
				frm.add_custom_button(__("Book Follow-up"), () => {
					frappe.new_doc("Patient Appointment", {
						patient: frm.doc.patient,
						doctor: frm.doc.doctor,
						appointment_date: frm.doc.follow_up_date,
						appointment_type: "Follow Up",
					});
				}).addClass("btn-primary");
			}
		}
	},

	patient(frm) {
		if (!frm.doc.patient || frm.doc.vital_signs) return;
		frappe
			.call("clinic_flow.patient_care.doctype.patient_encounter.patient_encounter.get_last_vitals", {
				patient: frm.doc.patient,
			})
			.then((r) => r.message && frm.set_value("vital_signs", r.message));
	},
});

frappe.ui.form.on("Prescription Item", {
	frequency: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
	duration_days: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
	dosage: (frm, cdt, cdn) => clinic_flow.calc_rx_qty(frm, cdt, cdn),
});
