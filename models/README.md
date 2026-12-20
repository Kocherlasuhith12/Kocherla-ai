# Models

Model weights are **never** committed to this repository.

* LLMs live in the inference engine (e.g. `ollama pull gemma3:4b`).
* Speech models live in `%LOCALAPPDATA%\KocherlaAI\data\models\` and are installed by an
  explicit user action:
  * UI: **AI Models → Speech models → Download** (verified with pinned checksums), or
  * `python scripts/download_speech_models.py --list`
  * Telugu/Hindi Whisper fine-tunes: `scripts/convert_hf_whisper.py` (see script header).

Licences per model are listed in `docs/compatibility-matrix.md` and shown in the UI.
