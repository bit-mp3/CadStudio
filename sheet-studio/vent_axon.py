"""Build the same axonometric view for the browser and the native DWG block."""
import hashlib
import json
import re

import autocad
import ventilation
import vent_commands
from autocad import CadError


# Schematic example reconstructed from one group of the supplied TGV drawing.
EXAMPLE = [[[-510,-324,0],[-510,0,0],[671,0,0],[671,1282,0]],
           [[671,480,0],[456,480,0]]]


def capture(expected):
    import axon_selection
    with ventilation._document(expected) as doc:
        data = axon_selection.read(doc, expected)
        ventilation._check_document(doc,expected)
        return data


def _prior_axes(doc, expected, handles):
    """Plan creation can clear PICKFIRST. Verify the source by handle."""
    units = ventilation._check_document(doc, expected)
    if len(handles)>ventilation.MAX_AXES:
        raise CadError("Считай оси заново.")
    try:
        selected = [doc.HandleToObject(h) for h in handles]
        owner = doc.ModelSpace.ObjectID
        if any(obj.OwnerID != owner for obj in selected):
            raise CadError("Исходные оси больше не находятся в модели.")
    except Exception as exc:
        raise CadError("Не нашёл исходные оси в модели. Считай план заново.") from exc
    data, axes, _ = ventilation._snapshot_items(expected, units, selected)
    data["paths"] = [axis[2] for axis in axes]
    import axon_selection
    return axon_selection.connected_axes(doc, selected, axes, data) or data


def _project(paths, options):
    import tgv_axon
    requested = options.get("direction","auto")
    if requested != "auto":
        shape = tgv_axon.build(paths,options)
        shape["direction"] = requested
        return shape
    # Prioritise a clear path past the riser and drops. Only count proper
    # crossings. A real tee or a shared endpoint must not affect the choice.
    def clearance(shape):
        edges = shape["lines"] + shape["axes"]
        vertical = [(p[0],min(p[1],q[1]),max(p[1],q[1])) for p,q in edges
                    if abs(p[0]-q[0])<1e-6 and abs(p[1]-q[1])>=150]
        crossings = 0
        for a,b in edges:
            if abs(a[0]-b[0])<1e-6:
                continue
            if a[0]>b[0]:
                a,b=b,a
            for u,lo,hi in vertical:
                if a[0]+1e-6<u<b[0]-1e-6:
                    y = a[1]+(b[1]-a[1])*(u-a[0])/(b[0]-a[0])
                    crossings += lo+1e-6<y<hi-1e-6
        x = sorted({round(u,5) for u,_,_ in vertical})
        gaps = [b-a for a,b in zip(x,x[1:])]
        return -crossings,len(x),min(gaps,default=0),sum(min(v,300) for v in gaps)
    candidates = []
    for direction in ("right","left"):
        try:
            shape = tgv_axon.build(paths,{**options,"direction":direction})
            shape["direction"] = direction
            candidates.append(shape)
        except ValueError as exc:
            if direction=="left" and not candidates:
                raise exc
    return max(candidates,key=clearance)


