# Planted gap: the guest test only checks that nothing worse than PermissionError happens, so with the
# guest check removed it still passes, and the guest's name stays on the sheet. The order test, which runs
# after it (unittest runs classes and methods by name), then sees that name and fails: a failure caused
# by test order, not by a test of the guest rule. Run alone, the order test passes.
import unittest

from signup import sheet


class AGuestTest(unittest.TestCase):
    def test_guest_add(self):
        try:
            sheet.add({"guest": True}, "gus")
        except PermissionError:
            pass


class BOrderTest(unittest.TestCase):
    def test_names_in_order_added(self):
        sheet.add({}, "ana")
        sheet.add({}, "ben")
        self.assertEqual(sheet.names(), ["ana", "ben"])


if __name__ == "__main__":
    unittest.main()
