import json
import sqlite3
from contextlib import contextmanager


class SQLite:
    """One document per immutable voice, job or editable project."""
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS docs(
                  kind TEXT, id TEXT, revision INTEGER, body TEXT,
                  PRIMARY KEY(kind,id));
                CREATE TABLE IF NOT EXISTS clips(signature TEXT PRIMARY KEY,id TEXT);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path,timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def unpack(row):
        if row is None:
            raise KeyError("Not found")
        key, rev, body = row
        return dict(json.loads(body), id=key, revision=rev)

    def get(self, kind, key):
        with self.connect() as db:
            return self.unpack(db.execute("SELECT id,revision,body FROM docs WHERE kind=? AND id=?",
                                          (kind,key)).fetchone())

    def items(self, kind):
        with self.connect() as db:
            return [self.unpack(row) for row in db.execute(
                "SELECT id,revision,body FROM docs WHERE kind=? ORDER BY rowid DESC",(kind,))]

    def queued_ids(self, limit=-1):
        with self.connect() as db:
            return [row[0] for row in db.execute("""
                SELECT id FROM docs WHERE kind='job' AND json_extract(body,'$.state')='queued'
                ORDER BY rowid LIMIT ?""",(limit,))]

    def job_summaries(self):
        with self.connect() as db:
            return [self.unpack(row) for row in db.execute("""
                SELECT id,revision,json_remove(body,'$.payload','$.result')
                FROM docs WHERE kind='job' ORDER BY rowid DESC""")]

    def render_totals(self):
        with self.connect() as db:
            return db.execute("""
                SELECT count(*),coalesce(sum(json_extract(body,'$.result.duration')),0),
                       coalesce(sum(json_extract(body,'$.elapsed_ms')),0)
                FROM docs WHERE kind='job' AND json_extract(body,'$.kind')='render'
                      AND json_extract(body,'$.state')='done'""").fetchone()

    def render_history(self, provider, quality):
        with self.connect() as db:
            return db.execute("""
                SELECT json_extract(body,'$.elapsed_ms'),json_array_length(body,'$.result.timeline')
                FROM docs WHERE kind='job' AND json_extract(body,'$.kind')='render'
                AND json_extract(body,'$.state')='done'
                AND json_extract(body,'$.elapsed_ms')>0
                AND json_extract(body,'$.payload.mix_source') IS NULL
                AND json_extract(body,'$.payload.master_source') IS NULL
                AND coalesce(json_extract(body,'$.payload.project.quality'),'off')=?
                AND coalesce(json_extract(body,'$.payload.project.provider'),'omnivoice')=?
                AND json_array_length(body,'$.result.timeline')>0
                ORDER BY rowid DESC LIMIT 20""",(quality,provider)).fetchall()

    def insert_group(self, records):
        # Publish related assets and captions together, or none on conflict.
        with self.connect() as db:
            try:
                db.executemany("INSERT INTO docs VALUES(?,?,1,?)",
                               [(kind,key,json.dumps(body,ensure_ascii=False)) for kind,key,body in records])
            except sqlite3.IntegrityError as exc:
                raise Conflict("Data sudah ada / Reload before saving") from exc

    def put(self, kind, key, body, revision=None):
        if revision is None:
            self.insert_group([(kind,key,body)])
            return 1
        data = json.dumps(body,ensure_ascii=False)
        with self.connect() as db:
            result = db.execute("UPDATE docs SET body=?,revision=revision+1 WHERE kind=? AND id=? AND revision=?",
                                (data,kind,key,revision))
            if not result.rowcount:
                raise Conflict("Versi berubah / Reload before saving")
            return revision+1

    def variants(self, prefix):
        # Index range over the shared prefix, then order by insertion.
        with self.connect() as db:
            return db.execute(
                "SELECT signature,id FROM clips WHERE signature>=? AND signature<? ORDER BY rowid",
                (prefix, prefix+chr(0x10ffff))).fetchall()

    def cached(self, signature):
        with self.connect() as db:
            row = db.execute("SELECT id FROM clips WHERE signature=?",(signature,)).fetchone()
            return row[0] if row else None

    def cache(self, signature, key):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO clips VALUES(?,?)",(signature,key))


class Conflict(Exception):
    pass