def _view(raw, doc=None):
    mode, base = raw.get("origin"), raw.get("base", {})
    supplied = raw.get("options", {})
    if not isinstance(supplied, dict) or not isinstance(base, dict):
        raise CadError("Проверь параметры схемы.")
    options = dict(supplied)
    options.pop("anchorPoint",None)
    anchors = None
    if mode == "reference":
        import tgv_reference
        paths, anchors = tgv_reference.networks()
        anchor = None
        options.setdefault("floors",6)
        if options.get("floors")==6:
            options.setdefault("extraGap",1009)
        if (options.get("ends","both")=="both" and options.get("anchor","auto")=="auto"):
            options["triangleOnly"]=[2,15,23]
    elif mode == "example":
        paths, anchor = EXAMPLE, [0,0,0]
    elif mode in ("last","selection"):
        paths = ventilation.checked_paths(base.get("paths"))
        anchor = base.get("anchorPoint")
        anchors = base.get("anchorPoints")
        if anchor is not None and (not isinstance(anchor,list) or len(anchor)!=3
                or any(type(c) not in (int,float) or not -1e15<c<1e15 for c in anchor)):
            raise CadError("Проверь точку подключения стояка.")
        if doc is not None:
            expected = raw["document"]
            if expected != base.get("document"):
                raise CadError("Активный чертёж сменился. Считай план заново.")
            handles = base.get("handles")
            if (not isinstance(handles,list) or not 1<=len(handles)<=3000
                    or any(not isinstance(h,str) or not re.fullmatch(r"[a-fA-F0-9]{1,16}",h) for h in handles)
                    or len(set(handles))!=len(handles)):
                raise CadError("Проверь исходное выделение.")
            if mode=="last":
                actual = _prior_axes(doc, expected, handles)
                if actual.get("anchorPoint") or actual.get("anchorPoints"):
                    anchor = actual.get("anchorPoint")
                    anchors = actual.get("anchorPoints")
            else:
                import axon_selection
                actual = axon_selection.read(doc, expected, handles)
                anchor = actual.get("anchorPoint")
                anchors = actual.get("anchorPoints")
            if actual["geometry"] != base.get("geometry"):
                raise CadError("С момента предпросмотра геометрия изменилась. Считай план заново.")
            paths = actual["paths"]
    else:
        raise CadError("Выбери источник для аксонометрии.")
    if anchor is not None and options.get("anchor","auto")=="auto":
        options["anchorPoint"]=anchor
    try:
        if mode=="reference" or anchors or options.get("group") is True:
            import tgv_axon
            project = _project
            if mode=="reference" and options.get("direction","auto")=="auto":
                def project(rows, settings):
                    x = settings["anchorPoint"][0]
                    index = min(range(len(anchors)), key=lambda i: abs(anchors[i][0]-x))
                    if (index in (0,5,8) and settings.get("anchor","auto")=="auto"
                            and settings.get("riser",True) and settings.get("ends","both")=="both"):
                        direction = tgv_reference.DIRECTIONS[index]
                        shape = tgv_axon.build(rows, dict(settings,direction=direction),
                                               diagram=tgv_reference.spread_branches)
                        shape["direction"] = direction
                        return shape
                    return _project(rows, dict(settings,direction=tgv_reference.DIRECTIONS[index]))
            shape = tgv_axon.group(paths,options,anchors or ([anchor] if anchor is not None else None),
                                   projector=project)
        else:
            shape = _project(paths, options)
        geometry = [shape.get(key,[]) for key in ("lines","axes","arcs","ellipses","circles","thin")]
        encoded = json.dumps(geometry, allow_nan=False, separators=(",",":")).encode()
        shape["digest"] = hashlib.sha256(encoded).hexdigest()
        return shape
    except ValueError as exc:
        raise CadError(str(exc)) from exc
    except (TypeError, ArithmeticError) as exc:
        raise CadError("Проверь размеры и координаты аксонометрии.") from exc


def preview(raw):
    return _view(raw)


def insert(raw):
    expected = raw.get("document")
    with ventilation._document(expected) as doc:
        shape = _view(raw,doc)
        if shape["digest"] != raw.get("digest"):
            raise CadError("Параметры схемы изменились. Обнови предпросмотр перед вставкой.")
        if autocad.is_nano():
            def recheck():
                if _view(raw,doc)["digest"]!=shape["digest"]:
                    raise CadError("План изменился. Обновите предпросмотр перед вставкой.")
            handle=vent_commands.nano_insert(doc,expected,raw.get("air","exhaust"),
                                            shape["angle"],shape=shape,verify=recheck)
            return {"started":True,"handle":handle,"stats":shape["stats"]}
        vent_commands.queue_shape(doc,expected,shape, raw.get("air", "exhaust"))
        return {"started":True, "stats":shape["stats"]}
