// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Patient", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (frm.doc.allergies) {
			frm.dashboard.set_headline_alert(
				`<b>${__("Allergies")}:</b> ${frappe.utils.escape_html(frm.doc.allergies)}`,
				"red"
			);
		}

		frm.add_custom_button(__("Book Appointment"), () => {
			frappe.new_doc("Patient Appointment", { patient: frm.doc.name });
		}).addClass("btn-primary");

		frm.add_custom_button(__("Record Vitals"), () => {
			frappe.new_doc("Vital Signs", { patient: frm.doc.name });
		}, __("Create"));

		frm.add_custom_button(__("Lab Test"), () => {
			frappe.new_doc("Lab Test", { patient: frm.doc.name });
		}, __("Create"));

		frm.add_custom_button(__("Patient History"), () => clinic_flow.show_patient_history(frm.doc.name), __("View"));

		if (!frm.doc.user && frm.doc.email) {
			frm.add_custom_button(__("Invite to Portal"), () => {
				frm.call("invite_to_portal").then((r) => {
					frappe.show_alert({ message: __("Portal user {0} created", [r.message]), indicator: "green" });
					frm.reload_doc();
				});
			}, __("Actions"));
		}
	},

	date_of_birth(frm) {
		if (!frm.doc.date_of_birth) return;
		const dob = moment(frm.doc.date_of_birth);
		const years = moment().diff(dob, "years");
		const months = moment().diff(dob.clone().add(years, "years"), "months");
		frm.set_value("age", years > 0 ? `${years} Years ${months} Months` : `${months} Months`);
	},
});
