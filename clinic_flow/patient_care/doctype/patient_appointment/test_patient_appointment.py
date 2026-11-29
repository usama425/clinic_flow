# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from clinic_flow.tests.factories import (
	make_appointment,
	make_doctor,
	make_patient,
	make_schedule,
	next_weekday,
)
from clinic_flow.utils.scheduling import get_available_slots


class TestPatientAppointment(FrappeTestCase):
	def setUp(self):
		frappe.db.delete("Patient Appointment")
		frappe.db.delete("Doctor Leave")
		self.date = next_weekday(2)
		self.doctor = make_doctor()
		self.patient = make_patient()
		self.other_patient = make_patient("_Test", "Patient Two", mobile="03007654321")
		make_schedule(self.doctor, self.date)

	def test_slots_are_generated_from_schedule(self):
		slots = get_available_slots(self.doctor, self.date)
		# 09:00-12:00 in 15 minute slots
		self.assertEqual(len(slots), 12)
		self.assertTrue(all(s["available"] for s in slots))
		self.assertEqual(slots[0]["time"], "09:00:00")

	def test_booked_slot_becomes_unavailable(self):
		make_appointment(self.patient, self.doctor, self.date, "09:30:00")
		slots = {s["time"]: s for s in get_available_slots(self.doctor, self.date)}
		self.assertFalse(slots["09:30:00"]["available"])
		self.assertTrue(slots["09:45:00"]["available"])

	def test_double_booking_is_blocked(self):
		make_appointment(self.patient, self.doctor, self.date, "10:00:00")
		with self.assertRaises(frappe.ValidationError):
			make_appointment(self.other_patient, self.doctor, self.date, "10:00:00")

	def test_time_outside_schedule_is_blocked(self):
		with self.assertRaises(frappe.ValidationError):
			make_appointment(self.patient, self.doctor, self.date, "15:00:00")

	def test_booking_on_leave_is_blocked(self):
		frappe.get_doc(
			{"doctype": "Doctor Leave", "doctor": self.doctor, "from_date": self.date, "to_date": self.date}
		).insert()
		self.assertEqual(get_available_slots(self.doctor, self.date), [])
		with self.assertRaises(frappe.ValidationError):
			make_appointment(self.patient, self.doctor, self.date, "09:00:00")

	def test_cancelled_appointment_frees_the_slot(self):
		appt = make_appointment(self.patient, self.doctor, self.date, "11:00:00")
		appt.cancel_appointment("Patient asked")
		self.assertEqual(appt.status, "Cancelled")
		make_appointment(self.other_patient, self.doctor, self.date, "11:00:00")

	def test_invalid_status_transition(self):
		appt = make_appointment(self.patient, self.doctor, self.date, "09:15:00")
		with self.assertRaises(frappe.ValidationError):
			appt.set_status("Completed")

	def test_new_patient_pays_full_fee(self):
		appt = make_appointment(self.patient, self.doctor, self.date, "09:45:00")
		self.assertEqual(appt.consultation_fee, 1000)
		self.assertFalse(appt.is_follow_up)

	def test_duration_and_end_time(self):
		appt = make_appointment(self.patient, self.doctor, self.date, "10:15:00")
		self.assertEqual(appt.duration, 15)
		self.assertEqual(str(appt.end_time), "10:30:00")
