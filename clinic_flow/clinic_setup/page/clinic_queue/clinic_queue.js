// Clinic Queue: today's patients as a live board, grouped by status.
frappe.pages["clinic-queue"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Clinic Queue"), single_column: true });
	wrapper.clinic_queue = new ClinicQueue(page);
};

frappe.pages["clinic-queue"].on_page_show = function (wrapper) {
	const q = wrapper.clinic_queue;
	if (q && frappe.route_options && frappe.route_options.doctor) {
		q.doctor_field.set_value(frappe.route_options.doctor);
		frappe.route_options = null;
	}
	q && q.refresh();
};

const QUEUE_COLUMNS = [
	{ status: "Scheduled", label: __("Waiting to Arrive"), color: "blue" },
	{ status: "Checked In", label: __("In Waiting Room"), color: "orange" },
	{ status: "In Consultation", label: __("With Doctor"), color: "purple" },
	{ status: "Completed", label: __("Done"), color: "green" },
];

class ClinicQueue {
	constructor(page) {
		this.page = page;
		this.date_field = page.add_field({
			fieldname: "date",
			label: __("Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			change: () => this.refresh(),
		});
		this.doctor_field = page.add_field({
			fieldname: "doctor",
			label: __("Doctor"),
			fieldtype: "Link",
			options: "Doctor",
			change: () => this.refresh(),
		});
		page.set_primary_action(__("New Appointment"), () => frappe.new_doc("Patient Appointment"), "add");
		page.set_secondary_action(__("Refresh"), () => this.refresh(), "refresh");
		page.add_menu_item(__("Walk-in Patient"), () =>
			frappe.new_doc("Patient Appointment", { appointment_type: "Walk In" })
		);

		this.$body = $(`<div class="cf-queue"></div>`).appendTo(page.main);
		this.$body.on("click", "[data-action]", (e) => this.handle_action(e));

		frappe.realtime.on("clinic_queue_updated", (data) => {
			if (data.date === this.date_field.get_value()) this.refresh();
		});
	}

	refresh() {
		frappe
			.call("clinic_flow.api.get_queue", {
				date: this.date_field.get_value(),
				doctor: this.doctor_field.get_value() || null,
			})
			.then(({ message }) => this.render(message));
	}

	render(data) {
		const by_status = {};
		data.appointments.forEach((a) => (by_status[a.status] ||= []).push(a));
		const other = (data.counts["Cancelled"] || 0) + (data.counts["No Show"] || 0);

		const summary = QUEUE_COLUMNS.map(
			(c) => `<div class="cf-queue-stat"><span class="indicator-pill ${c.color}">${c.label}</span>
				<b>${(by_status[c.status] || []).length}</b></div>`
		).join("");

		const columns = QUEUE_COLUMNS.map(
			(c) => `
			<section class="cf-queue-col">
				<header><span class="indicator ${c.color}"></span>${c.label}
					<span class="cf-count">${(by_status[c.status] || []).length}</span></header>
				${(by_status[c.status] || []).map((a) => this.card(a)).join("") ||
				`<div class="cf-empty">${__("Nobody here")}</div>`}
			</section>`
		).join("");

		this.$body.html(`
			<div class="cf-queue-summary">${summary}
				<div class="cf-queue-stat text-muted">${__("Cancelled / No Show")}: <b>${other}</b></div>
			</div>
			<div class="cf-queue-board">${columns}</div>`);
	}

	card(a) {
		const esc = frappe.utils.escape_html;
		const time = moment(a.appointment_time, "HH:mm:ss").format("h:mm A");
		const actions = {
			Scheduled: `<button class="btn btn-xs btn-primary" data-action="check_in" data-name="${a.name}">${__("Check In")}</button>
				<button class="btn btn-xs btn-default" data-action="mark_no_show" data-name="${a.name}">${__("No Show")}</button>`,
			"Checked In": `<button class="btn btn-xs btn-primary" data-action="start_consultation" data-name="${a.name}">${__("Start")}</button>
				<button class="btn btn-xs btn-default" data-action="vitals" data-name="${a.name}" data-patient="${a.patient}">${__("Vitals")}</button>`,
			"In Consultation": `<button class="btn btn-xs btn-primary" data-action="start_consultation" data-name="${a.name}">${__("Open")}</button>`,
			Completed: a.clinic_invoice
				? `<a class="btn btn-xs btn-default" href="/desk/clinic-invoice/${a.clinic_invoice}">${__("Invoice")}</a>`
				: "",
		}[a.status] || "";

		return `
			<article class="cf-queue-card">
				<div class="cf-queue-card-top">
					<span class="cf-time">${time}</span>
					${a.appointment_type !== "New" ? `<span class="cf-tag">${__(a.appointment_type)}</span>` : ""}
					${a.source === "Portal" ? `<span class="cf-tag">${__("Online")}</span>` : ""}
				</div>
				<a class="cf-patient" href="/desk/patient-appointment/${a.name}">${esc(a.patient_name)}</a>
				<div class="text-muted small">Dr. ${esc(a.doctor_name || "")}${a.notes ? ` · ${esc(a.notes)}` : ""}</div>
				<div class="cf-actions">${actions}</div>
			</article>`;
	}

	handle_action(e) {
		const $btn = $(e.currentTarget);
		const action = $btn.data("action");
		const name = $btn.data("name");

		if (action === "vitals") {
			frappe.new_doc("Vital Signs", { patient: $btn.data("patient"), appointment: name });
			return;
		}
		$btn.prop("disabled", true);
		frappe
			.call("run_doc_method", {
				dt: "Patient Appointment",
				dn: name,
				method: action,
			})
			.then((r) => {
				if (action === "start_consultation" && r.message) {
					frappe.set_route("Form", "Patient Encounter", r.message);
				} else {
					this.refresh();
				}
			})
			.always(() => $btn.prop("disabled", false));
	}
}
