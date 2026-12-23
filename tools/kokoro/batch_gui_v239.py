import base64
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(os.environ.get("KOKORO_ROOT", Path(__file__).resolve().parents[2])).resolve()
os.chdir(ROOT)
os.environ.setdefault("HF_HOME", str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "gradio_v5"))

import gradio as gr
import numpy as np
import soundfile as sf
from kokoro import KPipeline
from openpyxl import load_workbook

from tts_core import VOICES, get_lang_code


SAMPLE_RATE = 24000
OUTPUT_ROOT = ROOT / "batch_outputs" / "v239"
HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")
PILOT_TERMS = ("nginx", "SQL", "UUID", "IaaS", "kubectl", "CPU", "BIOS", "USB", "배포판", "생성형 AI")
_pipelines = {}
_korean_voice = None


def read_deck(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = workbook["Cards"].values
        headers = next(rows)
        required = ("term_id", "용어", "풀네임", "용어 읽기 보정", "풀네임 읽기 보정")
        missing = [name for name in required if headers.count(name) != 1]
        if missing:
            raise ValueError(f"Cards 시트에서 열을 확인하세요. {', '.join(missing)}")
        indexes = [headers.index(name) for name in required]
        cards = []
        seen = set()
        for row_number, row in enumerate(rows, start=2):
            identifier, term, full_name, term_override, full_override = [
                row[index] for index in indexes
            ]
            if all(value is None or value == "" for value in
                   (identifier, term, full_name, term_override, full_override)):
                continue
            if type(identifier) is not int or identifier < 1 or identifier in seen:
                raise ValueError(f"Cards {row_number}행의 term_id가 누락, 중복 또는 잘못된 값입니다.")
            term, full_name, term_override, full_override = (
                "" if value is None else str(value).strip()
                for value in (term, full_name, term_override, full_override)
            )
            if not term:
                raise ValueError(f"Cards {row_number}행에 용어가 없습니다.")
            seen.add(identifier)
            cards.append((identifier, term, full_name, term_override, full_override))
        if not cards:
            raise ValueError("Cards 시트에 생성할 카드가 없습니다.")
        return cards
    finally:
        workbook.close()


def pilot_cards(cards, limit):
    by_name = {card[1].casefold(): card for card in cards}
    chosen = [by_name[name.casefold()] for name in PILOT_TERMS if name.casefold() in by_name]
    selected = {card[0] for card in chosen}
    remaining = sorted(
        (card for card in cards if card[0] not in selected),
        key=lambda card: not bool(card[3] or card[4]),
    )
    return (chosen + remaining)[:limit]


def powershell(script, **values):
    encoded = base64.b64encode(
        ("$ErrorActionPreference='Stop'\n" + script).encode("utf-16-le")
    ).decode("ascii")
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        env={**os.environ, **values}, capture_output=True, timeout=90,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout.decode("utf-8-sig").strip()


def get_korean_voice():
    global _korean_voice
    if _korean_voice is None:
        _korean_voice = powershell(r"""
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice = $synth.GetInstalledVoices() | Where-Object {
    $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'ko-KR'
} | Select-Object -First 1
if ($voice) { $voice.VoiceInfo.Name }
$synth.Dispose()
""")
    if not _korean_voice:
        raise RuntimeError("Windows System.Speech에서 사용할 수 있는 한국어(ko-KR) 음성이 없습니다.")
    return _korean_voice


def render_korean(text, wav, folder, voice):
    source = folder / "text.txt"
    source.write_text(text, encoding="utf-8")
    powershell(r"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $synth.SelectVoice($env:CIL_TTS_VOICE)
    $synth.SetOutputToWaveFile($env:CIL_TTS_WAV)
    $synth.Speak([System.IO.File]::ReadAllText($env:CIL_TTS_TEXT, [System.Text.Encoding]::UTF8))
} finally {
    $synth.Dispose()
}
""", CIL_TTS_VOICE=voice, CIL_TTS_WAV=str(wav), CIL_TTS_TEXT=str(source))


def render_kokoro(text, wav, voice, speed):
    language = get_lang_code(voice)
    if language not in _pipelines:
        _pipelines[language] = KPipeline(lang_code=language)
    pieces = []
    for _, _, audio in _pipelines[language](text, voice=voice, speed=speed):
        if audio is not None:
            array = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
            if array.size:
                pieces.append(array)
    if not pieces:
        raise RuntimeError("Kokoro가 음성을 생성하지 못했습니다.")
    sf.write(str(wav), np.concatenate(pieces), SAMPLE_RATE)


def generate_mp3(text, target, voice, speed, korean_voice):
    with TemporaryDirectory(dir=target.parent) as temporary:
        folder = Path(temporary)
        wav = folder / "audio.wav"
        mp3 = folder / "audio.mp3"
        args = []
        if korean_voice:
            render_korean(text, wav, folder, korean_voice)
            args = ["-af", f"atempo={speed}"]
        else:
            render_kokoro(text, wav, voice, speed)
        bundled = ROOT / "ffmpeg.exe"
        ffmpeg = str(bundled) if bundled.is_file() else "ffmpeg"
        result = subprocess.run(
            [ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(wav),
             *args, "-ar", str(SAMPLE_RATE), "-ac", "1", "-codec:a",
             "libmp3lame", "-b:a", "192k", str(mp3)],
            capture_output=True, timeout=60,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace").strip())
        if not mp3.is_file() or not mp3.stat().st_size:
            raise RuntimeError("ffmpeg가 MP3를 만들지 못했습니다.")
        mp3.replace(target)


def save_report(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)


def run_batch(excel_file, voice, speed, limit=None):
    if not excel_file or voice not in {value for _, value in VOICE_CHOICES}:
        yield "Excel 파일과 Voice를 선택하세요."
        return
    try:
        path = Path(excel_file)
        cards = read_deck(path)
        revision = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    except (OSError, ValueError, KeyError) as error:
        yield f"Excel 읽기 실패\n{error}"
        return
    speed = float(speed)
    output = OUTPUT_ROOT / revision / voice / f"speed_{speed:.1f}".replace(".", "_")
    for kind in ("term", "full_name"):
        (output / kind).mkdir(parents=True, exist_ok=True)
    if limit:
        cards = pilot_cards(cards, limit)
    jobs = [
        (term_id, kind, label, override or label)
        for term_id, term, full_name, term_override, full_override in cards
        for kind, label, override in (
            ("term", term, term_override), ("full_name", full_name, full_override)
        )
        if label
    ]
    manifest, failures = [], []
    counts = dict(created=0, skipped=0, failed=0)
    korean_voice, korean_error = None, None
    yield f"생성 대상 {len(jobs)}개\n저장 위치 {output}"
    if any(HANGUL.search(job[3]) for job in jobs):
        try:
            korean_voice = get_korean_voice()
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            korean_error = str(error)
    for done, (term_id, kind, label, text) in enumerate(jobs, 1):
        relative = Path(kind) / f"{term_id:04d}.mp3"
        target = output / relative
        status = "skipped"
        error_text = ""
        contains_korean = bool(HANGUL.search(text))
        try:
            if not (target.is_file() and target.stat().st_size):
                if contains_korean and korean_error:
                    raise RuntimeError(korean_error)
                generate_mp3(text, target, voice, speed, korean_voice if contains_korean else None)
                status = "created"
        except Exception as error:
            status = "failed"
            error_text = str(error)
            failures.append((term_id, kind, label, text, error_text))
        counts[status] += 1
        engine = "windows-ko" if contains_korean else "kokoro"
        used_voice = (korean_voice or "") if contains_korean else voice
        manifest.append((term_id, kind, label, text, engine, used_voice, speed,
                         relative.as_posix(), status, error_text))
        if done % 10 == 0 or done == len(jobs):
            yield (f"{done}/{len(jobs)}개 처리\n새로 생성 {counts['created']}개, "
                   f"기존 {counts['skipped']}개, 실패 {counts['failed']}개\n{output}")
    prefix = "sample_" if limit else ""
    save_report(output / f"{prefix}manifest.csv",
                ("term_id", "kind", "display_text", "tts_text", "engine", "voice",
                 "speed", "audio_path", "status", "error"), manifest)
    save_report(output / f"{prefix}failed.csv",
                ("term_id", "kind", "display_text", "tts_text", "error"), failures)
    yield (f"완료 {len(jobs)}개\n새로 생성 {counts['created']}개, 기존 {counts['skipped']}개, "
           f"실패 {counts['failed']}개\n저장 위치 {output}")


def test_run(
    excel_file,
    voice,
    speed,
):
    yield from run_batch(
        excel_file,
        voice,
        speed,
        limit=10,
    )


def full_run(
    excel_file,
    voice,
    speed,
):
    yield from run_batch(
        excel_file,
        voice,
        speed,
        limit=None,
    )


def voice_label(lang, voice):
    if len(voice) > 1:
        if voice[1] == "f":
            gender = "♀️"
        elif voice[1] == "m":
            gender = "♂️"
        else:
            gender = ""
    else:
        gender = ""

    return f"{gender} {lang} - {voice}".strip()


VOICE_CHOICES = [
    (
        voice_label(lang, voice),
        voice,
    )
    for lang, voices in VOICES.items()
    for voice in voices
]


default_voice = (
    "af_heart"
    if any(
        value == "af_heart"
        for _, value in VOICE_CHOICES
    )
    else VOICE_CHOICES[0][1]
)


with gr.Blocks(
    title="Kokoro Batch MP3 Generator"
) as app:

    gr.Markdown(
        "# Kokoro v239 MP3 생성"
    )

    excel = gr.File(
        label="v239 원장 (.xlsx)",
        file_types=[".xlsx"],
        type="filepath",
    )

    voice = gr.Dropdown(
        label="Voice",
        choices=VOICE_CHOICES,
        value=default_voice,
    )

    speed = gr.Slider(
        label="Speed",
        minimum=0.5,
        maximum=2.0,
        value=1.0,
        step=0.1,
    )

    gr.Markdown(
        "**MP3: 24 kHz / 192 kbps**"
    )

    with gr.Row():
        test_button = gr.Button(
            "발음 확인용 10개 카드 시험 생성"
        )

        full_button = gr.Button(
            "전체 생성",
            variant="primary",
        )

    status = gr.Textbox(
        label="진행 상황",
        lines=14,
        interactive=False,
    )

    gr.Markdown(
        "중간에 종료해도 됩니다. "
        "같은 Voice와 Speed로 다시 실행하면 "
        "이미 생성된 MP3는 건너뜁니다. 한글이 포함된 항목은 Windows 한국어 음성을 사용합니다."
    )

    test_button.click(
        test_run,
        inputs=[
            excel,
            voice,
            speed,
        ],
        outputs=status,
    )

    full_button.click(
        full_run,
        inputs=[
            excel,
            voice,
            speed,
        ],
        outputs=status,
    )


if __name__ == "__main__":
    app.queue()

    app.launch(
        server_name="127.0.0.1",
        share=False,
        inbrowser=True,
        show_error=True,
    )
