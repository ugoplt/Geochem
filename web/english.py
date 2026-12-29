"""The files to download in English: the texts of english.json, {French: English}, as english.js reads them for the page."""

import json
import re
from functools import cache
from pathlib import Path

WORDS = json.loads((Path(__file__).parent / "english.json").read_text(encoding="utf-8"))
_NUMBER = r"([\d.,\u00a0\u202f ]*\d)"


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


def _pattern(french):
    pieces = re.split(r"(\{n?\})", _plain(french))
    return re.compile("".join(_NUMBER if p == "{n}" else "(.+?)" if p == "{}" else re.escape(p) for p in pieces), re.S), len("".join(pieces[::2]))


@cache
def _read():
    whole = {_plain(french): english for french, english in WORDS.items() if "{" not in french}
    patterns = sorted(((*_pattern(french), english) for french, english in WORDS.items() if "{" in french), key=lambda p: -p[1])
    # "{} sur {}" is in too many sentences to be tried before they are cut
    return whole, *([(found, english) for found, length, english in patterns if (length < 8) == loose] for loose in (False, True))


def _decimal(text):
    return re.sub(r"^([^\d]*[\d\s]*\d),(\d+\D*)$", r"\1.\2", text)


def _look(text):
    whole, patterns, _ = _read()
    return whole.get(text) or _matched(text, patterns)


def _matched(text, patterns):
    for found, english in patterns:
        if values := found.fullmatch(text):
            values = iter(values.groups())
            return re.sub(r"\{n?\}", lambda _: _decimal(_piece(next(values))), english)
    return None


def _together(pieces, end):
    """The pieces, with those that are known together left together."""
    whole, out = _read()[0], []
    while pieces:
        n = next((n for n in range(min(len(pieces), 8), 1, -1) if end.join(pieces[:n]) in whole), 1)
        out.append(end.join(pieces[:n]))
        pieces = pieces[n:]
    return out


def _split(text):
    """Several sentences, or the items of a list, one by one."""
    for cut, end in ((r"(?<=[.!?…]) (?=\S)", " "), (" : ", ": "), (", ", ", ")):
        pieces = _together(re.split(cut, text), " " if end == " " else cut)
        done = [_look(p) or _split(p) for p in pieces] if len(pieces) > 1 else []
        if any(done):
            return end.join(d or p for d, p in zip(done, pieces))
    if inside := re.fullmatch(r"(.+?) \((.+)\)", text, re.S):
        done = [_look(p) or _split(p) for p in inside.groups()]
        if any(done):
            return "{} ({})".format(*(d or p for d, p in zip(done, inside.groups())))
    return _matched(text, _read()[2])


def _piece(text):
    plain = _plain(text)
    return _look(plain) or _split(plain) or text


def in_english(text: str) -> str:
    """The text in English, or as it is when nothing is known of it."""
    before, inside, after = re.fullmatch(r"(\s*)(.*?)(\s*)", text, re.S).groups()
    asked = _plain(inside)
    found = _look(asked) or (": " + _piece(asked[2:]) if asked.startswith(": ") else _split(asked))
    return before + (found or re.sub(r" ([:;?!])(?=\s|$)", r"\1", _decimal(inside))) + after
