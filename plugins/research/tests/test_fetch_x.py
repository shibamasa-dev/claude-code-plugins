#!/usr/bin/env python3
"""Tests of read-x-article's fetch_x.py, offline.

The fixtures keep the exact shape of real fxtwitter responses (keys, block types, entityMap entries, inline style
ranges); every author, handle, id, URL and text in them is fictional. fxtwitter_not_found.json is a real 404 body.
Expected values below are written from the fixtures, not from the script's output.
Every run uses LC_ALL=C and PYTHONIOENCODING=ascii, as on a console that is not UTF-8, so non-ASCII output
must still come out as UTF-8.
Run: python3 tests/test_fetch_x.py
"""

import http.server
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "skills" / "read-x-article" / "scripts" / "fetch_x.py"
FIX = HERE / "fixtures" / "read-x-article"
URL = "https://x.com/example_dev/status/1910000000000000001?s=20"


def run(*args, api_base=None):
    env = {k: v for k, v in os.environ.items() if k not in ("LANG", "LC_CTYPE", "PYTHONUTF8")}
    env.update(LC_ALL="C", PYTHONIOENCODING="ascii")
    if api_base:
        env["FETCH_X_API_BASE"] = api_base
    # not -I: isolated mode would ignore PYTHONIOENCODING
    p = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, timeout=60)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


def from_file(name, url=URL):
    return run("--response-file", str(FIX / name), url)


class ArticleWithCode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.out, cls.err = from_file("fxtwitter_article_code.json")

    def test_exits_zero(self):
        self.assertEqual(self.rc, 0, self.err)

    def test_header_has_title_author_date_and_source(self):
        head = self.out.split("\n---\n", 1)[0]
        self.assertTrue(head.startswith("# Getting started with Quill\n"))
        self.assertIn("Example Dev (@example_dev)", head)
        self.assertIn("2026-05-20", head)
        self.assertIn("https://x.com/example_dev/status/1910000000000000001", head)

    def test_prints_every_block_in_order(self):
        # one fragment per block of fixtures/read-x-article/fxtwitter_article_code.json, in block order
        fragments = [
            "Quill is a small command-line notebook.",
            "Everything below runs on macOS or Linux",
            "\n---\n",
            "## Prerequisites",
            "- macOS or Linux",
            "- Python 3.9 or newer",
            "- A git remote you can push to",
            "\n---\n",
            "## Step 1: Install",
            "Run the installer:",
            "curl -fsSL https://get.example.dev/quill/install.sh | sh",
            "The installer puts a single quill binary",
            "\n---\n",
            "## Step 2: Connect a remote",
            "Point Quill at the folder and the remote:",
            "quill init ~/notes",
            "The full list of flags is in the reference",
            "Expected output:",
            "0 notes to push, 0 to pull",
            "\n---\n",
            "## Step 3: Configure",
            "1. Open ",
            "2. Create a token with read and write access",
            "3. Save it in the config file shown below",
            'token_env = "QUILL_TOKEN"',
            "メモの本文は UTF-8 のまま保存されます。日本語のファイル名も使えます。",
            "\n---\n",
            "## Daily commands",
            '- Add a note: "quill add standup"',
            "- Ask a teammate:",
            '- Search: "quill grep deadline"',
            "Questions go to ",
            "End of guide: QUILL-SENTINEL-LAST",
        ]
        pos = 0
        for frag in fragments:
            i = self.out.find(frag, pos)
            self.assertGreaterEqual(i, 0, "missing or out of order after offset %d: %r" % (pos, frag))
            pos = i + len(frag)

    def test_code_blocks_are_printed_verbatim(self):
        blocks = [
            "```shell\ncurl -fsSL https://get.example.dev/quill/install.sh | sh\n```",
            "```shell\nquill init ~/notes --remote ssh://code.example.com/sample/notes.git\nquill sync --dry-run\n```",
            "```shell\n✓ Linked ~/notes → sample/notes (main)\n  0 notes to push, 0 to pull\n```",
            '```toml\n[remote]\nurl = "ssh://code.example.com/sample/notes.git"\ntoken_env = "QUILL_TOKEN"\n```',
        ]
        for block in blocks:
            self.assertIn("\n" + block + "\n", self.out)
        fences = [line for line in self.out.splitlines() if line.startswith("```")]
        self.assertEqual(len(fences), 2 * len(blocks))

    def test_links_and_mentions_become_markdown_links(self):
        for link in [
            "[python.example.org](http://python.example.org)",  # LINK entity without entityKey, also in data.urls
            "[code.example.com/new](https://code.example.com/new)",
            "[https://docs.example.dev/quill/flags](https://docs.example.dev/quill/flags)",
            "[code.example.com/settings/tokens](https://code.example.com/settings/tokens)",
            '"quill share [@sample_writer](https://x.com/sample_writer)"',
            "Questions go to [@example_dev](https://x.com/example_dev) or the issue tracker at "
            "[code.example.com/sample/quill/issues](https://code.example.com/sample/quill/issues).",
        ]:
            self.assertIn(link, self.out)
        self.assertNotIn("[[", self.out)  # a range in both entityMap and data.urls is linked once

    def test_lists_cover_image(self):
        self.assertTrue(self.out.rstrip().endswith("## Images\n\n1. https://pbs.twimg.com/media/ExAmpleCoverA.jpg"))


