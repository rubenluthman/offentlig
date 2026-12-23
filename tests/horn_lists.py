"""The typed horn sequences of this font and the tolerance of the room their hooks keep."""

HORN = "̛"
SEQUENCES = ["K" + HORN, "T" + HORN, "k" + HORN, "t" + HORN, "S" + HORN + "̄", "s" + HORN + "̄",
             "S" + HORN, "s" + HORN, "l" + HORN]
# features: sequences whose alternate form they reach
ALTERNATES = {"ss02": ["l" + HORN]}
TOLERANCE = 3  # units (2000 per em): rounding of the kerning and of the interpolated outlines
