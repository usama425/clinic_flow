import frappe
from frappe import _

from clinic_flow.utils.permissions import get_patient_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see your lab reports."), frappe.PermissionError)
	context.show_sidebar = True
	context.title = _("My Lab Reports")
	patient = get_patient_for_user()
	context.patient = patient
	context.reports = (
		frappe.get_all(
			"Lab Test",
			filters={"patient": patient, "docstatus": ("!=", 2)},
			fields=[
				"name",
				"template",
				"status",
				"result_date",
				"has_abnormal_result",
				"docstatus",
				"creation",
			],
			order_by="creation desc",
			limit=50,
		)
		if patient
		else []
	)
	return context
