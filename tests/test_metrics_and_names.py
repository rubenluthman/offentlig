"""Vertical metrics match ARCHITECTURE.md; names never use Public Sans; coverage; variable default."""
import plistlib
import re
import unicodedata
from functools import cache

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from conftest import BUILD, ROOT, STATIC_IDS, STATICS, WEIGHTS, static_path

SWEDISH = "ÅÄÖåäöÉé"


def recorded_metrics():
    text = (ROOT / "ARCHITECTURE.md").read_text()
    rows = re.findall(r"^\|\s*`(\w+)`\s*\|\s*(-?\d+)\s*\|", text, re.M)
    values = {k: int(v) for k, v in rows}
    assert values, "no metrics table found in ARCHITECTURE.md"
    return values


def actual_metrics(font):
    return {
        "unitsPerEm": font["head"].unitsPerEm,
        "typoAscender": font["OS/2"].sTypoAscender,
        "typoDescender": font["OS/2"].sTypoDescender,
        "typoLineGap": font["OS/2"].sTypoLineGap,
        "winAscent": font["OS/2"].usWinAscent,
        "winDescent": font["OS/2"].usWinDescent,
        "hheaAscender": font["hhea"].ascent,
        "hheaDescender": font["hhea"].descent,
        "hheaLineGap": font["hhea"].lineGap,
    }


def test_vertical_metrics_static(static_ttf):
    expected = recorded_metrics()
    actual = actual_metrics(static_ttf)
    assert {k: actual[k] for k in expected} == expected
    assert static_ttf["OS/2"].fsSelection & (1 << 7), "USE_TYPO_METRICS must be set"


def test_vertical_metrics_variable(variable_ttf):
    expected = recorded_metrics()
    actual = actual_metrics(variable_ttf)
    assert {k: actual[k] for k in expected} == expected


# Feature sets that swap in other bases or marks for a typed letter.
ALTERNATES = [
    {},
    {"ss03": True},
    {"salt": True},
    {"salt": True, "ss03": True},
    {"cv01": True, "cv03": True, "cv04": True, "cv05": True, "ss01": True, "ss02": True},
    {"cv01": True, "cv03": True, "cv04": True, "cv05": True, "ss01": True, "ss02": True, "ss03": True},
    {"case": True},
]


@cache
def typed_letters():
    """Every letter that decomposes into a base and combining marks, in that typed form."""
    out = []
    for codepoint in range(0x110000):
        letter = chr(codepoint)
        if unicodedata.category(letter).startswith("L"):
            typed = unicodedata.normalize("NFD", letter)
            if len(typed) > 1 and all(unicodedata.category(c).startswith("M") for c in typed[1:]):
                out.append((letter, typed))
    return out


def typed_extremes(font):
    """Highest and lowest ink, each with its letter, over the typed letters the `hb.Font` can set, with the alternates."""
    covered = set(font.face.unicodes)
    letters = [(letter, typed) for letter, typed in typed_letters() if all(ord(c) in covered for c in typed)]
    assert len(letters) > 400, len(letters)
    top, bottom = (0, ""), (0, "")
    for letter, typed in letters:
        for features in ALTERNATES:
            buf = hb.Buffer()
            buf.add_str(typed)
            # Set the script: shaping would otherwise compose the letter back or pick a script from the base.
            buf.script, buf.direction, buf.language = "Latn", "ltr", "en"
            hb.shape(font, buf, features)
            for info, position in zip(buf.glyph_infos, buf.glyph_positions):
                extents = font.get_glyph_extents(info.codepoint)
                if extents.height:
                    high = position.y_offset + extents.y_bearing
                    top = max(top, (high, letter))
                    bottom = min(bottom, (high + extents.height, letter))
    return top, bottom


def hb_font(path, weight=None):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    if weight:
        font.set_variations({"wght": weight})
    return font


def assert_typed_letters_fit(font, os2):
    top, bottom = typed_extremes(font)
    assert top[0] <= os2.usWinAscent, f"typed {top[1]} reaches {top[0]}"
    assert -bottom[0] <= os2.usWinDescent, f"typed {bottom[1]} reaches {bottom[0]}"


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_typed_letters_fit_the_win_metrics(weight, italic):
    path = static_path(weight, italic)
    assert_typed_letters_fit(hb_font(path), TTFont(path)["OS/2"])


