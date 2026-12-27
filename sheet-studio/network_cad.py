"""Model-space acquisition and verified interactive output for engineering networks."""
import math
import re
import autocad as cad
import axon_selection
from gost_font import DrawingFonts
import network_model as model
import sheet_excel
from sheet_release import identity
import vent_axon
import ventilation


STALE = "Сеть или чертёж изменились. Считайте исходные оси повторно."


def millimeters(doc,expected):
    if ventilation._check_document(doc,expected)!=4:
        raise cad.CadError("Для расчёта по осям подтвердите миллиметры в DWG (INSUNITS = 4).")
    return 4


def snapshot_key(data):
    # Window handles change across reopen. Units, file identity, model owner and handles
    # are checked separately, including on both sides of the interactive point prompt.
    return model.digest({k:v for k,v in data.items() if k not in ("geometry","document")})


def capture(raw, session):
    last = raw.get("last")
    if last is not None and not isinstance(last,dict):
        raise ValueError(STALE)
    with cad.document() as doc:
        expected = str(doc.HWND)
        if expected != raw.get("document"):
            raise cad.CadError(STALE)
        millimeters(doc,expected)
        origin = "selection"
        if last:
            if last.get("document") != expected or last.get("origin") not in ("selection","last"):
                raise cad.CadError(STALE)
            handles = last.get("handles")
            if (not isinstance(handles,list) or not 1<=len(handles)<=3000 or
                    not all(isinstance(h,str) and re.fullmatch(r"[a-fA-F0-9]{1,16}",h) for h in handles)
                    or len(set(handles))!=len(handles)):
                raise cad.CadError(STALE)
            origin = last["origin"]
            data = (vent_axon._prior_axes(doc,expected,handles) if origin=="last" else
                    axon_selection.read(doc,expected,handles,pinned=True))
            if last.get("geometry") != data["geometry"]:
                raise cad.CadError(STALE)
        else:
            data = axon_selection.read(doc,expected)
        return dict(data,origin=origin,drawing=doc.Name,drawingId=identity(doc,session),
                    persistent=snapshot_key(data))


def check(doc, source, session):
    expected = source.get("document")
    if not expected or identity(doc,session) != source.get("drawingId"):
        raise cad.CadError(STALE)
    units = millimeters(doc,expected)
    if doc.ReadOnly or doc.GetVariable("CMDNAMES"):
        raise cad.CadBusy("Для вставки нужен доступный чертёж без активной команды.")
    if source.get("origin") == "last":
        found = vent_axon._prior_axes(doc,expected,source["handles"])
    elif source.get("origin") == "selection":
        found = axon_selection.read(doc,expected,source["handles"],pinned=True)
    else:
        raise cad.CadError(STALE)
    same=(snapshot_key(found)==source["persistent"] if source.get("reopened") else
          found["geometry"]==source.get("geometry"))
    if (not same or
            model.digest(model.source_data(found | {"origin":"selection"})) != model.digest(model.source_data(source))
            or model.digest(found.get("guidePorts",[]))!=model.digest(source.get("guidePorts",[]))):
        raise cad.CadError(STALE)
    layer = ventilation._layer(doc)
    if not doc.ActiveLayer.Plottable:
        raise cad.CadError("Переключитесь на печатаемый слой.")
    return units,layer


def _value(value, places=3):
    return "" if value is None else f"{value:.{places}f}".rstrip("0").rstrip(".").replace(".",",")


def specification(result):
    fields = (("position","Поз.",12), ("name","Наименование",38), ("size","Размер, мм",39),
              ("unit","Ед.",10), ("quantity","Количество",18), ("surface","Площадь, м²",19))
    rows = []
    for i,entry in enumerate(result["spec"],1):
        rows.append(dict(entry,position=str(i),quantity=_value(entry["quantity"]),surface=_value(entry.get("surface"))))
    return fields,rows


def calculations(result):
    fields = (("index","№",8),("id","Участок",16),("size","Сечение, мм",18),("length","Длина, м",14),
              ("flow","Расход, м³/ч",18),("velocity","Скорость, м/с",18),("re","Re",16),
              ("friction","λ",15),("rate","Па/м",14),("zeta","Σζ",12),("linear","Трение, Па",17),
              ("local","Местные, Па",17),("loss","Итого, Па",16),("critical","Расчётная ветвь",22))
    rows = []
    for segment in result["segments"]:
        values = {k:_value(segment[k], 6 if k=="friction" else 3) for k,_,_ in fields
                  if k not in ("id","size","critical")}
        values.update(id=segment["id"],size=segment["size"],critical="Да" if segment["critical"] else "")
        if segment["zeta"] is None:
            values.update(zeta="Не задано",local="")
        rows.append(values)
    return fields,rows


