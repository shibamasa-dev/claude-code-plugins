"""The merged PRs of the default branch, oldest first, with the files each changed."""
from __future__ import annotations

import re

from repo import git

MERGE = re.compile(r"Merge pull request #(\d+) ")
SQUASH = re.compile(r"(.*?) \(#(\d+)\)\Z")


def history(top, commit, root):
    """[{pr, hash, date, title, files: {path from root: A | M | D}}]. A commit pushed without a PR has pr None."""
    log = git(top, "log", "--first-parent", "--diff-merges=first-parent", "--no-renames", "--reverse", "--name-status",
              "-z", "--format=%x01%H%x02%cs%x02%s%x02%b%x02", commit, "--", root or ".")
    steps = []
    for entry in log.split("\x01")[1:]:
        sha, date, subject, body, changes = entry.split("\x02", 4)
        merge, squash = MERGE.match(subject), SQUASH.match(subject)
        pr = int(merge.group(1)) if merge else int(squash.group(2)) if squash else None
        # GitHub writes the PR title on the first line of a merge commit's body
        title = (body.strip().split("\n")[0] or subject) if merge else squash.group(1) if squash else subject
        fields = [x.strip("\n") for x in changes.split("\0")]
        fields = [x for x in fields if x]
        prefix = root + "/" if root else ""
        steps.append({"pr": pr, "hash": sha[:8], "date": date, "title": title,
                      "files": {p[len(prefix):]: s for s, p in zip(fields[::2], fields[1::2])}})
    return steps


def of_file(steps, path):
    """(step the file appeared in, steps that changed it)."""
    first = max((i for i, s in enumerate(steps) if s["files"].get(path) == "A"), default=0)
    return first, [i for i, s in enumerate(steps) if path in s["files"]]


def web_url(top):
    """https://github.com/<owner>/<repo> of origin, or None. Anything else in the remote URL (a token) is dropped."""
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?\Z", (git(top, "config", "--get", "remote.origin.url", check=False) or "").strip())
    return f"https://github.com/{m.group(1)}/{m.group(2)}" if m else None
