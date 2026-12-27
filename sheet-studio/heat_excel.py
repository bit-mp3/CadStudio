"""Numeric room heat balances, geometry, emitter and hydraulic reports."""
import heat_cad
from network_cad import summary_sheet
from service_excel import page
from sheet_excel import book


def inventory(result):
    fields,rows=heat_cad.schedule(result)
    columns=[*fields,("wall","Стена",11),("center","Центр, мм",17),("demand","Требуется, Вт",19),
             ("section","Одна секция, Вт",21),("suggest","Подбор, шт.",17),("status","Проверка",48)]
    for row,(room,device) in zip(rows,((r,d) for r in result["rooms"] for d in r["radiators"])):
        row.update(wall=device["wall"]+1,center=device["center"],demand=device["required"],
                   length=device["length"],power=device["output"],section=room["rating"],
                   suggest=device["recommended"],status=", ".join(device["problems"]) or "По заданным данным")
    return page("Радиаторы",columns,rows,("position","name","model","status"))


def report(result,kind):
    if kind=="spec":
        if not result["ready"]:
            raise ValueError("Сначала проверьте подбор и расстановку во всех помещениях. Замечания есть в полном расчёте.")
        return book([inventory(result)])
    if kind!="report":
        raise ValueError("Выберите расчёт или спецификацию.")
    s=result["design"]
    notes=[("Система",result["system"],""),("Теплопотери с запасом",result["watts"],"Вт"),
           ("Мощность приборов",result["output"],"Вт"),("Радиаторы",result["devices"],"шт."),
           ("Секции",result["sections"],"шт."),("Расход теплоносителя",result["flow"],"л/ч"),
           ("Общие потери давления",s["common"],"кПа"),("Перепад с общей частью",result["loss"],"кПа"),
           ("Необходимый напор",result["head"],"м"),
           ("Ветви","Уточнить исходные данные" if result["incomplete"] else "Параллельные ветви",""),
           ("Расстановка","Проверена по заданным данным" if result["ready"] else "Требует уточнений",""),
           ("Наружный воздух",s["outdoor"],"°C"),("Подача",s["supply"],"°C"),("Обратка",s["returnT"],"°C"),
           ("Плотность воздуха",s["airRho"],"кг/м³"),("Теплоёмкость воздуха",s["airCp"],"Дж/(кг·К)"),
           ("Плотность теплоносителя",s["rho"],"кг/м³"),("Теплоёмкость теплоносителя",s["cp"],"Дж/(кг·К)"),
           ("Динамическая вязкость",s["viscosity"],"мПа·с"),("Шероховатость",s["roughness"],"мм"),
           ("Ограничение скорости",s["limit"],"м/с"),("Модель",s["model"],""),
           ("Паспортная мощность секции",s["nominal"],"Вт"),("Паспортный напор",s["reference"],"К"),
           ("Метод","Средний арифметический" if s["method"]=="mean" else "Средний логарифмический",""),
           ("Показатель степени",s["exponent"],""),("Коэффициент установки",s["correction"],""),
           ("Ширина секции",s["width"],"мм"),("Глубина",s["depth"],"мм"),("От стены",s["gap"],"мм"),
           ("Высота прибора",s["deviceHeight"],"мм"),("От пола",s["floorGap"],"мм"),
           ("Верхний зазор",s["topGap"],"мм"),("Методика","Предварительный расчёт. Проверьте проектные данные.","")]
    rooms=[("num","№",8),("name","Помещение",30),("area","Площадь, м²",17),("height","Высота, м",15),
           ("volume","Объём, м³",16),("indoor","Внутри, °C",15),("watts","Нагрузка, Вт",18),
           ("output","Мощность, Вт",18),("sections","Секции",12),("delta","Напор, К",15),
           ("wall","Стены, Вт",16),("window","Окна, Вт",16),("floor","Пол, Вт",15),
           ("ceiling","Потолок, Вт",17),("bridges","Мостики, Вт",18),("air","Приток, Вт",15),
           ("infiltration","Инфильтрация, Вт",22),("reserve","Запас, Вт",15),
           ("z","Отметка, мм",17),("warnings","Примечания",64)]
    wall_fields=[("num","№",8),("name","Помещение",28),("side","Стена",10),("type","Элемент",24),
                 ("width","Длина, мм",16),("height","Высота, мм",16),("center","Центр, мм",16),
                 ("sill","Подоконник, мм",22),("area","Площадь, м²",16),("u","U, Вт/(м²·К)",17),
                 ("other","Снаружи, °C",17),("power","Потери, Вт",17)]
    air_fields=[("num","№",8),("name","Помещение",28),("air","Приток, м³/ч",17),
                ("infiltration","Инфильтрация, м³/ч",24),("recovery","Рекуперация, %",21),
                ("bridges","Мостики, Вт/К",21),("reserve","Запас, %",14)]
    circuits=[("num","№",8),("name","Помещение",28),("flow","Расход, л/ч",17),("mass","Расход, кг/ч",18),
              ("supplyM","Подача, м",15),("returnM","Обратка, м",15),("diameter","D вн., мм",15),
              ("velocity","Скорость, м/с",18),("zeta","Σζ",12),("linear","Трение, кПа",18),
              ("local","Местные, кПа",18),("valve","Арматура, кПа",19),("loss","Итого, кПа",16),
              ("balance","Увязка, кПа",17),("note","Примечание",42)]
    room_rows,wall_rows,input_rows,branch_rows=[],[],[],[]
    for i,room in enumerate(result["rooms"],1):
        inputs=room["inputs"]
        label=dict(num=i,name=room["name"])
        room_rows.append({**room,**label,**room["details"],"warnings":" ".join(room["warnings"])})
        input_rows.append(dict(inputs,**label))
        c=room["circuit"]
        branch_rows.append({**inputs,**label,**c,"note":", ".join(word for flag,word in
                            [("over","Проверьте скорость"),("incomplete","Неполные данные")] if c[flag])
                            if c["active"] else "Нет нагрузки. Подводки не учтены."})
        for wall in room["walls"]:
            side=wall["index"]+1
            if not wall["outer"]:
                continue
            wall_rows.append(dict(label,side=side,type="Стена без проёмов",width=wall["length"],height=wall["height"],
                                  area=wall["area"],u=wall["u"],other=s["outdoor"],power=wall["wallW"]))
            for w in wall["windows"]:
                wall_rows.append(dict(w,**label,side=side,type="Окно",other=s["outdoor"],
                                      power=w["area"]*w["u"]*(room["indoor"]-s["outdoor"])))
        for key,title in (("floor","Пол"),("ceiling","Потолок")):
            wall_rows.append(dict(label,type=title,area=room["area"],u=inputs[key+"U"],other=inputs[key+"T"],
                                  power=room["details"][key]))
    return book([page("Помещения",rooms,room_rows,("name","warnings")),
                 page("Ограждения",wall_fields,wall_rows,("name","type")),
                 page("Воздух и запас",air_fields,input_rows,("name",)),inventory(result),
                 page("Ветви",circuits,branch_rows,("name","note")),summary_sheet(notes)])
