"""Numeric summaries for pipe, drainage and heating calculations."""
from network_cad import _value, summary_sheet
from sheet_excel import worksheet,book


def schedule(result):
    fields = (("position","Поз.",11),("name","Наименование",39),("size","Размер, мм",33),
              ("unit","Ед.",11),("quantity","Количество",18))
    rows = [dict(position=str(i),name=row["name"],size=row["size"],unit=row["unit"],quantity=_value(row["quantity"]))
            for i,row in enumerate(result["spec"],1)]
    return fields,rows


def page(title,fields,rows,labels=()):
    numeric={k for k,_,_ in fields if k not in labels}
    def values(row):
        return {k:(_value(row[k],6) if k in numeric and type(row.get(k)) in (int,float)
                   else "" if row.get(k) is None else row[k]) for k,_,_ in fields}
    return worksheet(fields,((values(row),()) for row in rows),name=title,numeric=numeric,freeze=1)


def inventory(result):
    columns,items=schedule(result)
    return page("Спецификация",(("system","Система",18),*columns),
                (dict(row,system=result["system"]) for row in items),("system","name","size","unit","position"))


def report(result,kind):
    if kind=="spec":
        return book([inventory(result)])
    if kind!="report":
        raise ValueError("Выберите расчёт или спецификацию.")
    water=result["medium"]=="water"
    common=result["design"]
    details=[("Система",result["system"],""),("Стояк",result["riser"],""),
             ("Корневой узел",result["topology"]["root"],""),("Общий расход",result["flow"],"л/с"),
             ("Длина по осям",result["length"],"м"),("В том числе вертикальные участки",result["vertical"],"м")]
    fields=[("index","№",8),("direction","Направление",18),("diameter","D вн., мм",15),
            ("length","Длина, м",15),("flow","Расход, л/с",18),("velocity","Скорость, м/с",19)]
    devices=[("id","Узел",11),("name","Прибор",26),("count","Кол-во",12),("unitFlow","На один, л/с",18),
             ("flow","Итого, л/с",16),("z","Отметка, м" if water else "Лоток, м",17)]
    if water:
        fields.extend([("z0","От корня, м",16),("z1","К точке, м",17),("re","Re",16),("friction","λ",14),
                       ("zeta","Σζ",15),("linear","Трение, Па",17),("local","Местные, Па",18),
                       ("headLoss","Потери, м",16),("accumulated","От корня, потери, м",25)])
        devices.extend([("static","Подъём, м",15),("free","Заданный напор, м",24),
                        ("loss","Потери сети, м",19),("required","Требуется, м",20),("balance","Невязка, м",18)])
        details.extend([("Расчётное окончание",result["critical"],""),("Требуется на вводе",result["required"],"м"),
                        ("Доступный напор",common["supply"],"м"),("Прочие потери",common["equipment"],"м"),
                        ("Запас",common["reserve"],"%"),("Дополнительный напор",result["head"],"м"),
                        ("Подача",result["pump"]["flow"],"м³/ч"),("Предельная скорость",common["limit"],"м/с"),
                        ("Шероховатость",common["roughness"],"мм"),("Плотность",common["density"],"кг/м³"),
                        ("Динамическая вязкость",common["viscosity"],"мПа·с"),("Участки без Σζ",result["missing"],"шт.")])
    else:
        fields.extend([("plan","На плане, м",18),("slope","Уклон, м/м",17),("invertIn","Лоток в начале, м",23),
                       ("invertOut","Лоток в конце, м",22),("depth","h/D",14),("capacity","При пределе h/D, л/с",27)])
        details.extend([("Режим","Уклоны по осям" if common["mode"]=="check" else "Проектные уклоны",""),
                        ("Отметка выпуска",result["outlet"],"м"),("Коэффициент Маннинга",common["manning"],""),
                        ("Предел наполнения",common["depth"],"h/D"),("Ориентир скорости",common["minimum"],"м/с"),
                        ("Проблемные участки",result["problems"],"шт."),("Отдельная проверка",result["pending"],"шт.")])
    fields.extend([("id","Участок",17),("comment","Примечание",48)])
    devices.append(("route","Путь от корня",52))
    rows=[]
    for r in result["segments"]:
        names=[r["start"],r["end"]]
        direction=" → ".join(names[::-1] if result["reverse"] else names)
        row=dict(r,direction=direction,comment=", ".join(r["issues"]))
        if water and r["zeta"] is None:
            row.update(zeta="Не задано",local="")
        rows.append(row)
    sheets=[page("Участки",fields,rows,("id","direction","comment")),
            page("Окончания",devices,(dict(row,route=", ".join(row["path"])) for row in result["ends"]),
                 ("id","name","route")),inventory(result)]
    if water:
        pump=result["pump"]
        if pump["items"]:
            cols=[("name","Модель",36),("flow","Q, м³/ч",16),("required","Требуется, м",20),("head","H модели, м",20),
                  ("margin","Разница, м",18),("status","По напору",34)]
            words={"enough":"Напор достаточен","low":"Недостаточно","outside":"Вне диапазона","off":"Повышение не требуется"}
            sheets.append(page("Насосы",cols,(dict(row,flow=pump["flow"],required=pump["required"],status=words[row["status"]])
                                            for row in pump["items"]),("name","status")))
            details.extend([("Данные насосов",pump["source"] or "Каталог пользователя",""),
                            ("Подбор насоса","Только сравнение Q и H. Проверьте кривую, допустимые режимы, среду, температуру и давление.","")])
    details.append(("Расходы","Сумма заданных расчётных нагрузок. Вероятность действия приборов отдельно не определяется.",""))
    details.extend(("Проверьте",w,"") for w in result["warnings"])
    sheets.append(summary_sheet(details))
    return book(sheets)
