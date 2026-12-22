"""This font's accent marks, punctuation and feature lists, and the pairs whose diaeresis keeps less than the floor."""

FLOOR = 30
ACCENT_SLACK = 2
TOP_MARKS = "́̀̂̄̃̆̈̌"
CLOSING_PUNCTUATION = ")]}?!'\"’”»›"
OPENING_PUNCTUATION = "([{¿¡'\"‘“«‹"
# The diaeresis of ï ḯ and the typed ị̈ ɨ̈ against tall letters H l i b k h d keeps 8 units only in ExtraBold and Black Italic;
# everywhere else the 30-unit floor applies.
DIAERESIS_TALL = {char: (8, "Hlibkhd") for char in ("ï", "ḯ", "ị\u0308", "ɨ\u0308")}
# The diaeresis of ï ḯ and typed ị̈ ɨ̈ is held to 8 units only next to H l i b k h d in ExtraBold and Black Italic.
DIAERESIS_FLOOR = {char: neighbours for char, (_floor, neighbours) in DIAERESIS_TALL.items()}
FEATURE_SETS = {"default": {}, "ss03": {"ss03": True}, "cv04": {"cv04": True}}
DIAERESIS_MIN = 8


def diaeresis_twin(text):
    """The typed `ị` and `ɨ` with a diaeresis kern like `ï` (test_spacing.py compares them), so they share its exceptions."""
    return "ï" if len(text) == 2 and text[1] == "\u0308" else text


def diaeresis_pair(a, b, weight, italic):
    """True for the pairs of ï ḯ ị̈ ɨ̈ with H l i b k h d in ExtraBold and Black Italic, which keep 8 units."""
    if not (italic and weight in ("ExtraBold", "Black")):
        return False
    ta, tb = diaeresis_twin(a), diaeresis_twin(b)
    return (ta in DIAERESIS_FLOOR and b in DIAERESIS_FLOOR[ta]) or (tb in DIAERESIS_FLOOR and a in DIAERESIS_FLOOR[tb])
