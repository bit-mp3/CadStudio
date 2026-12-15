;;; Independent Sheet Studio calculations and block inventory. Dimensions in mm.
;;; XData CADSTUDIO_ITEM v1: position, description, designation, unit, mass per item.

(defun cadprod:doc () (vla-get-ActiveDocument (vlax-get-acad-object)))

(defun cadprod:space (/ doc)
  (setq doc (cadprod:doc))
  (if (= (getvar "CVPORT") 1) (vla-get-PaperSpace doc) (vla-get-ModelSpace doc)))

(defun cadprod:run (fn args / doc result)
  (setq doc (cadprod:doc))
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn args))
  (vla-EndUndoMark doc)
  (if (vl-catch-all-error-p result)
    (progn (prompt (strcat "\nОперация прервана. " (vl-catch-all-error-message result))) nil)
    result))

(defun cadprod:positive (label default / answer)
  (initget (if default 6 7))
  (setq answer (getreal (strcat "\n" label (if default (strcat " <" (rtos default 2 3) ">") "") ": ")))
  (if answer answer default))

(defun cadprod:count (label / answer)
  (initget 6)
  (setq answer (getint (strcat "\n" label " <1>: ")))
  (if answer answer 1))

(defun cadprod:text (pt content / size)
  (setq size (cadprod:positive "Высота текста" (getvar "TEXTSIZE")))
  (cadprod:run 'csfont:text
    (list (cadprod:space) content (vlax-3d-point (trans pt 1 0)) size)))

(defun cadprod:result (content / pt)
  (prompt (strcat "\n" content))
  (if (setq pt (getpoint "\nТочка для надписи или Enter без вставки: "))
    (cadprod:text pt content)))

(defun cadprod:kgm (diam density)
  (* 0.00000025 pi diam diam density))

