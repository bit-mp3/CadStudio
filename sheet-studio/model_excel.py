"""Numeric multi-sheet engineering report, with per-section quantities and coordinates."""
import sheet_excel
from service_excel import page
from engineering import MEDIUM


def report(view):
    index={r["id"]:r["label"] for r in view["systems"]}
    sheets=[]
    def add(title,columns,values,labels):
        sheets.append(page(title,columns,values,set(labels.split())))
    add("Системы",(("id","Код",10),("label","Система",26),("type","Раздел",26),("material","Материал",25),
             ("count","Участки или комнаты",22),("length","Длина трасс, м",20),("flow","Расход",16),
             ("unit","Ед.",12),("watts","Нагрузка, Вт",18),("sections","Секции",13),("cover","Добавка к радиусу, мм",25),
             ("x","Сдвиг X, мм",17),("y","Сдвиг Y, мм",17),("z","Сдвиг Z, мм",17),("status","Проверка расчёта",35)),
        [dict(s,type=MEDIUM[s["medium"]],x=s["shift"][0],y=s["shift"][1],z=s["shift"][2],
              status="Есть новый расчёт" if s.get("outdated") else "Проверьте геометрию и подбор" if not s["canSchedule"]
              else "Требуется проверка" if not s["ready"] else "По заданным данным")
         for s in view["systems"]],"id label type material unit status")
    add("Спецификация",(("num","Поз.",9),("key","Код",10),("system","Система",28),("name","Наименование",39),
                ("material","Материал",22),("size","Параметры",53),("unit","Ед.",11),("quantity","Количество",18),
                ("surface","Поверхность, м²",20)),
        [dict(p,system=index[p["key"]]) for p in view["materials"]],"key system name material size unit")
    add("Трассы",(("key","Код",10),("part","Участок",18),("size","Размер, мм",20),("length","Длина, м",15),
        ("flow","Расход",16),("unit","Ед.",12),("velocity","Скорость, м/с",19),("slope","Уклон, м/м",16),
        *((k,k.upper()+", мм",19) for k in ("x1","y1","z1","x2","y2","z2"))),
        [dict(s,unit="м³/ч" if s["medium"]=="air" else "л/с",
              **{k+str(j+1):coord for j,p in enumerate(s["xyz"][::-1] if s["reverse"] else s["xyz"])
                 for k,coord in zip("xyz",p)}) for s in view["routes"]],"key part size unit")
    add("Помещения",(("id","Код",14),("name","Помещение",30),("z","Пол, мм",16),("height","Высота, м",15),
        ("area","Площадь, м²",17),("air","В отоплении, м³/ч",22),("supply","Приток, м³/ч",18),
        ("exhaust","Вытяжка, м³/ч",18),("unknown","Не задано, м³/ч",19),("balance","Баланс, м³/ч",19),
        ("watts","Нагрузка, Вт",17),("output","Мощность, Вт",18),("sections","Секции",13),
        ("connections","Точки ВК, шт.",18),("fixtures","Приборы ВК, шт.",20)),view["rooms"],"id name")
    modes={"skip":"Исключено","auto":"По координатам","manual":"Вручную","boundary":"Неоднозначно","outside":"Вне помещений"}
    add("Привязки",(("id","Точка",16),("name","Наименование",32),("room","Помещение",18),("link","Привязка",23),
        ("flow","Расход",16),("unit","Ед.",12),("x","X, мм",18),("y","Y, мм",18),("z","Z, мм",18)),
        [dict(t,link=modes[t["mode"]],unit="м³/ч" if t["medium"]=="air" else "л/с",
              x=t["point"][0],y=t["point"][1],z=t["point"][2]) for t in view["terminals"]],"id name room link unit")
    add("Зазоры",(("first","Система A",15),("a","Участок A",18),("second","Система B",15),("b","Участок B",18),
        ("gap","Зазор, мм",17),("limit","Задано, мм",17),("x","X, мм",18),("y","Y, мм",18),("z","Z, мм",18)),
        [dict(t,limit=view["clearance"],x=t["point"][0],y=t["point"][1],z=t["point"][2])
         for t in view["conflicts"]],"first a second b")
    add("Проверки",(("key","Система",15),("part","Элемент",20),("message","Замечание",97)),
        [dict(key="",part="",message=view["title"]),
         dict(key="",part="",message="Предварительная проверка разных систем по указанным габаритам. Отрицательный зазор означает пересечение."),
         dict(key="",part="",message=f'Совпадений {view["totalConflicts"]}. В отчёте показано {len(view["conflicts"])}.'),
         dict(key="",part="",message="Внутренние диаметры труб. Подводки к радиаторам указаны только по введённым длинам."),
         *view["issues"]],"key part message")
    return sheet_excel.book(sheets)
