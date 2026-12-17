"""Command line entry point: python3 -m notes.cli edit <user-id> <team> <role> <note-id> <text>."""
import sys

from .model import User
from .service import Notes


def run(notes: Notes, argv: list) -> int:
    if argv[:1] == ["edit"]:
        _, user_id, team, role, note_id, text = argv
        try:
            notes.edit(User(user_id, team, role), note_id, text)
        except PermissionError:
            print("permission denied", file=sys.stderr)
            return 2
        return 0
    print("usage: edit <user-id> <team> <role> <note-id> <text>", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(run(Notes(), sys.argv[1:]))
