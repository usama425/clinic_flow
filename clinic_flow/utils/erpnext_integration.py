"""Optional ERPNext sync. ClinicFlow works on plain Frappe; when ERPNext is installed and
"Create ERPNext Sales Invoice on Submit" is enabled in Clinic Settings, every submitted
Clinic Invoice also creates a Sales Invoice so clinic income lands in the general ledger."""

import frappe
from frappe import _


def is_erpnext_installed() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def sync_enabled() -> bool:
	return bool(is_erpnext_installed() and frappe.db.get_single_value("Clinic Settings", "sync_to_erpnext"))


def get_or_create_customer(patient: str) -> str:
	patient_doc = frappe.get_cached_doc("Patient", patient)
	existing = frappe.db.get_value(
		"Customer", {"customer_name": patient_doc.patient_name, "mobile_no": patient_doc.mobile_no}
	)
	if existing:
		return existing

	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": patient_doc.patient_name,
			"customer_type": "Individual",
			"customer_group": frappe.db.get_single_value("Selling Settings", "customer_group")
			or frappe.db.get_value("Customer Group", {"is_group": 0}),
			"territory": frappe.db.get_single_value("Selling Settings", "territory")
			or frappe.db.get_value("Territory", {"is_group": 0}),
			"mobile_no": patient_doc.mobile_no,
			"email_id": patient_doc.email,
		}
	)
	customer.insert(ignore_permissions=True)
	return customer.name


def create_sales_invoice(clinic_invoice) -> str | None:
	if not sync_enabled():
		return None

	settings = frappe.get_cached_doc("Clinic Settings")
	if not (settings.erpnext_company and settings.erpnext_income_item):
		frappe.msgprint(
			_("ERPNext sync is on, but Company or Item Code is missing in Clinic Settings. Skipped."),
			indicator="orange",
			alert=True,
		)
		return None

	try:
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": settings.erpnext_company,
				"customer": get_or_create_customer(clinic_invoice.patient),
				"posting_date": clinic_invoice.posting_date,
				"due_date": clinic_invoice.posting_date,
				"remarks": _("Created from Clinic Invoice {0}").format(clinic_invoice.name),
				"items": [
					{
						"item_code": settings.erpnext_income_item,
						"description": f"{row.item_type}: {row.description}",
						"qty": row.qty,
						"rate": row.rate,
					}
					for row in clinic_invoice.items
				],
				"additional_discount_percentage": clinic_invoice.discount_percentage or 0,
			}
		)
		si.flags.ignore_permissions = True
		si.insert()
		si.submit()
	except Exception:
		frappe.log_error(title=f"ClinicFlow: ERPNext sync failed for {clinic_invoice.name}")
		frappe.msgprint(
			_("Clinic Invoice saved, but the ERPNext Sales Invoice could not be created. See Error Log."),
			indicator="orange",
			alert=True,
		)
		return None
	else:
		return si.name


def cancel_sales_invoice(sales_invoice: str | None) -> None:
	if not (sales_invoice and is_erpnext_installed()):
		return
	si = frappe.get_doc("Sales Invoice", sales_invoice)
	if si.docstatus == 1:
		si.flags.ignore_permissions = True
		si.cancel()