@pytest.mark.parametrize("weight", range(100, 901, 50))
def test_typed_letters_fit_the_win_metrics_of_the_variable_fonts(variable_path, weight):
    assert_typed_letters_fit(hb_font(variable_path, weight), TTFont(variable_path)["OS/2"])


def test_the_highest_and_lowest_typed_letters_set_the_win_metrics():
    path = static_path("Black", False)
    os2 = TTFont(path)["OS/2"]
    assert typed_extremes(hb_font(path)) == ((os2.usWinAscent, "Ṏ"), (-os2.usWinDescent, "Ģ"))


NAME_IDS = (1, 2, 3, 4, 6, 16, 17, 21, 22, 25)


def test_names_use_offentlig_sans(static_ttf):
    for rec in static_ttf["name"].names:
        text = rec.toUnicode()
        if rec.nameID in NAME_IDS:
            assert "Public" not in text, (rec.nameID, text)
    family = static_ttf["name"].getBestFamilyName()
    assert family == "Offentlig Sans"
    assert static_ttf["name"].getName(6, 3, 1, 0x409).toUnicode().startswith("OffentligSans-")


def test_names_variable(variable_ttf):
    for rec in variable_ttf["name"].names:
        if rec.nameID in NAME_IDS:
            assert "Public" not in rec.toUnicode(), (rec.nameID, rec.toUnicode())
    assert variable_ttf["name"].getBestFamilyName() == "Offentlig Sans"


def test_upstream_copyright_kept(static_ttf):
    copyright_ = static_ttf["name"].getName(0, 3, 1, 0x409).toUnicode()
    assert "The Public Sans Project Authors" in copyright_
    assert "The Offentlig Project Authors" in copyright_


def test_swedish_letters_present(static_ttf):
    cmap = static_ttf.getBestCmap()
    assert [c for c in SWEDISH if ord(c) not in cmap] == []


def test_swedish_letters_present_variable(variable_ttf):
    cmap = variable_ttf.getBestCmap()
    assert [c for c in SWEDISH if ord(c) not in cmap] == []


def test_variable_default_is_regular(variable_ttf):
    axis = next(a for a in variable_ttf["fvar"].axes if a.axisTag == "wght")
    assert (axis.minValue, axis.defaultValue, axis.maxValue) == (100, 400, 900)
    assert variable_ttf["OS/2"].usWeightClass == 400


def test_variable_default_matches_regular_static(variable_path):
    """The variable default master is Regular: same advances and bounds within quadratic-conversion tolerance."""
    from fontTools.pens.boundsPen import BoundsPen
    italic = "Italic" in variable_path.name
    vf = TTFont(variable_path)
    st = TTFont(static_path("Regular", italic))
    for name in ("a", "aring", "g", "l", "H", "endash", "space"):
        assert vf["hmtx"][name][0] == st["hmtx"][name][0], name
        bounds = []
        for f in (vf, st):
            gs = f.getGlyphSet()
            bp = BoundsPen(gs)
            gs[name].draw(bp)
            bounds.append(bp.bounds)
        if bounds[0] is not None:
            assert all(abs(x - y) <= 1 for x, y in zip(bounds[0], bounds[1])), (name, bounds)


def test_static_weight_classes():
    expected = dict(zip(WEIGHTS, range(100, 1000, 100)))
    for weight, cls in expected.items():
        for italic in (False, True):
            f = TTFont(static_path(weight, italic))
            assert f["OS/2"].usWeightClass == cls, (weight, italic)


PANOSE_MASTERS = {
    "Thin": [2, 11, 3, 4, 2, 2, 2, 2, 2, 4],
    "Regular": [2, 11, 5, 4, 3, 5, 2, 2, 2, 4],
    "Black": [2, 11, 8, 4, 3, 5, 2, 2, 2, 4],
}


def panose(font):
    p = font["OS/2"].panose
    return [p.bFamilyType, p.bSerifStyle, p.bWeight, p.bProportion, p.bContrast, p.bStrokeVariation,
            p.bArmStyle, p.bLetterForm, p.bMidline, p.bXHeight]


def test_panose(static_ttf):
    """Masters carry their own PANOSE; statics between masters keep the default master's, with weight, contrast and stroke variation 'any'."""
    name = static_ttf["name"].getDebugName(6)
    weight, italic = next((w, i) for w, i in STATICS if static_path(w, i).stem == name)
    expected = list(PANOSE_MASTERS.get(weight, PANOSE_MASTERS["Regular"]))
    if weight not in PANOSE_MASTERS:
        expected[2] = expected[4] = expected[5] = 0
    if italic:
        expected[7] = 9
    assert panose(static_ttf) == expected, (weight, italic)


