import json
import sqlite3
from pathlib import Path
from contextlib import closing
from circle_editor.app.core.model import clean, preset

class Storage:
    def __init__(self, folder):
        self.root=Path(folder); self.root.mkdir(parents=True, exist_ok=True)
        self.file=self.root/'studio.sqlite3'
        with closing(self.connect()) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS media(kind TEXT,path TEXT,info TEXT,PRIMARY KEY(kind,path));
            CREATE TABLE IF NOT EXISTS projects(name TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS presets(kind TEXT,name TEXT,data TEXT NOT NULL,PRIMARY KEY(kind,name));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
            """)
    def connect(self): return sqlite3.connect(self.file, timeout=10)
    def execute(self, sql, args=()):
        with closing(self.connect()) as db, db:
            return db.execute(sql,args).fetchall()
    def get(self,k,default=''):
        rows=self.execute('SELECT value FROM settings WHERE key=?',(k,))
        return json.loads(rows[0][0]) if rows else default
    def set(self,k,v): self.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
    def save(self,name,s): self.execute('INSERT OR REPLACE INTO projects VALUES(?,?)',(name,json.dumps(clean(s),ensure_ascii=False)))
    def load(self,name):
        r=self.execute('SELECT data FROM projects WHERE name=?',(name,))
        return clean(json.loads(r[0][0]) if r else {})
    def media(self,k):
        return [dict(path=p,**json.loads(i)) for p,i in self.execute('SELECT path,info FROM media WHERE kind=? ORDER BY path COLLATE NOCASE',(k,))]
    def put_media(self,k,p,i):
        self.execute('INSERT OR REPLACE INTO media VALUES(?,?,?)',(k,p,json.dumps(i,ensure_ascii=False)))
    def put_preset(self,k,n,data,replace=False):
        if k not in ('circle','banner','project') or not n.strip(): raise ValueError("Укажите тип и название пресета.")
        sql='INSERT INTO presets VALUES(?,?,?)'
        if replace: sql+=' ON CONFLICT(kind,name) DO UPDATE SET data=excluded.data'
        try:
            self.execute(sql,(k,n.strip(),json.dumps(preset(clean(data),k),ensure_ascii=False)))
        except sqlite3.IntegrityError as error:
            raise ValueError('Это имя уже занято. Замените пресет или введите другое имя.') from error

    def transfer_preset(self,kind,source,dest,move,replace):
        dest=dest.strip()
        if not dest: raise ValueError('Введите новое название.')
        if dest==source:
            if move: return
            raise ValueError('Введите другое имя для копии.')
        with closing(self.connect()) as db, db:
            row=db.execute('SELECT data FROM presets WHERE kind=? AND name=?',(kind,source)).fetchone()
            if not row: raise ValueError('Выберите существующий пресет.')
            if replace: db.execute('DELETE FROM presets WHERE kind=? AND name=?',(kind,dest))
            try:
                db.execute('INSERT INTO presets VALUES(?,?,?)',(kind,dest,row[0]))
            except sqlite3.IntegrityError as error:
                raise ValueError('Это имя уже занято. Замените пресет или введите другое имя.') from error
            if move:
                db.execute('DELETE FROM presets WHERE kind=? AND name=?',(kind,source))
                db.execute('UPDATE settings SET value=? WHERE key=? AND value=?',
                           (json.dumps(dest), 'default-'+kind,json.dumps(source)))

    def read_preset(self,k,n):
        r=self.execute('SELECT data FROM presets WHERE kind=? AND name=?',(k,n))
        if not r: raise ValueError("Выберите существующий пресет.")
        return json.loads(r[0][0])
