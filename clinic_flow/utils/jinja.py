import frappe
from frappe.utils import get_time


def get_clinic_settings():
	"""Used by print formats to render the clinic header."""
	return frappe.get_cached_doc("Clinic Settings")


def format_time_12h(value) -> str:
	if not value:
		return ""
	return get_time(value).strftime("%I:%M %p").lstrip("0")
