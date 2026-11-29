# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, flt, today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{
			"fieldname": "medication",
			"label": _("Medication"),
			"fieldtype": "Link",
			"options": "Medication",
			"width": 200,
		},
		{"fieldname": "generic_name", "label": _("Generic"), "fieldtype": "Data", "width": 150},
		{"fieldname": "dosage_form", "label": _("Form"), "fieldtype": "Data", "width": 100},
		{"fieldname": "stock_qty", "label": _("In Stock"), "fieldtype": "Float", "width": 100},
		{"fieldname": "reorder_level", "label": _("Reorder Level"), "fieldtype": "Float", "width": 120},
		{"fieldname": "dispensed_30d", "label": _("Dispensed (30 Days)"), "fieldtype": "Float", "width": 150},
		{"fieldname": "days_left", "label": _("Days of Stock Left"), "fieldtype": "Float", "width": 150},
		{
			"fieldname": "suggested_order",
			"label": _("Suggested Order Qty"),
			"fieldtype": "Float",
			"width": 160,
		},
	]


def get_data(filters):
	condition = "" if filters.show_all else "and m.stock_qty <= m.reorder_level"
	rows = frappe.db.sql(
		f"""
		select m.name as medication, m.generic_name, m.dosage_form, m.stock_qty, m.reorder_level,
			coalesce((
				select sum(i.qty) from `tabPharmacy Stock Entry Item` i
				join `tabPharmacy Stock Entry` e on e.name = i.parent
				where i.medication = m.name and e.docstatus = 1 and e.entry_type = 'Dispense'
					and e.posting_date >= %(since)s
			), 0) as dispensed_30d
		from `tabMedication` m
		where m.disabled = 0 {condition}
		order by m.stock_qty - m.reorder_level asc
		""",
		{"since": add_days(today(), -30)},
		as_dict=True,
	)
	for r in rows:
		daily = flt(r.dispensed_30d) / 30
		r.days_left = flt(r.stock_qty / daily, 1) if daily else None
		# enough for 30 days of usage plus the reorder buffer
		r.suggested_order = max(0, round(daily * 30 + flt(r.reorder_level) - flt(r.stock_qty)))
	return rows