(defun cadprod:length (/ pick end dist)
  (initget "Ввести Кривая _Manual Curve")
  (if (= "Curve" (getkword "\nДлина одного стержня [Ввести/Кривая] <Ввести>: "))
    (progn
      (if (setq pick (car (entsel "\nВыберите отрезок, дугу или полилинию в мм: ")))
        (progn
          (setq end (vl-catch-all-apply 'vlax-curve-getEndParam (list pick)))
          (if (numberp end)
            (setq dist (vl-catch-all-apply 'vlax-curve-getDistAtParam (list pick end))))))
      (if (and (numberp dist) (> dist 0.0)) dist
        (progn (prompt "\nКривая с положительной длиной не выбрана.") nil)))
    (cadprod:positive "Длина одного стержня, мм" nil)))

(defun c:CSTARTMASS (/ diam len qty density kgm metres)
  (vl-load-com)
  (if (setq len (cadprod:length))
    (progn
      (setq diam (cadprod:positive "Диаметр стержня, мм" 12.0)
            qty (cadprod:count "Количество стержней")
            density (cadprod:positive "Плотность, кг/м3" 7850.0)
            kgm (cadprod:kgm diam density)
            metres (* 0.001 len qty))
      (prompt (strcat "\nТеоретическая масса 1 м = " (rtos kgm 2 4) " кг."))
      (cadprod:result
        (strcat "Ø" (rtos diam 2 2) "  " (itoa qty) " шт.  Длина " (rtos metres 2 3)
                " м. Масса " (rtos (* kgm metres) 2 3) " кг"))))
  (princ))

(defun cadprod:rods (span spacing / n)
  (setq n (/ (float span) spacing))
  (+ (fix n) (if (equal n (fix n) 1e-9) 1 2)))

(defun c:CSTMESHMASS (/ x y dx dy sx sy nx ny density qty mass)
  (vl-load-com)
  (prompt "\nКрайние стержни по обоим краям. Шаг максимальный, без нахлёстов и выпусков.")
  (setq x (cadprod:positive "Длина сетки X, мм" nil)
        y (cadprod:positive "Ширина сетки Y, мм" nil)
        dx (cadprod:positive "Диаметр продольных стержней X, мм" 8.0)
        sx (cadprod:positive "Их шаг поперёк ширины Y, мм" 200.0)
        dy (cadprod:positive "Диаметр поперечных стержней Y, мм" dx)
        sy (cadprod:positive "Их шаг вдоль длины X, мм" sx)
        qty (cadprod:count "Количество сеток")
        density (cadprod:positive "Плотность, кг/м3" 7850.0)
        nx (cadprod:rods y sx)
        ny (cadprod:rods x sy)
        mass (* 0.001 (+ (* nx x (cadprod:kgm dx density)) (* ny y (cadprod:kgm dy density)))))
  (prompt (strcat "\nНа одну сетку вдоль X " (itoa nx) " шт., вдоль Y " (itoa ny)
    " шт. Теоретическая масса одной сетки " (rtos mass 2 3) " кг."))
  (cadprod:result (strcat "Сетка " (rtos x 2 2) "x" (rtos y 2 2) " мм, "
    (itoa qty) " шт. Масса " (rtos (* qty mass) 2 3) " кг"))
  (princ))

(defun cadprod:field (label default / value)
  (setq value (vl-string-trim " " (getstring T
      (strcat "\n" label (if (/= default "") (strcat " <" default ">") "") ": "))))
  (if (= value "") (setq value default))
  (while (> (strlen value) 60)
    (setq value (vl-string-trim " " (getstring T "\nУкажите не более 60 знаков: "))))
  (if (= value "-") "" value))

(defun cadprod:attr (attrs tags fallback / value)
  (while (and tags (not value))
    (setq value (cdr (assoc (car tags) attrs)) tags (cdr tags))
    (if (equal value "") (setq value nil)))
  (if value value fallback))

(defun cadprod:block-ok (name / def)
  (and name (/= name "") (not (vl-string-search "|" name)) (/= "*" (substr name 1 1))
       (setq def (tblsearch "BLOCK" name)) (= 0 (logand 28 (cdr (assoc 70 def))))))

(defun cadprod:data (ename / app codes)
  (setq app (cadr (assoc -3 (entget ename '("CADSTUDIO_ITEM"))))
        codes (cdr app))
  (if (and (= (length codes) 6) (equal (car codes) '(1070 . 1))
           (vl-every '(lambda (pair) (= (car pair) 1000)) (cdr codes)))
    (mapcar 'cdr (cdr codes))))

(defun cadprod:spec-item (block / name data attrs attr)
  (if (= (vla-get-ObjectName block) "AcDbBlockReference")
    (progn
      (setq name (if (vlax-property-available-p block 'EffectiveName)
                   (vla-get-EffectiveName block) (vla-get-Name block)))
      (if (cadprod:block-ok name)
        (progn
          (if (= (vla-get-HasAttributes block) :vlax-true)
            (foreach attr (append (vlax-invoke block 'GetAttributes)
                                  (vlax-invoke block 'GetConstantAttributes))
              (setq attrs (cons (cons (strcase (vla-get-TagString attr))
                                       (vla-get-TextString attr)) attrs))))
          (setq data (cadprod:data (vlax-vla-object->ename block)))
          (list
            (if data (nth 0 data) (cadprod:attr attrs '("POS" "POSITION" "ПОЗ" "ПОЗИЦИЯ") ""))
            (if data (nth 1 data) (cadprod:attr attrs '("NAME" "DESCRIPTION" "НАИМЕНОВАНИЕ") name))
            (if data (nth 2 data) (cadprod:attr attrs '("TYPE" "MARK" "DESIGNATION" "МАРКА" "ТИП" "ОБОЗНАЧЕНИЕ") ""))
            (cadprod:attr attrs '("CODE" "КОД") "")
            (cadprod:attr attrs '("SUPPLIER" "MANUFACTURER" "ПОСТАВЩИК" "ИЗГОТОВИТЕЛЬ") "")
            (if data (nth 3 data) (cadprod:attr attrs '("UNIT" "ЕД" "ЕД_ИЗМ") "шт."))
            (if data (nth 4 data) (cadprod:attr attrs '("MASS" "WEIGHT" "МАССА") ""))
            (cadprod:attr attrs '("NOTE" "ПРИМЕЧАНИЕ") "")))))))

(defun cadprod:write (ename data / app ed old xd)
  (setq app "CADSTUDIO_ITEM"
        ed (entget ename (list app))
        old (assoc -3 ed))
  (cond
    ((and old (not (cadprod:data ename)))
      (prompt "\nНеизвестная версия данных изделия. Изменения не внесены.") nil)
    ((vl-some '(lambda (s) (> (strlen s) 60)) data)
      (prompt "\nДанные изделия длиннее 60 знаков. Используйте команду изменения свойств.") nil)
    (T
      (if (not (tblsearch "APPID" app)) (regapp app))
      (setq xd (list -3 (append (list app '(1070 . 1)) (mapcar '(lambda (s) (cons 1000 s)) data))))
      (if (entmod (if old (subst xd old ed) (append ed (list xd))))
        (progn (entupd ename) T)
        (progn (prompt "\nНе удалось изменить данные. Проверьте блокировку слоя.") nil)))))

(defun cadprod:edit-data (item / pos title mark unit mass)
  (prompt "\nEnter оставляет значение, знак минуса очищает поле.")
  (setq pos (cadprod:field "Позиция" (nth 0 item))
        mark (cadprod:field "Обозначение" (nth 2 item))
        title (cadprod:field "Наименование" (nth 1 item))
        unit (cadprod:field "Единица измерения" (nth 5 item))
        mass (cadprod:field "Масса единицы, кг" (nth 6 item)))
  (list pos title mark unit mass))

(defun cadprod:insert (source point factor angle data / ref ok)
  (setq ref (vla-InsertBlock (cadprod:space) (vlax-3d-point point) source factor factor factor angle))
  (setq ok (vl-catch-all-apply 'cadprod:write (list (vlax-vla-object->ename ref) data)))
  (if (or (not ok) (vl-catch-all-error-p ok))
    (progn (vla-Delete ref) (prompt "\nИзделие не вставлено. Проверьте данные блока.") nil)
    ref))

(defun cadprod:pick (/ ent item)
  (if (and (setq ent (car (entsel "\nВыберите вхождение блока: ")))
           (= "INSERT" (cdr (assoc 0 (entget ent))))
           (setq item (cadprod:spec-item (vlax-ename->vla-object ent))))
    (list ent item)
    (progn (prompt "\nНужен обычный блок или изделие. Внешние ссылки не поддерживаются.") nil)))

(defun c:CSTPRODUCTINSERT (/ mode source name point factor angle data pick)
  (vl-load-com)
  (if (member cstui:mode '("Block" "File" "Edit" "Catalog"))
    (setq mode cstui:mode)
    (progn
      (initget "Блок DWG Правка Каталог _Block File Edit Catalog")
      (setq mode (getkword "\nИзделие [Блок/DWG/Правка/Каталог] <Блок>: "))))
  (cond
    ((= mode "Catalog") (cadcatalog:open))
    ((= mode "Edit")
    (if (setq pick (cadprod:pick))
      (if (cadprod:run 'cadprod:write (list (car pick) (cadprod:edit-data (cadr pick))))
        (prompt "\nСвойства изделия обновлены."))))
    (T
      (if (= mode "File")
        (if (setq source (getfiled "Вставить изделие из DWG" "" "dwg" 0))
          (progn
            (setq name (vl-filename-base source))
            (if (tblsearch "BLOCK" name)
              (progn (prompt "\nБлок с таким именем уже есть. Выберите режим Блок или другой файл.")
                     (setq source nil)))))
        (progn
          (setq name (getstring T "\nИмя блока в текущем чертеже: "))
          (if (cadprod:block-ok name) (setq source name) (prompt "\nОбычный блок не найден."))))
      (if source
        (progn
          (setq data (cadprod:edit-data (list "" name "" "" "" "шт." "" ""))
                factor (cadprod:positive "Масштаб блока" 1.0)
                angle (getangle "\nУгол поворота вокруг оси Z <0>: "))
          (if (setq point (getpoint "\nТочка вставки изделия: "))
            (cadprod:run 'cadprod:insert (list source (trans point 1 0) factor (if angle angle 0.0) data)))))))
  (princ))

(defun c:CSTPRPOSITION (/ pick item mode pos point)
  (vl-load-com)
  (if (setq pick (cadprod:pick))
    (progn
      (setq item (cadr pick) pos (car item))
      (initget "Задать Снять Подписать _Assign Clear Label")
      (setq mode (getkword (strcat "\nПозиция " pos " [Задать/Снять/Подписать] <Задать>: ")))
      (if (= mode "Label")
        (if (= pos "") (prompt "\nСначала задайте позицию изделия.")
          (if (setq point (getpoint "\nТочка независимой подписи позиции: "))
            (cadprod:text point pos)))
        (progn
          (setq pos (if (= mode "Clear") "" (cadprod:field "Номер или марка позиции" pos)))
          (if (cadprod:run 'cadprod:write
                (list (car pick) (list pos (nth 1 item) (nth 2 item) (nth 5 item) (nth 6 item))))
            (prompt (if (= pos "") "\nПозиция снята." (strcat "\nПозиция изделия " pos))))))))
  (princ))

(defun cadprod:groups (ss / index groups row hit skipped)
  (setq index 0 skipped 0)
  (repeat (sslength ss)
    (setq row (cadprod:spec-item (vlax-ename->vla-object (ssname ss index))) index (1+ index))
    (cond
      ((not row) (setq skipped (1+ skipped)))
      ((setq hit (assoc row groups)) (setq groups (subst (cons row (1+ (cdr hit))) hit groups)))
      (T (setq groups (cons (cons row 1) groups)))))
  (if (> skipped 0) (prompt (strcat "\nПропущено внешних ссылок и массивов " (itoa skipped))))
  (reverse groups))

(defun cadprod:row (group cols / item qty)
  (setq item (car group) qty (itoa (cdr group)))
  (if (= cols 6)
    (list (nth 0 item) (nth 2 item) (nth 1 item) qty (nth 6 item) (nth 7 item))
    (list (nth 0 item) (nth 1 item) (nth 2 item) (nth 3 item) (nth 4 item)
          (nth 5 item) qty (nth 6 item) (nth 7 item))))

(defun cadprod:populate (table start groups style / cols group col value)
  (setq cols (vla-get-Columns table))
  (foreach group groups
    (setq col 0)
    (foreach value (cadprod:row group cols)
      (csfont:cell table start col value style)
      (setq col (1+ col)))
    (setq start (1+ start)))
  (vla-Update table))

(defun cadprod:new-table (pt groups factor / table result)
  (setq table (vla-AddTable (cadprod:space) (vlax-3d-point pt) (+ 2 (length groups)) 9
                            (* factor 9.0) (* factor 25.0)))
  (setq result (vl-catch-all-apply 'cadprod:format-table (list table groups factor)))
  (if (vl-catch-all-error-p result)
    (progn (vla-Delete table) (prompt (vl-catch-all-error-message result)) nil)
    T))

(defun cadprod:format-table (table groups factor / col width label labels fonts)
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (vla-put-TitleSuppressed table :vlax-false)
  (vla-put-HeaderSuppressed table :vlax-false)
  (setq fonts (csfont:table table))
  (vla-SetTextHeight table 7 (* 2.5 factor))
  (setq labels '("Спецификация изделий" "Поз." "Наименование" "Обозначение" "Код"
                 "Поставщик" "Ед. изм." "Кол." "Масса ед., кг" "Примечание"))
  (if (car (atoms-family 1 '("CADLANG:HEADERS"))) (setq labels (cadlang:headers labels)))
  (csfont:cell table 0 0 (car labels) fonts)
  (setq col 0)
  (foreach label (cdr labels)
    (setq width (nth col '(16 68 42 23 40 20 15 30 40)))
    (vla-SetColumnWidth table col (* factor width))
    (csfont:cell table 1 col label fonts)
    (setq col (1+ col)))
  (cadprod:populate table 2 groups fonts)
  (vla-put-RegenerateTableSuppressed table :vlax-false)
  (vla-Update table))

(defun cadprod:append-table (table groups / start count result style)
  (setq style (csfont:table nil))
  (setq start (vla-get-Rows table) count (length groups))
  (vla-InsertRows table start (vla-GetRowHeight table (1- start)) count)
  (setq result (vl-catch-all-apply 'cadprod:populate (list table start groups style)))
  (if (vl-catch-all-error-p result)
    (progn
      (vla-DeleteRows table start count)
      (prompt "\nНовые строки отменены. Проверьте доступность таблицы.") nil)
    T))

(defun cadprod:matches (pos qty desc / groups)
  (or (and (= pos "Поз.") (= qty "Кол.") (wcmatch desc "Наименование*"))
      (and (car (atoms-family 1 '("CADLANG:LOOKUP")))
           (setq groups (vl-catch-all-apply 'cadlang:lookup
             (list '("Поз." "Кол." "Наименование" "Наименование и техническая характеристика") T)))
           (not (vl-catch-all-error-p groups))
           (vl-some '(lambda (row) (and (= pos (car row)) (= qty (cadr row)) (member desc (cddr row)))) groups))))

(defun cadprod:compatible (table / cols)
  (and (= (vla-get-ObjectName table) "AcDbTable")
       (> (vla-get-Rows table) 2)
       (member (setq cols (vla-get-Columns table)) '(6 9))
       (cadprod:matches (vla-GetText table 1 0)
                        (vla-GetText table 1 (if (= cols 6) 3 6))
                        (vla-GetText table 1 (if (= cols 6) 2 1)))))

(defun c:CSTPRTOTABLE (/ ss groups pt mode en table done)
  (vl-load-com)
  (prompt "\nВыберите изделия или блоки для спецификации.")
  (if (and (setq ss (or (ssget "_I" '((0 . "INSERT"))) (ssget '((0 . "INSERT")))))
           (setq groups (cadprod:groups ss)))
    (progn
      (initget "Новая Дополнить _New Append")
      (setq mode (getkword "\nТаблица [Новая/Дополнить] <Новая>: "))
      (if (= mode "Append")
        (if (and (setq en (car (entsel "\nВыберите таблицу спецификации на 6 или 9 столбцов: ")))
                 (cadprod:compatible (setq table (vlax-ename->vla-object en))))
          (setq done (cadprod:run 'cadprod:append-table (list table groups)))
          (prompt "\nНужна спецификация с заголовками позиции, наименования и количества."))
        (if (setq pt (getpoint "\nВерхний левый угол спецификации: "))
          (setq done (cadprod:run 'cadprod:new-table
            (list (trans pt 1 0) groups (cadprod:positive "Множитель размера таблицы" 1.0))))))
      (if done (prompt (strcat "\nДобавлено строк " (itoa (length groups)) "."))))
    (prompt "\nНет подходящих изделий."))
  (princ))

(princ)
