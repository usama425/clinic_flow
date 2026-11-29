"""Test data builders shared across DocType tests."""

import frappe
from frappe.utils import add_days, getdate, today


def next_weekday(days_ahead: int = 1):
	"""A date at least `days_ahead` days in the future."""
	return getdate(add_days(today(), days_ahead))


def make_department(name="_Test Department"):
	if not frappe.db.exists("Medical Department", name):
		frappe.get_doc({"doctype": "Medical Department", "department_name": name}).insert()
	return name


def make_doctor(first_name="_Test", last_name="Doctor", fee=1000, follow_up_fee=300, validity=7):
	existing = frappe.db.get_value("Doctor", {"first_name": first_name, "last_name": last_name})
	if existing:
		return existing
	return (
		frappe.get_doc(
			{
				"doctype": "Doctor",
				"first_name": first_name,
				"last_name": last_name,
				"department": make_department(),
				"consultation_fee": fee,
				"follow_up_fee": follow_up_fee,
				"follow_up_validity_days": validity,
			}
		)
		.insert()
		.name
	)


def make_schedule(doctor, date, from_time="09:00:00", to_time="12:00:00", slot_duration=15, max_patients=0):
	"""Enabled schedule covering the weekday of `date`."""
	frappe.db.delete("Doctor Schedule", {"doctor": doctor})
	return frappe.get_doc(
		{
			"doctype": "Doctor Schedule",
			"doctor": doctor,
			"slot_duration": slot_duration,
			"valid_from": add_days(today(), -1),
			"enabled": 1,
			"time_slots": [
				{
					"day": getdate(date).strftime("%A"),
					"from_time": from_time,
					"to_time": to_time,
					"max_patients": max_patients,
				}
			],
		}
	).insert()


def make_patient(first_name="_Test", last_name="Patient", mobile="03001234567", **kw):
	existing = frappe.db.get_value("Patient", {"first_name": first_name, "last_name": last_name})
	if existing:
		return existing
	return (
		frappe.get_doc(
			{
				"doctype": "Patient",
				"first_name": first_name,
				"last_name": last_name,
				"gender": "Male",
				"mobile_no": mobile,
				**kw,
			}
		)
		.insert()
		.name
	)


def make_appointment(patient, doctor, date, time="09:00:00", **kw):
	return frappe.get_doc(
		{
			"doctype": "Patient Appointment",
			"patient": patient,
			"doctor": doctor,
			"appointment_date": date,
			"appointment_time": time,
			**kw,
		}
	).insert()


def make_medication(name="_Test Paracetamol", rate=5, reorder_level=10):
	if not frappe.db.exists("Medication", name):
		frappe.get_doc(
			{
				"doctype": "Medication",
				"medication_name": name,
				"generic_name": "Paracetamol",
				"dosage_form": "Tablet",
				"rate": rate,
				"reorder_level": reorder_level,
			}
		).insert()
	return name


def make_lab_template(name="_Test CBC"):
	if not frappe.db.exists("Lab Test Template", name):
		frappe.get_doc(
			{
				"doctype": "Lab Test Template",
				"test_name": name,
				"rate": 1500,
				"parameters": [
					{"parameter_name": "Hemoglobin", "uom": "g/dL", "min_value": 13, "max_value": 17},
					{"parameter_name": "WBC", "uom": "x10^9/L", "min_value": 4, "max_value": 11},
				],
			}
		).insert()
	return name
