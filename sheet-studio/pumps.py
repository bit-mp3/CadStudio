"""Small Q-H selector, with bounded interpolation of tabulated curves (50 Hz)."""
from bisect import bisect_left
import re

from network_model import number, text


# A few measured points only, m3/h and m. See the 50 Hz manufacturer sheet,
# page 2. Interpolation is a screening aid, not a certified operating point.
SOURCE = "https://www.pedrollo.com/wp-content/uploads/schede-tecniche/EN/2-5CR_EN-datasheet_50Hz.pdf"
REFERENCE = {
    "Pedrollo 2CRm 80": [(0.3,26),(1.2,22.5),(1.8,20),(2.4,16.5),(3,13),(3.6,9),(4.2,5)],
    "Pedrollo 3CRm 80": [(0.3,38),(1.2,34.5),(1.8,31),(2.4,27),(3,22.5),(3.6,17),(4.2,11),(4.8,5)],
    "Pedrollo 4CRm 80": [(0.3,50),(1.2,44.5),(1.8,40),(2.4,34),(3,28.5),(3.6,22.5),(4.2,16),(4.8,10)],
}


def read(value):
    """Paste a three-column table from a catalog. Slopes may turn, Q cannot repeat."""
    if not isinstance(value,str) or len(value)>24000:
        raise ValueError("Размер данных каталога превышает 24 000 знаков.")
    output = {}
    for i,line in enumerate(value.strip("\ufeff ").splitlines(),1):
        if not line.strip():
            continue
        fields = [v.strip() for v in re.split(r"[;\t]",line)]
        if len(fields)!=3:
            raise ValueError(f"Строка {i}. Нужны марка, расход и напор через точку с запятой или табуляцию.")
        name,q,h = fields
        if not output and name.casefold() in ("модель","марка","насос","model"):
            unit=lambda value:re.sub(r"[\s,()[\]]","",value.casefold().replace("³","3"))
            if (unit(q) not in ("q","qм3/ч","qm3/h","расходм3/ч") or
                    unit(h) not in ("h","hм","hm","напорм")):
                raise ValueError("Каталог насосов принимает только Q в м³/ч и H в метрах.")
            continue
        name = text(name,80)
        curve=output.setdefault(name,[])
        if len(output)>40 or len(curve)>=100:
            raise ValueError("Допустимо до 40 моделей и по 100 точек на модель.")
        curve.append((number(q,f"Расход в строке {i}",0,1e5),number(h,f"Напор в строке {i}",0,10000)))
    if not output:
        raise ValueError("Вставьте значения Q и H для каждой модели насоса.")
    for name,points in output.items():
        points.sort()
        if len(points)<2 or any(a[0]==b[0] for a,b in zip(points,points[1:])):
            raise ValueError(f"{name}. Нужно минимум два разных расхода. Уберите повторы.")
    return output


def head(points,q):
    if q<points[0][0]-1e-10 or q>points[-1][0]+1e-10:
        return None
    q=max(points[0][0],min(points[-1][0],q))
    i=bisect_left(points,(q,))
    if points[i][0]==q:
        return points[i][1]
    a,b=points[i-1]
    c,d=points[i]
    return b+(q-a)*(d-b)/(c-a)


def select(flow_m3h,required_m,custom="",*,allow_reference=False):
    if not isinstance(custom,str):
        raise ValueError("Введите точки каталога текстом.")
    curves = read(custom) if custom.strip() else (REFERENCE if allow_reference else {})
    results=[]
    for name,points in curves.items():
        h=head(points,flow_m3h)
        state="outside" if h is None else "low" if h+1e-9<required_m else "enough"
        if required_m<=1e-9:
            state="off"
        results.append(dict(name=name,head=h,margin=h-required_m if h is not None else None,
                            status=state,curve=points))
    results.sort(key=lambda r:(("enough","low","outside","off").index(r["status"]),
                               abs(r["margin"] or 0),r["name"]))
    return dict(flow=flow_m3h,required=required_m,items=results,
                source=SOURCE if curves is REFERENCE else "",custom=bool(custom.strip()))
