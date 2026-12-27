"""Explicit nanoCAD selection tickets. Never keep a COM proxy across HTTP requests."""
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import re
import secrets
from types import SimpleNamespace
import threading
import time

import autocad as cad


MISSING="Выбор объектов устарел. Повторите выбор в nanoCAD."
LIMIT=1024
_current=ContextVar("nano_pick",default=None)


def _identity(doc):
    space=doc.ActiveLayout.Block if int(doc.GetVariable("CVPORT"))==1 else doc.ModelSpace
    if doc.GetVariable("CMDNAMES") or str(doc.HWND)!=str(doc.Application.ActiveDocument.HWND):
        raise cad.CadBusy("Завершите команду и выберите нужный чертёж nanoCAD.")
    return (str(doc.HWND),str(doc.FullName),str(doc.ActiveLayout.Handle),int(space.ObjectID))


@dataclass(frozen=True)
class Snapshot:
    drawing: tuple
    items: tuple

    def resolve(self,doc):
        try:
            if _identity(doc)!=self.drawing:
                raise cad.CadError(MISSING)
            items=[]
            for handle,kind,oid in self.items:
                obj=doc.HandleToObject(handle)
                if (obj.Handle!=handle or obj.ObjectName!=kind or int(obj.ObjectID)!=oid
                        or int(obj.OwnerID)!=self.drawing[-1]):
                    raise cad.CadError(MISSING)
                items.append(obj)
        except cad.CadError:
            raise
        except Exception as error:
            raise cad.CadError(MISSING) from error
        return SimpleNamespace(Count=len(items),Item=items.__getitem__)


def snapshot(doc,selection):
    identity=_identity(doc)
    if not 1<=selection.Count<=LIMIT:
        raise cad.CadError("Выберите от 1 до 1024 объектов в одном пространстве.")
    items=[]
    for i in range(selection.Count):
        item=selection.Item(i)
        if (item.OwnerID!=identity[-1] or item.ObjectName=="AcDbViewport" or
                not re.fullmatch(r"[a-fA-F0-9]{1,16}",item.Handle)):
            raise cad.CadError("Выберите объекты в текущем пространстве без видовых экранов.")
        items.append((item.Handle,item.ObjectName,int(item.ObjectID)))
    if len(set(i[0] for i in items))!=len(items) or _identity(doc)!=identity:
        raise cad.CadError(MISSING)
    return Snapshot(identity,tuple(items))


def on_screen(expected):
    """Only invoked by a dedicated user action. The temporary set is never erased."""
    if not cad.is_nano():
        raise cad.CadError("Выбор в модели доступен в палитре nanoCAD.")
    with cad.document() as doc:
        identity=_identity(doc)
        if not isinstance(expected,str) or identity[0]!=expected:
            raise cad.CadError(MISSING)
        group=doc.SelectionSets.Add("CST_PICK_"+secrets.token_hex(10).upper())
        try:
            try:
                group.SelectOnScreen()
            except Exception as error:
                raise cad.CadError("Выбор отменён. Если выбор в окне недоступен, выделите объекты заранее.") from error
            if _identity(doc)!=identity:
                raise cad.CadError(MISSING)
            return snapshot(doc,group)
        finally:
            # Delete removes the named set only. Erase would delete the entities.
            group.Delete()


class Tickets:
    def __init__(self):
        self.lock=threading.Lock()
        self.slots=OrderedDict()

    def add(self,value):
        if not isinstance(value,Snapshot):
            raise cad.CadError(MISSING)
        ticket=secrets.token_urlsafe(24)
        with self.lock:
            self.slots[ticket]=(time.monotonic(),value)
            while len(self.slots)>48:self.slots.popitem(last=False)
        return dict(ticket=ticket,count=len(value.items))

    @contextmanager
    def use(self,ticket):
        if not ticket or not cad.is_nano():
            yield
            return
        with self.lock:
            created,value=self.slots.get(ticket,(0,None))
            if value is not None and time.monotonic()-created>7200:
                self.slots.pop(ticket,None)
                value=None
        marker=_current.set(value or False)
        try:
            yield
        finally:
            _current.reset(marker)


def current():
    value=_current.get()
    if value is False:
        raise cad.CadError(MISSING)
    return value


def picked(doc):
    value=current()
    return value.resolve(doc) if value is not None else doc.PickfirstSelectionSet
