from __future__ import annotations

import re
from pathlib import Path

CSS_PATH = Path(__file__).resolve().parents[1] / "server" / "static" / "css" / "learning.css"

PALETTE = {
    "domain-computer-fundamentals": ("#6B7280", "#FFFFFF"),
    "domain-linux": ("#FACC15", "#111827"),
    "domain-network": ("#2563EB", "#FFFFFF"),
    "domain-software-development": ("#16A34A", "#111827"),
    "domain-web": ("#F97316", "#111827"),
    "domain-data-systems": ("#06B6D4", "#111827"),
    "domain-security": ("#DC2626", "#FFFFFF"),
    "domain-cloud": ("#5B21B6", "#FFFFFF"),
    "domain-cloud-native": ("#92400E", "#FFFFFF"),
    "domain-ai": ("#DB2777", "#FFFFFF"),
}


def _relative_luminance(hex_color: str) -> float:
    raw = hex_color.lstrip("#")
    values = [int(raw[index:index + 2], 16) / 255 for index in (0, 2, 4)]

    def linearize(value: float) -> float:
        if value <= 0.04045:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (linearize(value) for value in values)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast_ratio(first: str, second: str) -> float:
    first_luminance = _relative_luminance(first)
    second_luminance = _relative_luminance(second)
    lighter = max(first_luminance, second_luminance)
    darker = min(first_luminance, second_luminance)
    return (lighter + 0.05) / (darker + 0.05)


def test_all_domain_tag_text_meets_wcag_aa_contrast() -> None:
    for name, (background, foreground) in PALETTE.items():
        ratio = _contrast_ratio(background, foreground)
        assert ratio >= 4.5, f"{name} contrast is only {ratio:.2f}:1"


def test_approved_domain_tag_palette_is_present_in_css() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")

    for class_name, (background, foreground) in PALETTE.items():
        match = re.search(
            rf"\.{re.escape(class_name)}\s*\{{(?P<body>.*?)\}}",
            css,
            flags=re.DOTALL,
        )
        assert match, f"missing CSS class: {class_name}"
        body = match.group("body")
        assert f"background: {background};" in body
        assert f"border-color: {background};" in body
        assert f"color: {foreground};" in body


def test_mobile_metadata_badges_do_not_break_character_by_character() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")

    shared_badge_rule = re.search(
        r"\.category-badge,\s*\.tag\s*\{(?P<body>.*?)\}",
        css,
        re.DOTALL,
    )
    category = re.search(r"\.category-badge\s*\{(?P<body>.*?)\}", css, re.DOTALL)
    tags = re.search(r"\.tag-list\s*\{(?P<body>.*?)\}", css, re.DOTALL)

    assert shared_badge_rule
    assert "white-space: nowrap;" in css

    assert category
    assert "flex-shrink: 0;" in category.group("body")

    assert tags
    assert "min-width: 0;" in tags.group("body")