def export(result,kind):
    if kind == "spec":
        columns,rows = specification(result)
        title = "Спецификация"
    elif kind == "report":
        columns,rows = calculations(result)
        title = "Участки"
    else:
        raise ValueError("Выберите таблицу для выгрузки.")
    columns = (("system","Система",17),*columns)
    values = {"quantity","surface","velocity","flow","re","friction","rate","zeta","linear","local","loss","length"}
    sheets = [sheet_excel.worksheet(columns, ((dict(row,system=result["system"]),[]) for row in rows),
                                    name=title,numeric=values)]
    if kind=="report":
        cols = (("system","Система",18),("id","Узел",14),("flow","Расход, м³/ч",20),
                ("device","Устройство, Па",20),("pressure","Сумма, Па",18),("balance","Невязка, Па",20),
                ("critical","Расчётная ветвь",22),("path","Путь от подключения",52))
        numeric = {"flow","device","pressure","balance"}
        ends = []
        for row in result["ends"]:
            cell = {key:_value(row[key]) for key in numeric}
            cell.update(system=result["system"],id=row["id"],path=", ".join(row["path"]),
                        critical="Да" if row["id"]==result["critical"] else "")
            ends.append((cell,[]))
        sheets.append(sheet_excel.worksheet(cols,ends,name="Окончания",numeric=numeric))
        common = result["design"]
        details = [
            ("Система",result["system"],""),("Точка подключения",result["topology"]["root"],""),
            ("Расчётное окончание",result["critical"],""),("Общий расход",result["flow"],"м³/ч"),
            ("Потери на расчётной ветви",result["pressure"],"Па"),
            ("Длина по осям",result["length"],"м"),("Площадь поверхности",result["surface"],"м²"),
            ("Предельная скорость",common["limit"],"м/с"),("Плотность",common["density"],"кг/м³"),
            ("Динамическая вязкость",common["viscosity"],"мкПа·с"),("Шероховатость",common["roughness"],"мм"),
            ("Участки без заданных Σζ",result["missing"],"шт."),
            ("Область расчёта","Только фактические оси. Ярусы схемы не добавляют длину.",""),
            *(("Проверьте",w,"") for w in result["warnings"])]
        sheets.append(summary_sheet(details))
    return sheet_excel.book(sheets)


def summary_sheet(details):
    columns = (("key","Показатель",38),("value","Число",19),("unit","Ед.",14),("text","Описание",67))
    def row(key,value,unit):
        if type(value) in (float,int):
            return dict(key=key,value=_value(value,6),unit=unit)
        return dict(key=key,text=value,unit=unit)
    return sheet_excel.worksheet(columns,((row(*item),()) for item in details),
                                 name="Сводка",freeze=1,numeric={"value"})


def pick(doc):
    import pythoncom
    try:
        p = doc.Utility.GetPoint(pythoncom.Missing, "\nCadStudio. Укажите левый верхний угол таблицы: ")
    except Exception as error:
        raise cad.CadError("Точка не выбрана. Таблица не добавлена.") from error
    if len(p)!=3 or not all(math.isfinite(v) for v in p):
        raise cad.CadError("Проверьте точку вставки.")
    return p


def add_table(doc, point, result, factor, table_data=None, title="Спецификация"):
    columns, rows = table_data if table_data is not None else specification(result)
    if not rows or len(rows)>500:
        raise cad.CadError("В одну таблицу можно вставить от 1 до 500 строк.")
    table = None
    doc.StartUndoMark()
    try:
        table = doc.ModelSpace.AddTable(cad.array(point), len(rows)+2,len(columns),7*factor,35*factor)
        table.RegenerateTableSuppressed = True
        table.TitleSuppressed = False
        table.HeaderSuppressed = False
        fonts = DrawingFonts(doc)
        style = fonts.table_style(table)
        table.SetTextHeight(7,2.5*factor)
        widths=(16,60,63,15,28,30) if table_data is None else [max(14,col[2]*1.65) for col in columns]
        for i,width in enumerate(widths):
            table.SetColumnWidth(i,width*factor)
        cells = [(0,0,title+" · " + result["system"])]
        for col,(key,title,_) in enumerate(columns):
            cells.append((1,col,title))
            cells.extend((i,col,row[key]) for i,row in enumerate(rows,2) if row[key]!="")
        for r,c,value in cells:
            table.SetText(r,c,cad.text_for_cad(value))
            fonts.set_cell(table,r,c,value,style)
        table.RegenerateTableSuppressed = False
        table.Update()
        if (table.Rows != len(rows)+2 or table.Columns != len(columns) or not table.Visible or
                any(table.GetText(r,c)!=cad.text_for_cad(value) for r,c,value in cells)):
            raise cad.CadError("AutoCAD не подтвердил содержимое таблицы.")
        doc.Regen(1)
        return {"count":len(rows),"handle":str(table.Handle)}
    except BaseException as error:
        if table is not None:
            try:
                table.Delete()
            except Exception:
                raise cad.CadError("AutoCAD не подтвердил отмену. Проверьте последнюю таблицу.") from error
        if isinstance(error,cad.CadError):
            raise
        raise cad.CadError("Не удалось создать таблицу спецификации.") from error
    finally:
        doc.EndUndoMark()


def insert(source, session, result, raw, guard):
    if source.get("origin") not in ("selection","last") or raw.get("confirm") is not True:
        raise cad.CadError("Сначала считайте сеть в DWG и подтвердите вставку.")
    factor = model.number(raw.get("scale",1),"Масштаб таблицы",.1,1000)
    with cad.document() as doc:
        before = check(doc,source,session)
        with guard():
            pass
        point = pick(doc)
        if before != check(doc,source,session):
            raise cad.CadError(STALE)
        with guard():
            return add_table(doc,point,result,factor)
