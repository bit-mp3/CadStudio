"""Coursework only. Table 2.10, sections 4.1/4.2, appendices В and Г."""
from decimal import Decimal
import math

import room_area
from room_geometry import measure

_ROUND = (100,125,140,160,180,200,225,250,280,315,355,400,450,500,560,630,
          710,800,900,1000,1120,1250,1400)
_RECT = ((100,150),(100,200),(150,150),(150,200),(150,250),(200,200),
         (200,250),(200,300),(250,250),(250,300),(200,400),(300,300),
         (250,400),(300,400),(250,500),(300,500),(400,400),(300,600),
         (400,500),(400,600),(500,500),(500,600),(400,800),(600,600),
         (500,800),(600,800),(500,1000),(600,1000),(800,800),(800,1000),
         (800,1200),(1000,1000),(1000,1250),(1200,1200),(1000,1600))
_DUCTS = sorted([(math.pi*(d/2000)**2,d,0) for d in _ROUND] +
                [(a*b/1e6,a,b) for a,b in _RECT])
_GRILLES = sorted(
    [(area,"РВ1",n,n) for n,area in [(100,.0049),(125,.0082),(150,.0124),(175,.0174),(200,.0233)]] +
    [(area,"АЛР-М",n,n) for n,area in [(100,.0085),(150,.020),(200,.036)]] +
    [(.074,"РВП1",315,300),(.0625,"РВП2",250,250),(.0425,"РВП3",250,170),(.0154,"РВП4",190,190)])


def read_area(document):
    data = room_area.capture(document)
    if data["suggestedMode"] == "axes":
        raise ValueError("Для воздухообмена выдели контур в чистоте, а не оси стен.")
    rings = data["rings"]
    shape = measure(rings[0], mode=data["suggestedMode"], other=rings[1] if len(rings)==2 else None)
    if data["units"] != 4:
        raise ValueError("Для переноса площади укажи в DWG единицы в мм.")
    return dict(document=document, area=shape["inside"], handles=[data["boundaryHandle"]]
                if "boundaryHandle" in data else data["handles"])


def _integer(value, lo, hi, title):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError(f"{title}. Укажи целое число от {lo} до {hi}.")
    return value


def _room(row):
    if not isinstance(row,dict) or row.get("stove") not in ("gas","electric"):
        raise ValueError("Выбери тип кухонной плиты.")
    area = row.get("area")
    if type(area) not in (int,float) or not 0 < area <= 10000:
        raise ValueError("Введи жилую площадь в м².")
    # Quantize to one square millimetre before threshold comparisons.
    area = Decimal(str(area)).quantize(Decimal("0.000001"))
    if not area:
        raise ValueError("Площадь меньше 1 мм².")
    bath = _integer(row.get("bath"),0,20,"Число ванн и совмещённых санузлов")
    wc = _integer(row.get("wc"),0,20,"Число отдельных уборных")
    rooms = _integer(row.get("rooms",1),1,30,"Число жилых комнат")
    kitchen = 100 if row["stove"]=="gas" else 60
    minimum = kitchen+50*bath+25*wc
    supply = 3*area
    flow = max(Decimal(minimum),supply)
    extra = flow-minimum
    return dict(supply=float(supply), minimum=minimum, flow=float(flow),
                kitchen=kitchen, bath=50*bath, wc=25*wc, extra=float(extra),
                grilles=1+bath+wc, valves=max(rooms,math.ceil(flow/75)))


def _duct(name, flow, low, high, minimum=0, *, satellite=False):
    # Fig. 4.5 uses round satellites. Fall back only if no diameter fits.
    choices = sorted(_DUCTS,key=lambda item: bool(item[2])) if satellite else _DUCTS
    for area,width,height in choices:
        v = float(flow)/(3600*area)
        if area>=minimum and low-1e-10<=v<=high+1e-10:
            return dict(name=name,flow=flow,area=area,width=width,height=height,speed=v,
                        size=f"{width}×{height}" if height else f"Ø{width}")
    return dict(name=name,flow=flow,warning="Нет сечения в диапазоне скоростей")


def _grille(name, flow, count):
    for area,kind,width,height in _GRILLES:
        v = flow/(3600*area)
        if .5<=v<=1:
            return dict(name=name,flow=flow,count=count,area=area,speed=v,
                        size=f"{kind} {width}×{height}")
    return dict(name=name,flow=flow,count=count,warning="Нет решётки для заданного расхода")


def _sections(r, floors, boost):
    kitchen = r["kitchen"] + (r["extra"] if boost else 0)
    grilles = [_grille("Кухня",kitchen,1)]
    for name,key,rate in [("Ванная / совм.","bath",50),("Уборная","wc",25)]:
        if r[key]:
            grilles.append(_grille(name,rate,r[key]//rate))
    ducts = [_duct("Спутник кухни",kitchen,1,1.5,satellite=True)]
    if r["bath"]+r["wc"]:
        ducts.append(_duct("Спутник санузла",r["bath"]+r["wc"],1,1.5,satellite=True))
    # One apartment per storey. The final section is the roof shaft.
    previous = 0
    for level in range(1,floors+1):
        flow = float(Decimal(str(r["flow"]))*level)
        section = (_duct("Шахта",flow,.5,1,previous) if level==floors else
                   _duct(f"Сборный × {level}",flow,2,2.5,previous))
        previous = section.get("area",previous)
        ducts.append(section)
    return dict(ducts=ducts,terminals=grilles)


def preview(raw):
    rows = raw.get("rows")
    if not isinstance(rows,list) or not 1<=len(rows)<=100:
        raise ValueError("Для этажа нужно от 1 до 100 квартир.")
    floors = _integer(raw.get("floors"),1,100,"Число одинаковых этажей")
    selected = _integer(raw.get("selected"),0,len(rows)-1,"Выбор квартиры")
    results = []
    for i,row in enumerate(rows):
        try:
            results.append(_room(row))
        except ValueError as exc:
            raise ValueError(f"Квартира {i+1}. {exc}") from exc
    total = sum(Decimal(str(r["flow"])) for r in results)
    boost = raw.get("boost",False)
    if type(boost) is not bool:
        raise ValueError("Проверь распределение расхода.")
    current = results[selected]
    sections = (_sections(current,floors,boost) if not current["extra"] or boost
                else dict(ducts=[],terminals=[]))
    return dict(rows=results, total=float(total), building=float(total*floors),
                valves=sum(r["valves"] for r in results), grilles=sum(r["grilles"] for r in results),
                **sections)

