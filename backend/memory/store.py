"""Local SQLite storage: personal memory, voice conversations, notes, reminders,
tool audit log. Text-chat history and document RAG live in Open WebUI during
prototyping (see docs/adr/0002-open-webui.md).

Everything is stored in ``<data_dir>/kocherla.db`` on this device only.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path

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
    id TEXT PRIMARY KEY, text TEXT NOT NULL, done INTEGER DEFAULT 0, created_at REAL, done_at REAL
);
CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, aliases TEXT DEFAULT '', phone TEXT NOT NULL,
    created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tool TEXT, args TEXT, status TEXT,
    result TEXT, confirmed INTEGER, origin TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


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
        self.db.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        """Columns added after the first release; existing databases get them here."""
        def add(table: str, col: str, decl: str) -> None:
            cols = {r["name"] for r in self._q(f"PRAGMA table_info({table})")}
            if col not in cols:
                self._x(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

        add("reminders", "kind", "TEXT DEFAULT 'reminder'")  # reminder | alarm | timer
        add("notes", "updated_at", "REAL")
        add("contacts", "email", "TEXT DEFAULT ''")  # for email drafts; phone may then be ""

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def _x(self, sql: str, args: tuple = ()) -> int:
        with self._lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.rowcount

    # -- settings -------------------------------------------------------------
    def get_setting(self, key: str, default=None):
        rows = self._q("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def set_setting(self, key: str, value) -> None:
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

    def delete_reminder(self, rid: str) -> bool:
        return self._x("DELETE FROM reminders WHERE id=?", (rid,)) > 0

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
        self._x("INSERT INTO audit_log(ts,tool,args,status,result,confirmed,origin) VALUES(?,?,?,?,?,?,?)",
                (_now(), tool, json.dumps(args, ensure_ascii=False), status, result[:2000], int(confirmed), origin))

    def audit_entries(self, limit: int = 200) -> list[dict]:
        return self._q("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))

    # -- privacy ------------------------------------------------------------------
    def export_all(self) -> dict:
        return {
            "exported_at": _now(),
            "memories": self.list_memories(),
            "conversations": [{**c, "messages": self.get_messages(c["id"])} for c in self.list_conversations()],
            "notes": self.list_notes(),
            "reminders": self.list_reminders(include_fired=True),
            "tasks": self.list_tasks(include_done=True),
            "contacts": self.list_contacts(),
            "audit_log": self.audit_entries(10_000),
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
            for t in ("messages", "conversations", "memories", "notes", "reminders", "tasks", "contacts", "audit_log"):
                self.db.execute(f"DELETE FROM {t}")  # noqa: S608 - fixed table names
            if "music_playlists" in self._tables():
                # Music Hub: playlists and history go; the index of the user's own files is kept
                # (it is rebuilt from the folders anyway), but favourites and play counts are cleared.
                for t in ("music_playlist_items", "music_playlists", "music_history"):
                    self.db.execute(f"DELETE FROM {t}")  # noqa: S608 - fixed table names
                self.db.execute("UPDATE music_tracks SET favourite=0, play_count=0, last_played=NULL")
                self.db.execute("DELETE FROM settings WHERE key='music_queue'")
            self.db.commit()
            self.db.execute("VACUUM")
