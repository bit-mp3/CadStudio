;;; Independent Sheet Studio helpers. Tables and notes use paper millimetres.
;;; Templates are editable examples, not certified standard forms.
(vl-load-com)

(defun cadoff:space (doc)
  (if (= (getvar "CVPORT") 1)
    (vla-get-Block (vla-get-ActiveLayout doc))
    (vla-get-ModelSpace doc)))

(defun cadoff:track (obj)
  (setq cadoff:created (cons obj cadoff:created)) obj)

(defun cadoff:run (fn args / doc cadoff:created result obj)
  (setq doc (vla-get-ActiveDocument (vlax-get-acad-object)))
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn (cons doc args)))
  (if (vl-catch-all-error-p result)
    (progn
      (foreach obj cadoff:created
        (vl-catch-all-apply 'vla-Delete (list obj)))
      (prompt (strcat "\nОперация прервана. " (vl-catch-all-error-message result)))))
  (vla-EndUndoMark doc)
  (princ))

(defun cadoff:scale (/ scale)
  (if (= (getvar "CVPORT") 1) 1.0
    (progn
      (initget 6)
      (setq scale (getreal "\nЕдиниц модели на 1 мм бумаги <1>: "))
      (if scale scale 1.0))))

(defun cadoff:count (label default limit / value)
  (initget 6)
  (setq value (getint (strcat "\n" label " <" (itoa default) ">: ")))
  (cond
    ((not value) default)
    ((> value limit) (prompt (strcat "\nДопускается не больше " (itoa limit) ".")) nil)
    (T value)))

;;; Write literal user text, never an expression or a field.
(defun cadoff:literal (s / i ch out)
  (setq i 1 out "")
  (while (<= i (strlen s))
    (setq ch (substr s i 1)
          out (strcat out (if (member ch '("\\" "{" "}")) "\\" "") ch)
          i (1+ i)))
  out)

(defun cadoff:input (label default / value)
  (setq value (vl-string-trim " " (getstring T (strcat "\n" label
                     (if default (strcat " <" default ">") "") ": "))))
  (cond
    ((vl-string-search "%<" value)
     (prompt "\nВставка выражений полей здесь не поддерживается.") nil)
    ((= value "") default)
    (T value)))

(defun cadoff:row (table r values / col cell)
  (setq col 0)
  (foreach cell values
    (if (/= cell "") (vla-SetText table r col (cadoff:literal cell)))
    (setq col (1+ col))))

(defun cadoff:table (doc pt scale title headers widths n values / table col width r row)
  (setq table (cadoff:track (vla-AddTable (cadoff:space doc)
              (vlax-3d-point pt) (+ 2 n) (length widths) (* scale 8.0) (* scale 20.0))))
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (vla-put-TitleSuppressed table :vlax-false)
  (vla-put-HeaderSuppressed table :vlax-false)
  (vla-SetTextHeight table 7 (* scale 2.5))
  (vla-SetTextHeight table 2 (* scale 3.5))
  (vla-SetRowHeight table 0 (* scale 11.0))
  (vla-SetRowHeight table 1 (* scale 12.0))
  (setq col 0)
  (foreach width widths
    (vla-SetColumnWidth table col (* scale width))
    (setq col (1+ col)))
  (vla-SetText table 0 0 (cadoff:literal title))
  (cadoff:row table 1 headers)
  (setq r 2)
  (foreach row values
    (cadoff:row table r row)
    (setq r (1+ r)))
  (vla-put-RegenerateTableSuppressed table :vlax-false)
  (vla-Update table)
  table)

(defun c:CSTTABLES (/ kind title headers widths n cols pt scale i)
  (if (member cstui:mode '("Sheets" "Spec" "Rooms" "Custom" "Specs" "Refs"))
    (setq kind cstui:mode)
    (progn
      (initget "Ведомость Спецификация Экспликация Таблица Перечень Ссылки _Sheets Spec Rooms Custom Specs Refs")
      (setq kind (getkword "\nШаблон [Ведомость/Спецификация/Экспликация/Таблица/Перечень/Ссылки] <Ведомость>: "))))
  (cond
    ((member kind '("Specs" "Refs")) (cadreg:run kind))
    ((= kind "Spec")
     (setq title "Спецификация оборудования и материалов"
           headers '("Поз." "Наименование" "Марка" "Ед. изм." "Кол." "Примечание")
           widths '(15 68 35 17 15 35)))
    ((= kind "Rooms")
     (setq title "Экспликация помещений"
           headers '("Номер" "Наименование помещения" "Площадь, м²" "Категория")
           widths '(20 100 35 30)))
    ((= kind "Custom")
     (if (and (setq title (cadoff:input "Название" "Таблица"))
              (setq cols (cadoff:count "Число столбцов" 4 20)))
       (progn
         (setq i cols)
         (repeat cols
           (setq headers (cons (strcat "Графа " (itoa i)) headers)
                 widths (cons 35.0 widths) i (1- i))))))
    (T
     (setq title "Ведомость рабочих чертежей"
           headers '("Лист" "Наименование" "Примечание")
           widths '(15 130 40))))
  (if (and headers (setq n (cadoff:count "Число строк без заголовков" 8 300))
           (setq scale (cadoff:scale))
           (setq pt (getpoint "\nУкажите верхний левый угол таблицы: ")))
    (cadoff:run 'cadoff:table (list (trans pt 1 0) scale title headers widths n nil)))
  (princ))

(defun cadoff:standards (doc / entry obj)
  (foreach entry '(("ЧР_Рамки" 7 50) ("ЧР_Текст" 7 25) ("ЧР_Размеры" 7 25)
                   ("ЧР_Оси" 1 18) ("ЧР_Таблицы" 7 25) ("ЧР_Примечания" 7 25))
    (if (not (tblsearch "LAYER" (car entry)))
      (progn
        (setq obj (cadoff:track (vla-Add (vla-get-Layers doc) (car entry))))
        (vla-put-Color obj (cadr entry))
        (vla-put-Lineweight obj (caddr entry)))))
  (if (not (tblsearch "STYLE" "ЧР_Текст"))
    (progn
      (setq obj (cadoff:track (vla-Add (vla-get-TextStyles doc) "ЧР_Текст")))
      (vla-SetFont obj "Arial" :vlax-false :vlax-false 204 34)
      (vla-put-Height obj 0.0)))
  (if (not (tblsearch "DIMSTYLE" "ЧР_Размеры"))
    (progn
      (setq obj (cadoff:track (vla-Add (vla-get-DimStyles doc) "ЧР_Размеры")))
      (vla-CopyFrom obj (vla-get-ActiveDimStyle doc))))
  (prompt (strcat "\nДобавлено слоёв и стилей " (itoa (length cadoff:created))
                  ". Существующие настройки не изменены.")))

(defun c:CSTSTANDARDS (/ mode)
  (if (member cstui:mode '("Create" "Import"))
    (setq mode cstui:mode)
    (progn
      (initget "Создать Импорт _Create Import")
      (setq mode (getkword "\nСлои и стили [Создать/Импорт] <Создать>: "))))
  (if (= mode "Import")
    (progn
      (prompt "\nВ Центре управления выберите DWG, затем перетащите слои или стили в текущий чертёж.")
      (command "_.ADCENTER"))
    (cadoff:run 'cadoff:standards nil))
  (princ))

;;; One application-specific profile entry per saved user note. Read only
;;; these slots and never evaluate their contents as AutoLISP.
(defun cadoff:slot (n) (strcat "CadStudio_Note_v1_" (itoa n)))

(defun cadoff:notes (/ items i value)
  (setq items '("Все размеры указаны в миллиметрах."
                "За отметку 0,000 принят уровень чистого пола первого этажа."
                "Размеры уточнить по месту до начала монтажа."
                "Отметки приведены в метрах."
                "См. также спецификацию оборудования и материалов.")
        i 1)
  (while (and (<= i 40) (setq value (getenv (cadoff:slot i))) (/= value ""))
    (setq items (append items (list value)) i (1+ i)))
  items)

(defun cadoff:add-note (items / value key result)
  (cond
    ((>= (length items) 45) (prompt "\nВ профиле уже 40 пользовательских примечаний.") nil)
    ((not (setq value (cadoff:input "Текст для сохранения в профиле AutoCAD" nil))) nil)
    ((member value items) (prompt "\nЭта запись уже есть в списке.") value)
    (T
     (setq key (cadoff:slot (- (length items) 4))
           result (vl-catch-all-apply 'setenv (list key value)))
     (if (or (vl-catch-all-error-p result) (/= value (getenv key)))
       (prompt "\nНе удалось сохранить примечание в профиле.")
       (prompt "\nПримечание сохранено."))
     value)))

(defun cadoff:note (doc pt scale value / obj)
  (setq obj (cadoff:track (vla-AddMText (cadoff:space doc)
              (vlax-3d-point pt) (* scale 130.0) (cadoff:literal value))))
  (vla-put-Height obj (* scale 2.5))
  (vla-put-AttachmentPoint obj 1)
  (vla-put-InsertionPoint obj (vlax-3d-point pt))
  (vla-Update obj))

(defun c:CSTNOTES (/ items mode i text value pt scale)
  (setq items (cadoff:notes))
  (initget "Вставить Добавить _Insert Add")
  (setq mode (getkword "\nПримечания [Вставить/Добавить] <Вставить>: "))
  (if (= mode "Add")
    (setq value (cadoff:add-note items))
    (progn
      (setq i 0)
      (foreach text items
        (setq i (1+ i))
        (prompt (strcat "\n" (itoa i) ". " text)))
      (if (setq i (cadoff:count "Номер примечания" 1 (length items)))
        (setq value (nth (1- i) items)))))
  (if (and value (not (vl-string-search "%<" value))
           (setq scale (cadoff:scale))
           (setq pt (getpoint "\nТочка вставки примечания или Enter без вставки: ")))
    (cadoff:run 'cadoff:note (list (trans pt 1 0) scale value)))
  (princ))

(defun c:CSTDOCS (/ org project code title sections rows pt scale)
  (prompt "\nСтадия П. Редактируемый образец титульных данных и содержания в AutoCAD.")
  (if (and (setq org (cadoff:input "Организация" "Организация"))
           (setq project (cadoff:input "Объект" "Наименование объекта"))
           (setq code (cadoff:input "Обозначение" "Шифр проекта"))
           (setq title (cadoff:input "Раздел" "Пояснительная записка"))
           (setq scale (cadoff:scale))
           (setq pt (getpoint "\nУкажите верхний левый угол образца: ")))
    (progn
      (setq sections '(("1" "Исходные данные") ("2" "Общие сведения об объекте")
                       ("3" "Основные проектные решения") ("4" "Расчёты и обоснования")
                       ("5" "Ссылочные документы") ("6" "Приложения"))
            rows (append (list (list "Организация" org) (list "Объект" project)
                         (list "Обозначение" code) (list "Раздел" title)
                         (list "Разработал" "") (list "Проверил" "") (list "Дата" "")
                         (list "№" "Содержание")) sections))
      (cadoff:run 'cadoff:table (list (trans pt 1 0) scale "Проектная документация. Стадия П"
                      '("Поле" "Титульные данные") '(45 140) (length rows) rows))))
  (princ))

(princ)
