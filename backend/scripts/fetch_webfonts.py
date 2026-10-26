from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parents[1] / "server" / "static" / "fonts"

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
    "GangwonEduAll-Regular.woff2": "https://raw.githubusercontent.com/rara-record/sss-rara-last/19569ea04fa437f073400f2e40d9d0c537daffb0/src/assets/fonts/GangwonEduAll.woff2",
    "GyeonggiBatang-Regular.woff2": "https://raw.githubusercontent.com/fonts-archive/GyeonggiBatang/173cb9a250a8741bb4b9f20b7d7bb9acfe20114f/GyeonggiBatang-Regular.woff2",
}


def download_fonts(*, force: bool = False) -> list[str]:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    downloaded: list[str] = []

    for filename, url in FONTS.items():
        destination = FONT_DIR / filename
        if destination.exists() and destination.stat().st_size > 0 and not force:
            continue

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "connected-it-learning-font-fetcher/1.0"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()

        if not data.startswith(b"wOF2"):
            raise RuntimeError(f"{filename}: downloaded file is not WOFF2")

        destination.write_bytes(data)
        downloaded.append(filename)

    return downloaded


def verify_fonts() -> list[str]:
    missing = []
    for filename in FONTS:
        path = FONT_DIR / filename
        if not path.exists() or path.stat().st_size == 0:
            missing.append(filename)
            continue
        if path.read_bytes()[:4] != b"wOF2":
            missing.append(filename)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch self-hosted learning-card webfonts.")
    parser.add_argument("--force", action="store_true", help="Download every font again.")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify that all expected WOFF2 files exist.",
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
