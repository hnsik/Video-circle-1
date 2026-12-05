"""Editor commands mutate the host's autosaved project and use its worker queue."""
import copy
import json
import sqlite3
from contextlib import closing
import threading
import time
from pathlib import Path
from PySide6.QtCore import QObject,Property,Signal,Slot,QUrl
from .models import validate,generate,variation,SCHEMES,paint
from .presets import encode,decode
from .export_adapter import export_animation
from circle_editor.app.core.engine import Cancelled

class MazeController(QObject):
    changed=Signal()
    def __init__(self,studio):
        super().__init__(studio);self.studio=studio;studio.maze_controller=self
        self.last_jobs=[];self.last_folder=None
        studio.changed.connect(self.changed)
        self.studio.db.execute("CREATE TABLE IF NOT EXISTS maze_presets(name TEXT PRIMARY KEY, data TEXT NOT NULL)")
        if not studio.db.get('visible-ring-layouts-v1',False):
            from .layout_presets import layouts
            for name,cfg in layouts():
                studio.db.execute('INSERT OR IGNORE INTO maze_presets VALUES(?,?)',(name,json.dumps(encode(cfg))))
            studio.db.set('visible-ring-layouts-v1',True)
    @Property("QVariantList",constant=True)
    def layoutNames(self):
        from .layout_presets import LAYOUTS
        return [r[0] for r in LAYOUTS]
    @Slot(int)
    def applyLayout(self,index):
        try:
            from .layout_presets import layouts
            cfg=copy.deepcopy(self.config);layout=layouts()[index][1]
            # Layout presets replace geometry and its readable style; other project choices stay.
            for key in ('rings','balls','width'):cfg[key]=layout[key]
            cfg['x']=max(0,min(1-cfg['width'],cfg['x']))
            cfg['y']=max(0,min(1-cfg['width']*9/16,cfg['y']))
            self.commit(cfg)
        except Exception as e:self.studio.message.emit(str(e))
    @Slot(int,float,float)
    def easyGeometry(self,count,thickness,gap):
        try:
            from .layout_presets import edit_geometry
            self.commit(edit_geometry(self.config,count,thickness,gap))
        except Exception as e:self.studio.message.emit(str(e))
    @Property("QVariantMap",notify=changed)
    def config(self):return self.studio.s["maze"]
    @Property("QVariantList",notify=changed)
    def names(self):return [r[0] for r in self.studio.db.execute("SELECT name FROM maze_presets ORDER BY name")]
    @Property("QVariantList",constant=True)
    def schemes(self):return list(SCHEMES)
    def commit(self,cfg):
        self.studio.commit({**self.studio.s,"maze":validate(cfg)})
    @Slot(str,int,str,"QVariant")
    def setValue(self,group,index,key,value):
        try:
            cfg=copy.deepcopy(self.config)
            target=cfg if group=="global" else cfg[group][index]
            target[key]=value
            if group=="rings" and key=="holes" and isinstance(value,(int,float)) and int(value)==value and 1<=value<=4:
                target["offsets"]=[i*360/int(value) for i in range(int(value))]
            self.commit(cfg)
        except Exception as e:self.studio.message.emit(str(e))
    @Slot(int,float,float,float,int)
    def generate(self,count,inner,outer,thickness,balls):
        try:self.commit(generate(self.config,count,inner,outer,thickness,balls))
        except Exception as e:self.studio.message.emit(str(e))
    @Slot(str,int,str,str,"QVariant")
    def style(self,group,index,layer,key,value):
        try:
            cfg=copy.deepcopy(self.config)
            cfg[group][index][layer][key]=value;self.commit(cfg)
        except Exception as e:self.studio.message.emit(str(e))
    @Slot(str,int,str,str,int,float,str)
    def stop(self,group,index,layer,action,stop_index,position,color):
        try:
            cfg=copy.deepcopy(self.config);stops=cfg[group][index][layer]["stops"]
            if action=="add":stops.append(dict(pos=position,color=color))
            elif action=="delete":stops.pop(stop_index)
            else:stops[stop_index]=dict(pos=position,color=color)
            self.commit(cfg)
        except Exception as e:self.studio.message.emit(str(e))
    @Slot(str)
    def scheme(self,name):
        cfg=copy.deepcopy(self.config)
        for r in cfg["rings"]:
            r["fill"]["stops"]=paint(SCHEMES[name])["stops"]
            r["outline"]["stops"]=paint([SCHEMES[name][-1]])["stops"]
        self.commit(cfg)
    @Slot()
    def reroll(self):
        cfg=copy.deepcopy(self.config);mode=cfg["batch"];cfg["batch"]="custom"
        cfg=variation(cfg,1);cfg["batch"]=mode
        self.commit(cfg)
    @Slot(str,str,str)
    def preset(self,action,name,extra):
        try:
            storage=self.studio.db
            name=name.strip()
            if action=="restore":
                from .models import default_config
                self.commit(default_config())
            elif action in ("import","save","replace"):
                config=self.config
                if action=="import":
                    path=Path(QUrl(extra).toLocalFile())
                    config=decode(json.loads(path.read_text("utf-8-sig")))
                    name=name or path.stem
                if not name: raise ValueError("Введите название пресета.")
                sql="INSERT INTO maze_presets VALUES(?,?)"
                if action=="replace": sql+=" ON CONFLICT(name) DO UPDATE SET data=excluded.data"
                storage.execute(sql,(name,json.dumps(encode(config))))
            else:
                with closing(storage.connect()) as db, db:
                    row=db.execute("SELECT data FROM maze_presets WHERE name=?",(name,)).fetchone()
                    if not row: raise ValueError("Выберите пресет.")
                    if action=="apply": self.commit(decode(json.loads(row[0])))
                    elif action=="delete": db.execute("DELETE FROM maze_presets WHERE name=?",(name,))
                    elif action.startswith(("rename","copy")):
                        target=extra.strip()
                        if not target: raise ValueError("Введите новое имя.")
                        move=action.startswith("rename")
                        if name==target:
                            if move: return
                            raise ValueError("Введите другое имя для копии.")
                        if action.endswith("-replace"): db.execute("DELETE FROM maze_presets WHERE name=?",(target,))
                        db.execute("INSERT INTO maze_presets VALUES(?,?)",(target,row[0]))
                        if move: db.execute("DELETE FROM maze_presets WHERE name=?",(name,))
                    elif action=="export":
                        Path(QUrl(extra).toLocalFile()).write_text(row[0],"utf-8")
            self.changed.emit()
        except sqlite3.IntegrityError:
            self.studio.message.emit("Имя пресета уже занято. Замените пресет или введите другое имя.")
        except Exception as error:
            self.studio.message.emit("Не удалось изменить пресет. "+str(error))
    @Slot()
    def retry(self):
        failed=[self.last_jobs[i] for i,row in enumerate(self.studio.rows)
                if row["status"] in ("Ошибка","Отменено")]
        if failed and self.last_folder:self._export(str(self.last_folder),failed)
    @Slot(str)
    def export(self,folder):
        self._export(folder)
    def _export(self,folder,retry_configs=None):
        host=self.studio
        if host.running:return
        try:
            dest=Path(QUrl(folder).toLocalFile() if folder.startswith("file:") else folder)
            if not dest.is_dir():raise ValueError("Выберите папку для анимаций.")
            cfg=validate(self.config);configs=retry_configs or [variation(cfg,i) for i in range(cfg["batchCount"])]
            self.last_jobs=copy.deepcopy(configs);self.last_folder=dest;host.queue_kind="maze"
            host.rows=[dict(path=f"Лабиринт {i+1} · seed {c['seed']}",status="Ожидает",percent=0,error="",output="",eta="") for i,c in enumerate(configs)]
            host.running=True;host.stop.clear();host.current=threading.Event();host.jobsChanged.emit()
        except Exception as e:host.message.emit(str(e));return
        def work():
            try:
                for i,c in enumerate(configs):
                    with host.lock:
                        if i:host.current=threading.Event()
                        cancel=host.current
                    output=None
                    def update(**changes):host.delivery.emit("job",(i,changes))
                    try:
                        if host.stop.is_set():raise Cancelled("Очередь остановлена.")
                        for suffix in range(100000):
                            candidate=dest/f"CircleMaze_{c['seed']}_{i+1}_{suffix+1}.mov"
                            try:
                                with candidate.open("xb"):pass
                                output=candidate
                                break
                            except FileExistsError:continue
                        if output is None:raise ValueError("Не удалось выбрать свободное имя MOV.")
                        update(status="Рендер");start=time.monotonic()
                        def progress(frac):
                            eta=f"≈ {round((time.monotonic()-start)*(1-frac)/frac)} с" if frac>.02 else ""
                            update(percent=round(frac*100),eta=eta)
                        export_animation(c,output,cancel=cancel,progress=progress)
                        update(status="Готово",percent=100,eta="",output=str(output))
                    except Exception as e:
                        if output:output.unlink(missing_ok=True)
                        update(status="Отменено" if isinstance(e,Cancelled) else "Ошибка",error=str(e),eta="")
            finally:host.delivery.emit("done",None)
        host.pool.submit(work)
