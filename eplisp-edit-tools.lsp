;;; Independent object and annotation tools for AutoCAD.
;;; Requires the document and coordinate helpers from eplisp-sheets.lsp.

(vl-load-com)

(defun ept:objects (selection / index entity tab layout objects)
  (setq index 0.0 tab (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model"))
  (repeat (sslength selection)
    (setq entity (ssname selection index) index (1+ index)
          layout (cdr (assoc 410 (entget entity))))
    (if (and layout (= (strcase layout) (strcase tab)))
      (setq objects (cons (vlax-ename->vla-object entity) objects))))
  (reverse objects)
)

(defun ept:unlocked (doc object / layer)
  (setq layer (eps:item (vla-get-Layers doc) (vla-get-Layer object)))
  (and layer (= (vla-get-Lock layer) :vlax-false))
)

(defun ept:each (doc selection fn args / objects object unlocked result count skipped)
  (setq objects (ept:objects selection) count 0 skipped 0)
  (vla-StartUndoMark doc)
  (foreach object objects
    (setq unlocked (vl-catch-all-apply 'ept:unlocked (list doc object))
          result (if (eq unlocked T)
                   (vl-catch-all-apply fn (cons object args))))
    (if (and result (not (vl-catch-all-error-p result)))
      (setq count (1+ count))
      (setq skipped (1+ skipped))))
  (vla-EndUndoMark doc)
  (prompt (strcat "\nОбработано объектов: " (itoa count) ". Пропущено: " (itoa skipped) "."))
  count
)

(defun ept:bbox (object / low high result)
  (setq result (vl-catch-all-apply 'vla-GetBoundingBox (list object 'low 'high)))
  (if (not (vl-catch-all-error-p result))
    (list (vlax-safearray->list low) (vlax-safearray->list high)))
)

(defun ept:mid (a b)
  (mapcar '(lambda (x y) (/ (+ x y) 2.0)) a b)
)

(defun ept:pivot (box option / low high middle)
  (setq low (car box) high (cadr box) middle (ept:mid low high))
  (cond ((= option "LowerLeft") (list (car low) (cadr low) (caddr middle)))
        ((= option "LowerRight") (list (car high) (cadr low) (caddr middle)))
        ((= option "UpperLeft") (list (car low) (cadr high) (caddr middle)))
        ((= option "UpperRight") (list (car high) (cadr high) (caddr middle)))
        ((= option "LowerMid") (list (car middle) (cadr low) (caddr middle)))
        ((= option "UpperMid") (list (car middle) (cadr high) (caddr middle)))
        ((= option "MidLeft") (list (car low) (cadr middle) (caddr middle)))
        ((= option "MidRight") (list (car high) (cadr middle) (caddr middle)))
        (T middle))
)

(defun ept:ask-pivot ()
  (initget "Центр НизЛево НизЦентр НизПраво Лево Право ВерхЛево ВерхЦентр ВерхПраво Вставка _Center LowerLeft LowerMid LowerRight MidLeft MidRight UpperLeft UpperMid UpperRight Insert")
  (getkword "\nБаза [Центр/НизЛево/НизЦентр/НизПраво/Лево/Право/ВерхЛево/ВерхЦентр/ВерхПраво/Вставка] <Центр>: ")
)

(defun ept:base (object box option)
  (if (and (= option "Insert") (vlax-property-available-p object 'InsertionPoint))
    (vlax-get object 'InsertionPoint)
    (ept:pivot box option))
)

(defun ept:ask-copy ()
  (initget "Объекты Копии _Objects Copies")
  (= "Copies" (getkword "\nЧто обработать [Объекты/Копии] <Объекты>: "))
)

(defun ept:transform (object method value option copy / box target point outcome)
  (if (setq box (ept:bbox object))
    (progn
      (setq point (vlax-3d-point (ept:base object box option))
            target (if copy (vla-Copy object) object)
            outcome (vl-catch-all-apply method (list target point value)))
      (if (vl-catch-all-error-p outcome)
        (progn (if copy (vl-catch-all-apply 'vla-Delete (list target))) nil)
        T)))
)

(defun c:EPMULTIROTATE (/ selected angle pivot copy)
  (prompt "\nВыберите объекты для поворота: ")
  (if (and (setq selected (ssget)) (setq angle (getreal "\nУгол поворота в градусах: ")))
    (progn
      (setq pivot (ept:ask-pivot) copy (ept:ask-copy))
      (ept:each (eps:doc) selected 'ept:transform (list 'vla-Rotate (* pi (/ angle 180.0)) pivot copy))))
  (princ)
)

(defun c:EPMULTISCALE (/ selected factor pivot copy)
  (prompt "\nВыберите объекты для масштабирования: ")
  (if (setq selected (ssget))
    (progn
      (initget 6)
      (if (setq factor (getreal "\nКоэффициент масштаба: "))
        (progn
          (setq pivot (ept:ask-pivot) copy (ept:ask-copy))
          (ept:each (eps:doc) selected 'ept:transform (list 'vla-ScaleEntity factor pivot copy))))))
  (princ)
)

(defun ept:mirror (object axis option replace / box center second clone outcome)
  (if (setq box (ept:bbox object))
    (progn
      (setq center (ept:base object box option)
            second (mapcar '+ center (if (= axis "Horizontal") '(1.0 0.0 0.0) '(0.0 1.0 0.0)))
            clone (vla-Mirror object (vlax-3d-point center) (vlax-3d-point second)))
      (if replace
        (progn
          (setq outcome (vl-catch-all-apply 'vla-Delete (list object)))
          (if (vl-catch-all-error-p outcome)
            (progn (vl-catch-all-apply 'vla-Delete (list clone)) (setq clone nil)))))
      clone))
)

(defun c:EPMULTIMIRROR (/ selected axis option operation)
  (prompt "\nВыберите объекты для отражения: ")
  (if (setq selected (ssget))
    (progn
      (initget "Вертикальная Горизонтальная _Vertical Horizontal")
      (setq axis (getkword "\nОсь отражения [Вертикальная/Горизонтальная] <Вертикальная>: ")
            option (ept:ask-pivot))
      (initget "Копии Заменить _Copies Replace")
      (setq operation (getkword "\nРезультат [Копии/Заменить] <Копии>: "))
      (ept:each (eps:doc) selected 'ept:mirror (list axis option (= operation "Replace")))))
  (princ)
)

(defun ept:z-point (object / result box)
  (cond
    ((vlax-property-available-p object 'InsertionPoint) (vlax-get object 'InsertionPoint))
    ((vlax-property-available-p object 'Center) (vlax-get object 'Center))
    ((vlax-property-available-p object 'StartPoint) (vlax-get object 'StartPoint))
    ((vlax-property-available-p object 'Position) (vlax-get object 'Position))
    ((and (setq result (vl-catch-all-apply 'vlax-curve-getStartPoint (list object)))
          (not (vl-catch-all-error-p result))) result)
    ((setq box (ept:bbox object)) (car box)))
)

(defun ept:raise (object z base / point box)
  (setq box (ept:bbox object)
        point (cond ((= base "Anchor") (ept:z-point object))
                    ((and box (= base "Top")) (cadr box))
                    ((and box (= base "Middle")) (ept:mid (car box) (cadr box)))
                    (box (car box))))
  (if point
    (progn
      (vla-Move object (vlax-3d-point 0.0 0.0 0.0)
        (vlax-3d-point 0.0 0.0 (- z (caddr point))))
      T))
)

(defun c:EPSETZ (/ selected value base)
  (prompt "\nВыберите объекты для переноса по оси Z: ")
  (if (and (setq selected (ssget)) (setq value (getreal "\nЦелевая отметка Z в единицах чертежа: ")))
    (progn
      (initget "Низ Середина Верх Опора _Bottom Middle Top Anchor")
      (setq base (getkword "\nПо какой точке [Низ/Середина/Верх/Опора] <Низ>: "))
      (ept:each (eps:doc) selected 'ept:raise (list value base))))
  (princ)
)

(defun ept:closed (object / value)
  (if (vlax-property-available-p object 'Closed)
    (= (vla-get-Closed object) :vlax-true)
    (member (vla-get-ObjectName object) '("AcDbCircle" "AcDbHatch" "AcDbRegion")))
)

(defun ept:areas (selected closed / object result label entry groups total count)
  (setq total 0.0 count 0)
  (foreach object (ept:objects selected)
    (setq result (if (or (not closed) (ept:closed object))
                   (vl-catch-all-apply 'vla-get-Area (list object))))
    (if (numberp result)
      (progn
        (setq total (+ total result) count (1+ count) label (vla-get-ObjectName object))
        (if (setq entry (assoc label groups))
          (setq groups (subst (list label (1+ (cadr entry)) (+ result (caddr entry))) entry groups))
          (setq groups (cons (list label 1 result) groups))))))
  (list count total (reverse groups))
)

(defun ept:area-label (kind)
  (cond ((= kind "AcDbCircle") "Окружности")
        ((= kind "AcDbArc") "Дуги")
        ((= kind "AcDbEllipse") "Эллипсы")
        ((= kind "AcDbHatch") "Штриховки")
        ((= kind "AcDbRegion") "Области")
        ((= kind "AcDbSpline") "Сплайны")
        (T "Полилинии"))
)

(defun ept:area-number (value unit)
  (if unit
    (strcat (vl-string-translate "." "," (rtos (* value unit unit) 2 6)) " м²")
    (strcat (vl-string-translate "." "," (rtos value 2 6)) " ед.²"))
)

(defun c:EPTOTALAREA (/ selected result item mm unit closed scale multiplier adjustment)
  (prompt "\nВыберите контуры, окружности, эллипсы, области или штриховки: ")
  (if (setq selected (ssget '((0 . "LWPOLYLINE,POLYLINE,CIRCLE,ELLIPSE,ARC,HATCH,REGION,SPLINE"))))
    (progn
      (initget "Все Замкнутые _All Closed")
      (setq closed (= "Closed" (getkword "\nКонтуры [Все/Замкнутые] <Все>: ")))
      (initget 6)
      (setq scale (getreal "\nЗнаменатель масштаба результата 1:N <1>: "))
      (initget 6)
      (setq multiplier (getreal "\nМножитель площади <1>: ")
            adjustment (/ (if multiplier multiplier 1.0) (expt (if scale scale 1.0) 2))
            result (ept:areas selected closed)
            mm (if (/= (getvar "INSUNITS") 0) (eps:unit-mm (getvar "INSUNITS")))
            unit (if mm (/ mm 1000.0)))
      (foreach item (caddr result)
        (prompt (strcat "\n" (ept:area-label (car item)) " (" (itoa (cadr item)) ") "
                       (ept:area-number (* adjustment (caddr item)) unit))))
      (prompt (strcat "\nСуммарная площадь: " (ept:area-number (* adjustment (cadr result)) unit)
                      ". Объектов: " (itoa (car result))
                      ". Пропущено: " (itoa (- (sslength selected) (car result))) "."))))
  (princ)
)

(defun ept:overlap (a b)
  (and a b
       (vl-every '(lambda (lo hi) (<= lo (+ hi 1e-8))) (car a) (cadr b))
       (vl-every '(lambda (lo hi) (<= lo (+ hi 1e-8))) (car b) (cadr a)))
)

(defun ept:intersects (source target / value)
  (setq value (vl-catch-all-apply 'vlax-invoke (list source 'IntersectWith target 0)))
  (and (not (vl-catch-all-error-p value)) value
       (cond ((listp value) value)
             ((= (type value) 'VARIANT)
              (if (= (logand (vlax-variant-type value) 8192) 8192)
                (vlax-safearray->list (vlax-variant-value value))))))
)

(defun ept:intersected (sources candidates / object key refs box selected test)
  (setq selected (ssadd))
  (foreach object (ept:objects sources)
    (setq refs (cons (list (vla-get-Handle object) object (ept:bbox object)) refs)))
  (foreach object (ept:objects candidates)
    (setq key (vla-get-Handle object))
    (if (not (assoc key refs))
      (progn
        (setq box (ept:bbox object) test refs)
        (while (and test
                    (not (and (ept:overlap box (nth 2 (car test)))
                              (ept:intersects (cadar test) object))))
          (setq test (cdr test)))
        (if test (ssadd (vlax-vla-object->ename object) selected)))))
  selected
)

(defun c:EPSELECTCROSS (/ source mode candidates result tab)
  (prompt "\nВыберите исходные линии или кривые: ")
  (if (setq source (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE,ARC,CIRCLE,ELLIPSE,SPLINE"))))
    (progn
      (initget "Все Набор _All Set")
      (setq mode (getkword "\nИскать среди [Все/Набор] <Все>: ")
            tab (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model"))
      (if (= mode "Set")
        (progn (prompt "\nВыберите кандидатов: ") (setq candidates (ssget (list (cons 410 tab)))))
        (setq candidates (ssget "_X" (list (cons 410 tab)))))
      (if candidates
        (progn
          (setq result (ept:intersected source candidates))
          (sssetfirst nil (if (> (sslength result) 0) result))
          (prompt (strcat "\nПересекаемых объектов: " (itoa (sslength result)) "."))))))
  (princ)
)

(defun ept:distances (line / token value sum result bad reset stop)
  (setq line (strcat (vl-string-translate "\t," " ." line) " ") sum 0.0)
  (while (and (not bad) (setq stop (vl-string-search " " line)))
    (setq token (substr line 1 stop) line (substr line (+ stop 2)))
    (if (/= token "")
      (progn
        (setq reset (= (substr token 1 1) "="))
        (if reset (setq token (substr token 2)))
        (setq value (distof token 2))
        (if (numberp value)
          (if reset
            (setq result (cons value result))
            (setq sum (+ sum value) result (cons sum result)))
          (setq bad T)))))
  (if (not bad) (reverse (vl-remove-if '(lambda (n) (equal n 0.0 1e-10)) result)))
)

(defun ept:offset-result (object value / result)
  (setq result (vl-catch-all-apply 'vlax-invoke (list object 'Offset value)))
  (if (and result (not (vl-catch-all-error-p result))) result)
)

(defun ept:multioffset (object distances / dist results)
  (if (vlax-method-applicable-p object 'Offset)
    (foreach dist distances
      (setq results (append (ept:offset-result object dist) results))))
  results
)

(defun c:EPMULTIOFFSET (/ selected input distances)
  (prompt "\nВыберите линии, полилинии или кривые для смещения: ")
  (if (setq selected (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE,ARC,CIRCLE,ELLIPSE,SPLINE"))))
    (progn
      (setq input (getstring T "\nСмещения со знаком через пробел (например, 20 -5 =25): ")
            distances (ept:distances input))
      (if distances
        (ept:each (eps:doc) selected 'ept:multioffset (list distances))
        (if (/= input "") (prompt "\nИз списка не получились ненулевые смещения.")))))
  (princ)
)

(defun ept:override (object / value)
  (and (vlax-property-available-p object 'TextOverride)
       (setq value (vla-get-TextOverride object))
       (/= value "") (not (vl-string-search "<>" value)))
)

(defun ept:reset-dim (object)
  (if (ept:override object) (progn (vla-put-TextOverride object "") T))
)

(defun ept:color-dim (object color)
  (if (ept:override object) (progn (vla-put-Color object color) T))
)

(defun ept:delete-dim (object)
  (if (ept:override object) (progn (vla-Delete object) T))
)

(defun c:EPDIMOVERRIDES (/ selected mode matching dim color confirm)
  (initget "Найти Цвет Сбросить Удалить _Find Color Reset Delete")
  (setq mode (getkword "\nРучные значения размеров [Найти/Цвет/Сбросить/Удалить] <Найти>: "))
  (if (member mode '("Color" "Reset" "Delete"))
    (progn
      (prompt "\nВыберите размеры для обработки: ")
      (if (setq selected (ssget '((0 . "DIMENSION"))))
        (cond
          ((= mode "Reset") (ept:each (eps:doc) selected 'ept:reset-dim nil))
          ((= mode "Color")
           (initget 6)
           (setq color (getint "\nИндекс цвета от 1 до 255 <1>: "))
           (if (not color) (setq color 1))
           (if (<= color 255)
             (ept:each (eps:doc) selected 'ept:color-dim (list color))
             (prompt "\nИндекс цвета должен быть от 1 до 255.")))
          (T
           (initget "Да Нет _Yes No")
           (setq confirm (getkword "\nУдалить выбранные размеры с ручным значением? [Да/Нет] <Нет>: "))
           (if (= confirm "Yes") (ept:each (eps:doc) selected 'ept:delete-dim nil))))))
    (progn
      (setq matching (ssadd)
            selected (ssget "_X" (list '(0 . "DIMENSION")
              (cons 410 (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model")))))
      (if selected
        (foreach dim (ept:objects selected)
          (if (ept:override dim) (ssadd (vlax-vla-object->ename dim) matching))))
      (sssetfirst nil (if (> (sslength matching) 0) matching))
      (prompt (strcat "\nРазмеров с подменённым значением: " (itoa (sslength matching)) "."))))
  (princ)
)

(defun ept:attributes-rotate (object angle tag / attribute changed)
  (if (= (vla-get-HasAttributes object) :vlax-true)
    (foreach attribute (vlax-invoke object 'GetAttributes)
      (if (or (= tag "") (= tag (strcase (vla-get-TagString attribute))))
        (progn
          (vla-put-Rotation attribute angle)
          (setq changed T)))))
  (if changed (vla-Update object))
  changed
)

(defun c:EPATTRROTATE (/ selected angle tag)
  (prompt "\nВыберите блоки с атрибутами: ")
  (if (and (setq selected (ssget '((0 . "INSERT"))))
           (setq angle (getreal "\nНовый угол атрибутов в градусах: ")))
    (progn
      (setq tag (strcase (vl-string-trim " " (getstring T "\nТег атрибута (Enter: все теги): "))))
      (ept:each (eps:doc) selected 'ept:attributes-rotate (list (* pi (/ angle 180.0)) tag))))
  (princ)
)

(defun ept:text-property (object)
  (cond
    ((vlax-property-available-p object 'TextOverride T) 'TextOverride)
    ((and (vlax-property-available-p object 'TextString T)
          (or (/= (vla-get-ObjectName object) "AcDbMLeader")
              (= (vla-get-ContentType object) 2))) 'TextString))
)

(defun ept:append-text (object prefix suffix / property old)
  (if (setq property (ept:text-property object))
    (progn
      (setq old (vlax-get object property))
      (if (and (= property 'TextOverride) (= old "")) (setq old "<>"))
      (vlax-put object property (strcat prefix old suffix))
      T))
)

(defun c:EPADDTEXT (/ selected prefix suffix)
  (prompt "\nВыберите текст, размеры или мультивыноски: ")
  (if (setq selected (ssget '((0 . "TEXT,MTEXT,DIMENSION,MULTILEADER"))))
    (progn
      (setq prefix (getstring T "\nПрефикс (Enter: пусто): ")
            suffix (getstring T "\nСуффикс (Enter: пусто): "))
      (if (or (/= prefix "") (/= suffix ""))
        (ept:each (eps:doc) selected 'ept:append-text (list prefix suffix)))))
  (princ)
)

(defun ept:move-center (object target)
  (vla-put-Alignment object 10)
  (vla-put-TextAlignmentPoint object (vlax-3d-point target))
  T
)

(defun ept:new-center-text (doc point text / object)
  (setq object (csfont:text (esp:space doc) text (vlax-3d-point point) (getvar "TEXTSIZE")))
  (ept:move-center object point)
  object
)

(defun c:EPCENTERTEXT (/ doc mode first second target selected text)
  (setq doc (eps:doc))
  (initget "Создать Переместить _New Move")
  (setq mode (getkword "\nТекст по центру [Создать/Переместить] <Создать>: "))
  (if (and (setq first (getpoint "\nПервая опорная точка: "))
           (setq second (getpoint first "\nВторая опорная точка: ")))
    (progn
      (setq target (ept:mid (trans first 1 0) (trans second 1 0)))
      (if (= mode "Move")
        (progn
          (prompt "\nВыберите однострочный текст: ")
          (if (setq selected (ssget "_:S" '((0 . "TEXT"))))
            (if (= (sslength selected) 1)
              (ept:each doc selected 'ept:move-center (list target))
              (prompt "\nВыберите одну надпись."))))
        (if (/= (setq text (getstring T "\nНовый текст: ")) "")
          (eps:run doc 'ept:new-center-text (list doc target text))))))
  (princ)
)

(princ)
