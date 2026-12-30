from __future__ import annotations

import argparse
import io
import os
import re
import zipfile
import sys
import urllib.request
from pathlib import Path

from fontTools.ttLib import TTFont

FONT_DIR = Path(__file__).resolve().parents[1] / "server" / "static" / "fonts"
GANGWON_FILENAME = "GangwonEduAll-Light.ttf"
GANGWON_OFFICIAL_URL = "https://www.gwe.go.kr/cmm/fileDown.do?key=49&type=fileMng"
GANGWON_SOURCE_PAGE = "https://www.gwe.go.kr/main/content.do?key=m2307211207715"
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_FONT_BYTES = 30 * 1024 * 1024

FONTS = {
    "NotoSansKR-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NotoSansKR/990e1673ebebf21bf8d6dd3ce9160ff1910f67b3/NotoSansKR-Regular.woff2",
    "Pretendard-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/Pretendard/1d4e36dfd92048e87d8e49bb297768aa89444bd0/Pretendard-Regular.woff2",
    "NanumSquare-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NanumSquare/a05a5654189e508324912ceb03f77fb6e593197f/NanumSquare.woff2",
    "NanumMyeongjo-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NanumMyeongjo/e97889124e963a90752c3a8fd8a452d2aa1238b0/NanumMyeongjo.woff2",
    "NanumBarunGothic-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NanumBarunGothic/477d81034940c7b0393ad491719567efc3a6d231/NanumBarunGothic.woff2",
    "RIDIBatang-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/RIDIBatang/f1628238e56fd41c12451dfc7d975527b61ebfc7/RIDIBatang.woff2",
    "GmarketSans-Medium.woff2": "https://raw.githubusercontent.com/fonts-archive/GmarketSans/6e540c26aa0aef8a3316eff984d614647cd7340f/GmarketSansMedium.woff2",
    "NanumSquareNeo-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NanumSquareNeo/44ddf60f0bd60dcf81fa74d10b99dafa1de988d0/NanumSquareNeo.woff2",
    "NanumSquareRound-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/NanumSquareRound/a36996c7df903b993c5ce5ab20e4cec0528a30c8/NanumSquareRound.woff2",
    "MaruBuri-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/MaruBuri/977eeff68d1d40bcef341f09c1f56cce1903bb8a/MaruBuri-Regular.woff2",
    "LINESeedKR-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/LINESeedKR/2d5df65a40d31aba7243f1ebeaee81450248eab3/LINESeedKR-Regular.woff2",
    GANGWON_FILENAME: GANGWON_OFFICIAL_URL,
    "GyeonggiBatang-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/GyeonggiBatang/173cb9a250a8741bb4b9f20b7d7bb9acfe20114f/GyeonggiBatang-Regular.woff2",
}


def is_gangwon_light(data: bytes) -> bool:
    """Accept only the original TrueType family and light weight."""
    if not data.startswith(b"\x00\x01\x00\x00"):
        return False
    try:
        with TTFont(io.BytesIO(data)) as font:
            names = [r.toUnicode() for r in font["name"].names
                     if r.nameID in (1, 2, 4, 6, 16, 17)]
            normalized = [re.sub(r"[^a-z0-9가-힣]", "", name.lower()) for name in names]
            family = any("gangwoneduall" in n or "강원교육모두" in n for n in normalized)
            weight = font["OS/2"].usWeightClass
            light = weight in (200, 300) or (
                weight < 500 and any("light" in n or "라이트" in n for n in normalized)
            )
            return family and light
    except Exception:
        return False


def extract_gangwon_light(data: bytes) -> bytes:
    """Select exactly one Light TTF from the publisher's Windows package."""
    if is_gangwon_light(data):
        return data
    stream = io.BytesIO(data)
    if not zipfile.is_zipfile(stream):
        raise RuntimeError("Gangwon official download is not a ZIP or Light TTF")
    with zipfile.ZipFile(stream) as archive:
        matches = []
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.lower().endswith(".ttf"):
                continue
            if not 0 < entry.file_size <= MAX_FONT_BYTES:
                continue
            candidate = archive.read(entry)
            if is_gangwon_light(candidate) and candidate not in matches:
                matches.append(candidate)
        if len(matches) != 1:
            raise RuntimeError(f"Expected one GangwonEduAll Light TTF, found {len(matches)}")
        return matches[0]


def download_bytes(url: str, *, max_bytes: int = MAX_ARCHIVE_BYTES) -> bytes:
    headers = {"User-Agent": "connected-it-learning-font-fetcher/1.0"}
    if url == GANGWON_OFFICIAL_URL:
        headers["Referer"] = GANGWON_SOURCE_PAGE
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RuntimeError("Font download exceeds size limit")
    return data


def valid_font(filename: str, data: bytes) -> bool:
    if filename == GANGWON_FILENAME:
        return is_gangwon_light(data)
    return data.startswith(b"wOF2")


def download_fonts(*, force: bool = False) -> list[str]:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    downloaded: list[str] = []
    for filename, url in FONTS.items():
        destination = FONT_DIR / filename
        if destination.is_file() and not force and valid_font(filename, destination.read_bytes()):
            continue
        if filename == GANGWON_FILENAME:
            # An explicitly supplied original official ZIP/TTF supports offline builds.
            supplied = os.environ.get("GANGWON_FONT_ARCHIVE")
            if supplied:
                source = Path(supplied)
                if source.stat().st_size > MAX_ARCHIVE_BYTES:
                    raise RuntimeError("Gangwon official archive exceeds size limit")
                data = source.read_bytes()
            else:
                data = download_bytes(url)
            data = extract_gangwon_light(data)
        else:
            data = download_bytes(url)
        if not valid_font(filename, data):
            raise RuntimeError(f"{filename}: invalid font")
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_bytes(data)
        temporary.replace(destination)
        downloaded.append(filename)
    return downloaded


def verify_fonts() -> list[str]:
    return [filename for filename in FONTS
            if not (FONT_DIR / filename).is_file()
            or not valid_font(filename, (FONT_DIR / filename).read_bytes())]


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch self-hosted learning-card webfonts.")
    parser.add_argument("--force", action="store_true", help="Download every font again.")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify that all expected font files exist.",
    )
    args = parser.parse_args()

    if args.verify_only:
        missing = verify_fonts()
        if missing:
            print("Missing or invalid fonts:")
            for filename in missing:
                print(f"- {filename}")
            return 1
        print(f"{len(FONTS)} webfonts verified.")
        return 0

    downloaded = download_fonts(force=args.force)
    missing = verify_fonts()
    if missing:
        raise RuntimeError(f"Font verification failed: {missing}")

    print(f"{len(FONTS)} webfonts ready ({len(downloaded)} downloaded).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