class ArticleWithMedia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.out, cls.err = from_file("fxtwitter_article_media.json")

    def test_media_embedded_posts_and_emoji_in_order(self):
        self.assertEqual(self.rc, 0, self.err)
        fragments = [
            "Release notes, May 2026",
            "[Embedded post](https://x.com/i/status/1920000000000000301)",
            "[Embedded post](https://x.com/i/status/1920000000000000302)",
            "## Faster sync for everyone (more coming 🚀)",
            "![image](https://pbs.twimg.com/media/ExAmpleMedia1.jpg)",
            "[Read the details](https://example.dev/blog/incremental-sync).",  # LINK with no data.urls
            "[Embedded post](https://x.com/i/status/1920000000000000303)",
            # an emoji outside the BMP comes before these ranges: offsets count code points
            "🎉 Thanks to sample_writer and the docs team: guides now live at "
            "[docs.example.dev](https://docs.example.dev/) and the CLI source at "
            "[code.example.com/sample/quill](https://code.example.com/sample/quill).",
            "![image](https://pbs.twimg.com/media/ExAmpleMedia2.jpg)",
            "Follow [@example_dev](https://x.com/example_dev) and [@sample_writer](https://x.com/sample_writer) "
            "for updates. RELEASE-SENTINEL-LAST",
        ]
        pos = 0
        for frag in fragments:
            i = self.out.find(frag, pos)
            self.assertGreaterEqual(i, 0, "missing or out of order after offset %d: %r" % (pos, frag))
            pos = i + len(frag)

    def test_lists_every_image(self):
        images = self.out.split("## Images\n", 1)[1].split()
        self.assertEqual(images, ["1.", "https://pbs.twimg.com/media/ExAmpleCoverB.jpg",
                                  "2.", "https://pbs.twimg.com/media/ExAmpleMedia1.jpg",
                                  "3.", "https://pbs.twimg.com/media/ExAmpleMedia2.jpg"])


class CodeBlock(unittest.TestCase):
    def test_fence_is_longer_than_backticks_inside(self):
        # no real article sampled had code-block blocks; this uses Draft.js's plain block shape
        body = ('{"code":200,"tweet":{"author":{},"article":{"title":"t","content":{"entityMap":[],"blocks":['
                '{"type":"code-block","text":"before"},{"type":"code-block","text":"```"},'
                '{"type":"code-block","text":"after"}]}}}}')
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write(body)
        try:
            rc, out, err = run("--response-file", f.name, URL)
        finally:
            os.unlink(f.name)
        self.assertEqual(rc, 0, err)
        self.assertIn("\n````\nbefore\n```\nafter\n````\n", out)


