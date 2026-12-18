"""Part 5 Desk: what the Desk staging adds to a method video. She sits at Desk Corner and tells what a source says; a
number she says that the source has gets a fact card. Plain Python, no Blender."""
import re

import grounded
import visuals


def _said(line):
    import method
    return method._said(line)


def backed(line, text, title=""):
    """The numbers a script line says that are in the source, in the order said ([] = none, or the line has a number or a
    study the source doesn't back: then nothing of it goes on a card)."""
    said = _said(line)
    if not text or not said:
        return []
    import method
    if not method._figure(said) or grounded.problems([said], text, title):
        return []
    have = grounded._numbers(text) | grounded._numbers(re.sub(r"(?<=\d) (?=\d{3}\b)", "", text))
    stated = grounded._stated(said)
    out = []
    for n, _, _ in visuals._numbers(grounded._plain(said)):
        n = abs(n)
        if n in have and n in stated and n not in out:
            out.append(n)
    return out


def cards(lines, text, title=""):
    """How many script lines have a number from the source: the Desk's score counts them."""
    return sum(bool(backed(ln, text, title)) for ln in lines) if text else 0
