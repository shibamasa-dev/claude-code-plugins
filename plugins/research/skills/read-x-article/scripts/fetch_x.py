#!/usr/bin/env python3
"""Print an X post or X Article as Markdown, fetched from the fxtwitter API.

Usage:
  python3 fetch_x.py <x.com or twitter.com status URL>
  python3 fetch_x.py --response-file <saved fxtwitter JSON> <url>   (offline: read the response from a file)

Exit codes:
  0  printed the post
  1  fxtwitter answered that the post does not exist or was deleted
  2  the argument is not an X status URL
  3  the fetch itself failed (network, timeout, a cut-short or non-JSON response, any other fxtwitter error);
     the caller may try another source

Standard library only; runs on Python 3.9. FETCH_X_API_BASE overrides https://api.fxtwitter.com.
"""

import argparse
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

API_BASE = os.environ.get("FETCH_X_API_BASE", "https://api.fxtwitter.com").rstrip("/")
STATUS_URL = re.compile(
    r"^https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/([A-Za-z0-9_]+)/status(?:es)?/(\d+)", re.IGNORECASE)
LIST_PREFIX = {"unordered-list-item": "- ", "blockquote": "> "}
HEADER_PREFIX = {"header-one": "# ", "header-two": "## ", "header-three": "### "}

EXIT_NOT_FOUND, EXIT_USAGE, EXIT_FETCH = 1, 2, 3


class Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def parse_url(url):
    m = STATUS_URL.match(url.strip())
    if not m:
        raise Failure(EXIT_USAGE, "not an x.com or twitter.com status URL: %s" % url)
    return m.group(1), m.group(2)


def decode(body):
    """Turn an fxtwitter body into its tweet object, or raise Failure."""
    try:
        data = json.loads(body)
    except ValueError:
        # fxtwitter serves some missing posts as its HTML page with status 200, but a block page or an
        # interstitial looks the same, so this is not proof that the post is gone
        raise Failure(EXIT_FETCH, "fxtwitter did not return JSON")
    if not isinstance(data, dict):
        raise Failure(EXIT_FETCH, "fxtwitter returned unexpected JSON")
    if data.get("tweet"):
        return data["tweet"]
    if data.get("code") == 404:  # fxtwitter's answer for a missing or deleted post
        raise Failure(EXIT_NOT_FOUND, "post not found or deleted (fxtwitter: %s)" % data.get("message"))
    # any other answer without a post (an upstream error, an empty object) says nothing about the post
    raise Failure(EXIT_FETCH, "fxtwitter returned no post (code %s: %s)" % (data.get("code"), data.get("message")))


