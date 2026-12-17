"""What the hooks and the scripts share: git, the place of the settings file, and the state kept between runs.

Nothing here writes to the repository except `git fetch`, which moves refs/remotes/origin/<default branch>.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile

PLUGIN = "repo-setup"
DEFAULT_CONFIG = ".claude/module-map.json"


class MapError(Exception):
    """A reason the map cannot be built, worded for the user."""


def clean_env():
    """The environment without the variables that point git at a repository, so a command run elsewhere finds its own."""
    return {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")}


def git(top, *args, env=None, timeout=60, text=True, check=True):
    """Output of a git command run in top. With check=False, None when it fails."""
    clean = clean_env()
    clean.update({"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}, **(env or {}))
    try:
        r = subprocess.run(["git", "-C", top, "-c", "core.quotepath=false", *args], capture_output=True, env=clean,
                           timeout=timeout, stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, OSError) as e:
        if check:
            raise MapError(f"git {args[0]} did not finish: {e}")
        return None
    if r.returncode != 0:
        if check:
            raise MapError(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
        return None
    return r.stdout.decode("utf-8", "replace") if text else r.stdout


def toplevel(cwd):
    out = git(cwd, "rev-parse", "--show-toplevel", check=False, timeout=5)
    return out.strip() if out and out.strip() else None


def common_dir(top):
    return os.path.realpath(git(top, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())


def repo_name(top):
    """Folder name of the main checkout, the same from every worktree."""
    d = common_dir(top)
    return os.path.basename(os.path.dirname(d)) if os.path.basename(d) == ".git" else re.sub(r"\.git$", "", os.path.basename(d))


def project_path(path):
    """A project root as a path from the repository's top, "." for the top itself."""
    p = os.path.normpath(path or ".").replace(os.sep, "/")
    if os.path.isabs(p) or p == ".." or p.startswith("../"):
        raise MapError(f"--project is a folder of the repository, written from its top: {path}")
    return p


def locate_config(top, option, project="."):
    """(path inside the repository or None, absolute path). An unset option means the default place, which is in the
    project's folder, so that each project of a repository has its own settings and map."""
    option = option if option and "${" not in option else DEFAULT_CONFIG
    expanded = os.path.expanduser(option.replace("{repo}", repo_name(top)))
    if not os.path.isabs(expanded):
        inside = os.path.normpath(os.path.join(project, expanded))
        return inside, os.path.join(top, inside)
    if "{repo}" not in option:
        # The option is the same in every repository, so a fixed path outside would switch the hooks on everywhere
        raise MapError(f"module_map_settings is outside the repository, so it must contain {{repo}}: {option}")
    if project != ".":
        raise MapError(f"module_map_settings is outside the repository, where one file serves the whole repository; for the "
                       f"project {project}, set it back to a path inside, such as {DEFAULT_CONFIG}")
    return None, expanded


def read_config(top, option, project, commit):
    """(text or None, where it came from). The default branch decides; the working tree counts only until the file
    reaches the default branch, so that a first setup can be tried before it is merged."""
    inside, path = locate_config(top, option, project)
    if inside and commit:
        text = git(top, "show", f"{commit}:{inside}", check=False)
        if text is not None:
            return text, "default branch"
        if git(top, "log", "-1", "--format=%H", commit, "--", inside, check=False):
            return None, f"{inside} (removed from the default branch)"
    try:
        with open(path, encoding="utf-8") as f:
            return f.read(), "working tree" if inside else "outside the repository"
    except OSError:
        return None, path


def default_branch(top):
    out = git(top, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False, timeout=5)
    if out:
        return out.strip()[len("refs/remotes/origin/"):]
    out = git(top, "ls-remote", "--symref", "origin", "HEAD", check=False, timeout=10) or ""
    m = re.match(r"ref: refs/heads/(\S+)\tHEAD", out)
    return m.group(1) if m else None


def tip(top, branch):
    out = git(top, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}^{{commit}}", check=False, timeout=5)
    return out.strip() if out else None


def fetch(top, branch, timeout=60):
    return git(top, "fetch", "--quiet", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}", check=False,
               timeout=timeout) is not None


def merges_since(top, old, new, paths):
    """How many first-parent commits of new that touch paths are not in old. None when old is unknown here."""
    if git(top, "cat-file", "-e", f"{old}^{{commit}}", check=False) is None:
        return None
    return int(git(top, "rev-list", "--count", "--first-parent", f"{old}..{new}", "--", *paths))


def contains(top, commit, ancestor):
    return git(top, "merge-base", "--is-ancestor", ancestor, commit, check=False) is not None


# ---- state

def data_dir():
    """The module map's folder in this plugin's data directory. Bash may carry another plugin's value, so the name is checked."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA") or ""
    name = os.path.basename(os.path.normpath(data))
    if name == PLUGIN or name.startswith(PLUGIN + "-"):
        return os.path.join(data, "module-map")
    return os.path.expanduser(f"~/.claude/state/{PLUGIN}/module-map")


def repo_dir(top):
    """One directory per repository, shared by its worktrees."""
    return os.path.join(data_dir(), "maps", f"{repo_name(top)}-{hashlib.sha256(common_dir(top).encode()).hexdigest()[:10]}")


def map_dir(top, project):
    """One directory per map: the repository's, or one of its projects'."""
    return os.path.join(repo_dir(top), "root" if project == "." else "project-" + hashlib.sha256(project.encode()).hexdigest()[:10])


def published_maps(top):
    """[(directory, state)] of the maps of this repository that this machine published."""
    try:
        names = sorted(os.listdir(repo_dir(top)))
    except OSError:
        return []
    found = [(os.path.join(repo_dir(top), n), load(os.path.join(repo_dir(top), n), "state.json")) for n in names]
    return [(d, s) for d, s in found if s.get("published")]


def load(d, name):
    try:
        with open(os.path.join(d, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(d, name, value):
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=name + ".")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(d, name))
