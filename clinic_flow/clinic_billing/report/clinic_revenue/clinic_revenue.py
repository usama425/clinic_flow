# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate

ITEM_TYPES = ["Consultation", "Lab Test", "Medication", "Procedure", "Other"]
GROUP_EXPR = {
	"Day": "ci.posting_date",
	"Month": "date_format(ci.posting_date, '%%Y-%%m')",
	"Doctor": "coalesce(ci.doctor, 'Not Set')",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be after To Date."))
	filters.group_by = filters.group_by or "Day"
	data = get_data(filters)
	return get_columns(filters), data, None, get_chart(data, filters), get_summary(filters, data)


def get_columns(filters):
	first = {
		"Day": {"fieldname": "period", "label": _("Date"), "fieldtype": "Date", "width": 120},
		"Month": {"fieldname": "period", "label": _("Month"), "fieldtype": "Data", "width": 110},
		"Doctor": {
			"fieldname": "period",
			"label": _("Doctor"),
			"fieldtype": "Link",
			"options": "Doctor",
			"width": 140,
		},
	}[filters.group_by]
	cols = [first]
	cols += [
		{"fieldname": frappe.scrub(t), "label": _(t), "fieldtype": "Currency", "width": 130}
		for t in ITEM_TYPES
	]
	cols += [
		{"fieldname": "discount", "label": _("Discount"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "net_revenue", "label": _("Net Revenue"), "fieldtype": "Currency", "width": 140},
		{"fieldname": "invoices", "label": _("Invoices"), "fieldtype": "Int", "width": 90},
	]
	return cols


def get_data(filters):
	group = GROUP_EXPR[filters.group_by]
	conditions = ""
	if filters.doctor:
		conditions += " and ci.doctor = %(doctor)s"

	# item amounts are gross; discount is spread over items in proportion to their amount
	rows = frappe.db.sql(
		f"""
		select {group} as period, item.item_type,
			sum(item.amount) as gross,
			sum(item.amount * ci.discount_percentage / 100) as discount
		from `tabClinic Invoice Item` item
		join `tabClinic Invoice` ci on ci.name = item.parent
		where ci.docstatus = 1 and ci.posting_date between %(from_date)s and %(to_date)s {conditions}
		group by period, item.item_type
		order by period
		""",
		filters,
		as_dict=True,
	)
	invoice_counts = dict(
		frappe.db.sql(
			f"""
			select {group} as period, count(*) from `tabClinic Invoice` ci
			where ci.docstatus = 1 and ci.posting_date between %(from_date)s and %(to_date)s {conditions}
			group by period
			""",
			filters,
		)
	)

	out = {}
	for r in rows:
		key = str(r.period)
		rec = out.setdefault(
			key,
			{"period": r.period, "discount": 0, "net_revenue": 0, **{frappe.scrub(t): 0 for t in ITEM_TYPES}},
		)
		rec[frappe.scrub(r.item_type)] = flt(rec.get(frappe.scrub(r.item_type))) + flt(r.gross)
		rec["discount"] += flt(r.discount)
		rec["net_revenue"] += flt(r.gross) - flt(r.discount)

	for key, rec in out.items():
		rec["invoices"] = invoice_counts.get(rec["period"], 0) or invoice_counts.get(key, 0)
	return list(out.values())


def get_chart(data, filters):
	if not data:
		return None
	return {
		"data": {
			"labels": [str(r["period"]) for r in data],
			"datasets": [
				{"name": _(t), "values": [r[frappe.scrub(t)] for r in data], "chartType": "bar"}
				for t in ITEM_TYPES[:3]
			],
		},
		"type": "bar",
		"barOptions": {"stacked": 1},
		"colors": ["#2490ef", "#7048e8", "#2f9e44"],
		"fieldtype": "Currency",
	}


def get_summary(filters, data):
	collected = flt(
		frappe.db.sql(
			"""select sum(amount) from `tabClinic Payment`
			where docstatus = 1 and posting_date between %(from_date)s and %(to_date)s""",
			filters,
		)[0][0]
	)
	outstanding = flt(
		frappe.db.sql(
			"""select sum(outstanding_amount) from `tabClinic Invoice`
			where docstatus = 1 and posting_date between %(from_date)s and %(to_date)s""",
			filters,
		)[0][0]
	)
	net = sum(r["net_revenue"] for r in data)
	return [
		{"label": _("Net Revenue"), "value": net, "datatype": "Currency", "indicator": "Blue"},
		{"label": _("Collected"), "value": collected, "datatype": "Currency", "indicator": "Green"},
		{
			"label": _("Outstanding"),
			"value": outstanding,
			"datatype": "Currency",
			"indicator": "Red" if outstanding else "Green",
		},
		{
			"label": _("Discounts Given"),
			"value": sum(r["discount"] for r in data),
			"datatype": "Currency",
			"indicator": "Orange",
		},
	]
