import json

from .model import TITLE_MAX, Note, User


class Notes:
    def __init__(self):
        self.rows = {}

    def create(self, user: User, note_id: str, title: str, text: str, created: str, private=False) -> Note:
        if len(title) > TITLE_MAX:
            raise ValueError("TITLE_TOO_LONG")
        note = Note(note_id, user.team, user.id, title, text, created, private)
        self.rows[note_id] = note
        return note

    def delete(self, user: User, note_id: str) -> None:
        note = self.rows[note_id]
        if note.author != user.id:
            raise PermissionError("not the author")
        del self.rows[note_id]

    def search(self, user: User, word: str) -> list:
        found = [n for n in self.rows.values() if n.team == user.team and word in n.text]
        return sorted(found, key=lambda n: n.created)

    def edit(self, user: User, note_id: str, text: str) -> None:
        if not can_edit(user):
            raise PermissionError("viewer")
        self.rows[note_id].text = text

    def archive(self) -> str:
        return json.dumps([n.__dict__ for n in self.rows.values() if not n.private])


def can_edit(user: User) -> bool:
    return user.role == "editor"
