"""Runs the tests in a temporary copy: once as they are, then once per deliberate breakage.

The copy is written from git's objects, so nothing here reads or writes the user's files. It is removed at the end and
on SIGINT, SIGTERM and SIGHUP; a copy left by a killed process is removed by the next run.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

from repo import MapError, clean_env, git

PER_FILE = 14  # places broken in one file, spread evenly over it
PREFIX = "module-map-"


class Copy:
    """A temporary folder with the repository's root folder in base."""

    def __init__(self):
        parent = os.path.realpath(tempfile.gettempdir())
        for name in os.listdir(parent):
            m = re.match(PREFIX + r"(\d+)-", name)
            if m and not alive(int(m.group(1))):
                shutil.rmtree(os.path.join(parent, name), ignore_errors=True)
        self.dir = tempfile.mkdtemp(prefix=f"{PREFIX}{os.getpid()}-", dir=parent)
        self.base = os.path.join(self.dir, "code")
        self.starting, self.stopped = False, None

    def __enter__(self):
        def stop(number, _frame):
            self.stopped = 128 + number
            if not self.starting:  # otherwise run() stops, once it knows the process to kill
                raise SystemExit(self.stopped)
        self.before = {s: signal.signal(s, stop) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        return self

    def __exit__(self, *_):
        # A second signal must not cut the cleanup short
        for s in self.before:
            signal.signal(s, signal.SIG_IGN)
        shutil.rmtree(self.dir, ignore_errors=True)
        for s, handler in self.before.items():
            signal.signal(s, handler)

    def export(self, top, commit, root):
        """Write the root folder at commit to the copy (a private index; the repository's own is not touched)."""
        os.mkdir(self.base)
        env = {"GIT_INDEX_FILE": os.path.join(self.dir, "index")}
        git(top, "read-tree", f"{commit}:{root}", env=env)
        git(top, "checkout-index", "--all", f"--prefix={self.base}/", env=env, timeout=600)

    def run(self, command, limit, output=subprocess.DEVNULL):
        """Exit status, or None when the limit was reached."""
        if limit <= 0:
            return None
        self.starting = True
        p = subprocess.Popen(command, shell=True, cwd=self.base, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                             start_new_session=True, env={**clean_env(), "CI": "1"})
        try:
            self.starting = False
            if self.stopped:
                raise SystemExit(self.stopped)
            return p.wait(limit)
        except subprocess.TimeoutExpired:
            return None
        finally:
            kill(p)  # also what the tests started and left behind
            p.wait()


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def kill(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def setup(copy, command):
    if not command:
        return
    log = os.path.join(copy.dir, "setup.log")
    with open(log, "wb") as f:
        status = copy.run(command, 900, f)
    if status != 0:
        with open(log, encoding="utf-8", errors="replace") as f:
            raise MapError(f"The setup command failed ({command}):\n" + "\n".join(f.read().splitlines()[-15:]))


def report(path, base):
    """[(file from the root, test name)] of a JUnit report, skipped tests included."""
    if not os.path.exists(path):
        raise MapError("The test command wrote no JUnit report to {report}")
    tests = []

    def walk(node, file, names):
        for child in node:
            here = child.get("file") or file
            if child.tag == "testsuite":
                walk(child, here, names + [child.get("name") or ""])
            elif child.tag == "testcase":
                # Runners name the file in different places: node and jest in file, vitest in the suite's name
                where = next((p for p in (here, child.get("classname"), *names) if p and os.path.isfile(os.path.join(base, p))), "")
                label = " > ".join([n for n in names if n and not os.path.isfile(os.path.join(base, n))] + [child.get("name") or ""])
                tests.append((os.path.relpath(os.path.join(base, where), base) if where else "", label))
    try:
        root = ET.parse(path).getroot()
        walk([root] if root.tag == "testsuite" else root, None, [])
    except ET.ParseError as e:
        raise MapError(f"The JUnit report cannot be read: {e}")
    return tests


def run_tests(copy, command, limit):
    """(tests, status, seconds) of the unbroken code: status is "" when the tests pass, else testsFail or noTests (every
    test skipped, so a breakage could never be noticed). seconds is None when the limit was reached."""
    path, start = os.path.join(copy.dir, "report.xml"), time.monotonic()
    status = copy.run(command.replace("{report}", path), limit)
    seconds = time.monotonic() - start
    if status is None:
        return [], "timeLimit", None
    tests = report(path, copy.base)
    ran = sum(c.find("skipped") is None for c in ET.parse(path).getroot().iter("testcase"))
    return tests, "testsFail" if status else "" if ran else "noTests", seconds


def pick(places):
    step = max(1, len(places) / PER_FILE)
    return [places[int(i * step)] for i in range(min(len(places), PER_FILE))]


def failed(path):
    """Whether the JUnit report at path holds a failing test. No report, or one that cannot be read, holds none."""
    try:
        return any(c.find("failure") is not None or c.find("error") is not None for c in ET.parse(path).getroot().iter("testcase"))
    except (OSError, ET.ParseError):
        return False


def measure(copy, command, places, seconds, deadline):
    """{file: (noticed, tried, excluded)} for the files whose breakages were all tried before the deadline.

    places: {file: places}, in the order to try them. A breakage is noticed when a test fails or the tests hang. When
    the command fails with no failing test in its report (a type check stopped it, or a signal), the breakage is
    excluded: neither noticed nor tried, as mutation tools treat a compile error. One at a time: runners use every core
    themselves, and from the extra load of a second run, tests that wait for something fail.
    """
    path = os.path.join(copy.dir, "report.xml")
    command = command.replace("{report}", path)
    results = {}
    for file, all_places in places.items():
        source = os.path.join(copy.base, file)
        with open(source, "rb") as f:
            original = f.read()
        noticed, excluded, picked = 0, 0, pick(all_places)
        try:
            for place in picked:
                with open(source, "wb") as f:
                    f.write(original[:place["start"]] + place["text"].encode() + original[place["end"]:])
                if os.path.exists(path):
                    os.remove(path)
                status = copy.run(command, min(10 + 4 * seconds, deadline - time.monotonic()))
                if status is None and time.monotonic() >= deadline:
                    return results  # cut off, not noticed
                if status is None or status and failed(path):
                    noticed += 1
                elif status:
                    excluded += 1
        finally:
            with open(source, "wb") as f:
                f.write(original)
        results[file] = (noticed, len(picked) - excluded, excluded)
    return results
