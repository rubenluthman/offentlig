"""This font's alternate sets for `checks.pair_rules.FeaturePairs`."""
from typeface_production.checks import pair_rules as R

from accents import rules
from conftest import static_path

ALL_FEATURES = ["ss01", "ss02", "ss03", "cv01", "cv03", "cv04", "cv05", "cv06", "zero", "onum", "tnum", "case"]
# Each alternate on its own, then the combinations where two alternates meet in one pair.
ALTERNATE_SETS = {
    **{name: {name: True} for name in ("ss01", "ss02", "cv01", "cv03", "cv04", "cv05", "cv06", "zero", "onum", "tnum", "case")},
    "cv04+ss03": {"cv04": True, "ss03": True},
    "salt+ss03": {"salt": True, "ss03": True},
    "onum+zero+cv06": {"onum": True, "zero": True, "cv06": True},
    "tnum+onum": {"tnum": True, "onum": True},
    **{f"{name}+ss03": {name: True, "ss03": True} for name in ("ss01", "ss02", "cv01", "cv03", "cv05", "cv06", "zero", "onum", "tnum", "case")},
    "all": {name: True for name in ALL_FEATURES},
    "all, lining figures": {name: True for name in ALL_FEATURES if name != "onum"},
}


class FeaturePairs(R.FeaturePairs):
    def __init__(self, weight, italic, features, texts=None):
        self.weight, self.italic = weight, italic
        super().__init__(static_path(weight, italic), features, rules(weight, italic), texts)


def combination_texts(weight, italic, features):
    return R.combination_texts(static_path(weight, italic), features, rules(weight, italic))