def test_panose_variable(variable_ttf):
    assert panose(variable_ttf)[7] == (9 if variable_ttf["post"].italicAngle else 2)
    assert panose(variable_ttf)[:7] == PANOSE_MASTERS["Regular"][:7]


def source_numbers():
    """`(versionMajor, versionMinor)` from the six masters, which must agree with each other."""
    versions = set()
    for ufo in sorted((ROOT / "sources").glob("OffentligSans*.ufo")):
        with open(ufo / "fontinfo.plist", "rb") as f:
            info = plistlib.load(f)
        versions.add((info["versionMajor"], info["versionMinor"]))
    assert len(versions) == 1, f"the masters carry different versions: {sorted(versions)}"
    return versions.pop()


def source_version():
    major, minor = source_numbers()
    return f"Version {major}.{minor:03d}"


def assert_revision_matches_the_sources(font):
    """`head.fontRevision` is `versionMajor.versionMinor` with three minor digits (a 16.16 fixed-point number, so within 0.001)."""
    major, minor = source_numbers()
    assert 0 <= minor <= 999, f"versionMinor {minor} does not fit three digits"
    assert font["head"].fontRevision == pytest.approx(float(f"{major}.{minor:03d}"), abs=0.001)


def assert_name_id_5_matches_the_sources(font, hinted=False):
    """Name ID 5 is `Version X.NNN`, or `Version X.NNN; X.Y.Z` with the SemVer of the release after the `;`.

    A hinted font then ends with the `; ttfautohint (vN)` tag that ttfautohint appends, and no other font has it.
    """
    text = font["name"].getName(5, 3, 1, 0x409).toUnicode()
    tag = re.search(r"; ttfautohint \(v[^()]*\)$", text)
    assert bool(tag) == hinted, text
    counter, _, semver = (text[: tag.start()] if tag else text).partition(";")
    assert counter == source_version()
    if semver:
        top = re.search(r"^## \[(\d+\.\d+\.\d+)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
        assert top, "CHANGELOG.md has no release heading"
        assert semver.strip() == top.group(1), (text, top.group(1))


def test_version_matches_the_sources(static_ttf):
    # gftools builder keeps the unhinted font when ttfautohint fails (`--fail-ok`).
    assert "fpgm" in static_ttf
    assert_name_id_5_matches_the_sources(static_ttf, hinted=True)
    assert_revision_matches_the_sources(static_ttf)


def test_variable_version_matches_the_sources(variable_ttf):
    assert_name_id_5_matches_the_sources(variable_ttf)
    assert_revision_matches_the_sources(variable_ttf)


def test_proof_text_is_covered():
    """Every character of the Allemansrätten tester text exists in the upright and italic variable fonts."""
    text = (ROOT / "docs" / "proof" / "allemansratten.txt").read_text(encoding="utf-8")
    for name in ("OffentligSans[wght].ttf", "OffentligSans-Italic[wght].ttf"):
        cmap = TTFont(BUILD / "variable" / name).getBestCmap()
        missing = sorted({c for c in text if not c.isspace() and ord(c) not in cmap})
        assert missing == [], (name, missing)


def test_variable_default_instance_names_match_name_table(variable_ttf):
    """The default named instance and the font's own PostScript name agree (Fontspector valid_default_instance_nameids)."""
    name = variable_ttf["name"]
    ps = name.getName(6, 3, 1, 0x409).toUnicode()
    default = [i for i in variable_ttf["fvar"].instances if i.coordinates["wght"] == 400]
    assert default and name.getDebugName(default[0].postscriptNameID) == ps


def test_no_glyph_name_is_over_31_characters(static_ttf):
    """Longer names are legacy-long to Fontspector and PDF tools; give a long source name a short one in `public.postscriptNames`."""
    assert [g for g in static_ttf.getGlyphOrder() if len(g) > 31] == []


@pytest.mark.parametrize("kind", ["otf", "variable", "webfonts"])
def test_no_glyph_name_is_over_31_characters_in_other_builds(kind):
    paths = sorted((BUILD / kind).glob("*.*"))
    assert paths, f"no fonts in {kind}"
    long = {p.name: [g for g in TTFont(p).getGlyphOrder() if len(g) > 31] for p in paths}
    assert {k: v for k, v in long.items() if v} == {}
