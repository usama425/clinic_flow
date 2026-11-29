from frappe import _


def get_data():
	return {
		"fieldname": "clinic_invoice",
		"transactions": [{"label": _("Payments"), "items": ["Clinic Payment"]}],
	}