class RegularPost(unittest.TestCase):
    def test_prints_text_and_photos(self):
        rc, out, err = from_file("fxtwitter_post.json", "https://twitter.com/example_dev/status/1930000000000000001")
        self.assertEqual(rc, 0, err)
        self.assertIn("\nQuill 2.0 is out: incremental sync, a new grep command and Windows support. "
                      "ノートの同期が速くなりました。\n", out)
        self.assertIn("Example Dev (@example_dev)", out)
        self.assertIn("2026-06-01", out)
        self.assertIn("1. https://pbs.twimg.com/media/ExAmplePhoto1.jpg?name=orig\n"
                      "2. https://pbs.twimg.com/media/ExAmplePhoto2.jpg?name=orig", out)


class Failures(unittest.TestCase):
    def assertOneLine(self, rc, out, err, want):
        self.assertEqual(rc, want)
        self.assertEqual(out, "")
        self.assertEqual(len(err.strip().splitlines()), 1, err)

    def test_not_found_json_exits_1(self):
        self.assertOneLine(*from_file("fxtwitter_not_found.json"), want=1)

    def test_json_error_or_malformed_post_exits_3(self):
        # only fxtwitter's explicit 404 means the post is gone; an upstream error must leave the fallback open
        for body in ('{"code":500,"message":"API_FAIL","tweet":null}', "{}", "[]", '{"code":200,"tweet":[1]}',
                     '{"code":200,"tweet":{"article":{"content":{"blocks":[1]}}}}'):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                f.write(body)
            try:
                self.assertOneLine(*run("--response-file", f.name, URL), want=3)
            finally:
                os.unlink(f.name)

    def test_html_page_instead_of_json_exits_3(self):
        # fxtwitter serves some missing posts as status 200 and its HTML page; so does a block page
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
            f.write('<!DOCTYPE html><html><head><meta property="og:title" content="FxTwitter"/></head></html>')
        try:
            self.assertOneLine(*run("--response-file", f.name, URL), want=3)
        finally:
            os.unlink(f.name)

    def serve(self, status, body, length=None):
        """Run the script against a local server that answers every GET with status and body."""

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body) if length is None else length))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            return run(URL, api_base="http://127.0.0.1:%d" % server.server_port)
        finally:
            server.shutdown()
            server.server_close()

    def test_http_404_exits_1(self):
        self.assertOneLine(*self.serve(404, (FIX / "fxtwitter_not_found.json").read_bytes()), want=1)

    def test_cut_short_404_answer_exits_3(self):
        body = (FIX / "fxtwitter_not_found.json").read_bytes()
        self.assertOneLine(*self.serve(404, body[:10], length=len(body)), want=3)

    def test_cut_short_response_exits_3(self):
        body = (FIX / "fxtwitter_article_code.json").read_bytes()
        self.assertOneLine(*self.serve(200, body[:4000], length=len(body)), want=3)

    def test_unreachable_api_exits_3(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
        port = server.server_port
        server.server_close()  # nothing listens on this port any more
        self.assertOneLine(*run(URL, api_base="http://127.0.0.1:%d" % port), want=3)

    def test_not_a_status_url_exits_2(self):
        self.assertOneLine(*run("https://example.com/example_dev/1910000000000000001"), want=2)


class Rows(unittest.TextTestResult):
    """Prints one run-all.sh verdict row per test on stdout; failure details still go to stderr."""

    def row(self, test, verdict):
        print("  %s.%s -> %s (expect ok)" % (type(test).__name__, test._testMethodName, verdict), flush=True)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.row(test, "ok")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.row(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self.row(test, "error")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.row(test, "skipped")


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Rows, verbosity=0))
