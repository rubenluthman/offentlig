"""Kerning groups and spacing of the glyphs and alternates added since Public Sans.

Every letter and every letter alternate belongs to a kerning group on both sides (or is named in `EXEMPT` with a
reason), and the pairs that were fixed keep their targets: the right side of ẞ follows B and its left side H, Ĳ ĳ ŉ
follow the letters they are made of, `G.cv03` closes like O, the old-style 7 clears a colon, the hook of ƈ clears the
bar of T, and the marks of ǐ ǰ ḯ ǒ ě ḻ ṟ ṯ (and the diaeresis of ï ő) keep a gap to their neighbours. Accented lowercase letters clear the arm of T V W Y.
"""
import unicodedata

import pytest

from accent_lists import CLOSING_PUNCTUATION, DIAERESIS_TALL, OPENING_PUNCTUATION
from conftest import ALL_FONTS, ALL_IDS, MASTERS, static_path
from floor import glyph_contours, pair_distance, static_floor
from spans import shaper
from ufo import source, ufo_glyph_name

MASTER_FONTS = [("Thin", False), ("Regular", False), ("Black", False), ("Thin", True), ("Regular", True), ("Black", True)]
MASTER_IDS = [f"{w}{'-italic' if i else ''}" for w, i in MASTER_FONTS]

# Letters (and letter alternates) that are deliberately left without a kerning group.
EXEMPT = {
    "Ezh": "rare Latin letter, no kerning group upstream; spacing is by side bearings",
    "Ezhcaron": "rare Latin letter, no kerning group upstream; spacing is by side bearings",
    "ezh": "rare Latin letter, no kerning group upstream; spacing is by side bearings",
    "ezhcaron": "rare Latin letter, no kerning group upstream; spacing is by side bearings",
    "Ohm": "unit sign, not a letter of running text",
    "pi": "Greek letter used as a maths symbol",
    "florin": "currency sign",
    "literSign": "unit sign",
    "dcroat": "inherited from Public Sans without a right-hand group",
    "Ldot": "inherited from Public Sans: the italic masters have no right-hand group",
    "Ldot.ss03": "inherited from Public Sans: the italic masters have no right-hand group",
    "ldot": "inherited from Public Sans: the italic masters have no right-hand group",
    "ldot.ss03": "inherited from Public Sans: the italic masters have no right-hand group",
    "ldot.ss02": "follows ldot: the italic masters have no right-hand group",
    "ldot.ss02.ss03": "follows ldot: the italic masters have no right-hand group",
    "figurespace": "space, no outline: it kerns with nothing, so it has no kerning group",
    "punctuationspace": "space, no outline: it kerns with nothing, so it has no kerning group",
    "thinspace": "space, no outline: it kerns with nothing, so it has no kerning group",
    "narrownbspace": "space, no outline: it kerns with nothing, so it has no kerning group",
}


def kerned_letters(font):
    """Encoded letters, and the cv / ss alternates of a letter."""
    letters = set()
    for glyph in font:
        if glyph.unicodes and unicodedata.category(chr(glyph.unicodes[0])) in ("Lu", "Ll"):
            letters.add(glyph.name)
    alternates = {
        n for n in font.keys() if (".cv" in n or ".ss" in n) and n.split(".")[0] in letters
    }
    return letters | alternates


@pytest.mark.parametrize("master", MASTERS)
def test_every_letter_and_letter_alternate_is_in_a_kern1_and_a_kern2_group(master):
    font = source(master)
    kern1 = {g for name, members in font.groups.items() if name.startswith("public.kern1.") for g in members}
    kern2 = {g for name, members in font.groups.items() if name.startswith("public.kern2.") for g in members}
    missing = sorted(n for n in kerned_letters(font) if (n not in kern1 or n not in kern2) and n not in EXEMPT)
    assert missing == []


def test_the_exempt_letters_all_exist():
    names = set(source("Regular").keys())
    assert [n for n in EXEMPT if n not in names] == []


