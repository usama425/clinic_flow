frappe.views.calendar["Patient Appointment"] = {
	field_map: {
		start: "start",
		end: "end",
		id: "name",
		title: "title",
		allDay: "allDay",
		color: "color",
	},
	gantt: false,
	filters: [
		{ fieldtype: "Link", fieldname: "doctor", options: "Doctor", label: __("Doctor") },
		{ fieldtype: "Link", fieldname: "department", options: "Medical Department", label: __("Department") },
	],
	get_events_method: "clinic_flow.patient_care.doctype.patient_appointment.patient_appointment.get_events",
};
