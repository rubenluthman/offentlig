"""The floor of the plain pairs and the pairs of this font that are left out of it."""

FLOOR = 30
FRACTION_SLASH = "⁄"
# Pairs the test leaves alone, each with the reason given; the design-decision audit in the ROADMAP reviews each of them.
LEFT_OUT = {
    # The fraction slash overlaps the figures around it; `frac` builds the fractions and the slash is kerned for them, not for letters or signs.
    "fraction slash": lambda a, b: FRACTION_SLASH in a + b,
}