@pytest.mark.parametrize("master", MASTERS)
def test_new_groups_hold_what_they_should(master):
    font = source(master)
    groups = font.groups
    assert "G.cv03" not in groups["public.kern1.G"]
    assert "G.cv03" in groups["public.kern1.Gcv03"] and "G.cv03" in groups["public.kern2.O"]
    assert "seven.osf" not in groups["public.kern2.seven"]
    assert groups["public.kern2.sevenosf"] == ["seven.osf"]
    assert "Germandbls" in groups["public.kern1.B"] and "Germandbls" in groups["public.kern2.N"]


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_eszett_kerns_like_b_on_the_right_and_like_h_on_the_left(weight, italic):
    s = shaper(weight, italic)
    for right in "TVYA":
        assert s.kern("ẞ" + right) == s.kern("B" + right)
    assert s.kern("ẞT") < 0 and s.kern("ẞY") < 0
    for left in "TVYAL":
        assert s.kern(left + "ẞ") == s.kern(left + "H")


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_ij_ligatures_kern_like_the_letters_they_are_made_of(weight, italic):
    s = shaper(weight, italic)
    for right in "AOTVYaoy.":
        assert s.kern("Ĳ" + right) == s.kern("J" + right)
        assert s.kern("ĳ" + right) == s.kern("j" + right)
        assert s.kern("ŉ" + right) == s.kern("n" + right)
    for left in "AOTVYaoy.":
        assert s.kern(left + "Ĳ") == s.kern(left + "I")
        assert s.kern(left + "ĳ") == s.kern(left + "i")
        assert s.kern(left + "ŉ") == s.kern(left + "’")
    assert s.kern("ĲA") < 0


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_round_g_closes_like_o_next_to_a_period_and_an_a(weight, italic):
    s = shaper(weight, italic)
    for right in ".A":
        assert abs(s.gap("G" + right, {"cv03": True}) - s.gap("O" + right)) <= 25


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_oldstyle_seven_clears_a_colon(weight, italic):
    s = shaper(weight, italic)
    assert s.gap(":7", {"onum": True}) >= 30
    assert s.gap(":7", {"onum": True, "ss03": True}) >= 30


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_lining_seven_keeps_its_colon_kerning(weight, italic):
    """The lining 7 and the old-style 7 start from the same pairs; only the colon differs."""
    s = shaper(weight, italic)
    assert s.kern(".7") == s.kern(".7", {"onum": True})
    assert s.kern(":7", {"onum": True}) >= s.kern(":7")


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_hook_of_c_hook_clears_the_bar_of_t_as_the_f_does(weight, italic):
    s = shaper(weight, italic)
    short = s.gap("fT") - s.gap("ƈT")
    assert short <= 5
    assert s.gap("ƈY") >= 30


# (floor, neighbours) per character; both sides unless noted.
CLEARANCE = {
    "ǐ": (30, "bdfhijkqBEFHJKTVWXYZ7!'’\"()[]{}/\\|"),
    "ǰ": (30, "bdfhijkqBEFHJKTVWXYZ7!'’\"()[]{}/\\|"),
    "ḯ": (30, "bdfhijkqBCEFHJKOPSTVWXYZ0236789!?'’\"()[]{}/\\|*$<>%"),
    "ḻ": (30, "([{)]}jQq_|"),
    "ṟ": (30, "([{)]}jQq_|"),
    "ṯ": (30, "([{)]}jQq_|"),
    "ï": (30, "bdfhijkqBEFHJKTVWXYZ7!'’\"()[]{}/\\|"),
    "ő": (30, "bhklBEFHKPRTVWXY7!'’\"()[]{}\\"),
}
ARM_ONLY = {"ǒ": (30, "TYVW"), "ě": (30, "TYVW")}  # on the right side of the capital with an arm
CLEARANCE_DEFAULT = {**CLEARANCE, "ị\u0308": (30, "Hlibkhd"), "ɨ\u0308": (30, "Hlibkhd")}


@pytest.mark.parametrize("features", [{}, {"ss03": True}], ids=["default", "ss03"])
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
@pytest.mark.parametrize("char", sorted(CLEARANCE_DEFAULT))
def test_marks_and_hooks_keep_a_gap_to_their_neighbours(weight, italic, char, features):
    s = shaper(weight, italic)
    floor, neighbours = CLEARANCE_DEFAULT[char]  # the round dots of `ss03` keep the same lists
    narrow_e2 = italic and weight in ("ExtraBold", "Black") and char in DIAERESIS_TALL
    tight = []
    for n in neighbours:
        eff_floor = 8 if (narrow_e2 and n in "Hlibkhd") else floor
        for text in (n + char, char + n):
            gap = s.gap(text, features)
            if gap is None or gap < eff_floor:  # None: no shared rows, which none of these pairs has
                tight.append((text, gap))
    assert tight == []


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
@pytest.mark.parametrize("char", list(ARM_ONLY))
def test_caron_clears_the_arm_of_t_y_v_w(weight, italic, char):
    s = shaper(weight, italic)
    floor, neighbours = ARM_ONLY[char]
    gaps = ((n + char, s.gap(n + char)) for n in neighbours)
    tight = [(text, gap) for text, gap in gaps if gap is None or gap < floor]  # None: no shared rows, which no pair here has
    assert tight == []


