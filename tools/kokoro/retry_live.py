"""Local Gradio review tool for Kokoro pronunciation revisions.

Configure KOKORO_ROOT, KOKORO_SOURCE_DIR and KOKORO_PLAN_JSON before launch.
The review plan and audio corpus are user-supplied local project data and are
not included in this public source package.
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path, PurePosixPath


ROOT = Path(os.environ.get("KOKORO_ROOT", Path(__file__).resolve().parent)).resolve()
os.environ.setdefault("HF_HOME", str(ROOT))

import gradio as gr
import numpy as np
import soundfile as sf
from kokoro import KPipeline
SOURCE_VALUE = os.environ.get("KOKORO_SOURCE_DIR")
PLAN_VALUE = os.environ.get("KOKORO_PLAN_JSON")
if not SOURCE_VALUE or not PLAN_VALUE:
    raise RuntimeError(
        "Set KOKORO_SOURCE_DIR and KOKORO_PLAN_JSON to the local audio corpus "
        "and review-plan JSON before starting the review tool."
    )
SOURCE = Path(SOURCE_VALUE).expanduser().resolve()
PLAN_PATH = Path(PLAN_VALUE).expanduser().resolve()
VOICE = os.environ.get("KOKORO_VOICE", "af_heart")
LANG_CODE = os.environ.get("KOKORO_LANG_CODE", "a")
SPEED = float(os.environ.get("KOKORO_SPEED", "1.0"))
EXPECTED_MANIFEST_ROWS = int(os.environ.get("KOKORO_EXPECTED_MANIFEST_ROWS", "1543"))
FFMPEG_VALUE = os.environ.get("KOKORO_FFMPEG")
FFMPEG = Path(FFMPEG_VALUE).expanduser().resolve() if FFMPEG_VALUE else ROOT / "ffmpeg.exe"
SAMPLE_RATE = 24000

if not ROOT.is_dir():
    raise RuntimeError(f"KOKORO_ROOT does not exist: {ROOT}")
if not SOURCE.is_dir():
    raise RuntimeError(f"KOKORO_SOURCE_DIR does not exist: {SOURCE}")
if not PLAN_PATH.is_file():
    raise RuntimeError(f"KOKORO_PLAN_JSON does not exist: {PLAN_PATH}")

with PLAN_PATH.open("r", encoding="utf-8") as stream:
    PLAN = json.load(stream)
if not isinstance(PLAN, list) or not PLAN:
    raise ValueError("The review plan must be a non-empty JSON array.")

ALLOWED_ACTIONS = {"original", "retry_v1", "retry_v2", "retry_v3"}
for row in PLAN:
    if not isinstance(row, dict) or row.get("action") not in ALLOWED_ACTIONS:
        raise ValueError("The review plan contains an invalid row or action.")
    audio_path = str(row.get("audio_path", ""))
    rel = PurePosixPath(audio_path)
    if (rel.is_absolute() or not rel.parts or ".." in rel.parts
            or "\\" in audio_path or ":" in audio_path):
        raise ValueError(f"Unsafe audio_path in review plan: {audio_path!r}")
    if not row.get("display_text") or not row.get("kind"):
        raise ValueError("Each review-plan row must include display_text and kind.")

JOBS = [row for row in PLAN if row["action"] == "retry_v3"]
if not JOBS:
    raise ValueError("The review plan contains no retry_v3 jobs.")

OUT = SOURCE / "retry_live"
OUT.mkdir(parents=True, exist_ok=True)
STATE = OUT / "review.json"
review = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
if not isinstance(review, dict):
    raise ValueError("review.json must contain a JSON object.")

pipe = None
choices = ["original", "retry_v1", "retry_v2", "retry_v3_exact", "retry_live"]


def key(row: dict) -> str:
    return str(row["audio_path"])


def safe_relative_path(value: str) -> Path:
    rel = PurePosixPath(value)
    if (rel.is_absolute() or not rel.parts or ".." in rel.parts
            or "\\" in value or ":" in value):
        raise ValueError(f"Unsafe relative audio path: {value!r}")
    target = (SOURCE / Path(*rel.parts)).resolve()
    if target != SOURCE and SOURCE not in target.parents:
        raise ValueError(f"Audio path escapes source directory: {value!r}")
    return target


def path_for(row: dict, choice: str) -> Path:
    if choice not in choices:
        raise ValueError(f"Unknown audio choice: {choice}")
    base = SOURCE if choice == "original" else SOURCE / choice
    rel = safe_relative_path(key(row))
    target = (base / rel.relative_to(SOURCE)).resolve()
    if target != base.resolve() and base.resolve() not in target.parents:
        raise ValueError("Resolved audio path escapes its selected directory.")
    return target


def existing(path: Path) -> str | None:
    return str(path) if path.is_file() and path.stat().st_size else None


def save_review() -> None:
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(STATE)


def load(index: int | str):
    row = JOBS[int(index)]
    saved = review.get(key(row), {})
    text = saved.get("text", row.get("tts_text", row.get("phonemes", "")))
    mode = saved.get(
        "mode", "직접 음소" if "ˈ" in text or "ɡ" in text else "일반 텍스트"
    )
    return (
        f"{int(index) + 1}/{len(JOBS)} | {row['display_text']} | 확정 {len(review)}/{len(JOBS)}",
        row.get("note", ""),
        text,
        mode,
        *[existing(path_for(row, choice)) for choice in choices],
        saved.get("choice", "retry_live"),
        saved.get("memo", ""),
        saved.get("phonemes", ""),
    )


def synth(index: int, text: str, mode: str):
    global pipe
    row = JOBS[int(index)]
    if not isinstance(text, str) or not text.strip():
        raise gr.Error("입력값이 비어 있습니다.")
    if pipe is None:
        pipe = KPipeline(lang_code=LANG_CODE)

    pieces = []
    actual_phonemes = []
    if mode == "직접 음소":
        model = pipe.model
        pack = pipe.load_voice(VOICE).to(model.device)
        unsupported = set(text) - set(model.vocab)
        if unsupported:
            raise gr.Error("지원하지 않는 음소: " + repr(unsupported))
        if not 0 < len(text) <= min(510, len(pack)):
            raise gr.Error("음소 길이 오류")
        audio = KPipeline.infer(model, text, pack, SPEED)
        actual_phonemes.append(text)
        if audio is not None:
            pieces.append(audio.detach().cpu().numpy().reshape(-1))
    else:
        for _, phonemes, audio in pipe(text, voice=VOICE, speed=SPEED):
            actual_phonemes.append(phonemes)
            if audio is not None:
                pieces.append(audio.detach().cpu().numpy().reshape(-1))

    if not pieces:
        raise gr.Error("음성 생성 실패")
    samples = np.concatenate(pieces)
    if not samples.size or not np.isfinite(samples).all():
        raise gr.Error("잘못된 음성 데이터")

    target = path_for(row, "retry_live")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        folder = Path(temporary)
        wav_path = folder / "audio.wav"
        mp3_path = folder / "audio.mp3"
        sf.write(str(wav_path), samples, SAMPLE_RATE)
        ffmpeg = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
        result = subprocess.run(
            [ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(wav_path),
             "-ar", str(SAMPLE_RATE), "-ac", "1", "-codec:a", "libmp3lame",
             "-b:a", "192k", str(mp3_path)],
            check=False, capture_output=True, timeout=60,
        )
        if result.returncode:
            message = result.stderr.decode(errors="replace").strip()
            raise gr.Error(message or "FFmpeg conversion failed.")
        if not mp3_path.is_file() or not mp3_path.stat().st_size:
            raise gr.Error("빈 MP3")
        mp3_path.replace(target)

    if key(row) in review and review[key(row)].get("choice") == "retry_live":
        del review[key(row)]
        save_review()
    metadata = {
        "text": text,
        "mode": mode,
        "phonemes": " | ".join(actual_phonemes),
    }
    target.with_suffix(".json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return str(target), metadata["phonemes"], "retry_live", "생성 완료. 재생 후 확정하세요."


def approve(index: int | str, choice: str, memo: str):
    row = JOBS[int(index)]
    if choice not in choices:
        raise gr.Error("유효하지 않은 음원 선택입니다.")
    selected_path = path_for(row, choice)
    if not existing(selected_path):
        raise gr.Error("선택한 음원이 없습니다.")
    metadata = {}
    if choice == "retry_live":
        metadata_path = selected_path.with_suffix(".json")
        if not metadata_path.is_file():
            raise gr.Error("실시간 생성 음원의 메타데이터가 없습니다.")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not metadata.get("text") or not metadata.get("mode"):
            raise gr.Error("실시간 생성 메타데이터가 불완전합니다.")
    review[key(row)] = {"choice": choice, "memo": memo, **metadata}
    save_review()
    return min(int(index) + 1, len(JOBS) - 1), f"확정 {len(review)}/{len(JOBS)}"


def reject(index: int | str, memo: str):
    row = JOBS[int(index)]
    review.pop(key(row), None)
    save_review()
    return "수정 필요 — 다시 합성하거나 다른 음원을 선택하세요."


def manifest_tts_text(row: dict, selected_source: str, saved: dict) -> str | None:
    if selected_source == "original":
        return None
    if selected_source == "retry_v1":
        return row.get("retry_v1_tts")
    if selected_source == "retry_v2":
        phonemes = row.get("phonemes")
        return phonemes.replace("g", "ɡ") if isinstance(phonemes, str) else None
    if selected_source == "retry_v3_exact":
        return row.get("tts_text")
    if selected_source == "retry_live":
        return saved.get("text")
    raise ValueError(f"Unknown selected source: {selected_source}")


def finalize():
    if any(key(row) not in review for row in JOBS):
        raise gr.Error(f"{len(JOBS)}개 항목을 모두 확정해야 합니다.")
    manifest_path = SOURCE / "manifest.csv"
    if not manifest_path.is_file():
        raise gr.Error("원본 manifest.csv가 없습니다.")
    with manifest_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != EXPECTED_MANIFEST_ROWS:
        raise gr.Error(
            f"Manifest 행 수 불일치: 기대 {EXPECTED_MANIFEST_ROWS}, 실제 {len(rows)}"
        )
    if not rows or len({row.get("audio_path") for row in rows}) != len(rows):
        raise gr.Error("Manifest가 비어 있거나 audio_path가 중복됩니다.")

    plan_by_path = {key(row): row for row in PLAN}
    if len(plan_by_path) != len(PLAN):
        raise gr.Error("Review plan에 중복 audio_path가 있습니다.")
    prepared = []
    for manifest_row in rows:
        relative = manifest_row.get("audio_path", "")
        try:
            safe_relative_path(relative)
        except ValueError as error:
            raise gr.Error(str(error)) from error
        plan_row = plan_by_path.get(relative)
        selected_source = plan_row["action"] if plan_row else "original"
        saved = review.get(relative, {})
        if selected_source == "retry_v3":
            selected_source = saved.get("choice")
        if selected_source not in choices:
            raise gr.Error(f"유효하지 않은 채택 음원: {relative}")
        selected_audio = path_for({"audio_path": relative}, selected_source)
        if not existing(selected_audio):
            raise gr.Error(f"누락된 음원: {relative} ({selected_source})")

        updated = dict(manifest_row)
        updated["selected_source"] = selected_source
        if plan_row and selected_source != "original":
            tts_text = manifest_tts_text(plan_row, selected_source, saved)
            if not tts_text:
                raise gr.Error(f"선택된 음원의 TTS 입력값이 없습니다: {relative}")
            updated["tts_text"] = tts_text
            updated["status"] = "created"
            updated["error"] = ""
        prepared.append((selected_audio, relative, updated))

    final_dir = SOURCE / "final"
    if final_dir.exists():
        raise gr.Error("final 폴더가 이미 있습니다. 덮어쓰지 않습니다.")
    staging = SOURCE / f"final_building_{uuid.uuid4().hex}"
    staging.mkdir()
    try:
        for audio_path, relative, _ in prepared:
            destination = staging / Path(*PurePosixPath(relative).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(audio_path, destination)
        output_manifest = staging / "manifest.csv"
        with output_manifest.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(prepared[0][2]))
            writer.writeheader()
            writer.writerows(item[2] for item in prepared)
        staging.rename(final_dir)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return f"최종 {len(prepared)}개 저장: {final_dir}"


with gr.Blocks(title="Kokoro 실시간 발음 검수") as app:
    gr.Markdown("# 실시간 발음 수정 및 확정")
    index = gr.Dropdown(
        choices=[(f"{i + 1}. {row['display_text']} ({row['kind']})", i)
                 for i, row in enumerate(JOBS)],
        value=0,
        label="항목",
    )
    heading = gr.Textbox(label="진행", interactive=False)
    note = gr.Textbox(label="기존 수정 지시", interactive=False)
    text = gr.Textbox(label="합성 입력 (그대로 전달)")
    mode = gr.Radio(["일반 텍스트", "직접 음소"], label="합성 방식")
    gr.Markdown(
        "일반 텍스트: 영어 문장 그대로. 직접 음소: Kokoro 내부 음소만 입력. "
        "A는 직접 음소에서 에이이며 일반 텍스트에서는 관사로 읽힐 수 있습니다. "
        "혼합 문자열은 자동 변환하지 않습니다."
    )
    generate = gr.Button("즉시 합성", variant="primary")
    phonemes = gr.Textbox(label="실제 모델 음소", interactive=False)
    audio_components = [
        gr.Audio(label=choice, type="filepath", interactive=False)
        for choice in choices
    ]
    selected_choice = gr.Radio(choices, label="채택 음원", value="retry_live")
    memo = gr.Textbox(label="메모")
    status = gr.Textbox(label="상태", interactive=False)
    with gr.Row():
        previous = gr.Button("이전")
        approve_button = gr.Button("정상 / 확정 후 다음", variant="primary")
        reject_button = gr.Button("수정 필요")
        next_button = gr.Button("다음")
    finalize_button = gr.Button("최종 음원 및 Manifest 정리")

    outputs = [heading, note, text, mode, *audio_components,
               selected_choice, memo, phonemes]
    app.load(load, index, outputs)
    index.change(load, index, outputs)
    generate.click(
        synth, [index, text, mode],
        [audio_components[-1], phonemes, selected_choice, status],
    )
    approve_button.click(approve, [index, selected_choice, memo], [index, status])
    reject_button.click(reject, [index, memo], status)
    previous.click(lambda value: max(0, int(value) - 1), index, index)
    next_button.click(lambda value: min(len(JOBS) - 1, int(value) + 1), index, index)
    finalize_button.click(finalize, None, status)


if __name__ == "__main__":
    app.queue().launch(server_name="127.0.0.1", inbrowser=True, share=False)
