"""postcount.py against the counts X publishes.

Cases marked "conformance" take their text and expected length from twitter-text's conformance/validate.yml
(WeightedTweetsWithDiscountedEmojiCounterTest), not from this script; see THIRD-PARTY-NOTICES.md.
"""
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "social-post", "scripts", "postcount.py")
FAMILY = "👨\u200d👩\u200d👧\u200d👦"


def run(text, *args):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "draft.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return subprocess.run([sys.executable, SCRIPT, path, *args], capture_output=True, text=True, encoding="utf-8",
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"))


class PostCount(unittest.TestCase):
    def length(self, text):
        return int(run(text).stdout.split()[2])

    def test_conformance_lengths(self):
        for text, want in (
            ("Hi http://test.co", 26),
            ("http://test.co", 23),
            ("A\u0301B", 2),
            ("H🐱☺" + FAMILY, 7),
            ("😷👾😡🔥💩", 10),
            ("🙋🏽👨\u200d🎤", 4),
            ("1\u20e3", 2),
            ("Unicode 9.0 emoji: 🤠; 💃; 💃🏾", 29),
            (FAMILY * 140, 280),
            ("randomurl" * 6 + "randomurls.com", 68),
        ):
            with self.subTest(text[:40]):
                self.assertEqual(self.length(text), want)

    def test_japanese_is_over_at_half_the_length(self):
        fits = run("今日の変更点" * 23 + "です")
        self.assertEqual((fits.returncode, fits.stdout), (0, "post 1: 280 / 280 fits\n"))
        over = run("今日の変更点" * 23 + "です。")
        self.assertEqual((over.returncode, over.stdout), (1, "post 1: 282 / 280 OVER by 2\n"))

    def test_url_ends_where_the_japanese_text_goes_on(self):
        self.assertEqual(self.length("https://example.com/aを見て"), 23 + 6)
        self.assertEqual(self.length("https://example.comを見て"), 23 + 6)

    def test_name_that_looks_like_a_domain_is_counted_and_named(self):
        r = run("See README.md")
        self.assertEqual(r.stdout.splitlines()[0], "post 1: 27 / 280 fits")
        self.assertIn("README.md", r.stdout.splitlines()[1])

    def test_url_under_an_unknown_ending_is_counted_in_full(self):
        r = run("a" * 250 + " https://example.invalid/" + "b" * 30)
        self.assertEqual((r.returncode, r.stdout.splitlines()[0]), (1, "post 1: 305 / 280 OVER by 25"))
        self.assertIn("example.invalid", r.stdout.splitlines()[1])
        self.assertEqual(self.length("https://example.CO.jp/" + "b" * 300), 23)

    def test_underscore_is_allowed_in_a_subdomain_only(self):
        r = run("a" * 250 + " https://ex_ample.com/" + "b" * 30)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(self.length("https://my_site.example.com/" + "b" * 300), 23)

    def test_mail_address_and_version_are_not_links(self):
        self.assertEqual(self.length("me" + "@a.com v1.2.3"), 15)

    def test_each_post_of_a_thread_is_counted(self):
        r = run("one\n---\n" + "あ" * 141 + "\n---\nthree\n")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "post 1: 3 / 280 fits\npost 2: 282 / 280 OVER by 2\npost 3: 5 / 280 fits\n")

    def test_limit_setting(self):
        for value, want in (("", 280), ("${user_config.post_char_limit}", 280), ("25000", 25000), ("500.0", 500)):
            with self.subTest(value):
                self.assertIn("/ %d fits" % want, run("a", "--limit", value).stdout)
        for value in ("0", "abc", "-5", "1.5", "inf", "nan"):
            with self.subTest(value):
                self.assertEqual(run("a", "--limit=" + value).returncode, 2)

    def test_empty_draft_is_an_error_not_a_pass(self):
        self.assertEqual(run("\n---\n").returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
