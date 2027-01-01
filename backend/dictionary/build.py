"""Download the English dictionary once and build the offline database KOCHERLA reads.

Sources (both pinned: a fixed release and a fixed commit, checked against SHA-256):

* Open English WordNet 2024 (CC BY 4.0): about 120,000 meanings for about 150,000 words and phrases,
  with parts of speech, examples, synonyms and opposites.
* dwyl/english-words ``words_alpha.txt`` (Unlicense): 370,105 English words, letters only. It adds words
  WordNet has no meaning for (plurals, verb forms, rare words), for "is X a word?" and spelling.

The downloads are read as data only (the XML's external DTD is never fetched) and deleted after the build.
The result is one SQLite file, ``<data_dir>/dictionary/english.sqlite``.
"""
from __future__ import annotations

import gzip
import hashlib
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

SOURCES = {
    "oewn": {
        "url": "https://github.com/globalwordnet/english-wordnet/releases/download/2024-edition/"
               "english-wordnet-2024.xml.gz",
        "sha256": "e1f633b0a93758cae34ea27c44c4dad310a8af2467b155f99dd6673af697e875",
        "size": 12_912_118,
        "name": "Open English WordNet 2024",
        "license": "CC BY 4.0",
    },
    "words": {
        "url": "https://raw.githubusercontent.com/dwyl/english-words/"
               "20f5cc9b3f0ccc8ce45d814c532b7c2031bba31c/words_alpha.txt",
        "sha256": "3ed0c94610d8bcf7c11bbb49c56aa49c7234d32b66824df91f554169e572da48",
        "size": 4_234_910,
        "name": "dwyl/english-words (words_alpha.txt)",
        "license": "Unlicense",
    },
}
SCHEMA_VERSION = 1
POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb", "c": "conjunction",
       "p": "adposition", "x": "other", "u": "other"}


def db_path(data_dir: Path) -> Path:
    return Path(data_dir) / "dictionary" / "english.sqlite"


def download(key: str, dest: Path, log=print) -> Path:
    src = SOURCES[key]
    dest.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    tmp = dest.with_suffix(dest.suffix + ".part")
    log(f"Downloading {src['name']} ({src['size'] / 1e6:.1f} MB) ...")
    with httpx.stream("GET", src["url"], follow_redirects=True, timeout=60) as r, open(tmp, "wb") as f:
        r.raise_for_status()
        for chunk in r.iter_bytes(1 << 16):
            h.update(chunk)
            f.write(chunk)
    if h.hexdigest() != src["sha256"]:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{src['name']}: checksum mismatch, download discarded")
    tmp.replace(dest)
    return dest


def _norm(word: str) -> str:
    return " ".join(word.replace("_", " ").split()).lower()


def parse_oewn(xml_gz: Path):
    """Yields ("entry", lemma, pos, [(synset, sense_id)]), ("synset", id, pos, definition, examples, members)
    and ("antonym", sense_id, target_sense_id)."""
    with gzip.open(xml_gz, "rb") as f:
        lemma = pos = None
        senses: list[tuple[str, str]] = []
        for event, el in ET.iterparse(f, events=("start", "end")):
            tag = el.tag
            if event == "start":
                if tag == "LexicalEntry":
                    lemma, pos, senses = None, None, []
                continue
            if tag == "Lemma":
                lemma, pos = el.get("writtenForm"), el.get("partOfSpeech")
            elif tag == "Sense":
                senses.append((el.get("synset"), el.get("id")))
                for rel in el.findall("SenseRelation"):
                    if rel.get("relType") == "antonym":
                        yield ("antonym", el.get("id"), rel.get("target"))
            elif tag == "LexicalEntry":
                if lemma:
                    yield ("entry", el.get("id"), lemma, pos, senses)
                el.clear()
            elif tag == "Synset":
                defs = [d.text or "" for d in el.findall("Definition")]
                exs = [e.text or "" for e in el.findall("Example")]
                yield ("synset", el.get("id"), el.get("partOfSpeech"), "; ".join(d for d in defs if d),
                       exs, (el.get("members") or "").split())
                el.clear()


