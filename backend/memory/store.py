"""Local SQLite storage: personal memory, voice conversations, notes, reminders,
tool audit log. Text-chat history and document RAG live in Open WebUI during
prototyping (see docs/adr/0002-open-webui.md).

Everything is stored in ``<data_dir>/kocherla.db`` on this device only.
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from ..security import secretbox
from ..security.context import device_name

log = logging.getLogger("kocherla")

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY, text TEXT NOT NULL, category TEXT DEFAULT 'fact',
    source TEXT DEFAULT 'user', language TEXT, created_at REAL, updated_at REAL,
    expires_at REAL
);
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(text, content='memories', content_rowid='rowid');
CREATE TRIGGER IF NOT EXISTS mem_ai AFTER INSERT ON memories BEGIN
  INSERT INTO memories_fts(rowid, text) VALUES (new.rowid, new.text); END;
CREATE TRIGGER IF NOT EXISTS mem_ad AFTER DELETE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts, rowid, text) VALUES('delete', old.rowid, old.text); END;
CREATE TRIGGER IF NOT EXISTS mem_au AFTER UPDATE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts, rowid, text) VALUES('delete', old.rowid, old.text);
  INSERT INTO memories_fts(rowid, text) VALUES (new.rowid, new.text); END;

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY, title TEXT, mode TEXT DEFAULT 'voice', created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY, conversation_id TEXT REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT, content TEXT, language TEXT, metrics TEXT, created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, title TEXT, body TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY, text TEXT, due_at REAL, created_at REAL, fired INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, text TEXT NOT NULL, done INTEGER DEFAULT 0, created_at REAL, done_at REAL, started_at REAL
);
CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, aliases TEXT DEFAULT '', phone TEXT NOT NULL,
    created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tool TEXT, args TEXT, status TEXT,
    result TEXT, confirmed INTEGER, origin TEXT
);
-- backend/security/center.py: what the Security page and "show my recent security activity" tell
CREATE TABLE IF NOT EXISTS security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, last_ts REAL, kind TEXT, severity TEXT,
    count INTEGER DEFAULT 1, data TEXT, seen INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS device_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, device_id TEXT, name TEXT, kind TEXT, event TEXT,
    detail TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
-- backend/expenses: money spent, in rupees; item = the thing in English ("petrol"), what = as it was said
CREATE TABLE IF NOT EXISTS expenses (
    id TEXT PRIMARY KEY, amount REAL, category TEXT, item TEXT, what TEXT, spent_at REAL, created_at REAL
);
-- backend/learning: words told as the word of the day or asked in the quiz; again = right answers still
-- needed until a word that was answered wrong stops coming back
CREATE TABLE IF NOT EXISTS english_words (
    word TEXT PRIMARY KEY, shown_at REAL, asked INTEGER DEFAULT 0, correct INTEGER DEFAULT 0,
    again INTEGER DEFAULT 0, last_at REAL
);
-- backend/sounds: when the doorbell, a cooker's whistle or a wrong sound of the fan was heard; never the sound itself
CREATE TABLE IF NOT EXISTS sounds_heard (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, at REAL);
"""


MAX_EVENTS = 1000  # security events kept, the newest ones
MAX_SOUNDS = 500  # times at which a sound was heard, the newest ones


def _now() -> float:
    return time.time()