@pytest.mark.parametrize("master", MASTERS)
def test_ss02_forms_of_fl_and_ldot_sit_in_the_groups_of_their_parts(master):
    """`fl.ss02` is left like `fl` and right like `l.ss02`; `ldot.ss02` is left like `l.ss02` and right like `ldot`."""
    font = source(master)

    def group(side, glyph):
        return [n for n, members in font.groups.items() if n.startswith(f"public.{side}.") and glyph in members]

    assert group("kern1", "fl.ss02") == group("kern1", "l.ss02") and group("kern2", "fl.ss02") == group("kern2", "fl")
    assert group("kern1", "ldot.ss02") == group("kern1", "ldot") and group("kern2", "ldot.ss02") == group("kern2", "l.ss02")
    assert group("kern1", "ldot.ss02.ss03") == group("kern1", "ldot.ss03")
    assert group("kern2", "ldot.ss02.ss03") == group("kern2", "ldot.ss03")
    assert group("kern1", "fl.ss02") and group("kern2", "ldot.ss02")


def accented_lowercase(font):
    """Encoded lowercase letters that decompose into a base letter and a mark."""
    found = []
    for glyph in font:
        if glyph.unicodes:
            char = chr(glyph.unicodes[0])
            if unicodedata.category(char) == "Ll" and len(unicodedata.normalize("NFD", char)) > 1:
                found.append(char)
    return found


@pytest.mark.parametrize("features", [{}, {"cv04": True}, {"ss03": True}, {"cv04": True, "ss03": True}, {"ss01": True}, {"ss02": True}, {"salt": True, "ss03": True}],
                         ids=["default", "cv04", "ss03", "cv04-ss03", "ss01", "ss02", "salt-ss03"])
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_accented_lowercase_clears_the_arm_of_t_v_w_y(weight, italic, features):
    """Pair exceptions between the T, V and Y kern1 groups and each accented lowercase keep at least 30 units of ink
    between the arm and the mark, at every weight (the masters aim at 40), with no features and with the
    single-storey `a` (`cv04`), the square dots (`ss03`) or both, and with the alternate `g` and `l` (`ss01`, `ss02`, `salt`)."""
    s = shaper(weight, italic)
    tight = []
    for left in "TVWYŤẂŶ":
        for right in accented_lowercase(source("Regular")):
            gap = s.gap(left + right, features)
            if gap is None or gap < 30:  # None: no shared rows, which no pair here has
                tight.append((left + right, gap))
    assert tight == []


ROMANIAN_RIGHT = "abcdefghijklmnopqrstuvwxyzăâșț"
HORN_CAPITALS = "ƠỜỚỞỠỢƯỪỨỬỮỰ"
BREVE_TALL_RIGHT = "lbhkiH"


def vietnamese_lowercase(font):
    """Basic Latin lowercase and the Vietnamese letters, the lowercase that follows Ơ and Ư in running text."""
    letters = set("abcdefghijklmnopqrstuvwxyz")
    for glyph in font:
        if glyph.unicodes:
            char = chr(glyph.unicodes[0])
            if unicodedata.category(char) == "Ll" and (char in "đăâêôơưàáãèéẽìíĩòóõùúũỳýỹ" or 0x1EA0 <= ord(char) <= 0x1EF9):
                letters.add(char)
    return sorted(letters)


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_circumflex_i_and_horn_capitals_clear_the_lowercase_that_follows(weight, italic):
    """The circumflex of î (Romanian) and the horn of Ơ Ư and their accented forms (Vietnamese) closed on the next
    lowercase letter in the heavy weights of Public Sans, and so did the breve of ĭ (and of the typed ị̆ ɨ̆) before
    `l b h k i H`; pair exceptions aim at 40 units and the test fails below 30."""
    s = shaper(weight, italic)
    tight = []
    texts = [("î" + r, {}) for r in ROMANIAN_RIGHT]
    texts += [(left + r, {}) for left in HORN_CAPITALS for r in vietnamese_lowercase(source("Regular"))]
    # ĭ and the typed ị̆ ɨ̆ closed on the same letters in Black and Black Italic (Public Sans: ĭl -15); the round-dot `i` has its own glyph
    for left in ("ĭ", "ị\u0306", "ɨ\u0306"):
        for r in BREVE_TALL_RIGHT:
            texts += [(left + r, {}), (left + r, {"ss03": True})]
    for text, features in texts:
        gap = s.gap(text, features)
        if gap is None or gap < 30:  # None: no shared rows, which no pair here has
            tight.append((text, tuple(features), gap))
    assert tight == []


