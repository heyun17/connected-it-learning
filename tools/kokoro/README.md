# Kokoro-based pronunciation audio tools

Project-specific utilities built around the Kokoro TTS runtime for producing and
reviewing pronunciation audio for the Connected IT Learning glossary.

## What is included

- `batch_gui_v239.py`: Gradio batch generator that reads the `Cards` worksheet,
  uses stable `term_id` values, applies reading overrides, creates MP3 files,
  skips existing outputs, and writes manifest/failure CSV reports.
- `retry_live.py`: local Gradio review tool for comparing original and revised
  audio, regenerating a selected item with text or phoneme input, recording
  approval decisions, and assembling a final audio directory and manifest.

These tools are project-specific integration code. They are not the Kokoro model,
voice assets, or the upstream Kokoro Windows GUI.

## Runtime and dependencies

The original workflow was developed against the Kokoro Windows bundle and its
embedded Python runtime. The batch generator imports `tts_core` from the bundle's
`scripts/gradio_v5` directory and uses Windows `System.Speech` for Korean text.
The live review tool uses `KPipeline`, Gradio, NumPy, SoundFile, and FFmpeg.

Use the matching Kokoro runtime and dependencies already installed with the
Windows bundle. `requirements.txt` lists the Python packages imported by these
scripts; it is not a lockfile and does not pin versions. FFmpeg must be available
as `ffmpeg.exe` under `KOKORO_ROOT` or on `PATH`.

## Configuration

### Batch generator

Place `batch_gui_v239.py` in the Kokoro bundle's `scripts/batch` directory, or set
`KOKORO_ROOT` to the bundle root before launching it. The default root inference
preserves the original `scripts/batch` layout.

```powershell
$env:KOKORO_ROOT = 'D:\Kokoro'
& "$env:KOKORO_ROOT\python\python.exe" .\batch_gui_v239.py
```

The workbook is selected in the UI. It must contain a `Cards` worksheet with
`term_id`, `용어`, `풀네임`, `용어 읽기 보정`, and `풀네임 읽기 보정` columns.

### Live review tool

The review plan and audio corpus are intentionally not included. Supply local
paths through environment variables:

```powershell
$env:KOKORO_ROOT = 'D:\Kokoro'
$env:KOKORO_SOURCE_DIR = 'D:\path\to\the\audio\run\speed_1_0'
$env:KOKORO_PLAN_JSON = 'D:\path\to\private\retry_plan_v3_exact.json'
$env:KOKORO_VOICE = 'af_heart'
$env:KOKORO_LANG_CODE = 'a'
$env:KOKORO_SPEED = '1.0'
& "$env:KOKORO_ROOT\python\python.exe" .\retry_live.py
```

Optional variables:

- `KOKORO_FFMPEG`: explicit path to FFmpeg executable.
- `KOKORO_EXPECTED_MANIFEST_ROWS`: expected row count in the source manifest
  (defaults to `1543` for the original project run).

The review UI binds to `127.0.0.1` and does not enable Gradio sharing.

## Data and privacy

Do not commit actual workbooks, review plans, review JSON, manifests, generated
MP3s, model weights, voice packs, FFmpeg binaries, API keys, or local machine
paths. The example review plan is synthetic and only documents the expected shape.

The live review tool writes approval state under
`KOKORO_SOURCE_DIR/retry_live/review.json` and refuses to overwrite an existing
`final` directory.

## Upstream attribution

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream projects and
third-party dependency notices.
