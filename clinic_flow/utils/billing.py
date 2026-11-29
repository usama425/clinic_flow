"""Billing helpers shared by encounters, pharmacy and appointments."""

import frappe
from frappe.utils import today


def get_open_invoice(patient: str, appointment: str | None = None) -> str | None:
	"""A draft invoice to append to: the appointment's invoice first, else today's draft for the patient."""
	if appointment:
		name = frappe.db.get_value("Patient Appointment", appointment, "clinic_invoice")
		if name and frappe.db.get_value("Clinic Invoice", name, "docstatus") == 0:
			return name
	return frappe.db.get_value(
		"Clinic Invoice",
		{"patient": patient, "docstatus": 0, "posting_date": today()},
		"name",
		order_by="creation desc",
	)


def add_items_to_invoice(
	patient: str, items: list[dict], appointment: str | None = None, doctor: str | None = None
) -> str:
	"""Append items to an open draft invoice, or create a new draft. Returns the invoice name."""
	name = get_open_invoice(patient, appointment)
	if name:
		invoice = frappe.get_doc("Clinic Invoice", name)
	else:
		invoice = frappe.get_doc(
			{
				"doctype": "Clinic Invoice",
				"patient": patient,
				"appointment": appointment,
				"doctor": doctor,
				"posting_date": today(),
			}
		)
	for item in items:
		invoice.append("items", item)
	invoice.flags.ignore_permissions = True
	invoice.save()
	return invoice.name