@pytest.mark.parametrize("features", [{}, {"ss03": True}], ids=["default", "ss03"])
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_accented_i_clears_the_closing_punctuation_after_it(weight, italic, features):
    """The accent of í î ï ĩ ī ĭ ǐ ȉ ȋ ḯ reaches over the stem and closed on `) ] } ? ! ' " ’ ” » ›` in the heavy
    weights of Public Sans (`(sí)`, `¿sí?`). Glyph-to-glyph pair exceptions aim at 40 units; the test fails below 30."""
    s = shaper(weight, italic)
    tight = []
    lefts = [c for c in accented_lowercase(source("Regular")) if unicodedata.normalize("NFD", c)[0] == "i"]
    # typed ị and ɨ with a top mark shape as one glyph (`idotbelow_acutecomb`, `istroke_brevecomb` and the others)
    lefts += [base + mark for base in "ịɨįı" for mark in "\u0301\u0300\u0302\u0304\u0303\u0306\u0308\u030c"]
    for left in lefts:
        for right in CLOSING_PUNCTUATION:
            gap = s.gap(left + right, features)
            if gap is None or gap < 30:  # None: no shared rows, which no pair here has
                tight.append((left + right, gap))
    assert tight == []


# Quote marks sit above the x-height, so beside a letter with no ascender they can share no row with it; any other pair of the two
# lists must.
QUOTES = "'\"‘’“”"

def accented_letters(font):
    """Every encoded accented letter, lowercase and capital, and the typed `ị` and `ɨ` with a top mark, which shape as one glyph."""
    letters = [
        c
        for c in (chr(g.unicodes[0]) for g in font if g.unicodes)
        if unicodedata.category(c) in ("Lu", "Ll") and len(unicodedata.normalize("NFD", c)) > 1
    ]
    return sorted(letters) + [base + mark for base in "ịɨįı" for mark in "\u0301\u0300\u0302\u0304\u0303\u0306\u0308\u030c"]


@pytest.mark.parametrize("features", [{}, {"ss03": True}, {"ss01": True}, {"ss02": True}, {"salt": True, "ss03": True}],
                         ids=["default", "ss03", "ss01", "ss02", "salt-ss03"])
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_accented_letters_clear_the_punctuation_next_to_them(weight, italic, features):
    """The marks of accented letters (`ŕ) ĵ? ű) ơ? (ì (ĭ ¡ḻ`) closed on the bracket, quote or mark next to them in the heavy
    weights of Public Sans. Glyph-to-glyph pair exceptions aim at 40 units on both sides of `) ] } ? ! ' " ’ ” » ›` and
    `( [ { ¿ ¡ ' " ‘ “ « ‹`; the test fails below 30."""
    s = shaper(weight, italic)
    tight = []
    for letter in accented_letters(source("Regular")):
        texts = [(letter + p, p) for p in CLOSING_PUNCTUATION] + [(p + letter, p) for p in OPENING_PUNCTUATION]
        for text, punctuation in texts:
            gap = s.gap(text, features)
            if gap is None:
                if punctuation not in QUOTES:
                    tight.append((text, gap))
            elif gap < 30:
                tight.append((text, round(gap)))
    assert tight == []


def resolved_kern(font, left, right):
    """Group kerning of a pair, ignoring a glyph-to-glyph exception."""
    kern1 = next((n for n, m in font.groups.items() if n.startswith("public.kern1.") and left in m), None)
    kern2 = next((n for n, m in font.groups.items() if n.startswith("public.kern2.") and right in m), None)
    for a, b in ((kern1, right), (left, kern2), (kern1, kern2)):
        if a and b and (a, b) in font.kerning:
            return font.kerning[(a, b)]
    return 0


