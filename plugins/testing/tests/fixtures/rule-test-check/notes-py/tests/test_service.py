import unittest

from notes.model import User
from notes.service import Notes, can_edit

ana = User("u1", "blue", "editor")
ben = User("u2", "blue", "viewer")
cyd = User("u3", "blue", "editor")


class DeleteTest(unittest.TestCase):
    def test_author_deletes(self):
        notes = Notes()
        notes.create(ana, "n1", "Plan", "kick-off", "2026-04-01")
        notes.delete(ana, "n1")
        self.assertEqual(notes.rows, {})

    def test_other_user_cannot_delete(self):
        notes = Notes()
        notes.create(ana, "n1", "Plan", "kick-off", "2026-04-01")
        for other in (ben, cyd):
            with self.assertRaises(PermissionError):
                notes.delete(other, "n1")
        self.assertIn("n1", notes.rows)


class SearchTest(unittest.TestCase):
    def test_finds_by_word(self):
        notes = Notes()
        notes.create(ana, "n1", "Plan", "kick-off meeting", "2026-04-02")
        notes.create(ana, "n2", "Retro", "meeting notes", "2026-04-01")
        self.assertEqual([n.id for n in notes.search(ben, "meeting")], ["n2", "n1"])


class EditTest(unittest.TestCase):
    def test_can_edit(self):
        self.assertTrue(can_edit(ana))
        self.assertFalse(can_edit(ben))

    def test_viewer_cannot_edit(self):
        notes = Notes()
        notes.create(ana, "n1", "Plan", "v1", "2026-04-01")
        with self.assertRaises(PermissionError):
            notes.edit(ben, "n1", "v2")
        self.assertEqual(notes.rows["n1"].text, "v1")


class TitleTest(unittest.TestCase):
    def test_long_title_refused(self):
        notes = Notes()
        with self.assertRaises(ValueError):
            notes.create(ana, "n1", "x" * 121, "text", "2026-04-01")
        notes.create(ana, "n2", "x" * 120, "text", "2026-04-01")


if __name__ == "__main__":
    unittest.main()
