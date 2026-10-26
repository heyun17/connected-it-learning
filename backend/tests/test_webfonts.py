from __future__ import annotations

from pathlib import Path

from scripts.fetch_webfonts import FONTS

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
    "gangwon-education-modu": "GangwonEduAll-Regular.woff2",
    "gg-century-batang": "GyeonggiBatang-Regular.woff2",
}


def test_all_font_choices_have_pinned_webfont_artifacts() -> None:
    assert set(FONTS) == set(EXPECTED_FONT_KEYS.values())
    assert len(FONTS) == 13
    assert all("/commit/" not in url for url in FONTS.values())
    assert all("raw.githubusercontent.com" in url for url in FONTS.values())
    assert all(url.endswith(".woff2") for url in FONTS.values())


def test_learning_css_self_hosts_every_font_choice() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")

    assert css.count("@font-face") >= 13
    for font_key, filename in EXPECTED_FONT_KEYS.items():
        assert f'data-font-key="{font_key}"' in css
        assert f'/static/fonts/{filename}' in css
