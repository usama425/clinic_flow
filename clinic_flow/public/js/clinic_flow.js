// Shared desk helpers for ClinicFlow
frappe.provide("clinic_flow");

clinic_flow.show_patient_history = function (patient) {
	if (!patient) return;
	frappe.call("clinic_flow.api.get_patient_history", { patient }).then(({ message: h }) => {
		const esc = frappe.utils.escape_html;
		const fmt = (d) => (d ? frappe.datetime.str_to_user(d) : "");
		const section = (title, rows, empty) => `
			<h5 class="cf-history-title">${title}</h5>
			${rows.length ? `<table class="table table-sm cf-history-table">${rows.join("")}</table>` : `<p class="text-muted">${empty}</p>`}`;

		const p = h.patient || {};
		const allergy = p.allergies
			? `<div class="cf-allergy-banner">${__("Allergies")}: ${esc(p.allergies)}</div>`
			: "";

		const html = `
			${allergy}
			<p><b>${esc(p.patient_name || "")}</b> · ${esc(p.gender || "")} · ${esc(p.age || "")}
			${p.blood_group ? ` · ${__("Blood Group")} ${esc(p.blood_group)}` : ""}</p>
			${p.chronic_conditions ? `<p class="text-muted">${__("Chronic")}: ${esc(p.chronic_conditions)}</p>` : ""}
			${section(
				__("Recent Vitals"),
				h.vitals.map(
					(v) => `<tr><td>${fmt(v.recorded_on)}</td><td>BP ${esc(v.blood_pressure || "-")}</td>
					<td>${__("Pulse")} ${v.pulse || "-"}</td><td>${v.temperature || "-"} °F</td>
					<td>SpO2 ${v.spo2 || "-"}%</td><td>BMI ${v.bmi || "-"}</td></tr>`
				),
				__("No vitals recorded.")
			)}
			${section(
				__("Past Consultations"),
				h.encounters.map(
					(e) => `<tr><td><a href="/desk/patient-encounter/${e.name}">${e.name}</a></td>
					<td>${fmt(e.encounter_date)}</td><td>Dr. ${esc(e.doctor_name || "")}</td>
					<td>${esc(e.chief_complaint || "")}</td></tr>`
				),
				__("No previous consultations.")
			)}
			${section(
				__("Diagnoses"),
				h.diagnoses.map(
					(d) => `<tr><td>${fmt(d.encounter_date)}</td><td>${esc(d.diagnosis)}</td><td>${esc(d.icd_code || "")}</td></tr>`
				),
				__("No diagnoses recorded.")
			)}
			${section(
				__("Lab Tests"),
				h.lab_tests.map(
					(l) => `<tr><td><a href="/desk/lab-test/${l.name}">${l.name}</a></td><td>${esc(l.template)}</td>
					<td>${esc(l.status)}</td><td>${l.has_abnormal_result ? `<span class="indicator-pill red">${__("Abnormal")}</span>` : ""}</td></tr>`
				),
				__("No lab tests.")
			)}`;

		const d = new frappe.ui.Dialog({ title: __("Patient History"), size: "extra-large" });
		d.$body.html(`<div class="cf-history">${html}</div>`);
		d.show();
	});
};

// Prescription qty = doses per day x days x units per dose (mirrors prescription.calculate_qty)
clinic_flow.FREQUENCY_PER_DAY = { OD: 1, BD: 2, TDS: 3, QID: 4, HS: 1, SOS: null, Weekly: 1 / 7 };

clinic_flow.dose_units = function (dosage) {
	if (!dosage) return 1;
	const text = dosage.trim().toLowerCase();
	if (text.includes("ml")) return 1;
	const frac = text.match(/^(\d+)\s*\/\s*(\d+)/);
	if (frac) return parseInt(frac[1]) / parseInt(frac[2]);
	const num = text.match(/^(\d+(?:\.\d+)?)/);
	return num ? parseFloat(num[1]) : 1;
};

clinic_flow.calc_rx_qty = function (frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const perDay = clinic_flow.FREQUENCY_PER_DAY[(row.frequency || "").split(" ")[0]];
	if (perDay === null || perDay === undefined || !row.duration_days) return;
	frappe.model.set_value(cdt, cdn, "qty", Math.ceil(perDay * row.duration_days * clinic_flow.dose_units(row.dosage)));
};
