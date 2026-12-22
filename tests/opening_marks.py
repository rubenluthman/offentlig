"""The marks that open a text before a letter, and the letters with a mark that are held to their base letter after them (K24)."""
import unicodedata as ud

from fontTools.ttLib import TTFont

LEFT = "‘“_‚„"
FEATURES = {"default": {}, "ss03": {"ss03": True}}


def marked_letters(path):
    """(letter, base letter) for every encoded letter whose first decomposed character is a plain Latin letter."""
    cmap = TTFont(path).getBestCmap()
    out = []
    for code in sorted(cmap):
        text = chr(code)
        parts = ud.normalize("NFD", text)
        if len(parts) > 1 and ud.category(text)[0] == "L" and parts[0].isascii() and parts[0].isalpha() and ord(parts[0]) in cmap:
            out.append((text, parts[0]))
    return out
