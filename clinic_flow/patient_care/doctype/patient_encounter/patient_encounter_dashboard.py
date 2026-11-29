from frappe import _


def get_data():
	return {
		"fieldname": "encounter",
		"transactions": [{"label": _("Orders"), "items": ["Prescription", "Lab Test"]}],
	}
