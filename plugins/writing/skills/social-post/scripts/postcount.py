#!/usr/bin/env python3
"""Counts posts the way X counts them and says whether each one fits.

Usage: postcount.py <draft file> [--limit N]     (posts of a thread are separated by a line holding only ---)

The rules are X's own: https://docs.x.com/fundamentals/counting-characters and the ranges in twitter-text's
config/v3.json. After NFC normalization a character in WEIGHT_1 counts 1, every other one 2, an emoji sequence 2 and
a URL 23. Where this is simpler than twitter-text (no list of top-level domains, ASCII URLs only) it counts more than
X does, not less, so a post it passes is not over the limit on X.

Exit status: 0 every post fits, 1 at least one is over, 2 the command or the file is unusable.
"""
import argparse
import re
import sys
import unicodedata

DEFAULT_LIMIT = 280
URL_LENGTH = 23
WEIGHT_1 = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))

PATH = r"(?:/(?:[\w!*';:=+,.$%#\[\]\-~@|&/]*[\w=#/+\-])?)?(?:\?[\w!?*'@;:&=+$/%#\[\]\-.,~|]*[\w\-&=#/])?"
DOMAIN = r"(?:[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}(?![a-z0-9@-])(?::\d+)?"
FLAGS = re.ASCII | re.IGNORECASE
URL = re.compile(r"https?://" + DOMAIN + PATH, FLAGS)
SCHEME = re.compile(r"https?://", FLAGS)
# A name X turns into a link although it has no https:// in front: example.com, but also README.md
BARE = re.compile(r"(?<![a-z0-9@$#_./-])" + DOMAIN + PATH, FLAGS)

EMOJI_BASE = ("[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2190-\u21ff\u2300-\u23ff\u24c2\u25a0-\u27bf\u2900-\u297f"
              "\u2b00-\u2bff\u3030\u303d\u3297\u3299\U0001f000-\U0001faff]")
EMOJI_ONE = EMOJI_BASE + "\ufe0f?[\U0001f3fb-\U0001f3ff]?[\U000e0020-\U000e007f]*"
EMOJI = re.compile("[\U0001f1e6-\U0001f1ff]{2}|[0-9#*]\ufe0f?\u20e3|" + EMOJI_ONE + "(?:\u200d" + EMOJI_ONE + ")*")


def count(post):
    """Returns (weighted length, names without https:// that were counted as links)."""
    text = unicodedata.normalize("NFC", post)
    total, bare, i = 0, [], 0
    while i < len(text):
        m = URL.match(text, i)
        if m:
            total += URL_LENGTH
        elif SCHEME.match(text, i):  # a URL this script cannot read to its end: 23 for it, and the rest as text
            m = SCHEME.match(text, i)
            total += URL_LENGTH
        elif BARE.match(text, i):
            m = BARE.match(text, i)
            total += max(URL_LENGTH, len(m.group()))
            bare.append(m.group())
        elif EMOJI.match(text, i):
            m = EMOJI.match(text, i)
            total += 2
        else:
            total += 1 if any(a <= ord(text[i]) <= b for a, b in WEIGHT_1) else 2
        i = m.end() if m else i + 1
    return total, bare


def split_posts(text):
    return [p.strip() for p in re.split(r"^---[ \t]*$", text, flags=re.M) if p.strip()]


def limit(value):
    """An unset setting reaches the command as an empty string or as the literal ${user_config...} placeholder."""
    if not value.strip() or value.startswith("${"):
        return DEFAULT_LIMIT
    try:
        number = float(value)  # a number setting may arrive as 280 or 280.0
        if number >= 1 and number == int(number):
            return int(number)
    except (ValueError, OverflowError):
        pass
    raise argparse.ArgumentTypeError("%r is not a whole number above 0" % value)


def main():
    p = argparse.ArgumentParser(description="Count posts the way X counts them.")
    p.add_argument("draft", help="text file; the posts of a thread are separated by a line holding only ---")
    p.add_argument("--limit", type=limit, default=DEFAULT_LIMIT, help="weighted limit per post (default 280)")
    args = p.parse_args()
    try:
        with open(args.draft, encoding="utf-8-sig") as f:
            posts = split_posts(f.read())
    except (OSError, UnicodeDecodeError) as e:
        p.error("cannot read the draft: %s" % e)
    if not posts:
        p.error("no post in %s" % args.draft)
    over = False
    for n, post in enumerate(posts, 1):
        length, bare = count(post)
        over = over or length > args.limit
        verdict = "OVER by %d" % (length - args.limit) if length > args.limit else "fits"
        print("post %d: %d / %d %s" % (n, length, args.limit, verdict))
        if bare:
            print("  counted as links (X links names that look like a domain): " + ", ".join(bare))
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
