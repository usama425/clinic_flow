from frappe import _


def get_data():
	return {
		"fieldname": "patient",
		"transactions": [
			{"label": _("Appointments"), "items": ["Patient Appointment", "Vital Signs"]},
			{"label": _("Clinical"), "items": ["Patient Encounter", "Prescription", "Lab Test"]},
			{"label": _("Billing"), "items": ["Clinic Invoice", "Clinic Payment"]},
		],
	}
