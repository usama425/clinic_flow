"""Pure tests of the slot engine's time helpers: no database needed."""

import datetime

try:
	from frappe.tests import UnitTestCase
except ImportError:  # Frappe 14 and 15
	from frappe.tests.utils import FrappeTestCase as UnitTestCase

from clinic_flow.utils.scheduling import combine, overlaps, td_to_label, td_to_str, to_timedelta

td = datetime.timedelta


class TestTimeHelpers(UnitTestCase):
	def test_to_timedelta_accepts_every_shape(self):
		self.assertEqual(to_timedelta("09:30"), td(hours=9, minutes=30))
		self.assertEqual(to_timedelta("09:30:15"), td(hours=9, minutes=30, seconds=15))
		self.assertEqual(to_timedelta(datetime.time(14, 5)), td(hours=14, minutes=5))
		self.assertEqual(to_timedelta(datetime.datetime(2026, 1, 1, 8, 0)), td(hours=8))
		self.assertEqual(to_timedelta(td(hours=7)), td(hours=7))

	def test_to_timedelta_rejects_empty_values(self):
		for value in (None, ""):
			with self.assertRaises(ValueError):
				to_timedelta(value)

	def test_formatting(self):
		self.assertEqual(td_to_str(td(hours=9, minutes=5)), "09:05:00")
		self.assertEqual(td_to_label(td(hours=0, minutes=15)), "12:15 AM")
		self.assertEqual(td_to_label(td(hours=12)), "12:00 PM")
		self.assertEqual(td_to_label(td(hours=17, minutes=45)), "5:45 PM")

	def test_overlaps_touching_slots_do_not_clash(self):
		self.assertTrue(overlaps(td(hours=9), td(hours=10), td(hours=9, minutes=30), td(hours=11)))
		self.assertFalse(overlaps(td(hours=9), td(hours=10), td(hours=10), td(hours=11)))

	def test_combine(self):
		self.assertEqual(combine("2026-05-01", td(hours=9, minutes=15)), datetime.datetime(2026, 5, 1, 9, 15))