def fetch(user, status_id):
    req = urllib.request.Request("%s/%s/status/%s" % (API_BASE, user, status_id),
                                 headers={"User-Agent": "fetch_x (claude-code-plugins research)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return decode(res.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise Failure(EXIT_FETCH, "fxtwitter returned HTTP %d" % e.code)
        try:
            body = e.read().decode("utf-8", "replace")
        except (http.client.HTTPException, OSError) as err:
            raise Failure(EXIT_FETCH, "could not read fxtwitter's 404 answer: %s" % err)
        return decode(body)
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        raise Failure(EXIT_FETCH, "could not reach fxtwitter: %s" % getattr(e, "reason", e))


# ------------------------------------------------------------------ X Article (Draft.js blocks)

def inline(block, entities):
    """Block text with links and mentions turned into Markdown. Offsets count code points."""
    text = block.get("text", "")
    spans = []  # (start, end, replacement); the first span claiming a range wins

    def add(start, end, replacement):
        if 0 <= start < end <= len(text) and all(end <= s or start >= e for s, e, _ in spans):
            spans.append((start, end, replacement))

    for r in block.get("entityRanges", []):
        ent = entities.get(str(r.get("key")), {})
        if ent.get("type") == "LINK" and ent.get("data", {}).get("url"):
            s = r["offset"]
            add(s, s + r["length"], "[%s](%s)" % (text[s:s + r["length"]], ent["data"]["url"]))
    data = block.get("data") or {}
    for u in data.get("urls", []):
        target = u["text"] if re.match(r"^[a-z]+://", u["text"]) else "https://" + u["text"]
        add(u["fromIndex"], u["toIndex"], "[%s](%s)" % (u["text"], target))
    for m in data.get("mentions", []):
        add(m["fromIndex"], m["toIndex"], "[@%s](https://x.com/%s)" % (m["text"], m["text"]))
    for s, e, rep in sorted(spans, reverse=True):
        text = text[:s] + rep + text[e:]
    return text.rstrip()


def atomic(block, entities, media):
    out = []
    for r in block.get("entityRanges", []):
        ent = entities.get(str(r.get("key")), {})
        kind, data = ent.get("type"), ent.get("data", {})
        if kind == "MARKDOWN":
            out.append(data.get("markdown", "").strip("\n"))
        elif kind == "DIVIDER":
            out.append("---")
        elif kind == "TWEET":
            out.append("[Embedded post](https://x.com/i/status/%s)" % data.get("tweetId"))
        elif kind == "MEDIA":
            for item in data.get("mediaItems", []):
                url = media.get(str(item.get("mediaId")))
                out.append("![image](%s)" % url if url else "[media %s]" % item.get("mediaId"))
    return "\n\n".join(out)


def media_url(m):
    return (m.get("media_info") or {}).get("original_img_url")


def article_body(article):
    content = article.get("content") or {}
    entities = {str(e["key"]): e.get("value", {}) for e in content.get("entityMap", [])}
    media = {str(m.get("media_id")): media_url(m) for m in article.get("media_entities") or [] if media_url(m)}
    parts = []  # (kind, text); consecutive list items of one kind are joined without a blank line
    number = 0
    code = None
    for block in content.get("blocks", []):
        kind = block.get("type", "unstyled")
        if kind == "code-block":
            if code is None:
                code = []
                parts.append(("code", code))
            code.append(block.get("text", ""))
            continue
        code = None
        number = number + 1 if kind == "ordered-list-item" else 0
        if kind == "atomic":
            text = atomic(block, entities, media)
        else:
            text = inline(block, entities)
            if not text.strip():
                continue
            if kind == "ordered-list-item":
                text = "%d. %s" % (number, text)
            else:
                text = HEADER_PREFIX.get(kind, LIST_PREFIX.get(kind, "")) + text
        if text:
            parts.append((kind, text))
    lines = []
    prev = None
    for kind, text in parts:
        if kind == "code":
            code = "\n".join(text)
            runs = re.findall(r"`+", code)
            fence = "`" * max([3] + [len(r) + 1 for r in runs])  # longer than any backtick run inside
            text = "%s\n%s\n%s" % (fence, code, fence)
        if lines:
            same_list = kind == prev and kind in ("unordered-list-item", "ordered-list-item", "blockquote")
            lines.append("\n" if same_list else "\n\n")
        lines.append(text)
        prev = kind
    return "".join(lines)


# ------------------------------------------------------------------ output

def posted(tweet):
    ts = tweet.get("created_timestamp")
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return tweet.get("created_at", "")


def render(tweet, source_url):
    author = tweet.get("author") or {}
    who = "%s (@%s)" % (author.get("name", ""), author.get("screen_name", ""))
    article = tweet.get("article")
    images = []
    if article:
        title = (article.get("title") or "").strip() or "X Article by " + who
        body = article_body(article)
        images = [u for u in [media_url(article.get("cover_media") or {})] if u]
        images += [media_url(m) for m in article.get("media_entities") or [] if media_url(m)]
    else:
        title = "Post by " + who
        body = tweet.get("text", "")
        images = [p.get("url") for p in (tweet.get("media") or {}).get("photos") or [] if p.get("url")]
    out = ["# " + title, "",
           "- Source: " + (tweet.get("url") or source_url),
           "- Author: " + who,
           "- Posted: " + posted(tweet),
           "- Kind: " + ("X Article" if article else "long post" if tweet.get("is_note_tweet") else "post"),
           "", "---", "", body]
    if images:
        out += ["", "## Images", ""] + ["%d. %s" % (i, u) for i, u in enumerate(images, 1)]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Print an X post or X Article as Markdown via fxtwitter.")
    ap.add_argument("url", help="x.com or twitter.com status URL")
    ap.add_argument("--response-file", help="read a saved fxtwitter JSON response instead of fetching")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # LANG may be unset; posts carry emoji and non-Latin text
    try:
        user, status_id = parse_url(args.url)
        if args.response_file:
            with open(args.response_file, encoding="utf-8") as f:
                tweet = decode(f.read())
        else:
            tweet = fetch(user, status_id)
        try:
            out = render(tweet, args.url)
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise Failure(EXIT_FETCH, "fxtwitter returned an unexpected response shape: %r" % e)
        sys.stdout.write(out)
    except Failure as e:
        print("fetch_x: %s" % e, file=sys.stderr)
        return e.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
