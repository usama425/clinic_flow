# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, getdate

from clinic_flow.utils.scheduling import get_schedule_slots, is_doctor_on_leave


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	columns = get_columns()
	data = get_data(filters)
	return columns, data, None, get_chart(data), get_summary(data)


def validate_filters(filters):
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be after To Date."))
	if date_diff(filters.to_date, filters.from_date) > 366:
		frappe.throw(_("Please choose a range of one year or less."))


def get_columns():
	return [
		{"fieldname": "doctor", "label": _("Doctor"), "fieldtype": "Link", "options": "Doctor", "width": 120},
		{"fieldname": "doctor_name", "label": _("Doctor Name"), "fieldtype": "Data", "width": 170},
		{
			"fieldname": "department",
			"label": _("Department"),
			"fieldtype": "Link",
			"options": "Medical Department",
			"width": 140,
		},
		{"fieldname": "available_slots", "label": _("Available Slots"), "fieldtype": "Int", "width": 120},
		{"fieldname": "booked", "label": _("Booked"), "fieldtype": "Int", "width": 90},
		{"fieldname": "completed", "label": _("Completed"), "fieldtype": "Int", "width": 100},
		{"fieldname": "no_show", "label": _("No Show"), "fieldtype": "Int", "width": 90},
		{"fieldname": "cancelled", "label": _("Cancelled"), "fieldtype": "Int", "width": 90},
		{"fieldname": "utilisation", "label": _("Utilisation %"), "fieldtype": "Percent", "width": 120},
		{"fieldname": "no_show_rate", "label": _("No-Show %"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "revenue", "label": _("Revenue"), "fieldtype": "Currency", "width": 130},
	]


def get_data(filters):
	doctor_filters = {}
	if filters.doctor:
		doctor_filters["name"] = filters.doctor
	if filters.department:
		doctor_filters["department"] = filters.department
	doctors = frappe.get_all("Doctor", filters=doctor_filters, fields=["name", "doctor_name", "department"])

	appt_counts = frappe.db.sql(
		"""
		select doctor, status, count(*) as cnt
		from `tabPatient Appointment`
		where appointment_date between %(from_date)s and %(to_date)s
		group by doctor, status
		""",
		filters,
		as_dict=True,
	)
	counts = {}
	for r in appt_counts:
		counts.setdefault(r.doctor, {})[r.status] = r.cnt

	revenue = dict(
		frappe.db.sql(
			"""
			select doctor, sum(grand_total) from `tabClinic Invoice`
			where docstatus = 1 and posting_date between %(from_date)s and %(to_date)s
			group by doctor
			""",
			filters,
		)
	)

	days = date_diff(filters.to_date, filters.from_date) + 1
	data = []
	for d in doctors:
		available = 0
		for i in range(days):
			date = add_days(filters.from_date, i)
			if not is_doctor_on_leave(d.name, date):
				available += len(get_schedule_slots(d.name, date))

		c = counts.get(d.name, {})
		cancelled = c.get("Cancelled", 0)
		no_show = c.get("No Show", 0)
		completed = c.get("Completed", 0)
		booked = sum(c.values()) - cancelled
		if not (available or booked):
			continue
		data.append(
			{
				"doctor": d.name,
				"doctor_name": d.doctor_name,
				"department": d.department,
				"available_slots": available,
				"booked": booked,
				"completed": completed,
				"no_show": no_show,
				"cancelled": cancelled,
				"utilisation": flt(booked * 100 / available, 1) if available else 0,
				"no_show_rate": flt(no_show * 100 / booked, 1) if booked else 0,
				"revenue": flt(revenue.get(d.name)),
			}
		)
	return sorted(data, key=lambda r: r["utilisation"], reverse=True)


def get_chart(data):
	if not data:
		return None
	return {
		"data": {
			"labels": [r["doctor_name"] for r in data],
			"datasets": [
				{"name": _("Utilisation %"), "values": [r["utilisation"] for r in data]},
				{"name": _("No-Show %"), "values": [r["no_show_rate"] for r in data]},
			],
		},
		"type": "bar",
		"colors": ["#2490ef", "#f59f00"],
		"barOptions": {"spaceRatio": 0.4},
	}


def get_summary(data):
	available = sum(r["available_slots"] for r in data)
	booked = sum(r["booked"] for r in data)
	return [
		{"label": _("Total Booked"), "value": booked, "datatype": "Int", "indicator": "Blue"},
		{
			"label": _("Completed"),
			"value": sum(r["completed"] for r in data),
			"datatype": "Int",
			"indicator": "Green",
		},
		{
			"label": _("No Shows"),
			"value": sum(r["no_show"] for r in data),
			"datatype": "Int",
			"indicator": "Orange",
		},
		{
			"label": _("Overall Utilisation"),
			"value": flt(booked * 100 / available, 1) if available else 0,
			"datatype": "Percent",
			"indicator": "Blue",
		},
		{
			"label": _("Revenue"),
			"value": sum(r["revenue"] for r in data),
			"datatype": "Currency",
			"indicator": "Green",
		},
	]
