from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts.fetch_webfonts import FONTS, GANGWON_FILENAME, GANGWON_OFFICIAL_URL, extract_gangwon_light, is_gangwon_light

BACKEND_DIR = Path(__file__).resolve().parents[1]
CSS_PATH = BACKEND_DIR / "server" / "static" / "css" / "learning.css"

EXPECTED_FONT_KEYS = {
    "default": "NotoSansKR-Regular.woff2",
    "pretendard": "Pretendard-Regular.woff2",
    "nanum-square": "NanumSquare-Regular.woff2",
    "nanum-myeongjo": "NanumMyeongjo-Regular.woff2",
    "nanum-barun-gothic": "NanumBarunGothic-Regular.woff2",
    "ridi-batang": "RIDIBatang-Regular.woff2",
    "gmarket-sans": "GmarketSans-Medium.woff2",
    "nanum-square-neo": "NanumSquareNeo-Regular.woff2",
    "nanum-square-round": "NanumSquareRound-Regular.woff2",
    "maru-buri": "MaruBuri-Regular.woff2",
    "line-seed-kr": "LINESeedKR-Regular.woff2",
    "gangwon-education-modu": GANGWON_FILENAME,
    "gg-century-batang": "GyeonggiBatang-Regular.woff2",
}


def test_all_font_choices_have_pinned_webfont_artifacts() -> None:
    assert set(FONTS) == set(EXPECTED_FONT_KEYS.values())
    assert len(FONTS) == 13
    assert all("/commit/" not in url for url in FONTS.values())
    assert FONTS[GANGWON_FILENAME] == GANGWON_OFFICIAL_URL
    assert all("raw.githubusercontent.com" in url and url.endswith(".woff2")
               for name, url in FONTS.items() if name != GANGWON_FILENAME)


def test_learning_css_self_hosts_every_font_choice() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")

    assert css.count("@font-face") >= 13
    for font_key, filename in EXPECTED_FONT_KEYS.items():
        assert f'data-font-key="{font_key}"' in css
        assert f'/static/fonts/{filename}' in css


def _fixture_ttf(family: str, style: str, weight: int) -> bytes:
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef"])
    builder.setupCharacterMap({})
    builder.setupGlyf({".notdef": TTGlyphPen(None).glyph()})
    builder.setupHorizontalMetrics({".notdef": (500, 0)})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": family, "styleName": style,
                            "uniqueFontIdentifier": family + style,
                            "fullName": family + " " + style,
                            "psName": family + "-" + style})
    builder.setupOS2(usWeightClass=weight, sTypoAscender=800, sTypoDescender=-200,
                     usWinAscent=800, usWinDescent=200)
    builder.setupPost()
    output = io.BytesIO()
    builder.save(output)
    return output.getvalue()


def test_gangwon_official_archive_selects_light_without_conversion() -> None:
    light = _fixture_ttf("GangwonEduAll", "Light", 200)
    bold = _fixture_ttf("GangwonEduAll", "Bold", 700)
    other = _fixture_ttf("OtherFont", "Light", 200)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("fonts/modu-light.ttf", light)
        archive.writestr("fonts/modu-bold.ttf", bold)
        archive.writestr("other.ttf", other)
    assert extract_gangwon_light(stream.getvalue()) == light
    assert is_gangwon_light(light)
    assert not is_gangwon_light(bold)
    assert not is_gangwon_light(other)
    assert not is_gangwon_light(b"<html>not a font</html>")


def test_gangwon_design_uses_same_official_ttf() -> None:
    template = (BACKEND_DIR / "server" / "templates" / "design_v4.html").read_text(encoding="utf-8")
    assert '/static/fonts/GangwonEduAll-Light.ttf' in template
    assert '91529b3330867d939c33.woff2' not in template
