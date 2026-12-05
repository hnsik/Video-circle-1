import copy
import json
import os
import time
import uuid
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PySide6.QtCore import QCoreApplication,QObject,Property,Signal,Slot,QUrl,Qt,QTimer
from PySide6.QtGui import QDesktopServices
from core.font_catalog import available_fonts
from circle_editor.app.core.layers import centered_text_origin
from circle_editor.app.core.model import BANNER, CIRCLE, PAN, TEXT, circle_for_source, clean, preset
from circle_editor.app.core.safe_zone import BOUNDS, bounds, geometry as banner_geometry, place
from circle_editor.app.core.media import inspect
from circle_editor.app.core.engine import render,materials,reserve,Cancelled
from circle_editor.app.database.storage import Storage

def local(url):
    return QUrl(url).toLocalFile() if str(url).startswith('file:') else str(url)

class Controller(QObject):
    changed=Signal()
    message=Signal(str)
    delivery=Signal(str,object)
    previewReady=Signal(str,bool)
    previewChunkReady=Signal(str,float,float,float)
    monitorChanged=Signal()
    platesReady=Signal("QVariantMap")
    jobsChanged=Signal()
    importsChanged=Signal()
    def __init__(self,root):
        super().__init__()
        self.db=Storage(root); self.cache=self.db.root/'cache'; self.cache.mkdir(exist_ok=True)
        self.temp=self.cache/('session-'+uuid.uuid4().hex); self.temp.mkdir()
        self.name=self.db.get('active','Мой проект')
        self.s=self.db.load(self.name); self.db.save(self.name,self.s)
        self.history=[]; self.future=[]
        self.autosave=QTimer(self,interval=350,singleShot=True)
        self.autosave.timeout.connect(self.flushAutosave)
        self.theme=self.db.get('theme','dark')
        self.imports=0; self.shutdown=threading.Event();self.importPool=ThreadPoolExecutor(1)
        self.pool=ThreadPoolExecutor(1); self.previewPool=ThreadPoolExecutor(1)
        self.previewCancel=threading.Event(); self.generation=0; self.previewFile=None
        from circle_editor.app.core.proxy import ProxyCache
        self.proxyCache=ProxyCache(self.temp/'proxies');self.moviePool=ThreadPoolExecutor(1)
        self.movieCancel=threading.Event();self.movieRequest=0
        self.monitor=self.db.get('monitor',{'volume':1.,'muted':False,'device':''})
        self.choices={}; self.rows=[]; self.queue_kind='video'; self.running=False; self.stop=threading.Event()
        self.current=threading.Event(); self.lock=threading.Lock()
        self.delivery.connect(self.receive,Qt.QueuedConnection)
        if not self.db.get('seeded-v1',False):
            for title,patch in [('Center Circle',{'x':.18,'y':.32}),('Top Circle',{'x':.18,'y':.08}),
                                ('Large Circle',{'x':.05,'diameter':.9}),('Small Circle',{'x':.3,'diameter':.4})]:
                self.db.put_preset('circle',title,{'circle':patch})
            self.db.set('seeded-v1',True)
        self.refresh()
    def refresh(self):
        self.library={k:self.db.media(k) for k in ('source','background','banner','music','sfx')}
        self.names=[n for n, in self.db.execute('SELECT name FROM projects ORDER BY name')]
        self.presets=[dict(kind=k,name=n) for k,n in self.db.execute('SELECT kind,name FROM presets ORDER BY kind,name')]
        self.changed.emit()
    @Property('QVariantList', constant=True)
    def fontNames(self):
        return available_fonts()

    @Property('QVariantMap',notify=changed)
    def state(self):
        return {**self.s, "circle": circle_for_source(self.s, self.s["selected"])}
    @Property('QVariantMap',notify=changed)
    def mazePreviewConfig(self):return self.mazeForSource(self.s['selected'],self.s['maze'])
    @Property('QVariantMap',notify=changed)
    def libraryData(self): return self.library
    @Property('QVariantList',notify=changed)
    def projectNames(self): return self.names
    @Property('QVariantList',notify=changed)
    def presetList(self): return self.presets
    @Property(str,notify=changed)
    def projectName(self): return self.name
    @Property(str,notify=changed)
    def appearance(self): return self.theme
    @Property('QVariantList',notify=jobsChanged)
    def jobs(self): return self.rows
    @Property(int,notify=importsChanged)
    def importing(self):return self.imports
    @Property(bool,notify=jobsChanged)
    def busy(self): return self.running
    def flushAutosave(self):
        self.autosave.stop()
        try:
            self.db.save(self.name,self.s)
            if self.s['banner']['path']:
                self.db.set('banner:'+self.s['banner']['path'],self.s['banner'])
        except Exception as error:
            self.message.emit("Не удалось сохранить проект. "+str(error))

    def commit(self,new):
        new=clean(new)
        if new==self.s: return
        if QCoreApplication.instance(): self.autosave.start()
        if any(self.s[k]!=new[k] for k in ('background','randomBackground','music','randomMusic')):
            self.choices.clear()
        self.s=new; self.movieCancel.set(); self.movieRequest+=1; self.previewCancel.set(); self.generation+=1; self.changed.emit()
        if not QCoreApplication.instance(): self.flushAutosave()
    def geometryCommit(self,new):
        old=self.s
        self.commit(new)
        sections = [
            section for section in ("circle", "sourcePan", "banner", "texts", "maze")
            if old[section] != self.s[section]
        ]
        if sections:
            before = {section: old[section] for section in sections}
            after = {section: self.s[section] for section in sections}
            self.history.append((before, after))
            self.history = self.history[-100:]
            self.future.clear()

    @Slot(bool)
    def undoGeometry(self, redo):
        source, dest = (self.future, self.history) if redo else (self.history, self.future)
        if source:
            before, after = source.pop()
            self.commit({**self.s, **(after if redo else before)})
            dest.append((before, after))

    @Property('QVariantList',notify=changed)
    def bannerZone(self):
        return list(bounds(self.s['banner']))

    def autoBanner(self,b,horizontal=.5,vertical=None):
        meta=next((m for m in self.library['banner'] if m['path']==b['path']),None)
        if meta:
            place(b,meta,horizontal,(1. if b['zone'].endswith('-1') else 0.) if vertical is None else vertical)

    @Slot(str)
    def centerLayer(self, layer):
        state = copy.deepcopy(self.s)
        if layer.startswith("text"):
            text = state["texts"][int(layer[4:])]
            text["x"], text["y"] = centered_text_origin(text)
        else:
            item = state[layer]
            if layer == "banner":
                meta = next((record for record in self.library["banner"] if record["path"] == item["path"]), None)
                if not meta:
                    self.message.emit("Сначала добавьте видеобаннер.")
                    return
                width, height = banner_geometry(item, meta)
                item["autoZone"] = False
            else:
                width = item["diameter"] if layer == "circle" else item["width"]
                height = width * 9 / 16
            item.update(x=(1 - width) / 2, y=(1 - height) / 2)
        self.geometryCommit(state)

    @Slot(str)
    def alignBanner(self,alignment):
        x,y={'center-x':(.5,None),'center-y':(None,.5),'center':(.5,.5),
             'left':(0.,None),'right':(1.,None),'top':(None,0.),'bottom':(None,1.)}[alignment]
        new=copy.deepcopy(self.s)
        meta=next((m for m in self.library['banner'] if m['path']==new['banner']['path']),None)
        if meta:
            place(new['banner'],meta,x,y)
            self.geometryCommit(new)

    @Slot(str,str,'QVariant')
    def edit(self,section,key,value):
        try:
            new=copy.deepcopy(self.s)
            target=new if section=='project' else new['texts'][int(section[4:])] if section.startswith('text') else new[section]
            if section=='circle' and key=='zoom':
                value=max(.1,min(3.,value))
            if section=='circle' and key=='diameter':
                delta=target['diameter']-value
                target['x']+=delta/2; target['y']+=delta*9/32
            if section == "circle" and key in PAN:
                self.set_source_pan(new, **{key: value})
            else:
                target[key]=value
            if section=='banner' and key=='zone':
                target.update(zip(('zoneLeft','zoneTop','zoneRight','zoneBottom'),BOUNDS[value]))
                target['customZone']=False
            if section=='banner' and target['autoZone']:
                new=clean(new)
                self.autoBanner(new['banner'])
            if section in ('circle','banner') or section.startswith('text'):
                self.geometryCommit(new)
            else:
                self.commit(new)
        except Exception as e: self.message.emit(str(e))
    @Slot(str,float,float,float)
    def geometry(self,layer,x,y,size):
        try:
            s=copy.deepcopy(self.s)
            t=s['texts'][int(layer[4:])] if layer.startswith('text') else s[layer]
            t.update(x=x,y=y)
            if size>0: t['diameter' if layer=='circle' else 'width']=size
            if layer=='banner' and t['autoZone']: self.autoBanner(t)
            self.geometryCommit(s)
        except Exception as e: self.message.emit(str(e))
    @Slot(str,int)
    def textAction(self,action,index):
        s=copy.deepcopy(self.s); items=s['texts']
        if action=='add': items.append(copy.deepcopy(TEXT))
        elif 0<=index<len(items):
            if action=='copy': items.insert(index+1,copy.deepcopy(items[index]))
            elif action=='remove': items.pop(index)
            elif action in ('up','down'):
                dest=max(0,min(len(items)-1,index+(1 if action=='up' else -1)))
                items.insert(dest,items.pop(index))
        self.commit(s)
    @staticmethod
    def set_source_pan(state, **values):
        path = state["selected"]
        if path and path in state["sources"]:
            circle = circle_for_source(state, path)
            state["sourcePan"][path] = {**{key: circle[key] for key in PAN}, **values}
        else:
            state["circle"].update(values)

    @Slot(float,float)
    def crop(self, x, y):
        state = copy.deepcopy(self.s)
        self.set_source_pan(state, panX=x, panY=y)
        self.geometryCommit(state)

    @Slot(str)
    def reset(self, layer):
        state = copy.deepcopy(self.s)
        if layer == "circle":
            state["circle"].update({key: value for key, value in CIRCLE.items() if key not in PAN})
        elif layer == "crop":
            state["circle"].update(zoom=1., fit="fill", matte="#000000")
        elif layer == "banner":
            state["banner"] = dict(BANNER, path=state["banner"]["path"], enabled=state["banner"]["enabled"])
        if layer in ("circle", "crop"):
            self.set_source_pan(state, **PAN)
        self.geometryCommit(state)

    def with_preset(self, values):
        state = copy.deepcopy(self.s)
        state.update(values)
        if "circle" in values:
            state["circle"] = dict(values["circle"])
            position = {key: state["circle"][key] for key in PAN}
            state["circle"].update({key: self.s["circle"][key] for key in PAN})
            self.set_source_pan(state, **position)
        return state

    @Slot(str)
    def setTheme(self,v):
        self.theme=v; self.db.set('theme',v); self.changed.emit()
    @Slot(str)
    def project(self,name):
        try:
            name=name.strip()
            if not name: raise ValueError("Введите название проекта.")
            self.previewCancel.set(); self.generation+=1
            s=self.db.load(name)
            if name not in self.names:
                for k in ('project','circle','banner'):
                    default=self.db.get('default-'+k)
                    if default: s.update(self.db.read_preset(k,default))
            if self.autosave.isActive(): self.flushAutosave()
            self.history.clear(); self.future.clear()
            self.name=name; self.db.set('active',name); self.choices.clear()
            self.s=clean(s); self.db.save(name,self.s); self.refresh(); self.warnMissing()
        except Exception as e: self.message.emit(str(e))
    def warnMissing(self):
        paths=[self.s['background'],self.s['music'],self.s['banner']['path'],*self.s['sources']]
        absent=[p for p in paths if p and not Path(p).is_file()]
        if absent: self.message.emit('Файлы перемещены или удалены. Выберите замену:\n'+'\n'.join(absent))
    @Slot(str,'QVariantList')
    def add(self,kind,urls):
        self.import_media(kind, urls)

    def import_media(self, kind, urls, *, select=False):
        project=self.name
        self.imports+=1;self.importsChanged.emit()
        paths=[local(u.toString() if isinstance(u,QUrl) else u) for u in urls]
        def work():
            accepted=[]; errors=[]
            for path in paths:
                if self.shutdown.is_set():break
                try:
                    i=inspect(path,kind,self.cache,self.shutdown); self.db.put_media(kind,path,i); accepted.append(path)
                except Exception as e: errors.append(str(e))
            self.delivery.emit('import',(project,kind,accepted,errors,select))
        self.importPool.submit(work)
    @Slot(str,'QVariantList')
    def remove(self,kind,paths):
        s=copy.deepcopy(self.s)
        for p in paths:
            if kind=='source':
                s['sources']=[v for v in s['sources'] if v!=p]
                if s['selected']==p: s['selected']=next(iter(s['sources']),'')
            else:
                self.db.execute('DELETE FROM media WHERE kind=? AND path=?',(kind,p))
                if kind=='background' and s['background']==p: s['background']=''
                if kind in ('music','sfx') and s['music']==p: s['music']=''
                if kind=='banner' and s['banner']['path']==p: s['banner']=copy.deepcopy(BANNER)
        self.choices.clear(); self.commit(s); self.refresh()
    @Slot(str,str)
    def use(self,kind,path):
        s=copy.deepcopy(self.s)
        if kind=='source': s['selected']=path
        if kind=='background': s.update(background=path,randomBackground=False)
        if kind in ('music','sfx'): s.update(music=path,randomMusic=False)
        if kind=='banner':
            if s['banner']['path']: self.db.set('banner:'+s['banner']['path'],s['banner'])
            s['banner']=self.db.get('banner:'+path,dict(BANNER,y=s['circle']['y']+s['circle']['diameter']*9/16+.03))
            s['banner'].update(path=path,enabled=True)
            if s['banner']['autoZone']: self.autoBanner(s['banner'])
        self.commit(s)
    @Slot(str,str,str,str,str)
    def presetAction(self,action,kind,name,extra,url):
        try:
            path=Path(local(url))
            if action in ('save','replace'): self.db.put_preset(kind,name,self.state,action=='replace')
            elif action=='restore':
                self.geometryCommit(self.with_preset(preset(clean({}),kind)))
            elif action=='apply':
                self.commit(self.with_preset(self.db.read_preset(kind,name))); self.warnMissing()
            elif action=='default':
                self.db.read_preset(kind,name); self.db.set('default-'+kind,name)
            elif action in ('rename','copy','rename-replace','copy-replace'):
                self.db.transfer_preset(kind,name,extra,action.startswith('rename'),action.endswith('-replace'))
            elif action=='delete':
                self.db.execute('DELETE FROM presets WHERE kind=? AND name=?',(kind,name))
                if self.db.get('default-'+kind)==name:self.db.set('default-'+kind,'')
            elif action=='export':
                data=dict(version=1,kind=kind,name=name,data=self.db.read_preset(kind,name))
                path.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
            elif action=='import':
                data=json.loads(path.read_text('utf-8-sig'))
                if data['version']!=1: raise ValueError("Версия пресета не поддерживается.")
                self.db.put_preset(data['kind'],data['name'],data['data'])
            self.refresh()
        except Exception as e: self.message.emit("Не удалось выполнить операцию с пресетом. Проверьте название и формат JSON.\n"+str(e))
    def selectMaterials(self,path):
        if path not in self.choices:
            self.choices[path]=materials(self.s,[i['path'] for i in self.library['background']],
                                        [i['path'] for k in ('music','sfx') for i in self.library[k]],
                                        durations={i['path']:i['duration'] for i in self.library['background']})
        return self.choices[path]
    @Slot()
    def reroll(self):
        self.choices.clear();self.changed.emit()
    @Property('QVariantMap',notify=monitorChanged)
    def monitorSettings(self):return self.monitor
    @Slot(float,bool,str)
    def setMonitor(self,volume,muted,device):
        self.monitor=dict(volume=max(0.,min(1.,volume)),muted=muted,device=device)
        self.db.set('monitor',self.monitor);self.monitorChanged.emit()
    @Slot()
    def invalidateMovie(self):
        self.movieCancel.set();self.movieRequest+=1
    def moviePreview(self,position):
        path=self.s['selected']
        if not path:return
        self.previewCancel.set();self.movieRequest+=1;request=self.movieRequest
        if self.movieCancel.is_set():self.movieCancel=threading.Event()
        token=self.movieCancel
        try:selected=self.selectMaterials(path)
        except Exception as e:self.message.emit(str(e));return
        state=copy.deepcopy(self.s);state['maze']=self.mazeForSource(path,state['maze'])
        def work():
            if token.is_set() or request!=self.movieRequest:return
            try:
                result=self.proxyCache.get(path,state,selected,position,token)
                if token.is_set() or request!=self.movieRequest:return
                self.delivery.emit('chunk',(request,result))
                # Next four seconds are computed while this window is playing.
                if result[2]<result[3]-.01 and not token.is_set():
                    self.proxyCache.get(path,state,selected,result[2],token)
            except Cancelled:pass
            except Exception as e:
                if not token.is_set() and request==self.movieRequest:self.delivery.emit('error',str(e))
        self.moviePool.submit(work)
    @Slot(bool,float)
    def preview(self,movie,position):
        if movie:
            self.moviePreview(position);return
        self.previewCancel.set(); self.previewCancel=threading.Event(); token=self.previewCancel
        self.generation+=1; gen=self.generation
        path=self.s['selected']
        if not path: return
        try: selected=self.selectMaterials(path)
        except Exception as e: self.message.emit(str(e)); return
        s=copy.deepcopy(self.s)
        s['maze']=self.mazeForSource(path,s['maze'])
        def work():
            if token.is_set(): return
            dest=self.temp/(uuid.uuid4().hex+('.mp4' if movie else '.png'))
            try:
                if not movie:
                    from circle_editor.app.core.preview import plates
                    result=plates(path,s,selected,self.temp,position,token)
                    self.delivery.emit('plates',(gen,result))
                    return
                render(path,s,selected,dest,token,width=360)
                self.delivery.emit('preview',(gen,str(dest),movie))
            except Cancelled: pass
            except Exception as e:
                if not token.is_set(): self.delivery.emit('error',str(e))
        self.previewPool.submit(work)
    def mazeForSource(self,path,cfg):
        from circle_editor.app.modules.circle_maze.models import variation
        index=self.s['sources'].index(path) if path in self.s['sources'] else 0
        return variation(cfg,index)
    @Slot(bool)
    def batch(self,retry):
        if self.running:return
        if retry and self.queue_kind=="maze":
            self.maze_controller.retry()
            return
        self.queue_kind="video"
        try:
            s=copy.deepcopy(self.s)
            paths=[r['path'] for r in self.rows if r['status'] in ('Ошибка','Отменено')] if retry else s['sources']
            if not paths: raise ValueError("Добавьте исходные видео или выберите задачи для повтора.")
            if not s['folder'] or not Path(s['folder']).is_dir(): raise ValueError("Выберите существующую папку экспорта.")
            choices={}
            for p in paths:
                try: choices[p]=self.selectMaterials(p)
                except Exception as e: choices[p]=str(e)
            maze_choices={p:self.mazeForSource(p,s['maze']) for p in paths}
            self.rows=[dict(path=p,status='Ожидает',percent=0,error='',output='',eta='') for p in paths]
            self.running=True; self.stop.clear(); self.current=threading.Event(); self.jobsChanged.emit()
        except Exception as e: self.message.emit(str(e)); return
        def work():
            try:
                for index,path in enumerate(paths):
                    with self.lock:
                        if index:self.current=threading.Event()
                        token=self.current
                    dest=None
                    def update(**changes): self.delivery.emit('job',(index,changes))
                    try:
                        if self.stop.is_set(): raise Cancelled("Очередь остановлена.")
                        update(status='Рендер'); start=time.monotonic()
                        choice=choices[path]
                        if isinstance(choice,str): raise ValueError(choice)
                        dest=reserve(s['folder'],path)
                        def progress(frac):
                            elapsed=time.monotonic()-start
                            eta=f'≈ {round(elapsed*(1-frac)/frac)} с' if frac>.03 and elapsed>2 else ''
                            update(percent=round(frac*100),eta=eta)
                        current_state=copy.deepcopy(s)
                        current_state['maze']=maze_choices[path]
                        render(path,current_state,choice,dest,token,progress)
                        update(status='Готово',percent=100,output=str(dest),eta='')
                    except Exception as e:
                        if dest: dest.unlink(missing_ok=True)
                        update(status='Отменено' if isinstance(e,Cancelled) else 'Ошибка',error=str(e),eta='')
                        with (self.db.root/'render.log').open('a',encoding='utf-8') as log:
                            log.write(time.strftime('%Y-%m-%d %H:%M')+' '+path+'\n'+str(e)+'\n')
            finally: self.delivery.emit('done',None)
        self.pool.submit(work)
    @Slot(bool)
    def cancel(self,allJobs):
        if allJobs: self.stop.set()
        with self.lock:self.current.set()
    @Slot(str)
    def openPath(self,path):
        if path: QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    @Slot(str,result=str)
    def url(self,path): return QUrl.fromLocalFile(path).toString() if path else ''
    @Slot(str,result=str)
    def filePath(self,url): return local(url)
    @Slot(str,object)
    def receive(self,kind,value):
        if kind=='import':
            self.imports=max(0,self.imports-1);self.importsChanged.emit()
            project,category,paths,errors,select=value
            if category=='source':
                s=copy.deepcopy(self.s) if project==self.name else self.db.load(project)
                s['sources']=list(dict.fromkeys(s['sources']+paths))
                if paths and (select or not s['selected']):s['selected']=paths[0]
                if project==self.name:self.commit(s)
                else:self.db.save(project,s)
            self.refresh()
            if errors:self.message.emit('\n'.join(errors))
        elif kind=='plates':
            gen,result=value
            if gen==self.generation:self.platesReady.emit(result)
        elif kind=='chunk':
            request,result=value
            if request==self.movieRequest and not self.movieCancel.is_set():
                path,start,end,total=result
                url=Path(path).as_uri()
                self.previewChunkReady.emit(url,start,end,total)
                self.previewReady.emit(url,True)
        elif kind=='preview':
            gen,path,movie=value
            if gen==self.generation:
                old=self.previewFile; self.previewFile=Path(path)
                self.previewReady.emit(self.previewFile.as_uri(),movie)
                if old:
                    try:old.unlink(missing_ok=True)
                    except OSError:pass
            else:Path(path).unlink(missing_ok=True)
        elif kind=='job':
            idx,changes=value; self.rows[idx].update(changes); self.jobsChanged.emit()
        elif kind=='done':
            self.running=False; self.choices={p:v for p,v in self.choices.items() if p==self.s['selected']}; self.jobsChanged.emit()
        elif kind=='error':self.message.emit(value)
    def close(self):
        if self.autosave.isActive(): self.flushAutosave()
        self.shutdown.set();self.importPool.shutdown(wait=True,cancel_futures=True)
        self.cancel(True); self.movieCancel.set(); self.moviePool.shutdown(cancel_futures=True); self.previewCancel.set()
        self.previewPool.shutdown(cancel_futures=True); self.pool.shutdown(cancel_futures=True)
        import shutil
        shutil.rmtree(self.temp,ignore_errors=True)
