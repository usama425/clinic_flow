// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.ui.form.on("Doctor Schedule", {
	refresh(frm) {
		frm.add_custom_button(__("Add Weekday Template"), () => {
			frappe.prompt(
				[
					{ fieldname: "from_time", fieldtype: "Time", label: __("From"), default: "09:00:00", reqd: 1 },
					{ fieldname: "to_time", fieldtype: "Time", label: __("To"), default: "13:00:00", reqd: 1 },
					{
						fieldname: "days",
						fieldtype: "MultiCheck",
						label: __("Days"),
						options: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"].map(
							(d) => ({ label: __(d), value: d, checked: !["Saturday", "Sunday"].includes(d) })
						),
					},
				],
				(v) => {
					(v.days || []).forEach((day) => {
						frm.add_child("time_slots", { day, from_time: v.from_time, to_time: v.to_time });
					});
					frm.refresh_field("time_slots");
				},
				__("Add Time Slots"),
				__("Add")
			);
		});

		if (!frm.is_new()) {
			frm.add_custom_button(__("Preview Slots"), () => {
				frappe.prompt(
					{ fieldname: "date", fieldtype: "Date", label: __("Date"), default: frappe.datetime.get_today(), reqd: 1 },
					(v) => {
						frappe.call("clinic_flow.api.get_slots", { doctor: frm.doc.doctor, date: v.date }).then((r) => {
							const slots = r.message || [];
							const html = slots.length
								? `<div class="cf-slot-grid">${slots
										.map((s) => `<span class="cf-slot ${s.available ? "" : "is-taken"}">${s.label}</span>`)
										.join("")}</div>`
								: `<p class="text-muted">${__("No slots on this date.")}</p>`;
							frappe.msgprint({ title: __("Slots on {0}", [frappe.datetime.str_to_user(v.date)]), message: html, wide: true });
						});
					},
					__("Preview Slots")
				);
			});
		}
	},
});
