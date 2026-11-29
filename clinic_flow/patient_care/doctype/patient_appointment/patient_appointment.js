// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Patient Appointment", {
	setup(frm) {
		frm.set_query("doctor", () => ({ filters: { status: "Active" } }));
		frm.set_query("patient", () => ({ filters: { status: "Active" } }));
	},

	refresh(frm) {
		set_status_indicator(frm);
		if (frm.is_new()) {
			add_slot_picker_button(frm);
			return;
		}
		add_action_buttons(frm);
	},

	doctor(frm) {
		if (frm.doc.doctor && frm.doc.appointment_date && frm.doc.appointment_type !== "Walk In") {
			open_slot_picker(frm);
		}
	},

	appointment_date(frm) {
		if (frm.doc.doctor && frm.doc.appointment_date && frm.doc.appointment_type !== "Walk In") {
			open_slot_picker(frm);
		}
	},

	appointment_type(frm) {
		if (frm.doc.appointment_type === "Walk In" && frm.is_new()) {
			frm.set_value("appointment_date", frappe.datetime.get_today());
			frm.set_value("appointment_time", frappe.datetime.now_time());
		}
	},
});

function set_status_indicator(frm) {
	const colors = {
		Scheduled: "blue",
		"Checked In": "orange",
		"In Consultation": "purple",
		Completed: "green",
		Cancelled: "red",
		"No Show": "gray",
	};
	if (!frm.is_new()) {
		frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status] || "gray");
	}
}

function add_slot_picker_button(frm) {
	frm.add_custom_button(__("Find Available Slot"), () => open_slot_picker(frm)).addClass("btn-primary");
}

function add_action_buttons(frm) {
	const s = frm.doc.status;
	const call = (method, args = {}) =>
		frm.call(method, args).then((r) => {
			frm.reload_doc();
			return r;
		});

	if (s === "Scheduled") {
		frm.add_custom_button(__("Check In"), () => call("check_in")).addClass("btn-primary");
		frm.add_custom_button(__("Reschedule"), () => open_slot_picker(frm, true), __("Actions"));
		frm.add_custom_button(__("Mark No Show"), () => call("mark_no_show"), __("Actions"));
	}

	if (s === "Checked In" || s === "In Consultation") {
		frm.add_custom_button(__("Record Vitals"), () => {
			frappe.new_doc("Vital Signs", { patient: frm.doc.patient, appointment: frm.doc.name });
		});
		frm.add_custom_button(
			s === "Checked In" ? __("Start Consultation") : __("Open Consultation"),
			() =>
				frm.call("start_consultation").then((r) => {
					if (r.message) frappe.set_route("Form", "Patient Encounter", r.message);
				})
		).addClass("btn-primary");
	}

	if (["Scheduled", "Checked In"].includes(s)) {
		frm.add_custom_button(
			__("Cancel Appointment"),
			() => {
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(v) => call("cancel_appointment", { reason: v.reason }),
					__("Cancel Appointment"),
					__("Cancel Appointment")
				);
			},
			__("Actions")
		);
	}

	if (!["Cancelled", "No Show"].includes(s)) {
		if (frm.doc.clinic_invoice) {
			frm.add_custom_button(
				__("Invoice"),
				() => frappe.set_route("Form", "Clinic Invoice", frm.doc.clinic_invoice),
				__("View")
			);
		} else {
			frm.add_custom_button(
				__("Create Invoice"),
				() =>
					frm.call("create_invoice").then((r) => {
						frappe.set_route("Form", "Clinic Invoice", r.message);
					}),
				__("Actions")
			);
		}
	}

	frm.add_custom_button(
		__("Patient History"),
		() => clinic_flow.show_patient_history(frm.doc.patient),
		__("View")
	);
}

function open_slot_picker(frm, reschedule = false) {
	const d = new frappe.ui.Dialog({
		title: reschedule ? __("Reschedule Appointment") : __("Pick a Slot"),
		size: "large",
		fields: [
			{
				fieldname: "doctor",
				fieldtype: "Link",
				options: "Doctor",
				label: __("Doctor"),
				reqd: 1,
				default: frm.doc.doctor,
				read_only: reschedule ? 1 : 0,
				get_query: () => ({ filters: { status: "Active" } }),
				onchange: () => load_slots(),
			},
			{ fieldtype: "Column Break" },
			{
				fieldname: "date",
				fieldtype: "Date",
				label: __("Date"),
				reqd: 1,
				default: frm.doc.appointment_date || frappe.datetime.get_today(),
				onchange: () => load_slots(),
			},
			{ fieldtype: "Section Break" },
			{ fieldname: "slots_html", fieldtype: "HTML" },
		],
		primary_action_label: reschedule ? __("Reschedule") : __("Select"),
		primary_action(values) {
			if (!d.selected_time) {
				frappe.msgprint(__("Click a free slot first."));
				return;
			}
			if (reschedule) {
				frm.call("reschedule", {
					appointment_date: values.date,
					appointment_time: d.selected_time,
				}).then(() => {
					d.hide();
					frm.reload_doc();
				});
			} else {
				frm.set_value("doctor", values.doctor);
				frm.set_value("appointment_date", values.date);
				frm.set_value("appointment_time", d.selected_time);
				d.hide();
			}
		},
	});

	const $wrap = d.fields_dict.slots_html.$wrapper;

	function load_slots() {
		const { doctor, date } = d.get_values(true);
		d.selected_time = null;
		if (!doctor || !date) {
			$wrap.html(`<p class="text-muted">${__("Select a doctor and date.")}</p>`);
			return;
		}
		$wrap.html(`<p class="text-muted">${__("Loading slots…")}</p>`);
		frappe
			.call("clinic_flow.api.get_slots", {
				doctor,
				date,
				appointment: frm.is_new() ? null : frm.doc.name,
			})
			.then(({ message: slots }) => render(slots || []));
	}

	function render(slots) {
		if (!slots.length) {
			$wrap.html(
				`<div class="cf-empty">${__(
					"No slots on this date. The doctor may be on leave or has no schedule for this day."
				)}</div>`
			);
			return;
		}
		const free = slots.filter((s) => s.available).length;
		const html = `
			<div class="cf-slot-summary">${__("{0} of {1} slots free", [free, slots.length])}</div>
			<div class="cf-slot-grid">
				${slots
					.map(
						(s) => `<button type="button" class="cf-slot ${s.available ? "" : "is-taken"}"
							data-time="${s.time}" ${s.available ? "" : "disabled"}
							title="${s.reason || __("Free")}">${s.label}</button>`
					)
					.join("")}
			</div>`;
		$wrap.html(html);
		$wrap.find(".cf-slot:not(.is-taken)").on("click", function () {
			$wrap.find(".cf-slot").removeClass("is-selected");
			$(this).addClass("is-selected");
			d.selected_time = $(this).data("time");
		});
	}

	d.show();
	load_slots();
}
