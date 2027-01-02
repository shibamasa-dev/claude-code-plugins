#!/usr/bin/env python3
"""Counts posts the way X counts them and says whether each one fits.

Usage: postcount.py <draft file> [--limit N]     (posts of a thread are separated by a line holding only ---)

The rules are X's own: https://docs.x.com/fundamentals/counting-characters and the ranges in twitter-text's
config/v3.json. After NFC normalization a character in WEIGHT_1 counts 1, every other one 2, an emoji sequence 2 and
a URL 23. This is simpler than twitter-text (KNOWN_TLDS is part of its list, ASCII URLs only), and where it cannot tell
whether X makes a link of something, it takes the larger count.

Exit status: 0 every post fits, 1 at least one is over, 2 the command or the file is unusable.
"""
import argparse
import re
import sys
import unicodedata

DEFAULT_LIMIT = 280
URL_LENGTH = 23
WEIGHT_1 = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))
# Under these X makes a link, 23 long: every two-letter one it lists, and the common longer ones. Text under any other
# ending is counted in full when that is more than 23, since X may leave it as text.
KNOWN_TLDS = frozenset((
    "com net org edu gov mil int info biz name pro dev app page blog cloud tech online site store shop news "
    "xyz wiki live design agency studio media tokyo club world life work works art eco games tools systems "
    "solutions network digital academy school ac ad ae af ag ai al am an ao aq ar as at au aw ax az ba bb bd "
    "be bf bg bh bi bj bl bm bn bo bq br bs bt bv bw by bz ca cc cd cf cg ch ci ck cl cm cn co cr cu cv cw cx "
    "cy cz de dj dk dm do dz ec ee eg eh er es et eu fi fj fk fm fo fr ga gb gd ge gf gg gh gi gl gm gn gp gq "
    "gr gs gt gu gw gy hk hm hn hr ht hu id ie il im in io iq ir is it je jm jo jp ke kg kh ki km kn kp kr kw "
    "ky kz la lb lc li lk lr ls lt lu lv ly ma mc md me mf mg mh mk ml mm mn mo mp mq mr ms mt mu mv mw mx my "
    "mz na nc ne nf ng ni nl no np nr nu nz om pa pe pf pg ph pk pl pm pn pr ps pt pw py qa re ro rs ru rw sa "
    "sb sc sd se sg sh si sj sk sl sm sn so sr ss st su sv sx sy sz tc td tf tg th tj tk tl tm tn to tp tr tt "
    "tv tw tz ua ug uk um us uy uz va vc ve vg vi vn vu wf ws ye yt za zm zw "
).split())

PATH = r"(?:/(?:[\w!*';:=+,.$%#\[\]\-~@|&/]*[\w=#/+\-])?)?(?:\?[\w!?*'@;:&=+$/%#\[\]\-.,~|]*[\w\-&=#/])?"
# X allows "_" in a subdomain, not in the name right before the top-level domain
DOMAIN = (r"(?:[a-z0-9](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\."
          r"(?P<tld>[a-z]{2,63})(?![a-z0-9@-])(?::\d+)?")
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
    """Returns (weighted length, what X may or may not turn into a link)."""
    text = unicodedata.normalize("NFC", post)
    total, unsure, i = 0, [], 0
    while i < len(text):
        m = URL.match(text, i)
        if m and m.group("tld").lower() in KNOWN_TLDS:
            total += URL_LENGTH
        elif m:
            total += max(URL_LENGTH, len(m.group()))
            unsure.append(m.group())
        elif SCHEME.match(text, i):  # a URL this script cannot read to its end: 23 for it, and the rest as text
            m = SCHEME.match(text, i)
            total += URL_LENGTH
        elif BARE.match(text, i):
            m = BARE.match(text, i)
            total += max(URL_LENGTH, len(m.group()))
            unsure.append(m.group())
        elif EMOJI.match(text, i):
            m = EMOJI.match(text, i)
            total += 2
        else:
            total += 1 if any(a <= ord(text[i]) <= b for a, b in WEIGHT_1) else 2
        i = m.end() if m else i + 1
    return total, unsure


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
        length, unsure = count(post)
        over = over or length > args.limit
        verdict = "OVER by %d" % (length - args.limit) if length > args.limit else "fits"
        print("post %d: %d / %d %s" % (n, length, args.limit, verdict))
        if unsure:
            print("  X may or may not make a link of these, the larger count was taken: " + ", ".join(unsure))
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
