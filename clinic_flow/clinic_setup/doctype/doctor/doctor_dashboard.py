from frappe import _


def get_data():
	return {
		"fieldname": "doctor",
		"transactions": [
			{"label": _("Availability"), "items": ["Doctor Schedule", "Doctor Leave"]},
			{"label": _("Patients"), "items": ["Patient Appointment", "Patient Encounter"]},
			{"label": _("Orders"), "items": ["Prescription", "Lab Test"]},
		],
	}