def _id() -> str:
    return uuid.uuid4().hex


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA secure_delete=ON")  # what is deleted or replaced is overwritten in the file
        self.db.executescript(SCHEMA)
        self.on_audit: Callable[[str, str, str, bool], None] | None = None  # (tool, status, origin, confirmed)
        self._migrate()
        self._seal_secrets()

    def _migrate(self) -> None:
        """Columns added after the first release; existing databases get them here."""
        def add(table: str, col: str, decl: str) -> None:
            cols = {r["name"] for r in self._q(f"PRAGMA table_info({table})")}
            if col not in cols:
                self._x(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

        add("reminders", "kind", "TEXT DEFAULT 'reminder'")  # reminder | alarm | timer
        add("reminders", "warned", "INTEGER DEFAULT 0")  # "Your reminder is in 5 minutes" was said
        add("notes", "updated_at", "REAL")
        add("contacts", "email", "TEXT DEFAULT ''")  # for email drafts; phone may then be ""
        add("tasks", "started_at", "REAL")  # an open task that has it is in progress
        add("audit_log", "device", "TEXT DEFAULT ''")  # the paired device it came from; "" = this computer

    def _seal_secrets(self) -> None:
        """Encrypt the keys and tokens that an earlier version saved as plain text, and remove what is left
        of them in the database file. One that cannot be encrypted stays as it was."""
        if not secretbox.available():
            return
        done = 0
        for key in secretbox.SECRET_SETTINGS:
            raw = self._raw_setting(key)
            if not raw or secretbox.is_sealed(raw):
                continue
            try:
                self._write_setting(key, secretbox.seal(raw))
                done += 1
            except OSError as e:
                log.warning("%s could not be encrypted: %s", key, e)
        if done:
            log.info("%d saved key(s) or token(s) are encrypted now", done)
            try:
                with self._lock:
                    self.db.execute("VACUUM")
                    self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
            except sqlite3.OperationalError as e:  # another program has the database open
                log.warning("old copies of the keys may remain in the database file until it is compacted: %s", e)

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def _x(self, sql: str, args: tuple = ()) -> int:
        with self._lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.rowcount

    # -- settings -------------------------------------------------------------
    def _raw_setting(self, key: str, default=None):
        rows = self._q("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def get_setting(self, key: str, default=None):
        value = self._raw_setting(key, default)
        if key in secretbox.SECRET_SETTINGS and secretbox.is_sealed(value):
            try:
                return secretbox.unseal(value)
            except OSError as e:  # the database came from another Windows account: enter the key again
                log.warning("%s cannot be read on this Windows account: %s", key, e)
                return default
        return value

    def set_setting(self, key: str, value) -> None:
        if key in secretbox.SECRET_SETTINGS and value and secretbox.available():
            value = secretbox.seal(value)
        self._write_setting(key, value)

    def secret_state(self, key: str) -> str:
        """"none", "encrypted", "plain" (not on Windows) or "unreadable" (from another Windows account)."""
        raw = self._raw_setting(key)
        if not raw:
            return "none"
        if not secretbox.is_sealed(raw):
            return "plain"
        try:
            secretbox.unseal(raw)
            return "encrypted"
        except OSError:
            return "unreadable"

    def _write_setting(self, key: str, value) -> None:
        self._x("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value)))

    # -- memories -------------------------------------------------------------
    def add_memory(self, text: str, category: str = "fact", source: str = "user",
                   language: str | None = None, ttl_days: float | None = None) -> dict:
        mid, now = _id(), _now()
        exp = now + ttl_days * 86400 if ttl_days else None
        self._x("INSERT INTO memories(id,text,category,source,language,created_at,updated_at,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?)", (mid, text.strip(), category, source, language, now, now, exp))
        return self.get_memory(mid)

    def get_memory(self, mid: str) -> dict | None:
        rows = self._q("SELECT * FROM memories WHERE id=?", (mid,))
        return rows[0] if rows else None

    def list_memories(self) -> list[dict]:
        self.purge_expired()
        return self._q("SELECT * FROM memories ORDER BY updated_at DESC")

    def update_memory(self, mid: str, text: str) -> dict | None:
        self._x("UPDATE memories SET text=?, updated_at=? WHERE id=?", (text.strip(), _now(), mid))
        return self.get_memory(mid)

    def delete_memory(self, mid: str) -> bool:
        return self._x("DELETE FROM memories WHERE id=?", (mid,)) > 0

    def delete_all_memories(self) -> int:
        return self._x("DELETE FROM memories")

    def purge_expired(self) -> int:
        return self._x("DELETE FROM memories WHERE expires_at IS NOT NULL AND expires_at < ?", (_now(),))

    def steady_memories(self, limit: int = 12, max_chars: int = 1500) -> list[str]:
        """The memories every reply gets: preferences first, then the newest facts. The list does not
        depend on the question, so the prompt that holds it stays the same from question to question."""
        self.purge_expired()
        out: list[str] = []
        for r in self._q("SELECT text FROM memories ORDER BY category!='preference', updated_at DESC, rowid DESC"):
            if r["text"] in out or (out and sum(map(len, out)) + len(r["text"]) > max_chars):
                continue
            out.append(r["text"])
            if len(out) == limit:
                break
        return out

    def matching_memories(self, query: str, known: list[str], limit: int = 3) -> list[str]:
        """Memories about this question that are not in ``known`` (a store larger than steady_memories)."""
        if self._q("SELECT COUNT(*) AS n FROM memories")[0]["n"] <= len(known):
            return []
        return [t for t in self._facts_about(query, limit + len(known)) if t not in known][:limit]

    def relevant_memories(self, query: str, limit: int = 6) -> list[str]:
        """Preferences are always included; facts are ranked with FTS5 BM25."""
        self.purge_expired()
        prefs = [r["text"] for r in self._q(
            "SELECT text FROM memories WHERE category='preference' ORDER BY updated_at DESC LIMIT ?", (limit,))]
        facts = self._facts_about(query, limit)
        if not facts:  # small personal stores: fall back to most recent facts
            facts = [r["text"] for r in self._q(
                "SELECT text FROM memories WHERE category!='preference' ORDER BY updated_at DESC LIMIT 3")]
        seen, out = set(), []
        for t in prefs + facts:
            if t not in seen:
                seen.add(t)
                out.append(t)
        return out[:limit]

    def _facts_about(self, query: str, limit: int) -> list[str]:
        terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) > 2][:12]
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        try:
            return [r["text"] for r in self._q(
                "SELECT m.text FROM memories_fts f JOIN memories m ON m.rowid=f.rowid "
                "WHERE memories_fts MATCH ? AND m.category!='preference' ORDER BY bm25(memories_fts) LIMIT ?",
                (match, limit))]
        except sqlite3.OperationalError:
            return []

    # -- conversations ----------------------------------------------------------
    def create_conversation(self, title: str = "Voice conversation", mode: str = "voice") -> str:
        cid, now = _id(), _now()
        self._x("INSERT INTO conversations(id,title,mode,created_at,updated_at) VALUES(?,?,?,?,?)",
                (cid, title, mode, now, now))
        return cid

    def add_message(self, cid: str, role: str, content: str, language: str | None = None,
                    metrics: dict | None = None) -> str:
        mid, now = _id(), _now()
        self._x("INSERT INTO messages(id,conversation_id,role,content,language,metrics,created_at) VALUES(?,?,?,?,?,?,?)",
                (mid, cid, role, content, language, json.dumps(metrics) if metrics else None, now))
        self._x("UPDATE conversations SET updated_at=? WHERE id=?", (now, cid))
        return mid

    def rename_conversation(self, cid: str, title: str) -> None:
        self._x("UPDATE conversations SET title=? WHERE id=?", (title, cid))

    def list_conversations(self, query: str | None = None) -> list[dict]:
        if query:
            return self._q("SELECT DISTINCT c.* FROM conversations c JOIN messages m ON m.conversation_id=c.id "
                           "WHERE m.content LIKE ? OR c.title LIKE ? ORDER BY c.updated_at DESC",
                           (f"%{query}%", f"%{query}%"))
        return self._q("SELECT * FROM conversations ORDER BY updated_at DESC")

    def get_messages(self, cid: str) -> list[dict]:
        rows = self._q("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at", (cid,))
        for r in rows:
            r["metrics"] = json.loads(r["metrics"]) if r["metrics"] else None
        return rows

    def delete_conversation(self, cid: str) -> bool:
        return self._x("DELETE FROM conversations WHERE id=?", (cid,)) > 0

    # -- notes / reminders ------------------------------------------------------
    def add_note(self, title: str, body: str) -> dict:
        nid, now = _id(), _now()
        self._x("INSERT INTO notes(id,title,body,created_at,updated_at) VALUES(?,?,?,?,?)", (nid, title, body, now, now))
        return {"id": nid, "title": title, "body": body}

    def get_note(self, nid: str) -> dict | None:
        rows = self._q("SELECT * FROM notes WHERE id=?", (nid,))
        return rows[0] if rows else None

    def list_notes(self) -> list[dict]:
        return self._q("SELECT * FROM notes ORDER BY COALESCE(updated_at, created_at) DESC")

    def update_note(self, nid: str, title: str | None = None, body: str | None = None) -> dict | None:
        n = self.get_note(nid)
        if n is None:
            return None
        self._x("UPDATE notes SET title=?, body=?, updated_at=? WHERE id=?",
                (n["title"] if title is None else title, n["body"] if body is None else body, _now(), nid))
        return self.get_note(nid)

    def delete_note(self, nid: str) -> bool:
        return self._x("DELETE FROM notes WHERE id=?", (nid,)) > 0

    def add_reminder(self, text: str, due_at: float, kind: str = "reminder") -> dict:
        rid = _id()
        self._x("INSERT INTO reminders(id,text,due_at,created_at,kind) VALUES(?,?,?,?,?)",
                (rid, text, due_at, _now(), kind))
        return {"id": rid, "text": text, "due_at": due_at, "kind": kind}

    def get_reminder(self, rid: str) -> dict | None:
        rows = self._q("SELECT * FROM reminders WHERE id=?", (rid,))
        return rows[0] if rows else None

    def list_reminders(self, include_fired: bool = False) -> list[dict]:
        sql = "SELECT * FROM reminders" + ("" if include_fired else " WHERE fired=0") + " ORDER BY due_at"
        return self._q(sql)

    def clear_fired_reminders(self) -> int:
        return self._x("DELETE FROM reminders WHERE fired=1")

    def due_reminders(self) -> list[dict]:
        rows = self._q("SELECT * FROM reminders WHERE fired=0 AND due_at<=?", (_now(),))
        for r in rows:
            self._x("UPDATE reminders SET fired=1 WHERE id=?", (r["id"],))
        return rows

    def reminder_warned(self, rid: str) -> None:
        self._x("UPDATE reminders SET warned=1 WHERE id=?", (rid,))

    def delete_reminder(self, rid: str) -> bool:
        return self._x("DELETE FROM reminders WHERE id=?", (rid,)) > 0

    # -- expenses (backend/expenses) --------------------------------------------------
    def add_expense(self, amount: float, category: str, item: str, what: str, spent_at: float) -> dict:
        row = {"id": _id(), "amount": amount, "category": category, "item": item, "what": what, "spent_at": spent_at, "created_at": _now()}
        self._x("INSERT INTO expenses(id,amount,category,item,what,spent_at,created_at) VALUES(?,?,?,?,?,?,?)", tuple(row.values()))
        return row

    def get_expense(self, eid: str) -> dict | None:
        rows = self._q("SELECT * FROM expenses WHERE id=?", (eid,))
        return rows[0] if rows else None

    def list_expenses(self, start: float = 0.0, end: float = 1e12) -> list[dict]:
        """Newest first: by the day of spending for a period, and by when it was told for "the last expense"."""
        rows = self._q("SELECT * FROM expenses WHERE spent_at>=? AND spent_at<? ORDER BY created_at DESC, rowid DESC", (start, end))
        return sorted(rows, key=lambda e: -e["spent_at"]) if start else rows

    def update_expense(self, eid: str, amount: float) -> dict | None:
        self._x("UPDATE expenses SET amount=? WHERE id=?", (amount, eid))
        return self.get_expense(eid)

    def delete_expense(self, eid: str) -> bool:
        return self._x("DELETE FROM expenses WHERE id=?", (eid,)) > 0

    # -- English words: the word of the day and the vocabulary quiz (backend/learning) ---
    def english_words(self) -> dict[str, dict]:
        return {r["word"]: r for r in self._q("SELECT * FROM english_words")}

    def english_word_shown(self, word: str, at: float) -> None:
        self._x("INSERT INTO english_words(word,shown_at) VALUES(?,?) ON CONFLICT(word) DO UPDATE SET shown_at=excluded.shown_at",
                (word, at))

    def english_word_answered(self, word: str, right: bool, again: int) -> None:
        """``again``: how many right answers a word needs after a wrong one."""
        self._x("INSERT INTO english_words(word,asked,correct,again,last_at) VALUES(?,1,?,?,?) ON CONFLICT(word) DO UPDATE SET "
                "asked=asked+1, correct=correct+excluded.correct, last_at=excluded.last_at, "
                "again=CASE WHEN excluded.correct THEN MAX(again-1,0) ELSE excluded.again END",
                (word, int(right), 0 if right else again, _now()))

    # -- tasks (to-do list) ---------------------------------------------------------
    def add_task(self, text: str) -> dict:
        tid = _id()
        self._x("INSERT INTO tasks(id,text,done,created_at) VALUES(?,?,0,?)", (tid, text.strip(), _now()))
        return self.get_task(tid)

    def get_task(self, tid: str) -> dict | None:
        rows = self._q("SELECT * FROM tasks WHERE id=?", (tid,))
        return rows[0] if rows else None

    def list_tasks(self, include_done: bool = False) -> list[dict]:
        sql = "SELECT * FROM tasks" + ("" if include_done else " WHERE done=0") + " ORDER BY done, created_at"
        return self._q(sql)

    def set_task_done(self, tid: str, done: bool = True) -> dict | None:
        self._x("UPDATE tasks SET done=?, done_at=? WHERE id=?", (int(done), _now() if done else None, tid))
        return self.get_task(tid)

    def set_task_status(self, tid: str, status: str) -> dict | None:
        """status: "todo", "doing" (in progress) or "done"."""
        if status == "done":
            return self.set_task_done(tid)
        self._x("UPDATE tasks SET done=0, done_at=NULL, started_at=? WHERE id=?",
                (_now() if status == "doing" else None, tid))
        return self.get_task(tid)

    def rename_task(self, tid: str, text: str) -> dict | None:
        self._x("UPDATE tasks SET text=? WHERE id=?", (text.strip(), tid))
        return self.get_task(tid)

    def delete_task(self, tid: str) -> bool:
        return self._x("DELETE FROM tasks WHERE id=?", (tid,)) > 0

    # -- contacts (names, phone numbers for WhatsApp and emails for drafts; this device only) -------------
    def add_contact(self, name: str, phone: str, aliases: str = "", email: str = "") -> dict:
        cid, now = _id(), _now()
        self._x("INSERT INTO contacts(id,name,aliases,phone,email,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (cid, name.strip(), aliases.strip(), phone, email.strip(), now, now))
        return self.get_contact(cid)

    def get_contact(self, cid: str) -> dict | None:
        rows = self._q("SELECT * FROM contacts WHERE id=?", (cid,))
        return rows[0] if rows else None

    def list_contacts(self) -> list[dict]:
        return self._q("SELECT * FROM contacts ORDER BY name COLLATE NOCASE")

    def update_contact(self, cid: str, name: str | None = None, phone: str | None = None,
                       aliases: str | None = None, email: str | None = None) -> dict | None:
        for col, val in (("name", name), ("phone", phone), ("aliases", aliases), ("email", email)):
            if val is not None:
                self._x(f"UPDATE contacts SET {col}=?, updated_at=? WHERE id=?",  # noqa: S608 - fixed column names
                        (val.strip(), _now(), cid))
        return self.get_contact(cid)

    def delete_contact(self, cid: str) -> bool:
        return self._x("DELETE FROM contacts WHERE id=?", (cid,)) > 0

    # -- audit ------------------------------------------------------------------
    def audit(self, tool: str, args: dict, status: str, result: str, confirmed: bool, origin: str) -> None:
        """One line of the action history. Anything that looks like a key or password is left out."""
        self._x("INSERT INTO audit_log(ts,tool,args,status,result,confirmed,origin,device) VALUES(?,?,?,?,?,?,?,?)",
                (_now(), tool, json.dumps(secretbox.redact(args), ensure_ascii=False), status,
                 secretbox.redact_text(result)[:2000], int(confirmed), origin, device_name()))
        if self.on_audit is not None:
            self.on_audit(tool, status, origin, confirmed)

    def audit_entries(self, limit: int = 200) -> list[dict]:
        return self._q("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))

    # -- security events and the pairing history (backend/security/center.py) ------
    def add_event(self, ts: float, kind: str, severity: str, data: dict, seen: bool = False) -> int:
        with self._lock:
            cur = self.db.execute("INSERT INTO security_events(ts,last_ts,kind,severity,data,seen) VALUES(?,?,?,?,?,?)",
                                  (ts, ts, kind, severity, json.dumps(data, ensure_ascii=False), int(seen)))
            self.db.execute("DELETE FROM security_events WHERE id <= ?", (cur.lastrowid - MAX_EVENTS,))
            self.db.commit()
            return cur.lastrowid

    def update_event(self, eid: int, last_ts: float, count: int, severity: str, data: dict, seen: bool) -> None:
        self._x("UPDATE security_events SET last_ts=?, count=?, severity=?, data=?, seen=? WHERE id=?",
                (last_ts, count, severity, json.dumps(data, ensure_ascii=False), int(seen), eid))

    def events(self, limit: int = 100, since: float = 0.0) -> list[dict]:
        rows = self._q("SELECT * FROM security_events WHERE last_ts>=? ORDER BY last_ts DESC, id DESC LIMIT ?", (since, limit))
        return [{**r, "data": json.loads(r["data"] or "{}"), "seen": bool(r["seen"])} for r in rows]

    def mark_events_seen(self) -> int:
        return self._x("UPDATE security_events SET seen=1 WHERE seen=0")

    def add_device_history(self, ts: float, device_id: str, name: str, kind: str, event: str, detail: str = "") -> None:
        self._x("INSERT INTO device_history(ts,device_id,name,kind,event,detail) VALUES(?,?,?,?,?,?)",
                (ts, device_id, name, kind, event, detail))

    def device_history(self, limit: int = 200) -> list[dict]:
        return self._q("SELECT * FROM device_history ORDER BY ts DESC, id DESC LIMIT ?", (limit,))

    # -- Sound Sense (backend/sounds) ---------------------------------------------
    def add_sound(self, kind: str, at: float) -> None:
        self._x("INSERT INTO sounds_heard (kind, at) VALUES (?,?)", (kind, at))
        self._x("DELETE FROM sounds_heard WHERE id <= (SELECT MAX(id) FROM sounds_heard) - ?", (MAX_SOUNDS,))

    def list_sounds(self, since: float = 0.0, limit: int = MAX_SOUNDS) -> list[dict]:
        """The newest first."""
        return self._q("SELECT kind, at FROM sounds_heard WHERE at >= ? ORDER BY id DESC LIMIT ?", (since, limit))

    # -- privacy ------------------------------------------------------------------
    def export_all(self) -> dict:
        return {
            "exported_at": _now(),
            "memories": self.list_memories(),
            "conversations": [{**c, "messages": self.get_messages(c["id"])} for c in self.list_conversations()],
            "notes": self.list_notes(),
            "reminders": self.list_reminders(include_fired=True),
            "tasks": self.list_tasks(include_done=True),
            "english_words": list(self.english_words().values()),
            "expenses": self.list_expenses(),
            "sounds_heard": self.list_sounds(),
            "contacts": self.list_contacts(),
            "audit_log": self.audit_entries(10_000),
            "security_events": self.events(MAX_EVENTS),
            "device_history": self.device_history(10_000),
            **self._music_export(),
        }

    def _tables(self) -> set[str]:
        return {r["name"] for r in self._q("SELECT name FROM sqlite_master WHERE type='table'")}

    def _music_export(self) -> dict:
        """Music Hub personal data (backend/music/library.py): playlists, favourites, listening history."""
        if "music_playlists" not in self._tables():
            return {}
        return {"music_playlists": [{**p, "track_ids": [r["track_id"] for r in self._q(
                    "SELECT track_id FROM music_playlist_items WHERE playlist_id=? ORDER BY pos", (p["id"],))]}
                    for p in self._q("SELECT * FROM music_playlists")],
                "music_favourites": self._q("SELECT id, path, title, artist FROM music_tracks WHERE favourite=1"),
                "music_history": self._q("SELECT * FROM music_history ORDER BY id DESC LIMIT 10000")}

    def erase_all(self) -> None:
        with self._lock:
            for t in ("messages", "conversations", "memories", "notes", "reminders", "tasks", "contacts", "audit_log",
                      "security_events", "device_history", "english_words", "expenses", "sounds_heard"):
                self.db.execute(f"DELETE FROM {t}")  # noqa: S608 - fixed table names
            # Sound Sense: what it learned about your doorbell and your laptop's fan; the last forecasts and headlines
            self.db.execute("DELETE FROM settings WHERE key IN ('sound_doorbell', 'sound_fan', 'weather_saved', 'news_saved')")
            if "music_playlists" in self._tables():
                # Music Hub: playlists and history go; the index of the user's own files is kept
                # (it is rebuilt from the folders anyway), but favourites and play counts are cleared.
                for t in ("music_playlist_items", "music_playlists", "music_history"):
                    self.db.execute(f"DELETE FROM {t}")  # noqa: S608 - fixed table names
                self.db.execute("UPDATE music_tracks SET favourite=0, play_count=0, last_played=NULL")
                self.db.execute("DELETE FROM settings WHERE key='music_queue'")
            self.db.commit()
            self.db.execute("VACUUM")