def nearest_ink_without(weight, italic, shaped, moved):
    """Nearest-ink distance of a shaped pair with its exception taken away (`moved` units less kerning on the first glyph), and
    the floor of the static: a quarter of the nearest-ink distance of `oo` (`floor.py`)."""
    contours, _ = glyph_contours(static_path(weight, italic))
    (g1, advance), (g2, _) = shaped
    return pair_distance(contours, g1, g2, advance - moved), static_floor(weight, italic)


@pytest.mark.parametrize("master,weight,italic", [("Thin", "Thin", False), ("Regular", "Regular", False), ("ThinItalic", "Thin", True), ("RegularItalic", "Regular", True)])
def test_light_and_regular_masters_keep_the_spacing_where_the_punctuation_was_already_clear(master, weight, italic):
    """The exceptions that clear a heavy-weight collision must not loosen Thin and Regular where the pair was already
    clear: an exception that moves a pair by more than 10 units at a master must have been needed there (the pair
    without it sat under the aim, 10 units above the nearest-ink floor of the master, or the neighbouring weights between this
    master and Black or Thin forced it). The nearest ink is measured because the row gap reads a corner that meets at an angle as clear."""
    s = shaper(weight, italic)
    font = source(master)
    loosened = []
    for letter in accented_letters(source("Regular")):
        if "\u030c" in unicodedata.normalize("NFD", letter) and unicodedata.normalize("NFD", letter)[0] in "ijɨ":
            continue  # ǐ ǰ and typed ị̌ ɨ̌: their caron tip has its own mark-gap exceptions, and ExtraLight between Thin and Regular forces them
        for text in [letter + p for p in CLOSING_PUNCTUATION] + [p + letter for p in OPENING_PUNCTUATION]:
            for features in ({}, {"ss03": True}):
                shaped = s.shape(text, features)
                if len(shaped) != 2:
                    continue
                left, right = (ufo_glyph_name(font, s.font.glyph_to_string(gid)) for gid, _ in shaped)
                if (left, right) not in font.kerning:
                    continue
                moved = font.kerning[(left, right)] - resolved_kern(font, left, right)
                if moved > 10:
                    without, floor = nearest_ink_without(weight, italic, shaped, moved)
                    if without >= floor + 10:
                        loosened.append((text, round(without), round(moved)))
    assert sorted(set(loosened)) == []


TYPED_ON_THE_RIGHT = [
    (base + mark, precomposed)
    for base in "ịɨ"
    for mark, precomposed in (("̆", "ĭ"), ("̈", "ï"), ("̌", "ǐ"))
]


def left_neighbours(font):
    """Every encoded letter, digit, punctuation mark and symbol: the glyphs that can stand before a typed letter."""
    return sorted(
        c
        for c in (chr(g.unicodes[0]) for g in font if g.unicodes)
        if unicodedata.category(c)[0] in "LNPS" and c not in "ịɨį"
    )


@pytest.mark.parametrize("features", [{}, {"ss03": True}], ids=["default", "ss03"])
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_typed_i_with_breve_diaeresis_or_caron_kerns_after_a_letter_like_the_precomposed_letter(weight, italic, features):
    """Typed ị and ɨ with a breve, diaeresis or caron are one glyph built on ĭ ï ǐ (`idotbelow_brevecomb`,
    `istroke_dieresiscomb` and the others), so every pair with another glyph on the left kerns exactly like the
    precomposed letter, at every weight, with and without `ss03`. The opening punctuation `( [ { ¿ ¡ ' " ‘ “ « ‹` is left
    out: its exceptions are fitted per glyph to the 30-unit floor."""
    s = shaper(weight, italic)
    differing = []
    for left in left_neighbours(source("Regular")):
        if left in OPENING_PUNCTUATION:
            continue  # fitted per typed glyph to the 30-unit floor, see test_accented_letters_clear_the_punctuation_next_to_them
        for typed, precomposed in TYPED_ON_THE_RIGHT:
            a, b = s.kern(left + typed, features), s.kern(left + precomposed, features)  # fails unless both are two glyphs
            if a != b:
                differing.append((left + typed, a, left + precomposed, b))
    assert differing == []