def build(oewn_gz: Path, words_txt: Path, out: Path, log=print) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE words(word TEXT PRIMARY KEY) WITHOUT ROWID;
        CREATE TABLE synsets(id TEXT PRIMARY KEY, pos TEXT, definition TEXT, examples TEXT, members TEXT)
            WITHOUT ROWID;
        CREATE TABLE senses(word TEXT, lemma TEXT, pos TEXT, rank INTEGER, synset TEXT, sense TEXT);
        CREATE TABLE antonyms(sense TEXT, target TEXT);
    """)
    entry_lemma: dict[str, str] = {}
    sense_lemma: dict[str, str] = {}
    n_syn = n_ent = 0
    t0 = time.time()
    log("Reading Open English WordNet ...")
    for row in parse_oewn(oewn_gz):
        if row[0] == "entry":
            _, eid, lemma, pos, senses = row
            entry_lemma[eid] = lemma
            key = _norm(lemma)
            con.executemany("INSERT INTO senses VALUES (?,?,?,?,?,?)",
                            [(key, lemma, pos, i, syn, sid) for i, (syn, sid) in enumerate(senses)])
            for _, sid in senses:
                sense_lemma[sid] = lemma
            n_ent += 1
        elif row[0] == "synset":
            _, sid, pos, definition, examples, members = row
            con.execute("INSERT INTO synsets VALUES (?,?,?,?,?)",
                        (sid, pos, definition, "\n".join(examples), " ".join(members)))
            n_syn += 1
        elif row[0] == "antonym" and row[1]:
            con.execute("INSERT INTO antonyms VALUES (?,?)", (row[1], row[2]))
    # members are entry ids: store the written words instead
    rows = con.execute("SELECT id, members FROM synsets").fetchall()
    con.executemany("UPDATE synsets SET members=? WHERE id=?",
                    [("|".join(entry_lemma.get(m, "") for m in members.split() if m in entry_lemma), sid)
                     for sid, members in rows])
    con.execute("CREATE TABLE antonym_words AS SELECT a.sense AS sense, t.lemma AS antonym FROM antonyms a "
                "JOIN senses t ON t.sense = a.target")
    con.execute("DROP TABLE antonyms")
    log("Adding the English word list ...")
    words = {_norm(lemma) for lemma in entry_lemma.values()}
    with open(words_txt, encoding="utf-8", errors="replace") as f:
        words.update(w.strip().lower() for w in f if w.strip())
    con.executemany("INSERT OR IGNORE INTO words VALUES (?)", ((w,) for w in sorted(words)))
    con.executescript("""
        CREATE INDEX senses_word ON senses(word);
        CREATE INDEX antonym_sense ON antonym_words(sense);
    """)
    stats = {"words": len(words), "entries": n_ent, "meanings": n_syn, "schema": SCHEMA_VERSION,
             "sources": "; ".join(f"{s['name']} ({s['license']})" for s in SOURCES.values()),
             "built": time.strftime("%Y-%m-%d")}
    con.executemany("INSERT INTO meta VALUES (?,?)", [(k, str(v)) for k, v in stats.items()])
    con.commit()
    con.execute("VACUUM")
    con.close()
    tmp.replace(out)
    log(f"Built {out} in {time.time() - t0:.0f} s: {stats['words']:,} words, {n_syn:,} meanings.")
    return stats


def install(data_dir: Path, log=print, keep_downloads: bool = False) -> dict:
    """Download both sources (about 17 MB), verify them, build the database, delete the downloads."""
    out = db_path(data_dir)
    dl = out.parent / "downloads"
    try:
        oewn = download("oewn", dl / "english-wordnet-2024.xml.gz", log)
        words = download("words", dl / "words_alpha.txt", log)
        return build(oewn, words, out, log)
    finally:
        if not keep_downloads:
            for p in dl.glob("*"):
                p.unlink(missing_ok=True)
            if dl.exists():
                dl.rmdir()
