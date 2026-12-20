"""The runtime VITS tokenizer must produce exactly the token ids Coqui TTS produced at export.

The fixture is the tokenizer.json written by scripts/tts_eval/export_vits_onnx.py for
SYSPIN/vits_Telugu_Female (MIT): character vocabulary plus Coqui's own ids for reference
sentences, including digits, Latin letters, punctuation, quotes, ZWNJ and newlines.
"""
import json
from pathlib import Path

import pytest

from backend.speech.catalog import CATALOG, model_dir, tts_engine
from backend.speech.tts.vits_onnx import VitsTokenizer, multilingual_clean

SPEC = json.loads((Path(__file__).parents[1] / "fixtures" / "syspin-te-female.tokenizer.json").read_text(encoding="utf-8"))


def test_matches_coqui_reference_ids_exactly():
    tok = VitsTokenizer(SPEC)
    assert len(tok.tests) >= 18
    assert tok.verify() == []


def test_blank_interspersing():
    tok = VitsTokenizer(SPEC)
    ids = tok.ids("సరే")
    if tok.add_blank:
        assert ids[0] == tok.blank_id and ids[-1] == tok.blank_id and len(ids) % 2 == 1


@pytest.mark.parametrize("raw,clean", [
    ("  ఏం   లేదు!\nచెప్పు.  ", "ఏం లేదు! చెప్పు."),
    ("9:30 - ok; (yes)", "9,30 ok, yes"),
    ('"Quoted"', "quoted"),
])
def test_cleaner(raw, clean):
    assert multilingual_clean(raw) == clean


def test_rejects_unknown_tokenizer_format():
    with pytest.raises(ValueError):
        VitsTokenizer({**SPEC, "format": "something-else"})


def test_catalog_entry_is_vits_in_its_own_folder(tmp_path):
    m = CATALOG["syspin-te-female"]
    assert m.kind == "tts" and tts_engine(m) == "vits" and m.languages == ("te",)
    assert model_dir(tmp_path, m) == tmp_path / "vits" / "syspin-te-female"
    assert tts_engine(CATALOG["te_IN-padmavathi-medium"]) == "piper"
