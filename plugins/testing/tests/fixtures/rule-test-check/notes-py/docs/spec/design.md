# Team notes: design

Team notes keeps short notes for small teams. Each user belongs to one team and has the role viewer or editor.

## Rules

Only the author of a note can delete it. Anyone else gets `PermissionError`.

Search returns only notes that belong to the caller's team.

Only editors can change the text of a note, whether the change comes from the library or from the command line.

The archive export never includes notes marked private.

A note title longer than 120 characters is refused.

Search results are sorted by date.
