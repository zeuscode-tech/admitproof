"""Only public source observations go to SQLite; jobs and submitted profiles never do."""
from __future__ import annotations
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time


def utc(timestamp=None):return datetime.fromtimestamp(time.time() if timestamp is None else timestamp,timezone.utc).isoformat().replace('+00:00','Z')

def digest(data):return hashlib.sha256(data.encode()).hexdigest()

class Snapshots:
    MAX_TOTAL=600; VERSIONS=3; MAX_AGE=7*86400
    def __init__(self,path=None):
        self.path=Path(path or os.getenv('ADMITPROOF_RESEARCH_DB') or (Path(tempfile.gettempdir())/'admitproof-v3-public'/'research-v1.sqlite3'));self.lock=threading.RLock();self.ready=False
    def init(self):
        if self.ready:return
        with self.lock:
            if self.ready:return
            self.path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db:
                db.executescript('''CREATE TABLE IF NOT EXISTS snapshots (id TEXT PRIMARY KEY, university TEXT NOT NULL, url TEXT NOT NULL, version INTEGER NOT NULL, observed REAL NOT NULL, first_observed REAL NOT NULL, hash TEXT NOT NULL, candidates TEXT NOT NULL, has_evidence INTEGER NOT NULL, UNIQUE(university,url,version)); CREATE INDEX IF NOT EXISTS source_history ON snapshots(university,url,version DESC); CREATE INDEX IF NOT EXISTS university_coverage ON snapshots(university,has_evidence,observed DESC);''')
            self.ready=True
    def save(self,uid,url,parsed,now=None):
        self.init(); now=time.time() if now is None else now
        with self.lock, closing(sqlite3.connect(self.path,timeout=3)) as db,db:
            db.execute('BEGIN IMMEDIATE'); row=db.execute('SELECT id,version,hash FROM snapshots WHERE university=? AND url=? ORDER BY version DESC LIMIT 1',(uid,url)).fetchone(); sha=parsed['content_sha256']
            if row and row[2]==sha:
                sid,ver=row[:2]; state='unchanged_bytes'; db.execute('UPDATE snapshots SET observed=? WHERE id=?',(now,sid))
            else:
                ver=row[1]+1 if row else 1; state='changed_bytes' if row else 'first_observation'
                sid='s_'+digest(f'{uid}\0{url}\0{ver}\0{sha}\0{now:.6f}')[:32]
                db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?,?,?,?,?)',(sid,uid,url,ver,now,now,sha,json.dumps(parsed['candidates'],ensure_ascii=False),int(bool(parsed['candidates']))))
                db.execute('DELETE FROM snapshots WHERE university=? AND url=? AND version<=?',(uid,url,ver-self.VERSIONS))
            db.execute('DELETE FROM snapshots WHERE observed<?',(now-self.MAX_AGE,));db.execute('DELETE FROM snapshots WHERE id IN (SELECT id FROM snapshots ORDER BY observed DESC LIMIT -1 OFFSET ?)',(self.MAX_TOTAL,))
        snap=self.get(sid,now=now);return snap,state
    @staticmethod
    def _decode(row):
        if not row:return None
        sid,uid,url,ver,observed,first,sha,payload=row
        ev=[]
        for e in json.loads(payload):
            ev.append(dict(e,id='o_'+digest(sid+'\0'+e['claim_type']+'\0'+e['locator']+'\0'+e['excerpt'])[:24],source_url=url,status='unreviewed_observation',checked_at=utc(observed),content_sha256=sha,snapshot_id=sid))
        return dict(snapshot_id=sid,university_id=uid,url=url,version=ver,checked_at=utc(observed),first_observed_at=utc(first),content_sha256=sha,observed_evidence=ev)
    def get(self,sid,now=None):
        self.init()
        with closing(sqlite3.connect(self.path)) as db:
            return self._decode(db.execute('SELECT id,university,url,version,observed,first_observed,hash,candidates FROM snapshots WHERE id=? AND observed>=?',(sid,(time.time() if now is None else now)-self.MAX_AGE)).fetchone())
    def latest(self,uid,url):
        self.init()
        with closing(sqlite3.connect(self.path)) as db:
            return self._decode(db.execute("SELECT id,university,url,version,observed,first_observed,hash,candidates FROM snapshots WHERE university=? AND url=? AND observed>=? ORDER BY version DESC LIMIT 1",(uid,url,time.time()-self.MAX_AGE)).fetchone())
    def coverage(self,uid):
        self.init()
        with closing(sqlite3.connect(self.path)) as db:
            rows=db.execute('''SELECT s.id,s.observed,s.url FROM snapshots s WHERE s.university=? AND s.has_evidence=1 AND s.observed>=? AND NOT EXISTS(SELECT 1 FROM snapshots newer WHERE newer.university=s.university AND newer.url=s.url AND newer.version>s.version) ORDER BY s.observed DESC LIMIT 3''',(uid,time.time()-self.MAX_AGE)).fetchall()
        return {'status':'partially_researched','observed_at_utc':utc(rows[0][1]),'source_refs':[{'snapshot_id':i,'url':u,'checked_at':utc(t)} for i,t,u in rows]} if rows else None

    def covered_ids(self):
        self.init()
        with closing(sqlite3.connect(self.path)) as db:
            return {r[0] for r in db.execute("""SELECT DISTINCT s.university FROM snapshots s WHERE s.has_evidence=1 AND s.observed>=? AND NOT EXISTS(SELECT 1 FROM snapshots newer WHERE newer.university=s.university AND newer.url=s.url AND newer.version>s.version)""",(time.time()-self.MAX_AGE,))}
