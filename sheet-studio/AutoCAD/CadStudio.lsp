;;; Independent sheet tools for AutoCAD on Windows.
;;; Paper dimensions and placement are in millimetres.

(vl-load-com)

(defun cadstudio-eps:doc ()
  (vla-get-ActiveDocument (vlax-get-acad-object))
)

(defun cadstudio-eps:size (format)
  (assoc format '(("A0" 1189 841) ("A1" 841 594) ("A2" 594 420)
                  ("A3" 420 297) ("A4" 210 297)))
)

(defun cadstudio-eps:format (default / choice)
  (initget "A0 A1 A2 A3 A4")
  (setq choice (getkword (strcat "\nФормат листа [A0/A1/A2/A3/A4] <" default ">: ")))
  (if choice choice default)
)

(defun cadstudio-eps:xyz (x y)
  (vlax-3d-point x y 0.0)
)

(defun cadstudio-eps:xy (x y)
  (vlax-make-variant
    (vlax-safearray-fill (vlax-make-safearray vlax-vbDouble '(0 . 1)) (list x y)))
)

(defun cadstudio-eps:line (block x y coords weight / line)
  (setq line (vla-AddLine block
    (cadstudio-eps:xyz (+ x (car coords)) (+ y (cadr coords)))
    (cadstudio-eps:xyz (+ x (caddr coords)) (+ y (cadddr coords)))))
  (vla-put-Lineweight line weight)
  line
)

(defun cadstudio-eps:item (collection name / value)
  (setq value (vl-catch-all-apply 'vla-Item (list collection name)))
  (if (not (vl-catch-all-error-p value)) value)
)

;;; Module-only text styles. Never change TEXTSTYLE, DIMSTYLE or an existing
;;; user's STYLE. These fonts are preferences, not certificates of compliance.
(defun csfont:spec (kind)
  (cond
    ((= kind "iso") '("CS_ISO_ISOCPEUR" "isocpeur.ttf" "ISOCPEUR" 34))
    ((= kind "us")  '("CS_US_ROMANS" "romans__.ttf" "RomanS" 34))
    ((= kind "cn")  '("CS_CN_FANGSONG" "simfang.ttf" "FangSong" 34338))
    ((= kind "simhei") '("CS_CN_SIMHEI" "simhei.ttf" "SimHei" 34338))
    ((= kind "in") '("CS_NIRMALA_UI" "Nirmala.ttc" "Nirmala UI" 290))
    ((= kind "in-ttf") '("CS_NIRMALA_UI" "Nirmala.ttf" "Nirmala UI" 290))
    ((= kind "arial") '("CS_ARIAL" "arial.ttf" "Arial" 34))
    (T '("CS_GOST_2304_A" "GOST2304A.ttf" "GOST 2.304 type A" 52258))))

(defun csfont:path (file)
  (strcase (vl-string-translate "\\" "/" file)))

(defun csfont:compatible (id path spec / data file ext flags face)
  (setq data (entget id '("ACAD")) file (cdr (assoc 3 data))
        ext (cdr (cadr (assoc -3 data))) flags (cdr (assoc 1071 ext))
        face (cdr (assoc 1000 ext)))
  ;; After SAVEAS group 3 can be empty, with the family retained in ACAD.
  (and (or (not file) (= file "") (= (strcase file) (strcase (cadr spec)))
           (= (csfont:path file) (csfont:path path)))
       (if (and face (/= face "")) (= (strcase face) (strcase (caddr spec)))
         (and file (/= file "")))
       (or (not (assoc 4 data)) (= (cdr (assoc 4 data)) ""))
       (or (not flags) (zerop (logand flags 50331648)))
       (zerop (logand (cdr (assoc 70 data)) 21))
       (zerop (cdr (assoc 71 data)))
       (equal (cdr (assoc 40 data)) 0.0 1e-8)
       (equal (cdr (assoc 41 data)) 1.0 1e-8)
       (equal (cdr (assoc 50 data)) 0.0 1e-8)))

(defun csfont:registered (hive spec system user / key family file value)
  ;; Registry names of TTC collections may list several families.
  (setq key (strcat hive "\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Fonts")
        family (caddr spec) file (cadr spec)
        value (vl-registry-read key (strcat family " (TrueType)")))
  (if (and (not value) (= family "Nirmala UI"))
    (setq value (vl-some '(lambda (label)
      (if (vl-string-search "NIRMALA UI" (strcase label)) (vl-registry-read key label)))
      (vl-registry-descendents key T))))
  (if (= (type value) 'STR)
    (cond
      ((and system (or (= (strcase value) (strcase file))
                       (= (csfont:path value) (csfont:path system)))) system)
      ((and user (= (csfont:path value) (csfont:path user))) user))))

(defun csfont:installed (spec / root system user path)
  ;; AutoCAD can substitute simplex.shx for a file copied without registration.
  (if (setq root (getenv "windir"))
    (setq system (findfile (strcat root "/Fonts/" (cadr spec)))))
  (if (setq root (getenv "LOCALAPPDATA"))
    (setq user (findfile (strcat root "/Microsoft/Windows/Fonts/" (cadr spec)))))
  (if (or system user)
    (vl-some '(lambda (hive)
      (setq path (vl-catch-all-apply 'csfont:registered (list hive spec system user)))
      (if (not (vl-catch-all-error-p path)) path))
      '("HKEY_CURRENT_USER" "HKEY_LOCAL_MACHINE"))))

(defun csfont:ensure (kind / spec path base name id n)
  (setq spec (csfont:spec kind))
  (if (setq path (csfont:installed spec))
    (progn
      (setq base (car spec) name base n 0)
      (while (and (setq id (tblobjname "STYLE" name)) (not (csfont:compatible id path spec)))
        (setq n (1+ n) name (strcat base "_" (itoa n))))
      (if (or id
              (entmake (list '(0 . "STYLE") '(100 . "AcDbSymbolTableRecord")
                         '(100 . "AcDbTextStyleTableRecord") (cons 2 name) '(70 . 0)
                         '(40 . 0.0) '(41 . 1.0) '(50 . 0.0) '(71 . 0) '(42 . 2.5)
                         (cons 3 (cadr spec)) '(4 . "")
                         (list -3 (list "ACAD" (cons 1000 (caddr spec)) (cons 1071 (cadddr spec)))))))
        name (getvar "TEXTSTYLE")))
    (cond
      ((= kind "cn") (csfont:ensure "simhei"))
      ((= kind "in") (csfont:ensure "in-ttf"))
      ((member kind '("ru" "iso" "us")) (csfont:ensure "arial"))
      (T (getvar "TEXTSTYLE")))))

;;; Standalone EPLISP and the older ANSI engine have no UTF-8 preferences.
(defun csfont:settings (/ prefs)
  (if (and (car (atoms-family 1 '("CADLANG:FONT-SETTINGS")))
           (setq prefs (vl-catch-all-apply 'cadlang:font-settings nil))
           (not (vl-catch-all-error-p prefs)))
    prefs '("ru" "ru")))

(defun csfont:script (code)
  (cond
    ((<= 1024 code 1327) "ru")
    ((or (<= 13312 code 40959) (<= 63744 code 64255)) "cn")
    ((<= 2304 code 2559) "in")
    ((or (<= 1536 code 1791) (<= 1872 code 1919) (<= 2208 code 2303)
         (<= 64336 code 65023) (<= 65136 code 65279)) "arial")))

(defun csfont:choice (s prefs / points script profile lang)
  (setq profile (car prefs) lang (cadr prefs)
        points (if s (vl-string->list s)) script (vl-some 'csfont:script points))
  (cond
    (script)
    ((= lang "zh") "cn")
    ((member lang '("hi" "bn")) "in")
    ((member lang '("ar" "ur")) "arial")
    ((= profile "cn") "cn")
    ((member profile '("iso" "br")) "iso")
    ((= profile "us")
      (if (vl-every '(lambda (c) (< c 128)) points) "us" "arial"))
    (T "ru")))

(defun csfont:style () (csfont:ensure (csfont:choice "" (csfont:settings))))

(defun csfont:for-text (s style / prefs kind)
  (setq prefs (csfont:settings) kind (csfont:choice s prefs))
  (if (and style (= kind (csfont:choice "" prefs))) style (csfont:ensure kind)))

(defun csfont:text (space value pt size / obj)
  (setq obj (vla-AddText space value pt size))
  (vla-put-StyleName obj (csfont:for-text value nil))
  obj)

;;; Read preferences once per table. Paint all new row types, including
;;; blank cells. For existing tables only the newly appended cells change.
(defun csfont:table (table / prefs kind style)
  (setq prefs (csfont:settings) kind (csfont:choice "" prefs) style (csfont:ensure kind))
  (if table (vla-SetTextStyle table 7 style))
  (list prefs kind style (not table)))

(defun csfont:cell (table row col value state / kind)
  (vla-SetText table row col value)
  (setq kind (csfont:choice value (car state)))
  (cond
    ((/= kind (cadr state)) (vla-SetCellTextStyle table row col (csfont:ensure kind)))
    ((cadddr state) (vla-SetCellTextStyle table row col (caddr state)))))

(defun cadstudio-eps:style (doc) (csfont:style))

(defun cadstudio-eps:label (block style title x y width height rotation / obj)
  (setq obj (vla-AddMText block (cadstudio-eps:xyz x y) width title))
  (vla-put-StyleName obj style)
  (vla-put-AttachmentPoint obj 5)
  (vla-put-Height obj height)
  (vla-put-Rotation obj rotation)
  (vla-put-InsertionPoint obj (cadstudio-eps:xyz x y))
  obj
)

(defun cadstudio-eps:field (block style tag prompt x y width height / obj point)
  (setq point (cadstudio-eps:xyz x y)
        obj (vla-AddAttribute block height (if width 32 0) prompt point tag ""))
  (vla-put-StyleName obj style)
  (vla-put-Alignment obj 10)
  (vla-put-TextAlignmentPoint obj point)
  (if width
    (progn
      (vla-put-MTextBoundaryWidth obj width)
      (vla-UpdateMTextAttribute obj)))
  obj
)

(defun cadstudio-eps:block-name (format)
  (strcat "EPSHEET_3_" format)
)

(defun cadstudio-eps:draw-frame (block style format width height / x y segment item left row)
  (foreach segment (list (list 20 5 (- width 5) 5)
                         (list (- width 5) 5 (- width 5) (- height 5))
                         (list (- width 5) (- height 5) 20 (- height 5))
                         (list 20 (- height 5) 20 5))
    (cadstudio-eps:line block 0 0 segment 35))
  (setq x (- width 190) y 5)
  (foreach segment '((0 0 0 55) (0 55 185 55) (65 0 65 55)
                     (135 0 135 30) (0 20 185 20) (65 35 185 35)
                     (65 45 185 45) (135 30 185 30) (150 20 150 35)
                     (165 20 165 35) (10 30 10 55) (30 30 30 55)
                     (20 0 20 55) (40 0 40 55) (55 0 55 55))
    (cadstudio-eps:line block x y segment 25))
  (foreach row '(5 10 15 25 30 35 40 45 50)
    (cadstudio-eps:line block x y (list 0 row 65 row) 18))
  (foreach item '(("Изм." 5 9) ("Кол. уч." 15 9.5) ("Лист" 25 9)
                  ("№ док." 35 9) ("Подп." 47.5 14) ("Дата" 60 9))
    (cadstudio-eps:label block style (car item) (+ x (cadr item)) (+ y 32.5)
               (caddr item) 2.0 0.0))
  (foreach item '(("Стадия" 142.5 14) ("Лист" 157.5 14) ("Листов" 175 19))
    (cadstudio-eps:label block style (car item) (+ x (cadr item)) (+ y 32.5)
               (caddr item) 2.4 0.0))
  (foreach item '(("CODE" "Обозначение документа" 125 50 118 3.2)
                  ("OBJECT" "Объект строительства" 125 40 117 2.5)
                  ("SECTION" "Раздел или комплект" 100 27.5 68 2.5)
                  ("TITLE" "Наименование листа" 100 10 68 2.5)
                  ("ORG" "Организация" 160 10 48 2.3)
                  ("STAGE" "Стадия" 142.5 25 nil 2.7)
                  ("NUMBER" "Лист" 157.5 25 nil 2.7)
                  ("TOTAL" "Листов" 175 25 nil 2.7))
    (cadstudio-eps:field block style (car item) (cadr item) (+ x (nth 2 item))
               (+ y (nth 3 item)) (nth 4 item) (nth 5 item)))
  (setq row 27.5)
  (foreach left '(("1" "Разраб.") ("2" "Пров.") ("3" "") ("4" "")
                  ("5" "Н. контр.") ("6" "ГИП"))
    (if (/= (cadr left) "")
      (cadstudio-eps:label block style (cadr left) (+ x 10) (+ y row) 19.0 2.1 0.0)
      (cadstudio-eps:field block style (strcat "ROLE" (car left)) "Должность"
                 (+ x 10) (+ y row) nil 2.1))
    (cadstudio-eps:field block style (strcat "PERSON" (car left)) "Фамилия"
               (+ x 30) (+ y row) nil 2.1)
    (cadstudio-eps:field block style (strcat "DATE" (car left)) "Дата"
               (+ x 60) (+ y row) nil 2.1)
    (setq row (- row 5)))
  (foreach segment '((8 5 8 90) (8 90 20 90) (13 5 13 90) (8 5 20 5)
                     (8 30 20 30) (8 65 20 65))
    (cadstudio-eps:line block 0 0 segment 18))
  (foreach item '(("Инв. № подл." 17.5 24) ("Подп. и дата" 47.5 33)
                  ("Взам. инв. №" 77.5 24))
    (cadstudio-eps:label block style (car item) 10.5 (cadr item) (caddr item) 2.0 (/ pi 2)))
  (cadstudio-eps:label block style (strcat "Формат " format) (- width 22) 2.5 30 2.0 0.0)
)

;;; Existing references may still use the old Arial definition. Do not edit
;;; that shared definition when inserting another sheet in the same DWG.
(defun cadstudio-eps:matching-block (block style / entity ok count)
  (setq ok T count 0)
  (vlax-for entity block
    (if (member (vla-get-ObjectName entity) '("AcDbMText" "AcDbText" "AcDbAttributeDefinition"))
      (setq count (1+ count)
            ok (and ok (= (strcase (vla-get-StyleName entity)) (strcase style))))))
  (and ok (= count 39)))

(defun cadstudio-eps:definition (doc format / blocks definition size style base name n)
  (setq blocks (vla-get-Blocks doc) style (csfont:ensure "ru")
        base (cadstudio-eps:block-name format) name base n 0)
  (while (and (setq definition (cadstudio-eps:item blocks name))
              (not (cadstudio-eps:matching-block definition style)))
    (setq n (1+ n) name (strcat base "_CSG_" (itoa n))))
  (if (not definition)
    (progn
      (setq size (cadstudio-eps:size format)
            definition (vla-Add blocks (cadstudio-eps:xyz 0 0) name))
      (cadstudio-eps:draw-frame definition style format (cadr size) (caddr size))))
  definition
)

(defun cadstudio-eps:frame-name (name)
  (or (wcmatch name "EPSHEET_3_A[0-4]")
      (and (wcmatch name "EPSHEET_3_A[0-4]_CSG_#*")
           (not (wcmatch (substr name 18) "*[~0-9]*")))))

(defun cadstudio-eps:reference (layout / entity name found)
  (vlax-for entity (vla-get-Block layout)
    (if (and (= (vla-get-ObjectName entity) "AcDbBlockReference")
             (setq name (vla-get-Name entity))
             (cadstudio-eps:frame-name name))
      (setq found entity)))
  found
)

(defun cadstudio-eps:attributes (reference / attr pairs)
  (foreach attr (vlax-invoke reference 'GetAttributes)
    (setq pairs (cons (cons (vla-get-TagString attr) attr) pairs)))
  pairs
)

(defun cadstudio-eps:get-values (reference)
  (mapcar '(lambda (pair) (cons (car pair) (vla-get-TextString (cdr pair))))
          (cadstudio-eps:attributes reference))
)

(defun cadstudio-eps:set-values (reference values) (cadstudio-eps:write-values reference values nil))

(defun cadstudio-eps:write-values (reference values fresh / pair attr pairs-list prefs)
  (if fresh (setq prefs (csfont:settings)))
  (setq pairs-list (cadstudio-eps:attributes reference))
  (foreach pair values
    (if (setq attr (cdr (assoc (car pair) pairs-list)))
      (progn
        (if fresh
          (vla-put-StyleName attr (csfont:ensure (csfont:choice (cdr pair) prefs))))
        (vla-put-TextString attr (cdr pair))
        (if (= (vla-get-MTextAttribute attr) :vlax-true)
          (vla-UpdateMTextAttribute attr)))))
  (vla-Update reference)
)

(defun cadstudio-eps:insert (doc layout format values / definition reference)
  (setq definition (cadstudio-eps:definition doc format)
        reference (vla-InsertBlock (vla-get-Block layout) (cadstudio-eps:xyz 0 0)
                                   (vla-get-Name definition) 1.0 1.0 1.0 0.0))
  (if values (cadstudio-eps:write-values reference values T))
  reference
)

(defun cadstudio-eps:variant-list (value)
  (vlax-safearray->list (vlax-variant-value value))
)

(defun cadstudio-eps:setup (layout format / size media name candidate prefix wide-first)
  (setq size (cadstudio-eps:size format)
        prefix (strcat "ISO_FULL_BLEED_" format "_(")
        wide-first (strcat prefix (itoa (cadr size)) ".*"))
  (vla-put-ConfigName layout "DWG To PDF.pc3")
  (vla-RefreshPlotDeviceInfo layout)
  (foreach name (cadstudio-eps:variant-list (vla-GetCanonicalMediaNames layout))
    (cond
      ((wcmatch (strcase name) wide-first) (setq media name))
      ((wcmatch (strcase name) (strcat prefix "*")) (setq candidate name))))
  (if (not media) (setq media candidate))
  (if media
    (progn
      (vla-put-CanonicalMediaName layout media)
      (vla-put-PaperUnits layout 1)
      (vla-put-PlotRotation layout (if (wcmatch (strcase media) wide-first) 0 1))
      (vla-SetWindowToPlot layout (cadstudio-eps:xy 0.0 0.0) (cadstudio-eps:xy (cadr size) (caddr size)))
      (vla-put-PlotType layout 4)
      (vla-put-CenterPlot layout :vlax-true)
      (vla-put-UseStandardScale layout :vlax-false)
      (vla-SetCustomScale layout 1.0 1.0)
      (vla-put-PlotWithLineweights layout :vlax-true)
      T)
    (progn (prompt (strcat "\nВ настройках DWG To PDF нет бумаги " format ".")) nil))
)

(defun cadstudio-eps:layout (doc / layout)
  (setq layout (vla-get-ActiveLayout doc))
  (if (= (vla-get-ModelType layout) :vlax-false)
    (progn (vla-put-MSpace doc :vlax-false) layout)
    (progn (prompt "\nПерейдите на вкладку листа внизу окна.") nil))
)

(defun cadstudio-eps:paper-format (layout / code name item)
  (setq name (strcase (vla-get-CanonicalMediaName layout)))
  (foreach item '("A0" "A1" "A2" "A3" "A4")
    (if (wcmatch name (strcat "*" item "[_ (]*,*" item)) (setq code item)))
  (if code code "A1")
)

(defun cadstudio-eps:run (doc fn args / answer)
  (vla-StartUndoMark doc)
  (setq answer (vl-catch-all-apply fn args))
  (vla-EndUndoMark doc)
  (if (vl-catch-all-error-p answer)
    (progn (prompt (strcat "\nОшибка оформления листа: " (vl-catch-all-error-message answer))) nil)
    answer)
)

(defun cadstudio-eps:new-name (layouts base / index name)
  (setq name base index 1)
  (while (cadstudio-eps:item layouts name)
    (setq index (1+ index) name (strcat base " (" (itoa index) ")")))
  name
)

(defun cadstudio-eps:clear-default-viewport (layout / viewport number removable)
  (vlax-for viewport (vla-get-Block layout)
    (if (and (= (vla-get-ObjectName viewport) "AcDbViewport")
             (setq number (cdr (assoc 69 (entget (vlax-vla-object->ename viewport)))))
             (/= number 1))
      (setq removable (cons viewport removable))))
  (foreach viewport removable (vla-Delete viewport))
)

(defun cadstudio-eps:created-sheet (doc layout format / ref)
  (if (cadstudio-eps:setup layout format)
    (progn
      (vla-put-ActiveLayout doc layout)
      (vla-put-MSpace doc :vlax-false)
      (cadstudio-eps:clear-default-viewport layout)
      (setq ref (cadstudio-eps:insert doc layout format (list (cons "TITLE" (vla-get-Name layout)))))
      (vla-Regen doc 1)
      ref))
)

(defun cadstudio-eps:create (doc format name / layouts previous layout result)
  (setq layouts (vla-get-Layouts doc)
        previous (vla-get-ActiveLayout doc)
        layout (vla-Add layouts (cadstudio-eps:new-name layouts name))
        result (vl-catch-all-apply 'cadstudio-eps:created-sheet (list doc layout format)))
  (if (or (not result) (vl-catch-all-error-p result))
    (progn
      (vla-put-ActiveLayout doc previous)
      (vla-Delete layout)
      (if (vl-catch-all-error-p result)
        (prompt (strcat "\nНе удалось создать лист: " (vl-catch-all-error-message result))))
      nil)
    layout)
)

(defun c:CSTSHEETNEW (/ doc format name)
  (setq doc (cadstudio-eps:doc)
        format (cadstudio-eps:format "A1")
        name (getstring T (strcat "\nИмя нового листа <" format ">: ")))
  (if (= name "") (setq name format))
  (if (cadstudio-eps:run doc 'cadstudio-eps:create (list doc format name))
    (prompt "\nЛист создан. Рамка и штамп расположены в пространстве листа."))
  (princ)
)

(defun cadstudio-eps:add-frame (doc layout format)
  (if (cadstudio-eps:setup layout format)
    (cadstudio-eps:insert doc layout format (list (cons "TITLE" (vla-get-Name layout)))))
)

(defun c:CSTSHEETFRAME (/ doc layout format)
  (setq doc (cadstudio-eps:doc))
  (if (setq layout (cadstudio-eps:layout doc))
    (if (cadstudio-eps:reference layout)
      (prompt "\nНа этом листе уже есть рамка. Используйте кнопку «Сменить формат».")
      (progn
        (setq format (cadstudio-eps:format (cadstudio-eps:paper-format layout)))
        (if (cadstudio-eps:run doc 'cadstudio-eps:add-frame (list doc layout format))
          (prompt "\nРамка со штампом установлена в привязке к углу бумаги.")))))
  (princ)
)

(defun cadstudio-eps:inside (x y w h size)
  (and (>= (- x (/ w 2.0)) 20.0)
       (<= (+ x (/ w 2.0)) (- (cadr size) 5.0))
       (>= (- y (/ h 2.0)) 5.0)
       (<= (+ y (/ h 2.0)) (- (caddr size) 5.0))
       (or (>= (- y (/ h 2.0)) 60.0)
           (<= (+ x (/ w 2.0)) (- (cadr size) 190.0))))
)

(defun cadstudio-eps:viewport-fits (layout size / obj number center fits)
  (setq fits T)
  (vlax-for obj (vla-get-Block layout)
    (if (and (= (vla-get-ObjectName obj) "AcDbViewport")
             (setq number (cdr (assoc 69 (entget (vlax-vla-object->ename obj)))))
             (/= number 1)
             (setq center (cadstudio-eps:variant-list (vla-get-Center obj))))
      (if (not (cadstudio-eps:inside (car center) (cadr center)
                           (vla-get-Width obj) (vla-get-Height obj) size))
        (setq fits nil))))
  fits
)

(defun cadstudio-eps:replace (doc layout reference format / previous inserted result)
  (setq previous (substr (vla-get-Name reference) 11 2))
  (if (cadstudio-eps:viewport-fits layout (cadstudio-eps:size format))
    (progn
      (setq inserted (cadstudio-eps:insert doc layout format (cadstudio-eps:get-values reference))
            result (vl-catch-all-apply 'cadstudio-eps:setup (list layout format)))
      (if (or (not result) (vl-catch-all-error-p result))
        (progn (vla-Delete inserted) (cadstudio-eps:setup layout previous) nil)
        (progn (vla-Delete reference) inserted)))
    (progn (prompt "\nВидовой экран выходит за рабочее поле нового формата. Выберите больший формат или переместите экран.") nil))
)

(defun c:CSTSHEETFORMAT (/ doc layout reference previous format)
  (setq doc (cadstudio-eps:doc))
  (if (setq layout (cadstudio-eps:layout doc))
    (if (setq reference (cadstudio-eps:reference layout))
      (progn
        (setq previous (substr (vla-get-Name reference) 11 2) format (cadstudio-eps:format previous))
        (if (and (/= format previous)
                 (cadstudio-eps:run doc 'cadstudio-eps:replace (list doc layout reference format)))
          (prompt (strcat "\nФормат изменён на " format ". Данные штампа перенесены."))))
      (prompt "\nДобавьте рамку кнопкой «Рамка на лист».")))
  (princ)
)

(defun c:CSTSHEETSTAMP (/ doc layout reference)
  (setq doc (cadstudio-eps:doc))
  (if (setq layout (cadstudio-eps:layout doc))
    (if (setq reference (cadstudio-eps:reference layout))
      (progn (initdia) (command "_.EATTEDIT" (vlax-vla-object->ename reference)))
      (prompt "\nНа текущем листе нет штампа. Добавьте рамку.")))
  (princ)
)

(defun cadstudio-eps:renumber (doc / layout reference entries index total entry)
  (vlax-for layout (vla-get-Layouts doc)
    (if (and (= (vla-get-ModelType layout) :vlax-false) (setq reference (cadstudio-eps:reference layout)))
      (setq entries (cons (cons (vla-get-TabOrder layout) reference) entries))))
  (setq entries (vl-sort entries '(lambda (a b) (< (car a) (car b))))
        total (length entries) index 0)
  (foreach entry entries
    (setq index (1+ index))
    (cadstudio-eps:set-values (cdr entry) (list (cons "NUMBER" (itoa index))
      (cons "TOTAL" (if (= index 1) (itoa total) "")))))
  total
)

(defun c:CSTSHEETNUMBER (/ doc count)
  (setq doc (cadstudio-eps:doc) count (cadstudio-eps:run doc 'cadstudio-eps:renumber (list doc)))
  (if count (prompt (strcat "\nПронумеровано листов: " (itoa count) ".")))
  (princ)
)

(defun cadstudio-eps:viewport-layer (doc / layers layer)
  (setq layers (vla-get-Layers doc)
        layer (cadstudio-eps:item layers "EPSHEET_VIEWPORTS"))
  (if (not layer) (setq layer (vla-Add layers "EPSHEET_VIEWPORTS")))
  (vla-put-Plottable layer :vlax-false)
  (vla-get-Name layer)
)

(defun cadstudio-eps:zoom (doc viewport x y scale height)
  (vla-Display viewport :vlax-true)
  (vla-put-GridOn viewport :vlax-false)
  (vla-put-MSpace doc :vlax-true)
  (vla-put-ActivePViewport doc viewport)
  (vla-ZoomCenter (vlax-get-acad-object) (cadstudio-eps:xyz x y) (/ height scale))
  (vla-put-CustomScale viewport scale)
  (vla-put-DisplayLocked viewport :vlax-true)
  viewport
)

(defun cadstudio-eps:view (doc layout paper-x paper-y width height model-x model-y scale / vp result)
  (setq vp (vla-AddPViewport (vla-get-Block layout) (cadstudio-eps:xyz paper-x paper-y) width height))
  (vla-put-Layer vp (cadstudio-eps:viewport-layer doc))
  (setq result (vl-catch-all-apply 'cadstudio-eps:zoom (list doc vp model-x model-y scale height)))
  (vla-put-MSpace doc :vlax-false)
  (if (vl-catch-all-error-p result)
    (progn (vla-Delete vp)
           (prompt (strcat "\nНе удалось настроить вид: " (vl-catch-all-error-message result))) nil)
    vp)
)

(defun cadstudio-eps:model-window (/ a b)
  (if (and (setq a (getpoint "\nПервый угол области модели: "))
           (setq b (getcorner a "\nПротивоположный угол области: ")))
    (list (trans a 1 0) (trans b 1 0)))
)

(defun cadstudio-eps:unit-mm (units)
  (cdr (assoc units '((0 . 1.0) (1 . 25.4) (2 . 304.8) (4 . 1.0)
                      (5 . 10.0) (6 . 1000.0) (7 . 1000000.0) (14 . 100.0))))
)

;;; Viewport zones are (border stamp), each rectangle is (left bottom right top).
;;; Read the lines, not the block extents: the format label can be below the border.
(defun cadstudio-eps:studio-border (doc ref / def origin at sx sy item xs ys pt low high text-low
                              x0 y0 x1 y1)
  (setq def (vla-Item (vla-get-Blocks doc) (vla-get-Name ref))
        origin (vlax-get def 'Origin) at (vlax-get ref 'InsertionPoint)
        sx (vla-get-XScaleFactor ref) sy (vla-get-YScaleFactor ref))
  (if (and (> sx 0.0) (> sy 0.0) (equal (vla-get-Rotation ref) 0.0 1e-8)
           (equal (vlax-get ref 'Normal) '(0.0 0.0 1.0) 1e-8))
    (progn
      (vlax-for item def
        (cond
          ((= (vla-get-ObjectName item) "AcDbLine")
           (foreach pt (list (vlax-get item 'StartPoint) (vlax-get item 'EndPoint))
             (setq xs (cons (car pt) xs) ys (cons (cadr pt) ys))))
          ((= (vla-get-ObjectName item) "AcDbText")
           (vla-GetBoundingBox item 'low 'high)
           (setq text-low (cadr (vlax-safearray->list low))))))
      (if (>= (length xs) 8)
        (progn
          (setq x0 (apply 'min xs) x1 (apply 'max xs)
                y0 (apply 'min ys) y1 (apply 'max ys))
          ;; Leave room for the volume number and any ISO label inside the frame.
          (if (wcmatch (strcase (vla-get-Name ref)) "*_VOLUME") (setq y1 (- y1 6.0)))
          (if (and text-low (> text-low y0)) (setq y1 (min y1 text-low)))
          (list (+ (car at) (* sx (- x0 (car origin))))
                (+ (cadr at) (* sy (- y0 (cadr origin))))
                (+ (car at) (* sx (- x1 (car origin))))
                (+ (cadr at) (* sy (- y1 (cadr origin))))))))))

(defun cadstudio-eps:studio-stamp (layout border / entity low high box)
  (vlax-for entity (vla-get-Block layout)
    (if (= (vla-get-ObjectName entity) "AcDbTable")
      (progn
        (vla-GetBoundingBox entity 'low 'high)
        (setq low (vlax-safearray->list low) high (vlax-safearray->list high))
        (if (and (< (car low) (nth 2 border)) (> (car high) (car border))
                 (< (cadr low) (nth 3 border)) (> (cadr high) (cadr border))
                 (or (= (strcase (vla-get-StyleName entity)) "SHEET_STUDIO_TITLE")
                     (and (equal (car high) (nth 2 border) 0.1)
                          (equal (cadr low) (cadr border) 0.1))))
          (if (or (not box) (> (cadr high) (nth 3 box)))
            (setq box (list (car low) (cadr low) (car high) (cadr high))))))))
  box)

(defun cadstudio-eps:view-zone (doc layout / ref size right border entity frames)
  (if (setq ref (cadstudio-eps:reference layout))
    (progn
      (setq size (cadstudio-eps:size (substr (vla-get-Name ref) 11 2))
            right (- (cadr size) 5.0))
      (list (list 20.0 5.0 right (- (caddr size) 5.0))
            (list (- right 185.0) 5.0 right 60.0)))
    (progn
      (vlax-for entity (vla-get-Block layout)
        (if (and (= (vla-get-ObjectName entity) "AcDbBlockReference")
                 (wcmatch (strcase (vla-get-Name entity)) "SHEET_STUDIO_FRAME_*"))
          (setq frames (cons entity frames))))
      (cond
        ((not frames) (prompt "\nСначала добавьте рамку на лист.") nil)
        ((cdr frames) (prompt "\nНа листе несколько рамок. Оставьте одну рамку для привязки.") nil)
        ((setq border (cadstudio-eps:studio-border doc (car frames)))
         (list border (cadstudio-eps:studio-stamp layout border)))
        (T (prompt "\nНе удалось определить прямоугольный контур. Проверьте поворот и масштаб рамки.") nil)))))

(defun cadstudio-eps:paper-box (zone / border stamp a b x y width height left bottom right top)
  (setq border (car zone) stamp (cadr zone)
        a (getpoint "\nПервый угол экрана на листе (Enter: рабочая зона рамки): ")
        b (if a (getcorner a "\nПротивоположный угол экрана: ")))
  (cond
    ((and a b) (setq a (trans a 1 0) b (trans b 1 0)))
    ((not a)
     (setq a (list (+ (car border) 2.0) (+ (if stamp (nth 3 stamp) (cadr border)) 2.0))
           b (list (- (nth 2 border) 2.0) (- (nth 3 border) 2.0)))
     (if (or (<= (car b) (car a)) (<= (cadr b) (cadr a)))
       (progn (prompt "\nВнутри рамки недостаточно места для экрана.") (setq a nil)))))
  (if (and a b)
    (progn
      (setq left (min (car a) (car b)) bottom (min (cadr a) (cadr b))
            right (max (car a) (car b)) top (max (cadr a) (cadr b))
            width (- right left) height (- top bottom)
            x (/ (+ (car a) (car b)) 2.0) y (/ (+ (cadr a) (cadr b)) 2.0))
      (if (and (> width 0.01) (> height 0.01)
               (>= left (car border)) (>= bottom (cadr border))
               (<= right (nth 2 border)) (<= top (nth 3 border))
               (or (null stamp) (>= bottom (nth 3 stamp)) (<= right (car stamp))
                   (<= top (cadr stamp)) (>= left (nth 2 stamp))))
        (list x y width height)
        (progn (prompt "\nЭкран должен находиться внутри рамки и не перекрывать штамп.") nil))))
)

(defun cadstudio-eps:place-model-view (doc layout box mm tab / denom scale model first second)
  (initget 6)
  (setq denom (getreal "\nЗнаменатель масштаба 1:N <100>: ")
        scale (/ mm (if denom denom 100.0)))
  (setvar "TILEMODE" 1)
  (setq model (vl-catch-all-apply 'cadstudio-eps:model-window nil))
  (setvar "CTAB" tab)
  (if (and model (not (vl-catch-all-error-p model)))
    (progn
      (setq first (car model) second (cadr model))
      (if (and (<= (* scale (abs (- (car first) (car second)))) (nth 2 box))
               (<= (* scale (abs (- (cadr first) (cadr second)))) (nth 3 box)))
        (if (cadstudio-eps:run doc 'cadstudio-eps:view (append (list doc layout) box (list
              (/ (+ (car first) (car second)) 2.0)
              (/ (+ (cadr first) (cadr second)) 2.0) scale)))
          (prompt "\nВидовой экран создан. Масштаб заблокирован."))
        (prompt "\nОбласть модели не помещается. Выберите меньший масштаб или больший экран."))))
)

(defun c:CSTSHEETVIEW (/ *error* doc layout tab zone units mm box)
  (defun *error* (message)
    (if (and tab (/= (getvar "CTAB") tab)) (setvar "CTAB" tab))
    (if (and doc layout) (vl-catch-all-apply 'vla-put-MSpace (list doc :vlax-false)))
    (if (and message (not (wcmatch (strcase message) "*CANCEL*,*QUIT*,*BREAK*")))
      (prompt (strcat "\nОшибка видового экрана: " message)))
    (princ))
  (setq doc (cadstudio-eps:doc))
  (if (and (setq layout (cadstudio-eps:layout doc))
           (setq zone (cadstudio-eps:view-zone doc layout)))
    (progn
      (setq tab (getvar "CTAB") units (getvar "INSUNITS") mm (cadstudio-eps:unit-mm units))
      (if mm
        (progn
          (if (= units 0) (prompt "\nЕдиницы модели не заданы. Используются миллиметры."))
          (if (setq box (cadstudio-eps:paper-box zone))
            (cadstudio-eps:place-model-view doc layout box mm tab)))
        (prompt "\nЗадайте единицы модели в настройках чертежа."))))
  (princ)
)

(defun cadstudio-eps:pdf (doc path / background result)
  (setq background (getvar "BACKGROUNDPLOT"))
  (setvar "BACKGROUNDPLOT" 0)
  (setq result (vl-catch-all-apply 'vla-PlotToFile (list (vla-get-Plot doc) path)))
  (setvar "BACKGROUNDPLOT" background)
  (cond
    ((vl-catch-all-error-p result)
     (prompt (strcat "\nОшибка вывода PDF: " (vl-catch-all-error-message result))) nil)
    ((and (= result :vlax-true) (findfile path)) T)
    (T nil))
)

(defun c:CSTSHEETPDF (/ doc layout default path)
  (setq doc (cadstudio-eps:doc))
  (if (setq layout (cadstudio-eps:layout doc))
    (if (= (strcase (vla-get-ConfigName layout)) "DWG TO PDF.PC3")
      (progn
        (setq default (strcat (getvar "DWGPREFIX") (vla-get-Name layout) ".pdf")
              path (getfiled "Сохранить текущий лист в PDF" default "pdf" 1))
        (if path
          (cond
            ((findfile path) (prompt "\nТакой PDF уже существует. Выберите другое имя."))
            ((cadstudio-eps:pdf doc path) (prompt (strcat "\nPDF сохранён: " path)))
            (T (prompt "\nAutoCAD не создал PDF.")))))
      (prompt "\nДля листа должен быть настроен плоттер DWG To PDF. Кнопка «Рамка на лист» настроит новый лист.")))
  (princ)
)

(defun c:CSTSHEETBOOK ()
  (initdia)
  (command "_.PUBLISH")
  (princ)
)

(princ)

;;; Independent SPDS annotations and equipment schedules for AutoCAD.
;;; Requires the common helpers in eplisp-sheets.lsp.

(vl-load-com)

(defun cadstudio-esp:scale (/ saved annotation)
  (setq saved (vlax-ldata-get "EPLISP_SPDS" "Scale")
        annotation (getvar "CANNOSCALEVALUE"))
  (cond ((and (numberp saved) (> saved 0.0)) saved)
        ((and (numberp annotation) (> annotation 0.0)) (/ 1.0 annotation))
        (T 1.0))
)

(defun cadstudio-esp:factor (/ mm)
  (if (= (getvar "CVPORT") 1)
    1.0
    (progn
      (setq mm (cadstudio-eps:unit-mm (getvar "INSUNITS")))
      (if mm (/ (cadstudio-esp:scale) mm)
        (progn (prompt "\nУкажите единицы модели в настройках чертежа.") nil))))
)

(defun c:CSTSPDSSCALE (/ value)
  (initget 6)
  (setq value (getreal (strcat "\nЗнаменатель масштаба обозначений в модели 1:N <"
                               (rtos (cadstudio-esp:scale) 2 4) ">: ")))
  (if value (vlax-ldata-put "EPLISP_SPDS" "Scale" value))
  (princ)
)

(defun cadstudio-esp:space (doc)
  (if (= (getvar "CVPORT") 1)
    (vla-get-Block (vla-get-ActiveLayout doc))
    (vla-get-ModelSpace doc))
)

(defun cadstudio-esp:layer (doc name / layers layer)
  (setq layers (vla-get-Layers doc) layer (cadstudio-eps:item layers name))
  (if layer layer (vla-Add layers name))
)

(defun cadstudio-esp:array (type items)
  (vlax-safearray-fill (vlax-make-safearray type (cons 0 (1- (length items)))) items)
)

(defun cadstudio-esp:track (object)
  (setq cadstudio-esp:made (cons object cadstudio-esp:made))
  object
)

(defun cadstudio-esp:group (doc objects / group result)
  (if (cadr objects)
    (progn
      (setq group (vla-Add (vla-get-Groups doc) (strcat "EPLISP_SPDS_" (vla-get-Handle (car objects))))
            result (vl-catch-all-apply 'vla-AppendItems
              (list group (cadstudio-esp:array vlax-vbObject (reverse objects)))))
      (if (vl-catch-all-error-p result)
        (progn
          (vl-catch-all-apply 'vla-Delete (list group))
          (prompt "\nЭлементы созданы, но AutoCAD не объединил их в группу.")))))
)

(defun cadstudio-esp:build (doc fn args / cadstudio-esp:made result object grouping)
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn args))
  (if (vl-catch-all-error-p result)
    (progn
      (foreach object cadstudio-esp:made (vl-catch-all-apply 'vla-Delete (list object)))
      (prompt (strcat "\nAutoCAD не завершил команду СПДС: " (vl-catch-all-error-message result)))
      (setq result nil))
    (progn
      (setq grouping (vl-catch-all-apply 'cadstudio-esp:group (list doc cadstudio-esp:made)))
      (if (vl-catch-all-error-p grouping)
        (prompt "\nЭлементы созданы, но AutoCAD не объединил их в группу."))))
  (vla-EndUndoMark doc)
  result
)

(defun cadstudio-esp:flat (point reference)
  (list (car point) (cadr point) (caddr reference))
)

(defun cadstudio-esp:shift (point x y)
  (list (+ (car point) x) (+ (cadr point) y) (caddr point))
)

(defun cadstudio-esp:polar (point direction distance)
  (cadstudio-esp:shift point (* (cos direction) distance) (* (sin direction) distance))
)

(defun cadstudio-esp:angle (a b)
  (atan (- (cadr b) (cadr a)) (- (car b) (car a)))
)

(defun cadstudio-esp:wcs (point)
  (trans point 1 0)
)

(defun cadstudio-esp:line (space layer a b weight / line)
  (setq line (cadstudio-esp:track (vla-AddLine space (vlax-3d-point a) (vlax-3d-point b))))
  (vla-put-Layer line layer)
  (vla-put-Lineweight line weight)
  line
)

(defun cadstudio-esp:text (space layer style label point width height / text)
  (setq text (cadstudio-esp:track (vla-AddMText space (vlax-3d-point point) width label)))
  (vla-put-Layer text layer)
  (vla-put-StyleName text (csfont:for-text label style))
  (vla-put-AttachmentPoint text 5)
  (vla-put-Height text height)
  (vla-put-InsertionPoint text (vlax-3d-point point))
  text
)

(defun cadstudio-esp:marker (space layer style point label factor / circle radius)
  (setq radius (* factor (min 6.0 (max 4.0 (+ 1.5 (* 0.9 (strlen label))))))
        circle (cadstudio-esp:track (vla-AddCircle space (vlax-3d-point point) radius)))
  (vla-put-Layer circle layer)
  (vla-put-Lineweight circle 18)
  (cadstudio-esp:text space layer style label point (* radius 1.7)
            (* factor (if (> (strlen label) 3) 2.4 3.2)))
  radius
)

(defun cadstudio-esp:axis-type (doc / types linefile names name found)
  (setq types (vla-get-Linetypes doc)
        linefile (findfile "acadiso.lin")
        names '("осевая" "CENTER"))
  (while (and names (not found))
    (setq name (car names) names (cdr names))
    (if (and linefile (not (cadstudio-eps:item types name)))
      (vl-catch-all-apply 'vla-Load (list types name linefile)))
    (setq found (cadstudio-eps:item types name)))
  (if found (vla-get-Name found))
)

(defun cadstudio-esp:axis (doc a b label factor ends / line space layer style typ theta ra rb)
  (setq space (cadstudio-esp:space doc)
        typ (cadstudio-esp:axis-type doc)
        theta (cadstudio-esp:angle a b))
  (if typ
    (progn
      (setq layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Оси"))
            style (cadstudio-eps:style doc)
            ra (cadstudio-esp:marker space layer style a label factor)
            rb (if ends (cadstudio-esp:marker space layer style b label factor) 0.0))
      (setq line (cadstudio-esp:line space layer (cadstudio-esp:polar a theta ra) (cadstudio-esp:polar b theta (- rb)) 18))
      (vla-put-Linetype line typ)
      line)
    (progn (prompt "\nОсевой тип линии не найден в acadiso.lin.") nil))
)

(defun c:CSTSPDSAXIS (/ a b label side factor)
  (if (and (setq factor (cadstudio-esp:factor))
           (setq a (getpoint "\nЦентр первого кружка оси: "))
           (setq b (getpoint a "\nВторой конец оси: ")))
    (progn
      (setq a (cadstudio-esp:wcs a) b (cadstudio-esp:flat (cadstudio-esp:wcs b) a))
      (if (>= (distance a b) (* 14.0 factor))
        (progn
          (setq label (vl-string-trim " " (getstring T "\nОбозначение оси <1>: ")))
          (if (= label "") (setq label "1"))
          (if (<= (strlen label) 4)
            (progn
              (initget "Оба Один _Both One")
              (setq side (getkword "\nКружки оси [Оба/Один] <Оба>: "))
              (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:axis
                (list (cadstudio-eps:doc) a b label factor (/= side "One"))))
            (prompt "\nДля кружка оси введите обозначение до четырёх знаков.")))
        (prompt "\nОсь слишком короткая для выбранного размера обозначений."))))
  (princ)
)

(defun cadstudio-esp:level-text (value absolute / magnitude remainder decimal)
  (setq magnitude (fix (+ 0.5 (* (abs value) 1000.0)))
        remainder (rem magnitude 1000)
        decimal (itoa remainder))
  (cond ((< remainder 10) (setq decimal (strcat "00" decimal)))
        ((< remainder 100) (setq decimal (strcat "0" decimal))))
  (strcat (cond ((= magnitude 0) "") ((< value 0) "-") (absolute "") (T "+"))
          (itoa (/ (- magnitude remainder) 1000)) "," decimal)
)

(defun cadstudio-esp:level-plan (doc point text factor / space layer style w h a b c d)
  (setq space (cadstudio-esp:space doc)
        layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Отметки"))
        style (cadstudio-eps:style doc)
        w (* factor (max 7.5 (+ 2.0 (* (strlen text) 0.85))))
        h (* 2.8 factor)
        a (cadstudio-esp:shift point (- w) (- h))
        b (cadstudio-esp:shift point w (- h))
        c (cadstudio-esp:shift point w h)
        d (cadstudio-esp:shift point (- w) h))
  (cadstudio-esp:line space layer a b 18)
  (cadstudio-esp:line space layer b c 18)
  (cadstudio-esp:line space layer c d 18)
  (cadstudio-esp:line space layer d a 18)
  (cadstudio-esp:text space layer style text point (* 1.85 w) (* 2.5 factor))
)

(defun cadstudio-esp:level-section (doc point side text factor / space layer style f k knee tip width)
  (setq space (cadstudio-esp:space doc)
        layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Отметки"))
        style (cadstudio-eps:style doc)
        f factor
        k (if (= side "Left") -1.0 1.0)
        width (* f (max 18.0 (+ 5.0 (* (strlen text) 1.7))))
        knee (cadstudio-esp:shift point 0 (* 7 f))
        tip (cadstudio-esp:shift knee (* k width) 0))
  (cadstudio-esp:line space layer point knee 18)
  (cadstudio-esp:line space layer point (cadstudio-esp:shift point (* -2.35 f) (* 2.35 f)) 18)
  (cadstudio-esp:line space layer point (cadstudio-esp:shift point (* 2.35 f) (* 2.35 f)) 18)
  (cadstudio-esp:line space layer knee tip 18)
  (cadstudio-esp:text space layer style text (cadstudio-esp:shift knee (* k width 0.50) (* 2.05 f))
            (* width 0.96) (* 2.5 f))
)

(defun c:CSTSPDSLEVEL (/ type datum value point factor side text)
  (if (setq factor (cadstudio-esp:factor))
    (progn
      (initget "План Разрез _Plan Section")
      (setq type (getkword "\nВид отметки [План/Разрез] <План>: "))
      (initget "Условная Абсолютная _Relative Absolute")
      (setq datum (getkword "\nСистема высот [Условная/Абсолютная] <Условная>: "))
      (if (and (setq value (getreal "\nЗначение отметки в метрах: "))
               (setq point (getpoint "\nТочка установки отметки: ")))
        (progn
          (setq text (cadstudio-esp:level-text value (= datum "Absolute")))
          (if (= type "Section")
            (progn
              (initget "Влево Вправо _Left Right")
              (setq side (getkword "\nПолка отметки [Влево/Вправо] <Вправо>: "))
              (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:level-section
                (list (cadstudio-eps:doc) (cadstudio-esp:wcs point) side text factor)))
            (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:level-plan
              (list (cadstudio-eps:doc) (cadstudio-esp:wcs point) text factor)))))))
  (princ)
)

(defun cadstudio-esp:leader (doc a b label arrow factor / object index layer)
  (setq index 0
        layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Выноски"))
        object (cadstudio-esp:track (vla-AddMLeader (cadstudio-esp:space doc)
          (cadstudio-esp:array vlax-vbDouble (append a b)) index)))
  (vla-put-Layer object layer)
  (vla-put-ContentType object 2)
  (vla-put-TextStyleName object (csfont:for-text label nil))
  (vla-put-TextString object label)
  (vla-put-ArrowheadType object arrow)
  (vla-put-TextHeight object (* 2.5 factor))
  (vla-put-ArrowheadSize object (* 2.5 factor))
  (vla-put-DoglegLength object (* 4.0 factor))
  object
)

(defun c:CSTSPDSLEADER (/ a b label marker arrow factor)
  (if (and (setq factor (cadstudio-esp:factor))
           (setq a (getpoint "\nТочка стрелки выноски: "))
           (setq b (getpoint a "\nТочка полки: ")))
    (progn
      (setq label (vl-string-trim " " (getstring T "\nТекст выноски: ")))
      (if (and (/= label "") (> (distance a b) (* 0.01 factor)))
        (progn
          (initget "Точка Стрелка Без _Dot Arrow None")
          (setq marker (getkword "\nНачало выноски [Точка/Стрелка/Без] <Точка>: ")
                arrow (cond ((= marker "Arrow") 0) ((= marker "None") 19) (T 3)))
          (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:leader (list (cadstudio-eps:doc) (cadstudio-esp:wcs a)
            (cadstudio-esp:flat (cadstudio-esp:wcs b) (cadstudio-esp:wcs a)) label arrow factor)))
        (prompt "\nУкажите две разные точки и текст выноски."))))
  (princ)
)

(defun cadstudio-esp:section-end (space layer style point outer direction label f / tip rear anchor)
  (setq anchor (cadstudio-esp:polar point outer (* 4.0 f))
        tip (cadstudio-esp:polar anchor direction (* 7.0 f))
        rear (cadstudio-esp:polar tip direction (* -2.8 f)))
  (cadstudio-esp:line space layer (cadstudio-esp:polar anchor outer (* -7.0 f))
            (cadstudio-esp:polar anchor outer (* 2.0 f)) 70)
  (cadstudio-esp:line space layer (cadstudio-esp:polar anchor direction (* -1.6 f)) tip 25)
  (cadstudio-esp:line space layer tip (cadstudio-esp:polar rear outer (* 0.88 f)) 25)
  (cadstudio-esp:line space layer tip (cadstudio-esp:polar rear outer (* -0.88 f)) 25)
  (cadstudio-esp:text space layer style label
    (cadstudio-esp:polar (cadstudio-esp:polar tip outer (* 1.25 f)) direction (* 2.85 f))
    (* 10.0 f) (* 3.5 f))
)

(defun cadstudio-esp:section (doc a b look label factor / layer style direction theta side space)
  (setq style (cadstudio-eps:style doc)
        layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Разрезы"))
        theta (cadstudio-esp:angle a b)
        side (- (* (- (car b) (car a)) (- (cadr look) (cadr a)))
                (* (- (cadr b) (cadr a)) (- (car look) (car a))))
        direction (+ theta (if (< side 0.0) (- (/ pi 2.0)) (/ pi 2.0)))
        space (cadstudio-esp:space doc))
  (cadstudio-esp:section-end space layer style a (+ theta pi) direction label factor)
  (cadstudio-esp:section-end space layer style b theta direction label factor)
)

(defun c:CSTSPDSSECTION (/ a b look label factor)
  (if (and (setq factor (cadstudio-esp:factor))
           (setq a (getpoint "\nПервый конец линии разреза: "))
           (setq b (getpoint a "\nВторой конец линии разреза: "))
           (setq look (getpoint a "\nУкажите сторону, в которую направлен взгляд: ")))
    (progn
      (setq a (cadstudio-esp:wcs a) b (cadstudio-esp:flat (cadstudio-esp:wcs b) a) look (cadstudio-esp:wcs look))
      (if (>= (distance a b) (* 12.0 factor))
        (progn
          (setq label (vl-string-trim " " (getstring T "\nОбозначение разреза <А>: ")))
          (if (= label "") (setq label "А"))
          (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:section (list (cadstudio-eps:doc) a b look label factor)))
        (prompt "\nРасстояние между концами разреза слишком мало для выбранного масштаба."))))
  (princ)
)

(defun cadstudio-esp:value (attributes tags fallback / tag value)
  (while (and tags (not value))
    (setq tag (car tags) tags (cdr tags) value (cdr (assoc tag attributes)))
    (if (and value (= value "")) (setq value nil)))
  (if value value fallback)
)

(defun cadstudio-esp:equipment (block / name definition data attribute)
  (setq name (if (vlax-property-available-p block 'EffectiveName)
    (vla-get-EffectiveName block) (vla-get-Name block)))
  (setq definition (cadstudio-eps:item (vla-get-Blocks (cadstudio-eps:doc)) name))
  (if (and definition (not (wcmatch name "*|*"))
           (= (vla-get-IsXRef definition) :vlax-false))
    (progn
      (if (= (vla-get-HasAttributes block) :vlax-true)
        (foreach attribute (append (vlax-invoke block 'GetAttributes)
                                    (vlax-invoke block 'GetConstantAttributes))
          (setq data (cons (cons (strcase (vla-get-TagString attribute))
                                 (vla-get-TextString attribute)) data))))
      (list (cadstudio-esp:value data '("POS" "POSITION" "ПОЗ" "ПОЗИЦИЯ") "")
            (cadstudio-esp:value data '("NAME" "DESCRIPTION" "НАИМЕНОВАНИЕ") name)
            (cadstudio-esp:value data '("TYPE" "MARK" "DESIGNATION" "МАРКА" "ТИП" "ОБОЗНАЧЕНИЕ") "")
            (cadstudio-esp:value data '("CODE" "КОД") "")
            (cadstudio-esp:value data '("SUPPLIER" "MANUFACTURER" "ПОСТАВЩИК" "ИЗГОТОВИТЕЛЬ") "")
            (cadstudio-esp:value data '("UNIT" "ЕД" "ЕД_ИЗМ") "шт.")
            (cadstudio-esp:value data '("MASS" "WEIGHT" "МАССА") "")
            (cadstudio-esp:value data '("NOTE" "ПРИМЕЧАНИЕ") ""))))
)

(defun cadstudio-esp:group-equipment (selection / index block item existing groups)
  (setq index 0)
  (repeat (sslength selection)
    (setq block (vlax-ename->vla-object (ssname selection index))
          index (1+ index)
          item (if (and (car (atoms-family 1 '("CADPROD:SPEC-ITEM")))
                        (assoc -3 (entget (vlax-vla-object->ename block) '("CADSTUDIO_ITEM"))))
                 (cadprod:spec-item block)
                 (cadstudio-esp:equipment block)))
    (if item
      (if (setq existing (assoc item groups))
        (setq groups (subst (cons item (1+ (cdr existing))) existing groups))
        (setq groups (cons (cons item 1) groups)))))
  (reverse groups)
)

(defun cadstudio-esp:equipment-rows (groups form / row n item key values)
  (setq n 0)
  (foreach item groups
    (setq key (car item)
          n (1+ n)
          values (if (= (car key) "") (cons (itoa n) (cdr key)) key))
    (setq row (cons (if (= form "Short")
      (list (nth 0 values) (nth 2 values) (nth 1 values) (itoa (cdr item))
            (nth 6 values) (nth 7 values))
      (append (reverse (cddr (reverse values)))
              (list (itoa (cdr item)) (nth 6 values) (nth 7 values)))) row)))
  (reverse row)
)

(defun cadstudio-esp:table (doc point form rows blank factor / layer titles widths table idx r c values item labels fonts)
  (if (= form "Short")
    (setq titles '("Поз." "Обозначение" "Наименование" "Кол." "Масса ед., кг" "Примечание")
          widths '(10 35 65 10 15 50))
    (setq titles '("Поз." "Наименование и техническая характеристика"
                  "Тип, марка, обозначение документа, опросного листа" "Код продукции"
                  "Поставщик" "Ед. изм." "Кол." "Масса 1 ед., кг" "Примечание")
          widths '(20 130 60 35 45 20 20 25 40)))
  (setq layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Спецификации"))
        table (cadstudio-esp:track (vla-AddTable (cadstudio-esp:space doc) (vlax-3d-point point)
           (+ 2 (if rows (length rows) blank)) (length titles) (* factor 9.0) (* factor 15.0))))
  (vla-put-Layer table layer)
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (vla-put-TitleSuppressed table :vlax-false)
  (vla-put-HeaderSuppressed table :vlax-false)
  (setq fonts (csfont:table table))
  (vla-SetTextHeight table 7 (* 2.5 factor))
  (vla-SetRowHeight table 1 (* (if (= form "Short") 14.0 32.0) factor))
  (setq labels (cons (if (= form "Short") "Спецификация" "Спецификация оборудования, изделий и материалов") titles))
  (if (car (atoms-family 1 '("CADLANG:HEADERS"))) (setq labels (cadlang:headers labels)))
  (csfont:cell table 0 0 (car labels) fonts)
  (setq idx 0)
  (foreach values (cdr labels)
    (vla-SetColumnWidth table idx (* factor (nth idx widths)))
    (csfont:cell table 1 idx values fonts)
    (setq idx (1+ idx)))
  (setq r 2)
  (foreach values rows
    (setq c 0)
    (foreach item values
      (if (/= item "") (csfont:cell table r c item fonts))
      (setq c (1+ c)))
    (setq r (1+ r)))
  (vla-put-RegenerateTableSuppressed table :vlax-false)
  (vla-Update table)
  table
)

(defun c:CSTSPDSSPEC (/ form mode count selection rows point factor)
  (if (setq factor (cadstudio-esp:factor))
    (progn
      (initget "Оборудование Форма7 _Equipment Short")
      (setq form (getkword "\nВид таблицы [Оборудование/Форма7] <Оборудование>: "))
      (initget "Пустая ПоБлокам _Blank Blocks")
      (setq mode (getkword "\nЗаполнение [Пустая/ПоБлокам] <Пустая>: "))
      (if (= mode "Blocks")
        (progn
          (prompt "\nВыберите блоки оборудования: ")
          (if (setq selection (ssget '((0 . "INSERT"))))
            (setq rows (cadstudio-esp:equipment-rows (cadstudio-esp:group-equipment selection) form)))
          (if (not rows) (prompt "\nПодходящие блоки не выбраны.")))
        (progn
          (initget 6)
          (setq count (getint "\nЧисло пустых строк <5>: "))
          (if (not count) (setq count 5))))
      (if (and (or rows count) (setq point (getpoint "\nВерхний левый угол таблицы: ")))
        (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-esp:table
          (list (cadstudio-eps:doc) (cadstudio-esp:wcs point) form rows count factor)))))
  (princ)
)

(princ)

;;; Independent object and annotation tools for AutoCAD.
;;; Requires the document and coordinate helpers from eplisp-sheets.lsp.

(vl-load-com)

(defun cadstudio-ept:objects (selection / index entity tab layout objects)
  (setq index 0.0 tab (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model"))
  (repeat (sslength selection)
    (setq entity (ssname selection index) index (1+ index)
          layout (cdr (assoc 410 (entget entity))))
    (if (and layout (= (strcase layout) (strcase tab)))
      (setq objects (cons (vlax-ename->vla-object entity) objects))))
  (reverse objects)
)

(defun cadstudio-ept:unlocked (doc object / layer)
  (setq layer (cadstudio-eps:item (vla-get-Layers doc) (vla-get-Layer object)))
  (and layer (= (vla-get-Lock layer) :vlax-false))
)

(defun cadstudio-ept:each (doc selection fn args / objects object unlocked result count skipped)
  (setq objects (cadstudio-ept:objects selection) count 0 skipped 0)
  (vla-StartUndoMark doc)
  (foreach object objects
    (setq unlocked (vl-catch-all-apply 'cadstudio-ept:unlocked (list doc object))
          result (if (eq unlocked T)
                   (vl-catch-all-apply fn (cons object args))))
    (if (and result (not (vl-catch-all-error-p result)))
      (setq count (1+ count))
      (setq skipped (1+ skipped))))
  (vla-EndUndoMark doc)
  (prompt (strcat "\nОбработано объектов: " (itoa count) ". Пропущено: " (itoa skipped) "."))
  count
)

(defun cadstudio-ept:bbox (object / low high result)
  (setq result (vl-catch-all-apply 'vla-GetBoundingBox (list object 'low 'high)))
  (if (not (vl-catch-all-error-p result))
    (list (vlax-safearray->list low) (vlax-safearray->list high)))
)

(defun cadstudio-ept:mid (a b)
  (mapcar '(lambda (x y) (/ (+ x y) 2.0)) a b)
)

(defun cadstudio-ept:pivot (box option / low high middle)
  (setq low (car box) high (cadr box) middle (cadstudio-ept:mid low high))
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

(defun cadstudio-ept:ask-pivot ()
  (initget "Центр НизЛево НизЦентр НизПраво Лево Право ВерхЛево ВерхЦентр ВерхПраво Вставка _Center LowerLeft LowerMid LowerRight MidLeft MidRight UpperLeft UpperMid UpperRight Insert")
  (getkword "\nБаза [Центр/НизЛево/НизЦентр/НизПраво/Лево/Право/ВерхЛево/ВерхЦентр/ВерхПраво/Вставка] <Центр>: ")
)

(defun cadstudio-ept:base (object box option)
  (if (and (= option "Insert") (vlax-property-available-p object 'InsertionPoint))
    (vlax-get object 'InsertionPoint)
    (cadstudio-ept:pivot box option))
)

(defun cadstudio-ept:ask-copy ()
  (initget "Объекты Копии _Objects Copies")
  (= "Copies" (getkword "\nЧто обработать [Объекты/Копии] <Объекты>: "))
)

(defun cadstudio-ept:transform (object method value option copy / box target point outcome)
  (if (setq box (cadstudio-ept:bbox object))
    (progn
      (setq point (vlax-3d-point (cadstudio-ept:base object box option))
            target (if copy (vla-Copy object) object)
            outcome (vl-catch-all-apply method (list target point value)))
      (if (vl-catch-all-error-p outcome)
        (progn (if copy (vl-catch-all-apply 'vla-Delete (list target))) nil)
        T)))
)

(defun c:CSTMULTIROTATE (/ selected angle pivot copy)
  (prompt "\nВыберите объекты для поворота: ")
  (if (and (setq selected (ssget)) (setq angle (getreal "\nУгол поворота в градусах: ")))
    (progn
      (setq pivot (cadstudio-ept:ask-pivot) copy (cadstudio-ept:ask-copy))
      (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:transform (list 'vla-Rotate (* pi (/ angle 180.0)) pivot copy))))
  (princ)
)

(defun c:CSTMULTISCALE (/ selected factor pivot copy)
  (prompt "\nВыберите объекты для масштабирования: ")
  (if (setq selected (ssget))
    (progn
      (initget 6)
      (if (setq factor (getreal "\nКоэффициент масштаба: "))
        (progn
          (setq pivot (cadstudio-ept:ask-pivot) copy (cadstudio-ept:ask-copy))
          (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:transform (list 'vla-ScaleEntity factor pivot copy))))))
  (princ)
)

(defun cadstudio-ept:mirror (object axis option replace / box center second clone outcome)
  (if (setq box (cadstudio-ept:bbox object))
    (progn
      (setq center (cadstudio-ept:base object box option)
            second (mapcar '+ center (if (= axis "Horizontal") '(1.0 0.0 0.0) '(0.0 1.0 0.0)))
            clone (vla-Mirror object (vlax-3d-point center) (vlax-3d-point second)))
      (if replace
        (progn
          (setq outcome (vl-catch-all-apply 'vla-Delete (list object)))
          (if (vl-catch-all-error-p outcome)
            (progn (vl-catch-all-apply 'vla-Delete (list clone)) (setq clone nil)))))
      clone))
)

(defun c:CSTMULTIMIRROR (/ selected axis option operation)
  (prompt "\nВыберите объекты для отражения: ")
  (if (setq selected (ssget))
    (progn
      (initget "Вертикальная Горизонтальная _Vertical Horizontal")
      (setq axis (getkword "\nОсь отражения [Вертикальная/Горизонтальная] <Вертикальная>: ")
            option (cadstudio-ept:ask-pivot))
      (initget "Копии Заменить _Copies Replace")
      (setq operation (getkword "\nРезультат [Копии/Заменить] <Копии>: "))
      (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:mirror (list axis option (= operation "Replace")))))
  (princ)
)

(defun cadstudio-ept:z-point (object / result box)
  (cond
    ((vlax-property-available-p object 'InsertionPoint) (vlax-get object 'InsertionPoint))
    ((vlax-property-available-p object 'Center) (vlax-get object 'Center))
    ((vlax-property-available-p object 'StartPoint) (vlax-get object 'StartPoint))
    ((vlax-property-available-p object 'Position) (vlax-get object 'Position))
    ((and (setq result (vl-catch-all-apply 'vlax-curve-getStartPoint (list object)))
          (not (vl-catch-all-error-p result))) result)
    ((setq box (cadstudio-ept:bbox object)) (car box)))
)

(defun cadstudio-ept:raise (object z base / point box)
  (setq box (cadstudio-ept:bbox object)
        point (cond ((= base "Anchor") (cadstudio-ept:z-point object))
                    ((and box (= base "Top")) (cadr box))
                    ((and box (= base "Middle")) (cadstudio-ept:mid (car box) (cadr box)))
                    (box (car box))))
  (if point
    (progn
      (vla-Move object (vlax-3d-point 0.0 0.0 0.0)
        (vlax-3d-point 0.0 0.0 (- z (caddr point))))
      T))
)

(defun c:CSTSETZ (/ selected value base)
  (prompt "\nВыберите объекты для переноса по оси Z: ")
  (if (and (setq selected (ssget)) (setq value (getreal "\nЦелевая отметка Z в единицах чертежа: ")))
    (progn
      (initget "Низ Середина Верх Опора _Bottom Middle Top Anchor")
      (setq base (getkword "\nПо какой точке [Низ/Середина/Верх/Опора] <Низ>: "))
      (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:raise (list value base))))
  (princ)
)

(defun cadstudio-ept:closed (object / value)
  (if (vlax-property-available-p object 'Closed)
    (= (vla-get-Closed object) :vlax-true)
    (member (vla-get-ObjectName object) '("AcDbCircle" "AcDbHatch" "AcDbRegion")))
)

(defun cadstudio-ept:areas (selected closed / object result label entry groups total count)
  (setq total 0.0 count 0)
  (foreach object (cadstudio-ept:objects selected)
    (setq result (if (or (not closed) (cadstudio-ept:closed object))
                   (vl-catch-all-apply 'vla-get-Area (list object))))
    (if (numberp result)
      (progn
        (setq total (+ total result) count (1+ count) label (vla-get-ObjectName object))
        (if (setq entry (assoc label groups))
          (setq groups (subst (list label (1+ (cadr entry)) (+ result (caddr entry))) entry groups))
          (setq groups (cons (list label 1 result) groups))))))
  (list count total (reverse groups))
)

(defun cadstudio-ept:area-label (kind)
  (cond ((= kind "AcDbCircle") "Окружности")
        ((= kind "AcDbArc") "Дуги")
        ((= kind "AcDbEllipse") "Эллипсы")
        ((= kind "AcDbHatch") "Штриховки")
        ((= kind "AcDbRegion") "Области")
        ((= kind "AcDbSpline") "Сплайны")
        (T "Полилинии"))
)

(defun cadstudio-ept:area-number (value unit)
  (if unit
    (strcat (vl-string-translate "." "," (rtos (* value unit unit) 2 6)) " м²")
    (strcat (vl-string-translate "." "," (rtos value 2 6)) " ед.²"))
)

(defun c:CSTTOTALAREA (/ selected result item mm unit closed scale multiplier adjustment)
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
            result (cadstudio-ept:areas selected closed)
            mm (if (/= (getvar "INSUNITS") 0) (cadstudio-eps:unit-mm (getvar "INSUNITS")))
            unit (if mm (/ mm 1000.0)))
      (foreach item (caddr result)
        (prompt (strcat "\n" (cadstudio-ept:area-label (car item)) " (" (itoa (cadr item)) ") "
                       (cadstudio-ept:area-number (* adjustment (caddr item)) unit))))
      (prompt (strcat "\nСуммарная площадь: " (cadstudio-ept:area-number (* adjustment (cadr result)) unit)
                      ". Объектов: " (itoa (car result))
                      ". Пропущено: " (itoa (- (sslength selected) (car result))) "."))))
  (princ)
)

(defun cadstudio-ept:overlap (a b)
  (and a b
       (vl-every '(lambda (lo hi) (<= lo (+ hi 1e-8))) (car a) (cadr b))
       (vl-every '(lambda (lo hi) (<= lo (+ hi 1e-8))) (car b) (cadr a)))
)

(defun cadstudio-ept:intersects (source target / value)
  (setq value (vl-catch-all-apply 'vlax-invoke (list source 'IntersectWith target 0)))
  (and (not (vl-catch-all-error-p value)) value
       (cond ((listp value) value)
             ((= (type value) 'VARIANT)
              (if (= (logand (vlax-variant-type value) 8192) 8192)
                (vlax-safearray->list (vlax-variant-value value))))))
)

(defun cadstudio-ept:intersected (sources candidates / object key refs box selected test)
  (setq selected (ssadd))
  (foreach object (cadstudio-ept:objects sources)
    (setq refs (cons (list (vla-get-Handle object) object (cadstudio-ept:bbox object)) refs)))
  (foreach object (cadstudio-ept:objects candidates)
    (setq key (vla-get-Handle object))
    (if (not (assoc key refs))
      (progn
        (setq box (cadstudio-ept:bbox object) test refs)
        (while (and test
                    (not (and (cadstudio-ept:overlap box (nth 2 (car test)))
                              (cadstudio-ept:intersects (cadar test) object))))
          (setq test (cdr test)))
        (if test (ssadd (vlax-vla-object->ename object) selected)))))
  selected
)

(defun c:CSTSELECTCROSS (/ source mode candidates result tab)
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
          (setq result (cadstudio-ept:intersected source candidates))
          (sssetfirst nil (if (> (sslength result) 0) result))
          (prompt (strcat "\nПересекаемых объектов: " (itoa (sslength result)) "."))))))
  (princ)
)

(defun cadstudio-ept:distances (line / token value sum result bad reset stop)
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

(defun cadstudio-ept:offset-result (object value / result)
  (setq result (vl-catch-all-apply 'vlax-invoke (list object 'Offset value)))
  (if (and result (not (vl-catch-all-error-p result))) result)
)

(defun cadstudio-ept:multioffset (object distances / dist results)
  (if (vlax-method-applicable-p object 'Offset)
    (foreach dist distances
      (setq results (append (cadstudio-ept:offset-result object dist) results))))
  results
)

(defun c:CSTMULTIOFFSET (/ selected input distances)
  (prompt "\nВыберите линии, полилинии или кривые для смещения: ")
  (if (setq selected (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE,ARC,CIRCLE,ELLIPSE,SPLINE"))))
    (progn
      (setq input (getstring T "\nСмещения со знаком через пробел (например, 20 -5 =25): ")
            distances (cadstudio-ept:distances input))
      (if distances
        (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:multioffset (list distances))
        (if (/= input "") (prompt "\nИз списка не получились ненулевые смещения.")))))
  (princ)
)

(defun cadstudio-ept:override (object / value)
  (and (vlax-property-available-p object 'TextOverride)
       (setq value (vla-get-TextOverride object))
       (/= value "") (not (vl-string-search "<>" value)))
)

(defun cadstudio-ept:reset-dim (object)
  (if (cadstudio-ept:override object) (progn (vla-put-TextOverride object "") T))
)

(defun cadstudio-ept:color-dim (object color)
  (if (cadstudio-ept:override object) (progn (vla-put-Color object color) T))
)

(defun cadstudio-ept:delete-dim (object)
  (if (cadstudio-ept:override object) (progn (vla-Delete object) T))
)

(defun c:CSTDIMOVERRIDES (/ selected mode matching dim color confirm)
  (initget "Найти Цвет Сбросить Удалить _Find Color Reset Delete")
  (setq mode (getkword "\nРучные значения размеров [Найти/Цвет/Сбросить/Удалить] <Найти>: "))
  (if (member mode '("Color" "Reset" "Delete"))
    (progn
      (prompt "\nВыберите размеры для обработки: ")
      (if (setq selected (ssget '((0 . "DIMENSION"))))
        (cond
          ((= mode "Reset") (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:reset-dim nil))
          ((= mode "Color")
           (initget 6)
           (setq color (getint "\nИндекс цвета от 1 до 255 <1>: "))
           (if (not color) (setq color 1))
           (if (<= color 255)
             (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:color-dim (list color))
             (prompt "\nИндекс цвета должен быть от 1 до 255.")))
          (T
           (initget "Да Нет _Yes No")
           (setq confirm (getkword "\nУдалить выбранные размеры с ручным значением? [Да/Нет] <Нет>: "))
           (if (= confirm "Yes") (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:delete-dim nil))))))
    (progn
      (setq matching (ssadd)
            selected (ssget "_X" (list '(0 . "DIMENSION")
              (cons 410 (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model")))))
      (if selected
        (foreach dim (cadstudio-ept:objects selected)
          (if (cadstudio-ept:override dim) (ssadd (vlax-vla-object->ename dim) matching))))
      (sssetfirst nil (if (> (sslength matching) 0) matching))
      (prompt (strcat "\nРазмеров с подменённым значением: " (itoa (sslength matching)) "."))))
  (princ)
)

(defun cadstudio-ept:attributes-rotate (object angle tag / attribute changed)
  (if (= (vla-get-HasAttributes object) :vlax-true)
    (foreach attribute (vlax-invoke object 'GetAttributes)
      (if (or (= tag "") (= tag (strcase (vla-get-TagString attribute))))
        (progn
          (vla-put-Rotation attribute angle)
          (setq changed T)))))
  (if changed (vla-Update object))
  changed
)

(defun c:CSTATTRROTATE (/ selected angle tag)
  (prompt "\nВыберите блоки с атрибутами: ")
  (if (and (setq selected (ssget '((0 . "INSERT"))))
           (setq angle (getreal "\nНовый угол атрибутов в градусах: ")))
    (progn
      (setq tag (strcase (vl-string-trim " " (getstring T "\nТег атрибута (Enter: все теги): "))))
      (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:attributes-rotate (list (* pi (/ angle 180.0)) tag))))
  (princ)
)

(defun cadstudio-ept:text-property (object)
  (cond
    ((vlax-property-available-p object 'TextOverride T) 'TextOverride)
    ((and (vlax-property-available-p object 'TextString T)
          (or (/= (vla-get-ObjectName object) "AcDbMLeader")
              (= (vla-get-ContentType object) 2))) 'TextString))
)

(defun cadstudio-ept:append-text (object prefix suffix / property old)
  (if (setq property (cadstudio-ept:text-property object))
    (progn
      (setq old (vlax-get object property))
      (if (and (= property 'TextOverride) (= old "")) (setq old "<>"))
      (vlax-put object property (strcat prefix old suffix))
      T))
)

(defun c:CSTADDTEXT (/ selected prefix suffix)
  (prompt "\nВыберите текст, размеры или мультивыноски: ")
  (if (setq selected (ssget '((0 . "TEXT,MTEXT,DIMENSION,MULTILEADER"))))
    (progn
      (setq prefix (getstring T "\nПрефикс (Enter: пусто): ")
            suffix (getstring T "\nСуффикс (Enter: пусто): "))
      (if (or (/= prefix "") (/= suffix ""))
        (cadstudio-ept:each (cadstudio-eps:doc) selected 'cadstudio-ept:append-text (list prefix suffix)))))
  (princ)
)

(defun cadstudio-ept:move-center (object target)
  (vla-put-Alignment object 10)
  (vla-put-TextAlignmentPoint object (vlax-3d-point target))
  T
)

(defun cadstudio-ept:new-center-text (doc point text / object)
  (setq object (csfont:text (cadstudio-esp:space doc) text (vlax-3d-point point) (getvar "TEXTSIZE")))
  (cadstudio-ept:move-center object point)
  object
)

(defun c:CSTCENTERTEXT (/ doc mode first second target selected text)
  (setq doc (cadstudio-eps:doc))
  (initget "Создать Переместить _New Move")
  (setq mode (getkword "\nТекст по центру [Создать/Переместить] <Создать>: "))
  (if (and (setq first (getpoint "\nПервая опорная точка: "))
           (setq second (getpoint first "\nВторая опорная точка: ")))
    (progn
      (setq target (cadstudio-ept:mid (trans first 1 0) (trans second 1 0)))
      (if (= mode "Move")
        (progn
          (prompt "\nВыберите однострочный текст: ")
          (if (setq selected (ssget "_:S" '((0 . "TEXT"))))
            (if (= (sslength selected) 1)
              (cadstudio-ept:each doc selected 'cadstudio-ept:move-center (list target))
              (prompt "\nВыберите одну надпись."))))
        (if (/= (setq text (getstring T "\nНовый текст: ")) "")
          (cadstudio-eps:run doc 'cadstudio-ept:new-center-text (list doc target text))))))
  (princ)
)

(princ)

;;; Assemble editable tables and multileaders from AutoCAD entities.
;;; Requires the common helpers in the eplisp sheet and edit modules.

(vl-load-com)

(defun cadstudio-eta:segments (objects tolerance / object kind start end i a b middle result bad)
  (foreach object objects
    (setq kind (vla-get-ObjectName object))
    (cond
      ((= kind "AcDbLine")
       (setq result (cons (list (vlax-get object 'StartPoint) (vlax-get object 'EndPoint)) result)))
      ((member kind '("AcDbPolyline" "AcDb2dPolyline" "AcDb3dPolyline"))
       (setq start (vlax-curve-getStartParam object)
             end (vlax-curve-getEndParam object) i start)
       (if (and (numberp start) (numberp end))
         (while (< i (- end 1e-10))
           (setq a (vlax-curve-getPointAtParam object i)
                 b (vlax-curve-getPointAtParam object (min end (+ i 1.0)))
                 middle (vlax-curve-getPointAtParam object (min end (+ i 0.5))))
           (if (and a b middle (equal middle (cadstudio-ept:mid a b) tolerance))
             (setq result (cons (list a b) result))
             (setq bad T))
           (setq i (+ i 1.0)))
         (setq bad T)))))
  (if (not bad)
    (reverse (vl-remove-if '(lambda (pair) (equal (car pair) (cadr pair) tolerance)) result)))
)

(defun cadstudio-eta:local (point theta)
  (list (+ (* (car point) (cos theta)) (* (cadr point) (sin theta)))
        (- (* (cadr point) (cos theta)) (* (car point) (sin theta)))
        (caddr point))
)

(defun cadstudio-eta:borders (segments theta tolerance / segment a b dx dy z result bad)
  (setq z (caddar (car segments)))
  (foreach segment segments
    (setq a (cadstudio-eta:local (car segment) theta) b (cadstudio-eta:local (cadr segment) theta)
          dx (abs (- (car a) (car b))) dy (abs (- (cadr a) (cadr b))))
    (cond
      ((or (not (equal (caddr a) z tolerance)) (not (equal (caddr b) z tolerance)))
       (setq bad T))
      ((and (> dx tolerance) (<= dy tolerance))
       (setq result (cons (list 'Horizontal (/ (+ (cadr a) (cadr b)) 2.0)
                                (min (car a) (car b)) (max (car a) (car b))) result)))
      ((and (> dy tolerance) (<= dx tolerance))
       (setq result (cons (list 'Vertical (/ (+ (car a) (car b)) 2.0)
                                (min (cadr a) (cadr b)) (max (cadr a) (cadr b))) result)))
      (T (setq bad T))))
  (if (not bad) result)
)

(defun cadstudio-eta:coordinates (edges direction tolerance / edge values previous value unique)
  (foreach edge edges
    (if (= (car edge) direction) (setq values (cons (cadr edge) values))))
  (foreach value (vl-sort values '<)
    (if (or (not previous) (> (- value previous) tolerance))
      (setq unique (cons value unique) previous value)))
  (reverse unique)
)

(defun cadstudio-eta:covers (edges type at a b tolerance / low high end pieces edge)
  (setq low (min a b) high (max a b) end low)
  (foreach edge edges
    (if (and (= (car edge) type) (equal (cadr edge) at tolerance)
             (> (cadddr edge) (- low tolerance)) (< (caddr edge) (+ high tolerance)))
      (setq pieces (cons (cddr edge) pieces))))
  (setq pieces (vl-sort pieces '(lambda (a b)
    (if (= (car a) (car b)) (< (cadr a) (cadr b)) (< (car a) (car b))))))
  (while (and pieces (< end (- high tolerance)) (<= (caar pieces) (+ end tolerance)))
    (setq end (max end (cadar pieces)) pieces (cdr pieces)))
  (>= end (- high tolerance))
)

(defun cadstudio-eta:wall (edges direction at a b tolerance / low high)
  (setq low (min a b) high (max a b))
  (vl-some '(lambda (edge)
    (and (= (car edge) direction) (equal (cadr edge) at tolerance)
         (> (- (min high (cadddr edge)) (max low (caddr edge))) tolerance))) edges)
)

(defun cadstudio-eta:rectangle-valid (edges xs ys r0 c0 r1 c1 tolerance / left right top bottom r c ok)
  (setq left (nth c0 xs) right (nth (1+ c1) xs)
        top (nth r0 ys) bottom (nth (1+ r1) ys)
        ok (and (cadstudio-eta:covers edges 'Horizontal top left right tolerance)
                (cadstudio-eta:covers edges 'Horizontal bottom left right tolerance)
                (cadstudio-eta:covers edges 'Vertical left top bottom tolerance)
                (cadstudio-eta:covers edges 'Vertical right top bottom tolerance))
        c (1+ c0) r (1+ r0))
  (while (and ok (<= c c1))
    (if (cadstudio-eta:wall edges 'Vertical (nth c xs) top bottom tolerance) (setq ok nil))
    (setq c (1+ c)))
  (while (and ok (<= r r1))
    (if (cadstudio-eta:wall edges 'Horizontal (nth r ys) left right tolerance) (setq ok nil))
    (setq r (1+ r)))
  ok
)

(defun cadstudio-eta:rectangles (edges xs ys tolerance / rows cols r c r1 c1 rr cc seen result valid)
  (setq rows (1- (length ys)) cols (1- (length xs)) r 0 valid T)
  (while (and valid (< r rows))
    (setq c 0)
    (while (and valid (< c cols))
      (if (not (member (cons r c) seen))
        (progn
          (setq c1 c r1 r)
          (while (and (< (1+ c1) cols)
                      (not (cadstudio-eta:covers edges 'Vertical (nth (1+ c1) xs)
                        (nth r ys) (nth (1+ r) ys) tolerance)))
            (setq c1 (1+ c1)))
          (while (and (< (1+ r1) rows)
                      (not (cadstudio-eta:covers edges 'Horizontal (nth (1+ r1) ys)
                        (nth c xs) (nth (1+ c1) xs) tolerance)))
            (setq r1 (1+ r1)))
          (if (cadstudio-eta:rectangle-valid edges xs ys r c r1 c1 tolerance)
            (progn
              (setq rr r)
              (while (and valid (<= rr r1))
                (setq cc c)
                (while (and valid (<= cc c1))
                  (if (member (cons rr cc) seen)
                    (setq valid nil)
                    (setq seen (cons (cons rr cc) seen)))
                  (setq cc (1+ cc)))
                (setq rr (1+ rr)))
              (setq result (cons (list r c r1 c1) result)))
            (setq valid nil))))
      (setq c (1+ c)))
    (setq r (1+ r)))
  (if valid (reverse result))
)

(defun cadstudio-eta:locate (point rectangles xs ys tolerance / item match)
  (while (and rectangles (not match))
    (setq item (car rectangles) rectangles (cdr rectangles))
    (if (and (>= (car point) (- (nth (cadr item) xs) tolerance))
             (<= (car point) (+ (nth (1+ (cadddr item)) xs) tolerance))
             (<= (cadr point) (+ (nth (car item) ys) tolerance))
             (>= (cadr point) (- (nth (1+ (caddr item)) ys) tolerance)))
      (setq match (list (car item) (cadr item)))))
  match
)

(defun cadstudio-eta:contents (objects rectangles xs ys theta tolerance / object kind center loc data previous label)
  (foreach object objects
    (setq kind (vla-get-ObjectName object))
    (if (and (member kind '("AcDbText" "AcDbMText"))
             (setq center (cadstudio-ept:bbox object))
             (setq loc (cadstudio-eta:locate (cadstudio-eta:local (cadstudio-ept:mid (car center) (cadr center)) theta)
                                   rectangles xs ys tolerance)))
      (progn
        (setq previous (assoc loc data) label (vla-get-TextString object))
        (if previous
          (setq data (subst (cons loc (strcat (cdr previous) "\\P" label)) previous data))
          (setq data (cons (cons loc label) data))))))
  (reverse data)
)

(defun cadstudio-eta:table (doc point theta xs ys rectangles contents / rows cols table i item fonts)
  (setq rows (1- (length ys)) cols (1- (length xs))
        table (cadstudio-esp:track (vla-AddTable (cadstudio-esp:space doc) (vlax-3d-point point) rows cols
          (- (car ys) (cadr ys)) (- (cadr xs) (car xs)))))
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (vla-put-TitleSuppressed table :vlax-true)
  (vla-put-HeaderSuppressed table :vlax-true)
  (vla-put-Rows table rows)
  (vla-put-Columns table cols)
  (setq fonts (csfont:table table))
  (if (> cols 1)
    (vl-catch-all-apply 'vla-UnmergeCells (list table 0 0 0 (1- cols))))
  (setq i 0)
  (repeat cols
    (vla-SetColumnWidth table i (- (nth (1+ i) xs) (nth i xs)))
    (setq i (1+ i)))
  (setq i 0)
  (repeat rows
    (vla-SetRowHeight table i (- (nth i ys) (nth (1+ i) ys)))
    (setq i (1+ i)))
  (foreach item rectangles
    (if (or (/= (car item) (caddr item)) (/= (cadr item) (cadddr item)))
      (vla-MergeCells table (car item) (caddr item) (cadr item) (cadddr item))))
  (foreach item contents (csfont:cell table (caar item) (cadar item) (cdr item) fonts))
  (vla-put-RegenerateTableSuppressed table :vlax-false)
  (if (not (equal theta 0.0 1e-9)) (vla-Rotate table (vlax-3d-point point) theta))
  (vla-Update table)
  table
)

(defun cadstudio-eta:theta (/ a b axis)
  (initget "ПоСК ПоЛинии _UCS Line")
  (setq axis (getkword "\nОриентация сетки [ПоСК/ПоЛинии] <ПоСК>: "))
  (cond
    ((/= axis "Line")
     (cadstudio-esp:angle (trans '(0 0 0) 1 0) (trans '(1 0 0) 1 0)))
    ((and (setq a (getpoint "\nЛевый конец горизонтальной границы: "))
          (setq b (getpoint a "\nПравый конец горизонтальной границы: "))
          (not (equal a b 1e-9)))
     (cadstudio-esp:angle (trans a 1 0) (trans b 1 0))))
)

(defun c:CSTTABLEBUILD (/ selection objects tolerance theta edges xs ys rectangles contents point)
  (prompt "\nВыберите линии сетки и текст: ")
  (if (setq selection (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE,TEXT,MTEXT"))))
    (progn
      (setq objects (cadstudio-ept:objects selection))
      (initget 6)
      (setq tolerance (getreal "\nДопуск стыков границ <0.001>: "))
      (if (not tolerance) (setq tolerance 0.001))
      (if (setq theta (cadstudio-eta:theta))
        (if (and (setq edges (cadstudio-eta:borders (cadstudio-eta:segments objects tolerance) theta tolerance))
                 (setq xs (cadstudio-eta:coordinates edges 'Vertical tolerance))
                 (setq ys (reverse (cadstudio-eta:coordinates edges 'Horizontal tolerance)))
                 (cadr xs) (cadr ys)
                 (setq rectangles (cadstudio-eta:rectangles edges xs ys tolerance)))
          (progn
            (setq contents (cadstudio-eta:contents objects rectangles xs ys theta tolerance))
            (if (setq point (getpoint "\nВерхний левый угол новой таблицы: "))
              (if (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-eta:table
                  (list (cadstudio-eps:doc) (trans point 1 0) theta xs ys rectangles contents))
                (prompt (strcat "\nТаблица создана. Строк: " (itoa (1- (length ys)))
                                ", столбцов: " (itoa (1- (length xs))) ".")))))
          (prompt "\nНе распознана замкнутая прямоугольная сетка. Проверьте угол, стыки и объединённые ячейки.")))))
  (princ)
)

(defun cadstudio-eta:plain-cell (table row col / minrow maxrow mincol maxcol field state additional)
  (and (= (vla-IsMergedCell table row col 'minrow 'maxrow 'mincol 'maxcol) :vlax-false)
       (/= (vla-GetCellType table row col) 2)
       (or (not (vlax-method-applicable-p table 'GetHasFormula))
           (= (vla-GetHasFormula table row col 0) :vlax-false))
       (or (not (vlax-method-applicable-p table 'GetFieldId))
           (progn (setq field (vlax-invoke table 'GetFieldId row col))
                  (or (not field) (equal field 0) (equal field "0"))))
       (or (not (vlax-method-applicable-p table 'GetCellState))
           (progn (setq state (vla-GetCellState table row col)) (= (logand state 19) 0)))
       (or (not (vlax-method-applicable-p table 'GetContentType))
           (= (logand (vla-GetContentType table row col) 6) 0))
       (or (not (vlax-method-applicable-p table 'IsContentEditable))
           (= (vla-IsContentEditable table row col) :vlax-true))
       (or (not (vlax-method-applicable-p table 'GetTextString))
           (progn
             (setq additional (vl-catch-all-apply 'vla-GetTextString (list table row col 1)))
             (or (vl-catch-all-error-p additional) (= additional "")))))
)

(defun cadstudio-eta:sort-rows (table first last key firstcol lastcol columns / i j row col values content score records valid)
  (setq i first valid T)
  (while (and valid (<= i last))
    (setq j firstcol values nil)
    (while (and valid (<= j lastcol))
      (setq row (if columns j i) col (if columns i j))
      (if (cadstudio-eta:plain-cell table row col)
        (setq values (cons (cons (vla-GetText table row col) (vla-GetValue table row col 0)) values))
        (setq valid nil))
      (setq j (1+ j)))
    (if valid
      (progn
        (setq values (reverse values)
              content (vl-string-trim " " (car (nth (- key firstcol) values)))
              score (distof (vl-string-translate "," "." content) 2)
              records (cons (list i (if (numberp score) score (strcase content)) values) records))))
    (setq i (1+ i)))
  (if valid (reverse records))
)

(defun cadstudio-eta:compare-base (x y)
  (cond ((and (numberp x) (numberp y)) (< x y))
        ((numberp x) T) ((numberp y) nil)
        (T (< x y)))
)

(defun cadstudio-eta:compare (a b descending)
  (if (equal (cadr a) (cadr b))
    (< (car a) (car b))
    (if descending (cadstudio-eta:compare-base (cadr b) (cadr a))
      (cadstudio-eta:compare-base (cadr a) (cadr b))))
)

(defun cadstudio-eta:sort-copy (table point records first firstcol columns / clone i j item content)
  (setq clone (cadstudio-esp:track (vla-Copy table)) i first)
  (vla-put-InsertionPoint clone (vlax-3d-point point))
  (vla-put-RegenerateTableSuppressed clone :vlax-true)
  (foreach item records
    (setq j firstcol)
    (foreach content (caddr item)
      (vla-SetValue clone (if columns j i) (if columns i j) 0 (cdr content))
      (setq j (1+ j)))
    (setq i (1+ i)))
  (vla-put-RegenerateTableSuppressed clone :vlax-false)
  (vla-Update clone)
  clone
)

(defun cadstudio-eta:index (message default lower upper / value)
  (initget 6)
  (setq value (getint (strcat "\n" message " <" (itoa default) ">: ")))
  (if (not value) (setq value default))
  (if (and (>= value lower) (<= value upper))
    (1- value)
    (progn (prompt (strcat "\nДопустимый диапазон: " (itoa lower) " - " (itoa upper) ".")) nil))
)

(defun c:CSTTABLESORT (/ pick table dir columns top rows cols start last limit low high key descending records point result)
  (if (and (setq pick (entsel "\nВыберите таблицу: "))
           (= (cdr (assoc 0 (entget (car pick)))) "ACAD_TABLE"))
    (progn
      (setq table (vlax-ename->vla-object (car pick))
            rows (vla-get-Rows table) cols (vla-get-Columns table)
            top (+ (if (= (vla-get-TitleSuppressed table) :vlax-true) 0 1)
                   (if (= (vla-get-HeaderSuppressed table) :vlax-true) 0 1)))
      (initget "Строки Столбцы _Rows Columns")
      (setq dir (getkword "\nЧто переставлять [Строки/Столбцы] <Строки>: ")
            columns (= dir "Columns") limit (if columns cols rows)
            low (if columns top 0) high (1- (if columns rows cols)))
      (if (and (<= low high)
               (setq start (cadstudio-eta:index (if columns "Первый столбец" "Первая строка")
                                (if columns 1 (min rows (1+ top))) 1 limit))
               (setq last (cadstudio-eta:index (if columns "Последний столбец" "Последняя строка")
                                limit (1+ start) limit))
               (setq key (cadstudio-eta:index (if columns "Номер строки с ключом" "Номер столбца с ключом")
                                  (1+ low) (1+ low) (1+ high))))
        (progn
          (initget "Возрастание Убывание _Ascending Descending")
          (setq descending (= (getkword "\nПорядок [Возрастание/Убывание] <Возрастание>: ") "Descending")
                result (vl-catch-all-apply 'cadstudio-eta:sort-rows (list table start last key low high columns)))
          (if (and result (not (vl-catch-all-error-p result)))
            (progn
              (setq records (vl-sort result '(lambda (a b) (cadstudio-eta:compare a b descending))))
              (if (setq point (getpoint "\nВерхний левый угол отсортированной копии: "))
                (if (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-eta:sort-copy
                    (list table (trans point 1 0) records start low columns))
                  (prompt "\nОтсортированная копия создана."))))
            (prompt "\nВыберите область с обычными текстовыми ячейками без объединений, полей или формул.")))))
    (if pick (prompt "\nВыбранный объект должен быть таблицей AutoCAD.")))
  (princ)
)

(defun cadstudio-eta:number-cells (table fixed first last columns / i row col records valid)
  (setq i first valid T)
  (while (and valid (<= i last))
    (setq row (if columns fixed i) col (if columns i fixed))
    (if (cadstudio-eta:plain-cell table row col)
      (setq records (cons (list row col (vla-GetValue table row col 0)) records))
      (setq valid nil))
    (setq i (1+ i)))
  (if valid (reverse records))
)

(defun cadstudio-eta:number-write (table cells start step prefix suffix / result item changed failed previous count)
  (setq previous (vla-get-RegenerateTableSuppressed table) count 0)
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (while (and cells (not failed))
    (setq item (car cells) cells (cdr cells)
          result (vl-catch-all-apply 'vla-SetText (list table (car item) (cadr item)
            (strcat prefix (itoa start) suffix))))
    (if (vl-catch-all-error-p result)
      (setq failed T)
      (setq changed (cons item changed) start (+ start step) count (1+ count))))
  (if failed
    (foreach item changed
      (vl-catch-all-apply 'vla-SetValue (list table (car item) (cadr item) 0 (caddr item)))))
  (vla-put-RegenerateTableSuppressed table previous)
  (vla-Update table)
  (if failed nil count)
)

(defun c:CSTTABLENUM (/ pick table rows cols mode columns fixed first last limit top cells start step prefix suffix count)
  (if (and (setq pick (entsel "\nВыберите таблицу: "))
           (= (cdr (assoc 0 (entget (car pick)))) "ACAD_TABLE"))
    (progn
      (setq table (vlax-ename->vla-object (car pick)) rows (vla-get-Rows table) cols (vla-get-Columns table)
            top (+ (if (= (vla-get-TitleSuppressed table) :vlax-true) 0 1)
                   (if (= (vla-get-HeaderSuppressed table) :vlax-true) 0 1)))
      (initget "ПоСтолбцу ПоСтроке _Down Across")
      (setq mode (getkword "\nНаправление [ПоСтолбцу/ПоСтроке] <ПоСтолбцу>: ")
            columns (= mode "Across") limit (if columns cols rows))
      (if (and (setq fixed (cadstudio-eta:index (if columns "Номер строки" "Номер столбца")
                              (if columns (min rows (1+ top)) 1) 1 (if columns rows cols)))
               (setq first (cadstudio-eta:index (if columns "Первый столбец" "Первая строка")
                              (if columns 1 (min rows (1+ top))) 1 limit))
               (setq last (cadstudio-eta:index (if columns "Последний столбец" "Последняя строка")
                              limit (1+ first) limit)))
        (progn
          (setq cells (vl-catch-all-apply 'cadstudio-eta:number-cells (list table fixed first last columns)))
          (if (and cells (not (vl-catch-all-error-p cells)))
            (progn
              (setq start (getint "\nНачальный номер <1>: "))
              (initget 2)
              (setq step (getint "\nШаг нумерации <1>: ")
                    prefix (getstring T "\nПрефикс (Enter: пусто): ")
                    suffix (getstring T "\nСуффикс (Enter: пусто): ")
                    count (cadstudio-eps:run (cadstudio-eps:doc) 'cadstudio-eta:number-write
                      (list table cells (if start start 1) (if step step 1) prefix suffix)))
              (if count (prompt (strcat "\nЗаполнено ячеек: " (itoa count) "."))
                (prompt "\nВ выбранном диапазоне не удалось записать номера.")))
            (prompt "\nВыберите доступные ячейки без объединений, полей или формул.")))))
    (if pick (prompt "\nВыбранный объект должен быть таблицей AutoCAD.")))
  (princ)
)

(defun cadstudio-eta:touches (point segments tolerance / segment result)
  (foreach segment segments
    (if (or (equal point (car segment) tolerance) (equal point (cadr segment) tolerance))
      (setq result (cons segment result))))
  result
)

(defun cadstudio-eta:chain (segments tolerance / segment item start point options next path valid pool)
  (setq pool segments)
  (while (and pool (not start))
    (setq item (car pool) pool (cdr pool))
    (foreach point item
      (if (= 1 (length (cadstudio-eta:touches point segments tolerance))) (setq start point))))
  (setq path (if start (list start)) point start valid (not (null start)))
  (while (and valid segments)
    (setq options (cadstudio-eta:touches point segments tolerance))
    (if (= (length options) 1)
      (progn
        (setq segment (car options)
              next (if (equal point (car segment) tolerance) (cadr segment) (car segment))
              path (cons next path) point next
              segments (vl-remove segment segments)))
      (setq valid nil)))
  (if valid (reverse path))
)

(defun cadstudio-eta:leader (doc text points arrow / object layer index values point)
  (setq index 0 layer (vla-get-Name (cadstudio-esp:layer doc "СПДС_Выноски")))
  (foreach point points (setq values (append values point)))
  (setq object (cadstudio-esp:track (vla-AddMLeader (cadstudio-esp:space doc) (cadstudio-esp:array vlax-vbDouble values) index)))
  (vla-put-Layer object layer)
  (vla-put-ContentType object 2)
  (vla-put-TextStyleName object (csfont:for-text (vla-get-TextString text) nil))
  (vla-put-TextString object (vla-get-TextString text))
  (vla-put-TextHeight object (vla-get-Height text))
  (vla-put-ArrowheadType object arrow)
  (vla-put-ArrowheadSize object (vla-get-Height text))
  (if (vlax-property-available-p object 'DogLegged T) (vla-put-DogLegged object :vlax-false))
  (if (vlax-property-available-p object 'TextRotation T)
    (vla-put-TextRotation object (vla-get-Rotation text)))
  ;; Native landing settings can move the endpoint when applied to a new leader.
  (vla-SetLeaderLineVertices object index (cadstudio-esp:array vlax-vbDouble values))
  object
)

(defun cadstudio-eta:leader-selection (/ selected item texts curves)
  (setq selected (ssget "_I" '((0 . "LINE,LWPOLYLINE,POLYLINE,TEXT,MTEXT"))))
  (if selected
    (progn
      (foreach item (cadstudio-ept:objects selected)
        (if (member (vla-get-ObjectName item) '("AcDbText" "AcDbMText"))
          (setq texts (cons item texts))
          (setq curves (cons item curves))))
      (sssetfirst nil nil)))
  (list (if (= (length texts) 1) (car texts)) (reverse curves))
)

(defun c:CSTLEADERBUILD (/ pick text selection objects parts points near marker arrow origin delta center)
  (setq objects (cadstudio-eta:leader-selection) text (car objects))
  (if (or text
          (and (setq pick (entsel "\nВыберите текст будущей выноски: "))
               (member (cdr (assoc 0 (entget (car pick)))) '("TEXT" "MTEXT"))
               (setq text (vlax-ename->vla-object (car pick)))))
    (progn
      (setq objects (cadr objects))
      (if (not objects)
        (progn
          (prompt "\nВыберите одну цепочку отрезков или полилиний выноски: ")
          (if (setq selection (ssget '((0 . "LINE,LWPOLYLINE,POLYLINE"))))
            (setq objects (cadstudio-ept:objects selection)))))
      (if (and objects (setq parts (cadstudio-eta:segments objects 0.001))
               (setq points (cadstudio-eta:chain parts 0.001)))
        (progn
          (setq near (getpoint "\nУкажите конец со стрелкой (Enter: дальний от текста конец): "))
          (if near
            (progn (setq near (trans near 1 0))
              (if (< (distance near (last points)) (distance near (car points)))
                (setq points (reverse points))))
            (progn
              (setq center (cadstudio-ept:bbox text))
              (if (and center
                       (< (distance (cadstudio-ept:mid (car center) (cadr center)) (car points))
                          (distance (cadstudio-ept:mid (car center) (cadr center)) (last points))))
                (setq points (reverse points)))))
          (initget "Стрелка Точка Без _Arrow Dot None")
          (setq marker (getkword "\nУказатель [Стрелка/Точка/Без] <Стрелка>: ")
                arrow (cond ((= marker "Dot") 3) ((= marker "None") 19) (T 0))
                origin (getpoint "\nНовое положение полки (Enter: оставить на месте): "))
          (if origin
            (progn (setq delta (mapcar '- (trans origin 1 0) (last points)))
              (setq points (mapcar '(lambda (p) (mapcar '+ p delta)) points))))
          (if (cadstudio-esp:build (cadstudio-eps:doc) 'cadstudio-eta:leader (list (cadstudio-eps:doc) text points arrow))
            (prompt "\nРедактируемая мультивыноска создана.")))
        (if objects (prompt "\nЛинии должны образовывать одну непрерывную цепочку без ветвей."))))
    (if pick (prompt "\nВыберите текстовый объект или многострочный текст.")))
  (princ)
)

(princ)

;;; Independent text transfer and numbered copying for eplisp.
(vl-load-com)

(defun cadstudio-epx:text-location (pick / object property row col point direction hit)
  (setq object (vlax-ename->vla-object (car pick)))
  (cond
    ((= (vla-get-ObjectName object) "AcDbTable")
     (setq point (trans (cadr pick) 1 0)
           direction (trans '(0.0 0.0 -1.0) 2 0 T)
           hit (vl-catch-all-apply 'vla-HitTest
                 (list object (vlax-3d-point point) (vlax-3d-point direction) 'row 'col)))
     (if (and (not (vl-catch-all-error-p hit)) (= hit :vlax-true)
              (cadstudio-eta:plain-cell object row col))
       (list object nil row col)))
    ((setq property (cadstudio-ept:text-property object)) (list object property)))
)

(defun cadstudio-epx:dimension-text (object text / value kind precision factor displayed marker)
  (if (or (= text "") (vl-string-search "<>" text))
    (progn
      (setq value (vla-get-Measurement object)
            kind (vla-get-ObjectName object)
            precision (if (vlax-property-available-p object 'PrimaryUnitsPrecision)
                        (vla-get-PrimaryUnitsPrecision object) (getvar "LUPREC"))
            factor (if (vlax-property-available-p object 'LinearScaleFactor)
                     (abs (vla-get-LinearScaleFactor object)) 1.0)
            displayed (if (wcmatch kind "*Angular*")
                        (angtos value 0 precision) (rtos (* value factor) 2 precision)))
      (if (= text "")
        displayed
        (progn
          (setq marker (vl-string-search "<>" text))
          (strcat (substr text 1 marker) displayed (substr text (+ marker 3))))))
    text)
)

(defun cadstudio-epx:text-read (location / object property)
  (setq object (car location) property (cadr location))
  (cond
    ((= property 'TextOverride) (cadstudio-epx:dimension-text object (vla-get-TextOverride object)))
    (property (vlax-get object property))
    (T (vla-GetText object (nth 2 location) (nth 3 location))))
)

(defun cadstudio-epx:text-write (location text / object property)
  (setq object (car location) property (cadr location))
  (if property
    (vlax-put object property text)
    (vla-SetText object (nth 2 location) (nth 3 location) text))
  (vla-Update object)
)

(defun cadstudio-epx:same-location (a b)
  (and (= (vla-get-Handle (car a)) (vla-get-Handle (car b)))
       (equal (cdr a) (cdr b)))
)

(defun cadstudio-epx:text-transfer (doc source destination remove / value old result erased)
  (if (and (not (cadstudio-epx:same-location source destination))
           (cadstudio-ept:unlocked doc (car destination))
           (or (not remove) (cadstudio-ept:unlocked doc (car source))))
    (progn
      (setq value (cadstudio-epx:text-read source)
            old (if (cadr destination)
                  (vlax-get (car destination) (cadr destination)) (cadstudio-epx:text-read destination)))
      (if (and (not (vl-string-search "%<" old))
               (not (vl-string-search "%<" value))
               (or (/= (vla-get-ObjectName (car destination)) "AcDbText")
                   (not (vl-string-search "\\" value))))
        (progn
          (vla-StartUndoMark doc)
          (setq result (vl-catch-all-apply 'cadstudio-epx:text-write (list destination value)))
          (if (and remove (not (vl-catch-all-error-p result)))
            (setq erased (if (cadr source)
                           (vl-catch-all-apply 'vla-Delete (list (car source)))
                           (vl-catch-all-apply 'cadstudio-epx:text-write (list source "")))))
          (if (or (vl-catch-all-error-p result) (vl-catch-all-error-p erased))
            (progn (vl-catch-all-apply 'cadstudio-epx:text-write (list destination old)) (setq result nil))
            (setq result T))
          (vla-EndUndoMark doc)
          result))))
)

(defun c:CSTTEXTTRANSFER (/ mode remove pick target src dst outcome count)
  (initget "Копия Перенос _Copy Move")
  (setq mode (getkword "\nСодержимое [Копия/Перенос с удалением источника] <Копия>: ")
        remove (= mode "Move") count 0)
  (while (setq pick (entsel "\nВыберите источник: текст, размер, выноска или ячейка (Enter: завершить): "))
    (if (setq src (cadstudio-epx:text-location pick))
      (progn
        (setq target (entsel "\nВыберите объект или ячейку, куда вставить содержимое: "))
        (if (and target (setq dst (cadstudio-epx:text-location target)))
          (progn
            (setq outcome (vl-catch-all-apply 'cadstudio-epx:text-transfer (list (cadstudio-eps:doc) src dst remove)))
            (if (and outcome (not (vl-catch-all-error-p outcome)))
              (setq count (1+ count))
              (prompt "\nПара пропущена: проверьте тип объекта и доступность для записи.")))
          (prompt "\nПриёмник не выбран или не поддерживается.")))
      (prompt "\nИсточник не поддерживается. Для таблицы укажите обычную ячейку.")))
  (prompt (strcat "\nОбработано пар: " (itoa count) "."))
  (princ)
)

(defun cadstudio-epx:digit (character)
  (and (/= character "") (wcmatch character "#"))
)

(defun cadstudio-epx:number-parts (text / i first start dot character decimal token result)
  (setq i 1)
  (while (<= i (strlen text))
    (setq character (substr text i 1))
    (if (or (cadstudio-epx:digit character)
            (and (= character "-") (cadstudio-epx:digit (substr text (1+ i) 1))
                 (or (= i 1) (member (substr text (1- i) 1) '(" " "(" "=")))))
      (progn
        (setq first i dot nil decimal "." start (if (= character "-") (1+ i) i) i start)
        (while (cadstudio-epx:digit (substr text i 1)) (setq i (1+ i)))
        (if (and (member (substr text i 1) '("." ","))
                 (cadstudio-epx:digit (substr text (1+ i) 1)))
          (progn
            (setq dot i decimal (substr text i 1) i (1+ i))
            (while (cadstudio-epx:digit (substr text i 1)) (setq i (1+ i)))))
        (setq token (substr text first (- i first))
              result (cons (list first i (atof (vl-string-translate "," "." token))
                                 (- (if dot dot i) start)
                                 (if dot (- i dot 1) 0) decimal token)
                           result)))
      (setq i (1+ i))))
  (reverse result)
)

(defun cadstudio-epx:format-number (value width precision decimal trim / raw dot whole frac)
  (setq raw (vl-string-translate "," "." (rtos (abs value) 2 precision))
        dot (vl-string-search "." raw)
        whole (if dot (substr raw 1 dot) raw)
        frac (if dot (substr raw (+ dot 2)) ""))
  (while (< (strlen whole) width) (setq whole (strcat "0" whole)))
  (while (< (strlen frac) precision) (setq frac (strcat frac "0")))
  (if trim (setq frac (vl-string-right-trim "0" frac)))
  (strcat (if (and (< value 0.0) (/= (atof (strcat whole "." frac)) 0.0)) "-" "")
          whole (if (= frac "") "" (strcat decimal frac)))
)

(defun cadstudio-epx:precision (default / value)
  (setq default (min 8 default))
  (initget 4)
  (setq value (getint (strcat "\nЗнаков после запятой, от 0 до 8 <" (itoa default) ">: ")))
  (while (and value (> value 8))
    (initget 4)
    (setq value (getint "\nВведите число от 0 до 8: ")))
  (if value value default)
)

(defun cadstudio-epx:block-tag (object / tags pair index selected)
  (if (= (vla-get-HasAttributes object) :vlax-true)
    (progn
      (setq tags (reverse (cadstudio-eps:attributes object)))
      (if (> (length tags) 1)
        (progn
          (setq index 0)
          (foreach pair tags
            (prompt (strcat "\n" (itoa (setq index (1+ index))) ". " (car pair))))
          (setq selected (cadstudio-eta:index "\nНомер атрибута" 1 1 (length tags))))
        (setq selected 0))
      (if tags (nth selected tags))))
)

(defun cadstudio-epx:curve-elements (entity end count distance vertices closed offset / i limit at p tangent placements)
  (setq i 0 limit (if vertices (fix (vlax-curve-getEndParam entity)) (1- count)))
  (while (and (<= i limit)
              (or vertices (<= (* i distance) (+ end 1e-8)))
              (or (not closed) (< i limit) (not vertices)))
    (setq at (if vertices i (vlax-curve-getParamAtDist entity (min end (* i distance))))
          p (if at (vlax-curve-getPointAtParam entity at))
          tangent (if at (vlax-curve-getFirstDeriv entity at)))
    (if (and p (or vertices (not (and closed (> i 0) (equal (* i distance) end 1e-8)))))
      (setq placements
        (cons (list (mapcar '+ p offset)
                    (if (and tangent (> (+ (abs (car tangent)) (abs (cadr tangent))) 1e-12))
                      (angle '(0.0 0.0 0.0) tangent) 0.0))
              placements)))
    (setq i (1+ i)))
  (reverse placements)
)

(defun cadstudio-epx:route (/ pick entity end mode closed count distance offset turn kind result)
  (if (setq pick (entsel "\nВыберите линию, полилинию или другую кривую: "))
    (progn
      (setq entity (car pick) kind (cdr (assoc 0 (entget entity)))
            end (vl-catch-all-apply 'vlax-curve-getEndPoint (list entity)))
      (if (or (vl-catch-all-error-p end) (not end))
        (prompt "\nВыбранный объект не является кривой.")
        (progn
          (setq end (vlax-curve-getDistAtParam entity (vlax-curve-getEndParam entity))
                closed (vlax-curve-isClosed entity))
          (if (> end 1e-8)
            (progn
              (initget "Шаг Деление Вершины _Spacing Divide Vertices")
              (setq mode (getkword "\nРазмещение [Шаг/Деление/Вершины] <Шаг>: "))
              (cond
                ((= mode "Divide")
                 (setq count (1+ (cadstudio-eta:index "\nКоличество копий" 5 2 10000))
                       distance (/ end (if closed count (1- count)))))
                ((= mode "Vertices")
                 (if (not (member kind '("LWPOLYLINE" "POLYLINE")))
                   (prompt "\nДля размещения в вершинах нужна полилиния.")
                   (setq count (1+ (fix (vlax-curve-getEndParam entity))))))
                (T (initget 7) (setq distance (getdist "\nРасстояние между копиями: ")
                                    count (if (< (/ end distance) 10001) (1+ (fix (/ end distance))) 10001))))
              (if (and count (<= count 10000))
                (progn
                  (setq offset (getpoint "\nСмещение от кривой в текущей ПСК (Enter: 0,0): "))
                  (initget "Исходная Вдоль Влево Вправо _Same Along Left Right")
                  (setq turn (getkword "\nОриентация [Исходная/Вдоль/Влево/Вправо] <Исходная>: ")
                        result (cadstudio-epx:curve-elements entity end count distance (= mode "Vertices") closed
                                 (if offset (trans offset 1 0 T) '(0.0 0.0 0.0))))
                  (list result turn))
                (if count (prompt "\nПредел одной операции: 10000 копий.")))))))))
)

(defun cadstudio-epx:make-copy (object property tag text base placement turn / copy target rotation)
  (setq copy (vla-Copy object) cadstudio-epx:made (cons copy cadstudio-epx:made)
        target (vlax-3d-point (car placement)))
  (vla-Move copy (vlax-3d-point base) target)
  (if (and turn (/= turn "Same"))
    (progn
      (setq rotation (+ (cadr placement) (cond ((= turn "Left") (/ pi 2.0))
                                               ((= turn "Right") (- (/ pi 2.0))) (T 0.0))))
      (if (vlax-property-available-p copy 'Rotation)
        (setq rotation (- rotation (vla-get-Rotation copy))))
      (vla-Rotate copy target rotation)))
  (if tag (cadstudio-eps:set-values copy (list (cons tag text))) (vlax-put copy property text))
  (vla-Update copy)
)

(defun cadstudio-epx:copy-sequence (doc object property tag prefix suffix width precision decimal trim start step base placements turn
                          / cadstudio-epx:made text result item count)
  (setq count 0 result T)
  (vla-StartUndoMark doc)
  (while (and result placements)
    (setq item (car placements)
          text (strcat prefix (cadstudio-epx:format-number (+ start (* count step)) width precision decimal trim) suffix)
          result (vl-catch-all-apply 'cadstudio-epx:make-copy (list object property tag text base item turn)))
    (if (vl-catch-all-error-p result)
      (progn
        (foreach item cadstudio-epx:made (vl-catch-all-apply 'vla-Delete (list item)))
        (prompt (strcat "\nКопии отменены: " (vl-catch-all-error-message result)))
        (setq result nil))
      (setq count (1+ count) placements (cdr placements) result T)))
  (vla-EndUndoMark doc)
  (if result count 0)
)

(defun c:CSTNUMBERCOPY (/ pick object property tagpair text parts part index start step width precision prefix suffix
                        trim mode base point placements route turn count)
  (if (setq pick (entsel "\nВыберите текст, мультивыноску или блок с атрибутами: "))
    (progn
      (setq object (vlax-ename->vla-object (car pick))
            property (cadstudio-ept:text-property object))
      (cond
        ((= (vla-get-ObjectName object) "AcDbBlockReference")
         (if (setq tagpair (cadstudio-epx:block-tag object)) (setq text (vla-get-TextString (cdr tagpair)))))
        ((= property 'TextString) (setq text (vlax-get object property))))
      (if (and text (not (vl-string-search "%<" text))
               (not (vl-string-search "\\" text)) (setq parts (cadstudio-epx:number-parts text)))
        (if (cadstudio-ept:unlocked (cadstudio-eps:doc) object)
          (progn
            (setq index 0)
            (if (cdr parts)
              (foreach part parts (prompt (strcat "\n" (itoa (setq index (1+ index))) ". " (nth 6 part)))))
            (setq part (nth (if (cdr parts) (cadstudio-eta:index "\nНомер изменяемого числа" 1 1 (length parts)) 0) parts)
                  start (getreal (strcat "\nПервое число в копиях <" (nth 6 part) ">: ")))
            (if (not start) (setq start (nth 2 part)))
            (setq step (getreal "\nШаг нумерации <1>: "))
            (if (not step) (setq step 1.0))
            (setq width (1+ (cadstudio-eta:index "\nМинимум цифр до запятой" (min 16 (nth 3 part)) 1 16))
                  precision (cadstudio-epx:precision (nth 4 part)))
            (initget "Сохранить Заменить _Keep Replace")
            (if (= (getkword "\nТекст вокруг числа [Сохранить/Заменить] <Сохранить>: ") "Replace")
              (setq prefix (getstring T "\nПрефикс (Enter: пусто): ")
                    suffix (getstring T "\nСуффикс (Enter: пусто): "))
              (setq prefix (substr text 1 (1- (car part))) suffix (substr text (cadr part))))
            (initget "Да Нет _Yes No")
            (setq trim (= (getkword "\nУбирать конечные нули после запятой [Да/Нет] <Нет>: ") "Yes"))
            (initget "Точки Кривая _Points Curve")
            (setq mode (getkword "\nРазмещение копий [Точки/Кривая] <Точки>: "))
            (if (setq base (getpoint "\nБазовая точка исходного объекта: "))
              (progn
                (setq base (trans base 1 0))
                (if (= mode "Curve")
                  (if (setq route (cadstudio-epx:route))
                    (setq placements (car route) turn (cadr route)))
                  (progn
                    (while (setq point (getpoint (trans base 0 1) "\nТочка копии (Enter: создать копии): "))
                      (setq placements (cons (list (trans point 1 0) 0.0) placements)))
                    (setq placements (reverse placements))))
                (if placements
                  (progn
                    (setq count (cadstudio-epx:copy-sequence (cadstudio-eps:doc) object property (car tagpair)
                                  prefix suffix width precision (nth 5 part) trim start step base placements turn))
                    (prompt (strcat "\nСоздано копий: " (itoa count) ".")))))))
          (prompt "\nИсходный объект находится на заблокированном слое."))
        (prompt "\nНужен поддерживаемый объект с числом в обычном тексте без полей и кодов оформления."))))
  (princ)
)

(princ)

;;; Opens the title-block editor inside AutoCAD without writing to the drawing.
(defun cadstudio-open (tool / result)
  (setq result (vl-catch-all-apply 'CadStudioShowTool (list (if tool tool ""))))
  (if (vl-catch-all-error-p result)
    (prompt "\nПанель не загрузилась. Открой её кнопкой «Панель чертежей» на вкладке «Чертежи»."))
  (princ)
)

(defun c:CADSTUDIOOPEN ()
  (cadstudio-open nil)
)

;; The floating search palette can invoke these by name as well as the ribbon.
(defun c:CSTSELSIM () (command "_.SELECTSIMILAR") (princ))
(defun c:CSTCALC () (command "_.QUICKCALC") (princ))
(defun c:CSTDWGBASE () (command "_.ADCENTER") (princ))

;;; Independent length measurements for AutoCAD.

(defun cadstudio:length (entity / end length)
  (setq end (vl-catch-all-apply 'vlax-curve-getEndParam (list entity)))
  (if (and end (not (vl-catch-all-error-p end)))
    (progn
      (setq length (vl-catch-all-apply 'vlax-curve-getDistAtParam (list entity end)))
      (if (and (numberp length) (>= length 0.0)) length)))
)

(defun cadstudio:collect-lengths (selection / index entity kind old length result)
  (setq index 0)
  (while (< index (sslength selection))
    (setq entity (ssname selection index)
          kind (cdr (assoc 0 (entget entity)))
          length (cadstudio:length entity)
          index (1+ index))
    (if length
      (if (setq old (assoc kind result))
        (setq result (subst (list kind (1+ (cadr old)) (+ length (caddr old))) old result))
        (setq result (cons (list kind 1 length) result)))))
  (reverse result)
)

(defun c:CADSTUDIOLENGTH (/ filter selection result factor scale decimals entry sum label point)
  (vl-load-com)
  (setq filter '((0 . "LINE,LWPOLYLINE,POLYLINE,CIRCLE,ARC,ELLIPSE,SPLINE")))
  (if (setq selection (or (ssget "_I" filter) (ssget filter)))
    (if (setq result (cadstudio:collect-lengths selection))
      (progn
        (initget 6)
        (setq factor (getreal "\nМножитель <1>: "))
        (initget 6)
        (setq scale (getreal "\nЗнаменатель масштаба <1>: ")
              factor (/ (if factor factor 1.0) (if scale scale 1.0))
              decimals (getvar "LUPREC")
              sum 0.0)
        (foreach entry result
          (setq sum (+ sum (caddr entry)))
          (prompt (strcat "\n" (car entry) " | " (itoa (cadr entry)) " | "
                          (rtos (* (caddr entry) factor) 2 decimals))))
        (setq label (strcat "Сумма длин: " (rtos (* sum factor) 2 decimals)))
        (prompt (strcat "\n" label))
        (initget "Да Нет _Yes No")
        (if (and (= "Yes" (getkword "\nВставить результат в чертёж [Да/Нет] <Нет>: "))
                 (setq point (getpoint "\nТочка вставки надписи: ")))
          (entmake
            (list '(0 . "TEXT") (cons 10 (trans point 1 0)) (cons 40 (getvar "TEXTSIZE"))
                  (cons 7 (csfont:for-text label nil)) (cons 1 label)))))
      (prompt "\nСреди выбранных объектов нет измеряемых кривых.")))
  (princ)
)

;;; CADSTUDIOLAYERORDER. Manual draw order from back to front.

(defun cadlo:record ()
  (dictsearch (namedobjdict) "CADSTUDIO_LAYER_ORDER")
)

(defun cadlo:load (/ item entity data result)
  (foreach item (cadlo:record)
    (if (and (= (car item) 1)
             (setq entity (handent (cdr item)))
             (setq data (entget entity))
             (= (cdr (assoc 0 data)) "LAYER"))
      (setq result (cons (cdr (assoc 2 data)) result))
    )
  )
  (reverse result)
)

(defun cadlo:save (names / data name layer record dictionary key previous entity)
  (foreach name names
    (if (setq layer (tblobjname "LAYER" name))
      (setq data (cons (cons 1 (cdr (assoc 5 (entget layer)))) data))
    )
  )
  (setq data (reverse data))
  (setq dictionary (namedobjdict) key "CADSTUDIO_LAYER_ORDER" record (cadlo:record))
  (cond
    ((equal data (vl-remove-if-not '(lambda (pair) (= (car pair) 1)) record)) T)
    ((setq entity (entmakex (append '((0 . "XRECORD") (100 . "AcDbXrecord") (280 . 1)) data)))
     (setq previous (if record (dictremove dictionary key)))
     (if (and (or (not record) previous) (dictadd dictionary key entity))
       (progn (if previous (entdel previous)) T)
       (progn (if previous (dictadd dictionary key previous)) (entdel entity) nil)
     )
    )
  )
)

(defun cadlo:space ()
  (if (or (= (getvar "TILEMODE") 1) (> (getvar "CVPORT") 1)) "Model" (getvar "CTAB"))
)

(defun cadlo:literal (value / i char result)
  (setq i 1 result "")
  (repeat (strlen value)
    (setq char (substr value i 1) i (1+ i))
    (if (member char '("`" "#" "@" "." "*" "?" "~" "[" "]" "-" ","))
      (setq result (strcat result "`"))
    )
    (setq result (strcat result char))
  )
  result
)

(defun cadlo:select (name space)
  (ssget "_X" (list '(0 . "~VIEWPORT") (cons 8 (cadlo:literal name)) (cons 410 (cadlo:literal space))))
)

(defun cadlo:prompt-layers (by-object / name picked layer names finished)
  (prompt "\nУкажи слои по порядку от заднего к переднему. Enter завершает список.")
  (while (not finished)
    (setq name (if by-object
                 (if (setq picked (entsel "\nВыбери объект слоя: "))
                   (cdr (assoc 8 (entget (car picked))))
                 )
                 (getstring T "\nИмя слоя: ")
               ))
    (cond
      ((or (not name) (= name "")) (setq finished T))
      ((setq layer (tblsearch "LAYER" name))
       (setq name (cdr (assoc 2 layer)))
       (if (member name names)
         (prompt (strcat "\nСлой уже в списке: " name))
         (progn (setq names (cons name names)) (prompt (strcat "\nДобавлен слой: " name)))
       )
      )
      (T (prompt "\nТакого слоя нет в чертеже."))
    )
  )
  (reverse names)
)

(defun cadlo:apply (names / *error* space layer data selection added skipped undo-started)
  (defun *error* (message)
    (if undo-started (command-s "_.UNDO" "_End"))
    (if (and message (not (wcmatch (strcase message) "*CANCEL*,*QUIT*,*BREAK*")))
      (prompt (strcat "\nПорядок слоёв применён не полностью: " message))
    )
    (princ)
  )
  (setq space (cadlo:space) added 0 skipped 0)
  (if (= (logand (getvar "UNDOCTL") 11) 1)
    (progn (command-s "_.UNDO" "_Begin") (setq undo-started T))
  )
  (foreach layer names
    (if (setq data (tblsearch "LAYER" layer))
      (if (= 0 (logand 4 (cdr (assoc 70 data))))
        (if (setq selection (cadlo:select layer space))
          (progn (command-s "_.DRAWORDER" selection "" "_Front") (setq added (1+ added) selection nil))
        )
        (setq skipped (1+ skipped))
      )
    )
  )
  (if (cadlo:save names)
    (prompt (strcat "\nПорядок сохранён в DWG. Обработано слоёв: " (itoa added) "."))
    (prompt (strcat "\nОбработано слоёв: " (itoa added) ". Сохранить порядок в DWG не удалось."))
  )
  (if (> skipped 0) (prompt (strcat "\nЗаблокированных слоёв пропущено: " (itoa skipped) ".")))
  (if undo-started (command-s "_.UNDO" "_End"))
  (if (> added 0) (command-s "_.REGEN"))
  (princ)
)

(defun c:CADSTUDIOLAYERORDER (/ saved mode names)
  (setq saved (cadlo:load))
  (initget "Объекты Имена Повтор _Objects Names Repeat")
  (setq mode (getkword
    (strcat "\nПорядок слоёв [Объекты/Имена/Повтор] "
            (if saved "<Повтор>: " "<Объекты>: "))))
  (cond
    ((or (member mode '("Repeat" "Повтор")) (and (not mode) saved)) (setq names saved))
    ((member mode '("Names" "Имена")) (setq names (cadlo:prompt-layers nil)))
    (T (setq names (cadlo:prompt-layers T)))
  )
  (if names (cadlo:apply names) (prompt "\nСписок слоёв пуст."))
  (princ)
)

;;; Independent 2D annotation tools. Coordinates used by DXF and ActiveX are WCS.
(vl-load-com)

(defun cadann:xy (p z) (list (car p) (cadr p) z))
(defun cadann:sub (a b) (mapcar '- a b))
(defun cadann:dot (a b) (apply '+ (mapcar '* a b)))
(defun cadann:offset (p dir k)
  (mapcar '+ p (mapcar '(lambda (x) (* k x)) dir)))
(defun cadann:flat (data / normal)
  (or (not (setq normal (cdr (assoc 210 data))))
      (equal normal '(0.0 0.0 1.0) 1e-8)))
(defun cadann:editable (data / layer)
  (and (setq layer (tblsearch "LAYER" (cdr (assoc 8 data))))
       (zerop (logand 4 (cdr (assoc 70 layer))))))

;;; cadann:created is dynamically bound for a single operation. On failure,
;;; discard only objects created in this invocation, never an older selection.
(defun cadann:track (obj)
  (setq cadann:created (cons obj cadann:created))
  ;; Aligned and arc dimensions, including both halves of a split.
  (vla-put-TextStyle obj (csfont:for-text (vla-get-TextOverride obj) nil))
  obj)

(defun cadann:run (fn args / doc cadann:created result item)
  (setq doc (vla-get-ActiveDocument (vlax-get-acad-object)))
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn args))
  (if (or (not result) (vl-catch-all-error-p result))
    (progn
      (foreach item cadann:created
        (vl-catch-all-apply 'vla-Delete (list item)))
      (prompt "\nОперация не завершена. Проверьте геометрию и доступность слоёв.")
      (if (vl-catch-all-error-p result)
        (prompt (strcat "\n" (vl-catch-all-error-message result))))))
  (vla-EndUndoMark doc)
  (princ))

(defun cadann:distances (obj ss / i name hits point d len points ordered)
  (setq len (vlax-curve-getDistAtParam obj (vlax-curve-getEndParam obj))
        points (list 0.0 len) i 0)
  (if ss
    (repeat (sslength ss)
      (setq name (ssname ss i) i (1+ i))
      (if (not (equal name (vlax-vla-object->ename obj)))
        (progn
          (setq hits (vlax-invoke obj 'IntersectWith (vlax-ename->vla-object name) 0))
          (while hits
            (setq point (list (car hits) (cadr hits) (caddr hits))
                  hits (cdr (cddr hits))
                  d (vlax-curve-getDistAtPoint obj (vlax-curve-getClosestPointTo obj point)))
            (if (and d (> d 1e-7) (< d (- len 1e-7)))
              (setq points (cons d points))))))))
  (foreach d (vl-sort points '<)
    (if (or (not ordered) (> (- d (car ordered)) 1e-7))
      (setq ordered (cons d ordered))))
  (reverse ordered))

(defun cadann:chain (name ss pt / obj ds center radius doc space a b mid loc)
  (setq obj (vlax-ename->vla-object name)
        ds (cadann:distances obj ss)
        doc (vla-get-ActiveDocument (vlax-get-acad-object))
        space (if (= (getvar "CVPORT") 1) (vla-get-PaperSpace doc) (vla-get-ModelSpace doc))
        pt (cadann:xy pt (caddr (vlax-curve-getStartPoint obj))))
  (if (= (vla-get-ObjectName obj) "AcDbArc")
    (setq center (vlax-get obj 'Center)
          radius (distance center pt)))
  (if (or (not center) (> radius 1e-7))
    (progn
      (while (cdr ds)
        (setq a (vlax-curve-getPointAtDist obj (car ds))
              b (vlax-curve-getPointAtDist obj (cadr ds)))
        (if center
          (progn
            (setq mid (vlax-curve-getPointAtDist obj (* 0.5 (+ (car ds) (cadr ds))))
                  loc (cadann:offset center (cadann:sub mid center) (/ radius (vla-get-Radius obj))))
            (cadann:track (vla-AddDimArc space (vlax-3d-point center)
                           (vlax-3d-point a) (vlax-3d-point b) (vlax-3d-point loc))))
          (cadann:track (vla-AddDimAligned space (vlax-3d-point a)
                         (vlax-3d-point b) (vlax-3d-point pt))))
        (setq ds (cdr ds)))
      (prompt (strcat "\nСоздано размеров " (itoa (length cadann:created))))
      T)))

(defun c:CSTDIMBYLINE (/ pick data name ss pt)
  (if (setq pick (entsel "\nВыберите отрезок или дугу для цепочки размеров: "))
    (progn
      (setq name (car pick) data (entget name))
      (cond
        ((not (and (member (cdr (assoc 0 data)) '("LINE" "ARC"))
                   (cadann:flat data)
                   (equal (caddr (vlax-curve-getStartPoint name))
                          (caddr (vlax-curve-getEndPoint name)) 1e-7)))
         (prompt "\nНужен отрезок или дуга в плоскости XY."))
        (T
         (prompt "\nВыберите пересекающие объекты или нажмите Enter для одного размера.")
         (setq ss (ssget '((0 . "LINE,ARC,CIRCLE,LWPOLYLINE,POLYLINE,SPLINE,ELLIPSE,XLINE,RAY"))))
         (if (setq pt (getpoint "\nУкажите положение размерной линии: "))
           (cadann:run 'cadann:chain (list name ss (trans pt 1 0))))))))
  (princ))

;;; Return the dimension axis and signed span. Ignore oblique and non-planar
;;; dimensions rather than projecting their extension lines in the wrong plane.
(defun cadann:axis (data / kind a b vec dir theta span)
  (if (and (= "DIMENSION" (cdr (assoc 0 data)))
           (member (setq kind (logand 7 (cdr (assoc 70 data)))) '(0 1))
           (cadann:flat data)
           (or (not (assoc 52 data)) (equal (cdr (assoc 52 data)) 0.0 1e-10))
           (setq a (cdr (assoc 13 data))) (setq b (cdr (assoc 14 data)))
           (equal (caddr a) (caddr b) 1e-7) (not (equal a b 1e-7)))
    (progn
      (setq vec (cadann:sub b a)
            theta (if (assoc 50 data) (cdr (assoc 50 data)) 0.0)
            dir (if (= kind 0) (list (cos theta) (sin theta) 0.0)
                  (mapcar '(lambda (x) (/ x (distance a b))) vec))
            span (cadann:dot vec dir))
      (if (> (abs span) 1e-7) (list dir span)))))

(defun cadann:put (data key value)
  (subst (cons key value) (assoc key data) data))

(defun cadann:half (obj a b ref axis / copy id data start end)
  (setq copy (cadann:track (vla-Copy obj))
        id (vlax-vla-object->ename copy)
        data (entget id)
        start (cadann:offset ref axis (cadann:dot (cadann:sub a ref) axis))
        end (cadann:offset ref axis (cadann:dot (cadann:sub b ref) axis))
        data (cadann:put (cadann:put (cadann:put data 13 a) 14 b) 10 end)
        data (cadann:put data 11 (mapcar '(lambda (x y) (* 0.5 (+ x y))) start end)))
  (if (/= 0 (logand 128 (cdr (assoc 70 data))))
    (setq data (cadann:put data 70 (- (cdr (assoc 70 data)) 128))))
  (and (entmod data) (entupd id)
       (equal (cdr (assoc 13 (entget id))) a 1e-6)
       (equal (cdr (assoc 14 (entget id))) b 1e-6)
       (equal (abs (vla-get-Measurement copy)) (distance start end) 1e-5)))

(defun cadann:split (name data ax mid / obj a b ref)
  (setq obj (vlax-ename->vla-object name)
        a (cdr (assoc 13 data)) b (cdr (assoc 14 data))
        ref (cdr (assoc 10 data)))
  (and (cadann:half obj a mid ref ax)
       (cadann:half obj mid b ref ax)
       (entdel name)))

(defun c:CSTDIMBREAK (/ pick name data axis a b pt ratio mid)
  (if (setq pick (entsel "\nВыберите линейный или параллельный размер: "))
    (progn
      (setq name (car pick) data (entget name) axis (cadann:axis data))
      (cond
        ((not axis) (prompt "\nТребуется обычный линейный или параллельный размер в плоскости XY."))
        ((not (cadann:editable data)) (prompt "\nСлой размера заблокирован."))
        ((not (member (cdr (assoc 1 data)) '(nil "" "<>")))
         (prompt "\nСначала уберите ручную замену размерного текста."))
        ((setq pt (getpoint "\nУкажите точку деления между выносными линиями: "))
         (setq a (cdr (assoc 13 data)) b (cdr (assoc 14 data))
               ratio (/ (cadann:dot (cadann:sub (trans pt 1 0) a) (car axis)) (cadr axis))
               mid (cadann:offset a (cadann:sub b a) ratio))
         (if (and (> ratio 1e-7) (< ratio (- 1.0 1e-7)))
           (cadann:run 'cadann:split (list name data (car axis) mid))
           (prompt "\nТочка за пределами размера или совпадает с его концом."))))))
  (princ))

(defun cadann:align (base axis ss / i name data other ref pt shift changed)
  (setq i 0 ref (cdr (assoc 10 base)) changed 0)
  (repeat (sslength ss)
    (setq name (ssname ss i) i (1+ i) data (entget name))
    (if (and (not (equal name (cdr (assoc -1 base)))) (cadann:editable data)
             (setq other (cadann:axis data))
             (equal 1.0 (abs (cadann:dot axis (car other))) 1e-10)
             (setq pt (cdr (assoc 10 data))) (equal (caddr pt) (caddr ref) 1e-7))
      (progn
        (setq shift (cadann:sub (cadann:offset ref axis (cadann:dot (cadann:sub pt ref) axis)) pt)
              data (cadann:put data 10 (mapcar '+ pt shift))
              data (cadann:put data 11 (mapcar '+ (cdr (assoc 11 data)) shift)))
        (if (entmod data) (progn (entupd name) (setq changed (1+ changed)))))))
  (prompt (strcat "\nВыровнено параллельных размеров " (itoa changed))) T)

(defun c:CSTDIMJUSTIF (/ pick base axis ss)
  (if (setq pick (entsel "\nВыберите образец положения размерной линии: "))
    (if (setq axis (cadann:axis (setq base (entget (car pick)))))
      (progn
        (prompt "\nВыберите параллельные размеры для выравнивания.")
        (if (setq ss (ssget '((0 . "DIMENSION"))))
          (cadann:run 'cadann:align (list base (car axis) ss))))
      (prompt "\nТребуется линейный или параллельный размер в плоскости XY.")))
  (princ))

;;; Strip recognized overrides only. Keep escaped braces, Unicode, paragraphs,
;;; line breaks, stacked fractions and unknown escapes. Fields are skipped.
(defun cadann:plain (s / i ch code out end n)
  (setq i 1 out "" n (strlen s))
  (while (<= i n)
    (setq ch (substr s i 1) code (substr s (1+ i) 1))
    (cond
      ((member ch '("{" "}")) (setq i (1+ i)))
      ((/= ch "\\") (setq out (strcat out ch) i (1+ i)))
      ((member code '("L" "l" "O" "o" "K" "k")) (setq i (+ i 2)))
      ((and (member code '("F" "f" "H" "C" "c" "W" "T" "Q" "A" "p"))
            (setq end (vl-string-search ";" s (1+ i))))
       (setq i (+ end 2)))
      (T (setq out (strcat out ch code) i (+ i 2)))))
  out)

(defun cadann:clean-one (name / data dict obj old new raw pair)
  (setq data (entget name) dict (cdr (assoc 360 data)))
  (if (and (cadann:editable data) (not (and dict (dictsearch dict "ACAD_FIELD"))))
    (progn
      (setq obj (vlax-ename->vla-object name) old (vla-get-TextString obj) raw "")
      ;; Never replace an incomplete ActiveX reading of a multi-chunk MTEXT.
      (foreach pair data
        (if (member (car pair) '(3 1)) (setq raw (strcat raw (cdr pair)))))
      (if (and (= old raw) (not (vl-string-search "%<" old))
               (/= old (setq new (cadann:plain old))) (/= new ""))
        (progn
          (vla-put-TextString obj new)
          (if (= new (vla-get-TextString obj)) T
            (progn (vla-put-TextString obj old) nil)))))))

(defun cadann:clean (ss / i ok res)
  (setq i 0 ok 0)
  (repeat (sslength ss)
    (setq res (vl-catch-all-apply 'cadann:clean-one (list (ssname ss i))) i (1+ i))
    (if (and res (not (vl-catch-all-error-p res))) (setq ok (1+ ok))))
  (prompt (strcat "\nИзменено объектов МТекст " (itoa ok) " из " (itoa i)
                  ". Поля, заблокированные и неизменённые объекты пропущены.")) T)

(defun c:CSTSTRIPMTEXT (/ ss)
  (prompt "\nВыберите МТекст для снятия оформления. Абзацы и дроби сохранятся.")
  (if (setq ss (ssget '((0 . "MTEXT"))))
    (cadann:run 'cadann:clean (list ss)))
  (princ))

(princ)

;;; Independent Sheet Studio helpers. Tables and notes use paper millimetres.
;;; Templates are editable examples, not certified standard forms.
(vl-load-com)

;;; Only printed, built-in table headings are localized. Read the small subset
;;; of UTF-8 JSON written by the editor (one literal field per line). Window
;;; captions, drawing content and custom text never pass through the dictionary.
(defun cadlang:unicode ()
  (and (>= (atof (getvar "ACADVER")) 24.0) (member (getvar "LISPSYS") '(1 2))))

(defun cadlang:file (path limit fn args / size stream result)
  (if (and (setq size (vl-file-size path)) (> size 0) (<= size limit)
           (setq stream (vl-catch-all-apply 'open (list path "r" "utf8")))
           (not (vl-catch-all-error-p stream)))
    (progn
      (setq result (vl-catch-all-apply fn (cons stream args)))
      (close stream)
      (if (not (vl-catch-all-error-p result)) result))))

(defun cadlang:code (quoted / lang)
  (if (and (= (strlen quoted) 4)
           (member (setq lang (substr quoted 2 2))
                   '("ru" "en" "de" "fr" "es" "pt" "zh" "hi" "ar" "bn" "ur"))
           (= quoted (strcat "\"" lang "\"")))
    lang))

(defun cadlang:preference (stream key / line pos lang quoted)
  (while (and (not lang) (setq line (read-line stream)))
    (setq line (vl-string-trim " \t\r\n{}," line))
    (if (and (setq pos (vl-string-search ":" line)) (> pos 0)
             (= (vl-string-trim " \t" (substr line 1 pos)) (strcat "\"" key "\"")))
      (setq quoted (vl-string-trim " \t" (substr line (+ pos 2)))
            lang (if (= key "drawing_profile")
                   (if (member quoted '("\"ru\"" "\"iso\"" "\"br\"" "\"us\"" "\"cn\""))
                     (substr quoted 2 (- (strlen quoted) 2)))
                   (cadlang:code quoted)))))
  lang)

(defun cadlang:language (folder)
  (cond
    ((cadlang:file (strcat folder "/stamp.json") 262144 'cadlang:preference '("drawing_language")))
    ((cadlang:file (strcat folder "/language.json") 4096 'cadlang:preference '("language")))
    ((cadlang:file (strcat folder "/stamp.json") 262144 'cadlang:preference '("drawing_locale")))
    (T "ru")))

(defun cadlang:font-settings (/ folder lang profile)
  (if (and (cadlang:unicode) (setq folder (getenv "LOCALAPPDATA")))
    (progn
      (setq folder (strcat folder "/SheetStudio")
            lang (cadlang:language folder)
            profile (cadlang:file (strcat folder "/stamp.json") 262144
                                 'cadlang:preference '("drawing_profile")))
      (list (cond (profile) ((= lang "ru") "ru") (T "iso")) lang))))

;;; With no locale filter, return all matching tuples so an existing parts
;;; list can still be extended after the user switches the drawing language.
(defun cadlang:dictionary (stream lang keys / line code pairs pos key value groups)
  (while (and (or (not lang) (not groups)) (setq line (read-line stream)))
    (setq line (vl-string-trim " \t\r\n," line))
    (cond
      ((and (= (strlen line) 7) (= (substr line 5) ": {"))
       (setq code (cadlang:code (substr line 1 4)) pairs nil))
      ((= line "}")
       (if (and pairs (vl-every '(lambda (k) (assoc k pairs)) keys))
         (setq groups (cons (mapcar '(lambda (k) (cdr (assoc k pairs))) keys) groups)))
       (setq code nil pairs nil))
      ((and code (or (not lang) (= code lang))
            (setq pos (vl-string-search "\": \"" line)) (> pos 1)
            (member (setq key (substr line 2 (1- pos))) keys)
            (= (substr line 1 1) "\"") (= (substr line (strlen line)) "\"")
            (> (strlen line) (+ pos 5)) (< (strlen line) 256)
            (not (vl-string-search "\\" line)) (not (vl-string-search "%<" line)))
       (setq value (substr line (+ pos 5) (- (strlen line) pos 5)))
       (if (not (vl-string-search "\"" value))
         (setq pairs (cons (cons key value) pairs))))))
  groups)

(defun cadlang:lookup (keys all / root lang)
  (if (and (cadlang:unicode) (setq root (cond ((getenv "ProgramW6432")) ((getenv "ProgramFiles")))))
    (progn
      (if (not all)
        (setq lang (cadlang:language (strcat (getenv "LOCALAPPDATA") "/SheetStudio"))))
      (if (/= lang "ru")
        (cadlang:file
          (strcat root "/Autodesk/ApplicationPlugins/CadStudio.bundle/Contents/app/drawing-terms.json")
          524288 'cadlang:dictionary (list lang keys))))))

(defun cadlang:headers (keys / result)
  (setq result (vl-catch-all-apply 'cadlang:lookup (list keys nil)))
  (if (or (vl-catch-all-error-p result) (not result)) keys (car result)))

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

(defun cadoff:row (table r values fonts / col cell)
  (setq col 0)
  (foreach cell values
    (if (/= cell "") (csfont:cell table r col (cadoff:literal cell) fonts))
    (setq col (1+ col))))

(defun cadoff:table (doc pt scale title headers widths n values / table col width r row fonts)
  (setq table (cadoff:track (vla-AddTable (cadoff:space doc)
              (vlax-3d-point pt) (+ 2 n) (length widths) (* scale 8.0) (* scale 20.0))))
  (vla-put-RegenerateTableSuppressed table :vlax-true)
  (vla-put-TitleSuppressed table :vlax-false)
  (vla-put-HeaderSuppressed table :vlax-false)
  (setq fonts (csfont:table table))
  (vla-SetTextHeight table 7 (* scale 2.5))
  (vla-SetTextHeight table 2 (* scale 3.5))
  (vla-SetRowHeight table 0 (* scale 11.0))
  (vla-SetRowHeight table 1 (* scale 12.0))
  (setq col 0)
  (foreach width widths
    (vla-SetColumnWidth table col (* scale width))
    (setq col (1+ col)))
  (csfont:cell table 0 0 (cadoff:literal title) fonts)
  (cadoff:row table 1 headers fonts)
  (setq r 2)
  (foreach row values
    (cadoff:row table r row fonts)
    (setq r (1+ r)))
  (vla-put-RegenerateTableSuppressed table :vlax-false)
  (vla-Update table)
  table)

(defun c:CSTTABLES (/ kind title headers widths n cols pt scale i labels)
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
     (setq labels (cadlang:headers '("Таблица" "Графа")))
     (if (and (setq title (cadoff:input "Название" (car labels)))
              (setq cols (cadoff:count "Число столбцов" 4 20)))
       (progn
         (setq i cols)
         (repeat cols
           (setq headers (cons (strcat (cadr labels) " " (itoa i)) headers)
                 widths (cons 35.0 widths) i (1- i))))))
    (T
     (setq title "Ведомость рабочих чертежей"
           headers '("Лист" "Наименование" "Примечание")
           widths '(15 130 40))))
  (if (and headers (/= kind "Custom"))
    (setq labels (cadlang:headers (cons title headers)) title (car labels) headers (cdr labels)))
  (if (and headers (setq n (cadoff:count "Число строк без заголовков" 8 300))
           (setq scale (cadoff:scale))
           (setq pt (getpoint "\nУкажите верхний левый угол таблицы: ")))
    (cadoff:run 'cadoff:table (list (trans pt 1 0) scale title headers widths n nil)))
  (princ))

(defun cadoff:standards (doc / entry obj style data)
  (foreach entry '(("ЧР_Рамки" 7 50) ("ЧР_Текст" 7 25) ("ЧР_Размеры" 7 25)
                   ("ЧР_Оси" 1 18) ("ЧР_Таблицы" 7 25) ("ЧР_Примечания" 7 25))
    (if (not (tblsearch "LAYER" (car entry)))
      (progn
        (setq obj (cadoff:track (vla-Add (vla-get-Layers doc) (car entry))))
        (vla-put-Color obj (cadr entry))
        (vla-put-Lineweight obj (caddr entry)))))
  (setq style (csfont:style))
  (if (not (tblsearch "DIMSTYLE" "ЧР_Размеры"))
    (progn
      (setq obj (cadoff:track (vla-Add (vla-get-DimStyles doc) "ЧР_Размеры")))
      (vla-CopyFrom obj (vla-get-ActiveDimStyle doc))
      ;; Only the new dimension style receives a text style reference.
      (setq data (entget (tblobjname "DIMSTYLE" "ЧР_Размеры")))
      (if (assoc 340 data)
        (entmod (subst (cons 340 (tblobjname "STYLE" style)) (assoc 340 data) data)))))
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
  (vla-put-StyleName obj (csfont:for-text value nil))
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

;;; General data registers. CadAnnotation.lsp and CadOffice.lsp are loaded
;;; before this module. Source tables and text objects are read-only.

(defun cadreg:split (s sep / pos fields)
  (while (setq pos (vl-string-search sep s))
    (setq fields (cons (substr s 1 pos) fields)
          s (substr s (+ pos (strlen sep) 1))))
  (reverse (cons s fields)))

(defun cadreg:trim (s) (vl-string-trim " \t\r\n" s))

(defun cadreg:row-no (s limit / n)
  (setq s (cadreg:trim s))
  (if (and (> (strlen s) 0) (< (strlen s) 10)
           (not (wcmatch s "*[~0-9]*"))
           (> (setq n (atoi s)) 0) (<= n limit)) n))

;;; Row numbers are one-based on screen. Reject the entire request if any
;;; interval is invalid. Duplicate selections are ignored, source order kept.
(defun cadreg:ranges (s total / chunk pair lo hi valid result)
  (setq valid T)
  (foreach chunk (cadreg:split s ",")
    (setq pair (cadreg:split chunk "-")
          lo (cadreg:row-no (car pair) total)
          hi (if (cdr pair) (cadreg:row-no (cadr pair) total) lo))
    (if (and lo hi (not (cddr pair)) (<= lo hi) (<= (- hi lo) 299))
      (while (and (<= lo hi) valid)
        (if (not (member lo result)) (setq result (cons lo result)))
        (if (> (length result) 300) (setq valid nil))
        (setq lo (1+ lo)))
      (setq valid nil)))
  (if valid (vl-sort result '<)))

(defun cadreg:choose (first last / s result)
  (if (<= first last)
    (progn
      (setq s (getstring T (strcat "\nСтроки 1.." (itoa last) " (пример 3-5,8) <"
                     (itoa first) "-" (itoa last) ">: ")))
      (if (= (cadreg:trim s) "") (setq s (strcat (itoa first) "-" (itoa last))))
      (setq result (cadreg:ranges s last))
      (if (not result) (prompt "\nСтроки не выбраны. Проверьте диапазон, максимум 300 строк."))
      result)))

(defun cadreg:row (a b c / row)
  (setq row (mapcar 'cadreg:trim (list a b c)))
  (if (and (not (equal row '("" "" "")))
           (not (vl-some '(lambda (s) (vl-string-search "%<" s)) row))) row))

;;; In text, a single value is a name. Split only the first two separators,
;;; preserving any further vertical bars in the note column.
(defun cadreg:text-row (s / p q a b c)
  (if (setq p (vl-string-search "|" s))
    (progn
      (setq a (substr s 1 p) b (substr s (+ p 2)) c "")
      (if (setq q (vl-string-search "|" b))
        (setq c (substr b (+ q 2)) b (substr b 1 q)))
      (cadreg:row a b c))
    (cadreg:row "" s "")))

(defun cadreg:text (name / data s pair lines selection idx row rows)
  (setq data (entget name) s "")
  (foreach pair data
    (if (member (car pair) '(1 3)) (setq s (strcat s (cdr pair)))))
  (if (= (cdr (assoc 0 data)) "MTEXT")
    (setq lines (cadreg:split (cadann:plain s) "\\P"))
    (setq lines (list s)))
  (setq selection (if (= (length lines) 1) '(1) (cadreg:choose 1 (length lines))))
  (foreach idx selection
    (if (setq row (cadreg:text-row (nth (1- idx) lines)))
      (setq rows (cons row rows))))
  (reverse rows))

(defun cadreg:column (label default limit / n)
  (initget 4)
  (setq n (getint (strcat "\nСтолбец «" label "», 0 пропустить <" (itoa default) ">: ")))
  (if (not n) (setq n default))
  (if (<= n limit) n (prompt "\nТакого столбца нет.")))

(defun cadreg:cell (table r col / text)
  (if (zerop col) ""
    (progn
      (setq text (cadann:plain (vla-GetText table (1- r) (1- col))))
      (while (vl-string-search "\\P" text)
        (setq text (vl-string-subst " " "\\P" text)))
      text)))

(defun cadreg:table (name headers / table count cols first selection a b c idx row rows)
  (setq table (vlax-ename->vla-object name)
        count (vla-get-Rows table) cols (vla-get-Columns table)
        first (+ 1 (if (= :vlax-true (vla-get-TitleSuppressed table)) 0 1)
                   (if (= :vlax-true (vla-get-HeaderSuppressed table)) 0 1)))
  (prompt (strcat "\nИсходная таблица, столбцов " (itoa cols) ". Заголовки входят в нумерацию строк."))
  (if (and (setq selection (cadreg:choose (min first count) count))
           (setq a (cadreg:column (car headers) (if (> cols 1) 1 0) cols))
           (setq b (cadreg:column (cadr headers) (min 2 cols) cols))
           (setq c (cadreg:column (caddr headers) (if (> cols 2) 3 0) cols)))
    (foreach idx selection
      (if (setq row (cadreg:row (cadreg:cell table idx a)
                                 (cadreg:cell table idx b)
                                 (cadreg:cell table idx c)))
        (setq rows (cons row rows)))))
  (reverse rows))

(defun cadreg:read (name headers / kind)
  (setq kind (cdr (assoc 0 (entget name))))
  (cond
    ((= kind "ACAD_TABLE") (cadreg:table name headers))
    ((member kind '("TEXT" "MTEXT")) (cadreg:text name))))

;;; All user input stays in edit boxes. Nothing typed is evaluated or written
;;; into the dialog definition. Temporary files are managed by AutoCAD.
(defun cadreg:accept (/ a b c row)
  (setq a (get_tile "a") b (get_tile "b") c (get_tile "c")
        row (cadreg:row a b c))
  (cond
    (row (setq cadreg:pending row) (done_dialog 1))
    ((vl-some '(lambda (s) (vl-string-search "%<" s)) (list a b c))
     (set_tile "status" "Введите текст без выражений полей."))
    (T
     (set_tile "status" "Заполните хотя бы одну графу.")
     (mode_tile "b" 2))))

(defun cadreg:manual-window (headers / path line cadreg:pending)
  (setq path (vl-filename-mktemp "cadstudio-register-" nil ".dcl"))
  (if (and path (setq cadreg:file (open path "w")))
    (progn
      (foreach line
        '("cadreg_entry : dialog { label = \"Чертежи  |  Строка ведомости\";"
          " : text { key = \"heading\"; width = 60; fixed_width = true; }"
          " : boxed_column {"
          "   : text { key = \"first\"; width = 56; }"
          "   : edit_box { key = \"a\"; edit_width = 56; edit_limit = 120; }"
          "   : text { label = \"Наименование\"; }"
          "   : edit_box { key = \"b\"; edit_width = 56; edit_limit = 240; }"
          "   : text { label = \"Примечание\"; }"
          "   : edit_box { key = \"c\"; edit_width = 56; edit_limit = 160; }"
          " }"
          " : text { key = \"status\"; width = 60; fixed_width = true; }"
          " : row {"
          "   : button { label = \"Добавить строку\"; key = \"accept\"; is_default = true; }"
          "   : button { label = \"Отмена\"; key = \"cancel\"; is_cancel = true; }"
          " }"
          "}")
        (write-line line cadreg:file))
      (close cadreg:file)
      (setq cadreg:file nil cadreg:dialog (load_dialog path))
      (if (and cadreg:dialog (> cadreg:dialog 0) (new_dialog "cadreg_entry" cadreg:dialog))
        (progn
          (set_tile "heading" (if (= (car headers) "Лист")
                       "Ведомость спецификаций" "Ведомость ссылочных документов"))
          (set_tile "first" (car headers))
          (set_tile "status" "Пустые графы можно оставить незаполненными.")
          (action_tile "accept" "(cadreg:accept)")
          (action_tile "cancel" "(done_dialog 0)")
          (mode_tile "a" 2)
          (if (= 1 (start_dialog)) cadreg:pending "Cancel"))))))

(defun cadreg:manual (headers / cadreg:file cadreg:dialog row)
  (setq row (vl-catch-all-apply 'cadreg:manual-window (list headers)))
  (if cadreg:file (vl-catch-all-apply 'close (list cadreg:file)))
  (if (and cadreg:dialog (> cadreg:dialog 0))
    (vl-catch-all-apply 'unload_dialog (list cadreg:dialog)))
  (if (or (vl-catch-all-error-p row) (not row))
    (setq row (cadreg:row (getstring T (strcat "\n" (car headers) ": "))
                          (getstring T "\nНаименование: ")
                          (getstring T "\nПримечание: "))))
  (if (and row (listp row)) (list row)))

(defun cadreg:choice (title n / mode)
  (setq mode (vl-catch-all-apply 'cstui:choose
              (list (strcat title "  |  Строк " (itoa n))
                '(("Select" "Выбрать таблицы или тексты")
                  ("Add" "Дописать строку вручную")
                  ("Back" "Убрать последнюю строку")
                  ("Insert" "Вставить ведомость")))))
  (if (or (vl-catch-all-error-p mode) (not mode))
    (progn
      (initget "Выбрать Дописать Убрать Вставить Отмена _Select Add Back Insert Cancel")
      (setq mode (getkword (strcat "\n[Выбрать/Дописать/Убрать/Вставить/Отмена] <"
                        (if (> n 0) "Вставить" "Выбрать") ">: ")))
      (if (not mode) (setq mode (if (> n 0) "Insert" "Select")))))
  mode)

(defun cadreg:run (kind / refs title headers widths mode ss i batch rows item result pt scale labels)
  (setq refs (= kind "Refs")
        title (if refs "Ведомость ссылочных документов" "Ведомость спецификаций")
        headers (list (if refs "Обозначение" "Лист") "Наименование" "Примечание")
        widths (if refs '(55 100 30) '(15 140 30)))
  (prompt (strcat "\n" title ". В тексте разделяйте графы символом |. Пустые строки и коды полей пропускаются."))
  (while (not (member mode '("Insert" "Cancel")))
    (prompt (strcat "\nСобрано строк " (itoa (length rows)) "."))
    (setq mode (cadreg:choice title (length rows)))
    (setq batch nil)
    (cond
      ((= mode "Select")
       (prompt "\nВыберите таблицы AutoCAD или тексты, затем нажмите Enter.")
       (if (setq ss (ssget '((0 . "ACAD_TABLE,TEXT,MTEXT"))))
         (progn
           (setq i 0)
           (repeat (sslength ss)
             (setq result (vl-catch-all-apply 'cadreg:read (list (ssname ss i) headers))
                   i (1+ i))
             (if (vl-catch-all-error-p result)
               (prompt (strcat "\nИсточник пропущен. " (vl-catch-all-error-message result)))
               (setq batch (append batch result)))))))
      ((= mode "Add") (setq batch (cadreg:manual headers)))
      ((and (= mode "Insert") (not rows))
       (prompt "\nВ ведомости ещё нет строк. Сначала выберите источник или добавьте строку.")
       (setq mode nil))
      ((and (= mode "Back") rows) (setq rows (reverse (cdr (reverse rows))))))
    (if (> (+ (length rows) (length batch)) 300)
      (prompt "\nНовые строки не добавлены. В одной таблице допускается до 300 строк.")
      (progn
        (foreach item batch
          (prompt (strcat "\n" (car item) " | " (cadr item) " | " (caddr item))))
        (setq rows (append rows batch)))))
  (if (and (= mode "Insert") rows (setq scale (cadoff:scale))
           (setq pt (getpoint "\nУкажите верхний левый угол ведомости: ")))
    (progn
      (setq labels (cadlang:headers (cons title headers)))
      (cadoff:run 'cadoff:table (list (trans pt 1 0) scale (car labels) (cdr labels) widths (length rows) rows))))
  (princ))

(princ)

;;; Independent ribbon commands for AutoCAD on Windows.
;;; No drawing settings or reactors are installed at load time.

(defun cadedit:space-name ()
  (if (= (getvar "CVPORT") 1) (getvar "CTAB") "Model"))

(defun cadedit:writable (name / record)
  (and name (setq record (tblsearch "LAYER" name))
       (= 0 (logand 21 (cdr (assoc 70 record))))))

(defun cadedit:confirm (question)
  (initget "Да Нет _Yes No")
  (member (getkword (strcat "\n" question " [Да/Нет] <Нет>: ")) '("Yes" "Да")))

(defun cadedit:confirm-count (number)
  (or (<= number 1000)
      (cadedit:confirm (strcat "Создать объектов: " (rtos number 2 0) "?"))))

;;; These lists are dynamically scoped by cadedit:run. Never undo an earlier
;;; user operation. Original inserts are only erased after all copies exist.
(defun cadedit:track (obj)
  (setq cadedit:created (cons obj cadedit:created))
  obj)

(defun cadedit:rollback (/ current result failed)
  (foreach current cadedit:originals
    (if (not (entget current))
      (progn
        (setq result (vl-catch-all-apply 'entdel (list current)))
        (if (or (null result) (vl-catch-all-error-p result)) (setq failed T)))))
  (foreach current cadedit:created
    (if (vl-catch-all-error-p (vl-catch-all-apply 'vla-Delete (list current)))
      (setq failed T)))
  (if failed (prompt "\nОткат неполный. Проверьте объекты и при необходимости отмените операцию.")))

(defun cadedit:run (fn args / *error* cadedit:doc cadedit:created cadedit:originals opened result)
  (defun *error* (msg)
    (if opened
      (progn (cadedit:rollback)
             (vl-catch-all-apply 'vla-EndUndoMark (list cadedit:doc))))
    (if msg (prompt (strcat "\nОперация прервана. " msg)))
    (princ))
  (setq cadedit:doc (vla-get-ActiveDocument (vlax-get-acad-object)))
  (vla-StartUndoMark cadedit:doc)
  (setq opened T result (vl-catch-all-apply fn args))
  (if (or (null result) (vl-catch-all-error-p result))
    (progn
      (cadedit:rollback)
      (prompt (if result (strcat "\nНе удалось завершить операцию. " (vl-catch-all-error-message result))
                         "\nНе удалось завершить операцию. Проверьте объекты и слои."))
      (setq result nil)))
  (setq opened nil)
  (vla-EndUndoMark cadedit:doc)
  result)

(defun cadedit:copy-series (items step count / index base end original copy)
  (setq index 0 base (vlax-3d-point '(0.0 0.0 0.0)))
  (repeat count
    (setq index (1+ index)
          end (vlax-3d-point (mapcar '(lambda (val) (* index val)) step)))
    (foreach original items
      (setq copy (cadedit:track (vla-Copy original)))
      (vla-Move copy base end)))
  (length cadedit:created))

(defun c:CSTMULTICOPY (/ selected i entity data items first second count result)
  (vl-load-com)
  (prompt "\nВыберите объекты для линейного копирования: ")
  (if (setq selected (ssget "_:L"))
    (progn
      (setq i 0.0)
      (repeat (sslength selected)
        (setq entity (ssname selected i) data (entget entity) i (1+ i))
        (if (and (equal (cdr (assoc 410 data)) (cadedit:space-name))
                 (cadedit:writable (cdr (assoc 8 data))))
          (setq items (cons (vlax-ename->vla-object entity) items))))
      (cond
        ((null items) (prompt "\nНет доступных объектов в текущем пространстве."))
        ((and (setq first (getpoint "\nНачало шага: "))
              (setq second (getpoint first "\nКонец шага первой копии: ")))
         (if (equal first second 1e-9)
           (prompt "\nЗадайте ненулевой шаг.")
           (progn
             (initget 6)
             (if (and (setq count (getint "\nЧисло копий без исходного набора: "))
                      (cadedit:confirm-count (* 1.0 count (length items)))
                      (setq result (cadedit:run 'cadedit:copy-series
                                    (list items (mapcar '- (trans second 1 0) (trans first 1 0)) count))))
               (prompt (strcat "\nСоздано объектов: " (itoa result) ".")))))))))
  (princ))

(defun cadedit:length (obj / param)
  (if (setq param (vlax-curve-getEndParam obj))
    (vlax-curve-getDistAtParam obj param)))

(defun cadedit:slope-lines (top bottom pitch count ratio / space index point foot end)
  (setq space (if (= 1 (getvar "CVPORT")) (vla-get-PaperSpace cadedit:doc) (vla-get-ModelSpace cadedit:doc))
        index 0)
  (repeat count
    (setq point (vlax-curve-getPointAtDist top (* pitch index))
          foot (if point (vlax-curve-getClosestPointTo bottom point)))
    (if (and foot (not (equal point foot 1e-8)))
      (progn
        (setq end (if (zerop (rem index 2)) foot
                    (mapcar '(lambda (a b) (+ a (* ratio (- b a)))) point foot)))
        (cadedit:track (vla-AddLine space (vlax-3d-point point) (vlax-3d-point end)))))
    (setq index (1+ index)))
  (length cadedit:created))

(defun c:CSTSLOPE (/ top bottom len other pitch percent count result)
  (vl-load-com)
  (if (and (setq top (car (entsel "\nВерхняя бровка откоса: ")))
           (setq bottom (car (entsel "\nНижняя бровка откоса: "))))
    (progn
      (setq len (vl-catch-all-apply 'cadedit:length (list top))
            other (vl-catch-all-apply 'cadedit:length (list bottom)))
      (cond
        ((or (eq top bottom) (not (numberp len)) (not (numberp other)) (<= len 0) (<= other 0))
         (prompt "\nВыберите две разные кривые ненулевой длины."))
        ((not (cadedit:writable (getvar "CLAYER"))) (prompt "\nТекущий слой недоступен."))
        (T
         (initget 6)
         (if (setq pitch (getdist "\nШаг штрихов по верхней бровке: "))
           (progn
             (initget 6)
             (setq percent (getreal "\nДлина короткого штриха в процентах <50>: "))
             (if (not percent) (setq percent 50.0))
             (cond
               ((> percent 100.0) (prompt "\nДоля не должна превышать 100 процентов."))
               ((> (/ len pitch) 2147483645.0) (prompt "\nСлишком малый шаг."))
               (T
                (setq count (1+ (fix (/ len pitch))))
                (if (and (vlax-curve-isClosed top) (> count 1)
                         (equal (* (1- count) pitch) len 1e-8))
                  (setq count (1- count)))
                (if (and (cadedit:confirm-count count)
                         (setq result (cadedit:run 'cadedit:slope-lines
                                       (list top bottom pitch count (/ percent 100.0)))))
                  (prompt (strcat "\nСоздано штрихов: " (itoa result) ".")))))))))))
  (princ))

(defun cadedit:regular-block (entity / data obj definition)
  (if (and entity (setq data (entget entity))
       (= (cdr (assoc 0 data)) "INSERT")
       (not (assoc -3 (entget entity '("*"))))
       (equal (cdr (assoc 410 data)) (cadedit:space-name))
       (cadedit:writable (cdr (assoc 8 data)))
       (setq obj (vlax-ename->vla-object entity))
       (= (vla-get-ObjectName obj) "AcDbBlockReference")
       (setq definition (tblsearch "BLOCK" (cdr (assoc 2 data))))
       (zerop (logand 28 (cdr (assoc 70 definition)))))
    obj))

(defun cadedit:attributes (obj / att pairs)
  (if (= (vla-get-HasAttributes obj) :vlax-true)
    (foreach att (vlax-invoke obj 'GetAttributes)
      (setq pairs (cons (cons (strcase (vla-get-TagString att)) att) pairs))))
  (reverse pairs))

(defun cadedit:replace (sample targets / old src obj values pair tag found ok)
  (foreach old targets
    (setq src (vlax-ename->vla-object old)
          values (cadedit:attributes src)
          obj (cadedit:track (vla-Copy sample)))
    (vla-put-XScaleFactor obj (vla-get-XScaleFactor src))
    (vla-put-YScaleFactor obj (vla-get-YScaleFactor src))
    (vla-put-ZScaleFactor obj (vla-get-ZScaleFactor src))
    (vla-put-Rotation obj (vla-get-Rotation src))
    (vla-put-InsertionPoint obj (vla-get-InsertionPoint src))
    (vla-put-Layer obj (vla-get-Layer src))
    (foreach pair (cadedit:attributes obj)
      (setq tag (car pair))
      (if (setq found (assoc tag values))
        (progn
          (vla-put-TextString (cdr pair) (vla-get-TextString (cdr found)))
          (setq values (vl-remove found values)))))
    (vla-Update obj))
  (setq ok T)
  (foreach old targets
    (if ok
      (progn
        (setq cadedit:originals (cons old cadedit:originals))
        (if (not (entdel old)) (setq ok nil)))))
  (if ok (length targets)))

(defun c:CSTBLKREPLACE (/ sample obj selected index entity original targets rejected result)
  (vl-load-com)
  (if (setq sample (car (entsel "\nВыберите блок-образец: ")))
    (if (not (setq obj (cadedit:regular-block sample)))
      (prompt "\nУкажите обычный блок без расширенных данных на доступном слое.")
      (progn
        (prompt "\nВыберите заменяемые блоки. Образец останется на месте: ")
        (if (setq selected (ssget "_:L" '((0 . "INSERT"))))
          (progn
            (setq index 0.0 rejected 0)
            (repeat (sslength selected)
              (setq entity (ssname selected index) index (1+ index))
              (if (not (eq entity sample))
                (if (and (setq original (cadedit:regular-block entity))
                         (equal (vlax-get original 'Normal) (vlax-get obj 'Normal) 1e-8))
                  (setq targets (cons entity targets))
                  (setq rejected (1+ rejected)))))
            (if (> rejected 0)
              (prompt (strcat "\nПропущено несовместимых вхождений: " (itoa rejected) ".")))
            (cond
              ((null targets) (prompt "\nНет блоков для замены."))
              ((cadedit:confirm (strcat "Заменить блоков: " (itoa (length targets))
                                "? Сохранятся слой, положение, масштаб, поворот и совпадающие атрибуты. Продолжить"))
               (if (setq result (cadedit:run 'cadedit:replace (list obj targets)))
                 (prompt (strcat "\nЗаменено вхождений: " (itoa result) "."))))))))))
  (princ))

(defun c:CSTLAYERAUTO (/ kind var mode name obj result)
  (vl-load-com)
  (if (member cstui:mode '("Dim" "Hatch" "Text" "Leader" "Center" "Xref"))
    (setq kind cstui:mode)
    (progn
      (initget "Размеры Штриховка Текст Выноски Оси Ссылки _Dim Hatch Text Leader Center Xref")
      (setq kind (getkword "\nВид объектов [Размеры/Штриховка/Текст/Выноски/Оси/Ссылки]: "))))
  (setq var (cdr (assoc kind '(("Dim" . "DIMLAYER") ("Hatch" . "HPLAYER") ("Text" . "TEXTLAYER")
                               ("Leader" . "MLEADERLAYER") ("Center" . "CENTERLAYER") ("Xref" . "XREFLAYER")))))
  (if var
    (if (not (getvar var))
      (prompt "\nЭта настройка недоступна в вашей версии AutoCAD.")
      (progn
        (prompt (strcat "\nТекущее правило для " var ": " (getvar var)))
        (initget "Образец Имя Отключить _Pick Name Off")
        (setq mode (getkword "\nКак назначить слой [Образец/Имя/Отключить]: "))
        (cond
          ((= mode "Pick")
           (if (setq obj (car (entsel "\nВыберите объект нужного слоя: ")))
             (setq name (cdr (assoc 8 (entget obj))))))
          ((= mode "Name") (setq name (getstring T "\nИмя существующего слоя: ")))
          ((= mode "Off") (setq name ".")))
        (cond
          ((or (null name) (= name "")) nil)
          ((not (or (= name ".") (cadedit:writable name)))
           (prompt "\nСлой отсутствует, заморожен, заблокирован или относится к внешней ссылке."))
          (T
           (setq result (vl-catch-all-apply 'setvar (list var name)))
           (cond ((vl-catch-all-error-p result) (prompt "\nНе удалось изменить настройку слоя."))
                 ((= name ".") (prompt "\nПравило выключено. Новые объекты будут на текущем слое."))
                 (T (prompt (strcat "\nСлой новых объектов: " name ".")))))))))
  (princ))

(defun c:CSTREMOVESCALES (/ current)
  (setq current (getvar "CANNOSCALE"))
  (prompt (strcat "\nСохраните текущий масштаб " current
                  ". В списке масштабов выберите только лишние и нажмите «Удалить»."))
  (initdia)
  (command "_.OBJECTSCALE")
  (while (not (zerop (logand 1 (getvar "CMDACTIVE")))) (command pause))
  (princ))

(princ)

;;; Independent Sheet Studio layout, projection and numbering commands.

(defun cadlay:doc () (vla-get-ActiveDocument (vlax-get-acad-object)))

(defun cadlay:edit (fn args / doc result)
  (setq doc (cadlay:doc))
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn args))
  (vla-EndUndoMark doc)
  (if (vl-catch-all-error-p result)
    (progn (prompt (strcat "\nОперация прервана. " (vl-catch-all-error-message result))) nil)
    result))

(defun cadlay:tabs (/ tabs tab)
  (vlax-for tab (vla-get-Layouts (cadlay:doc))
    (if (= (vla-get-ModelType tab) :vlax-false)
      (setq tabs (cons (cons (vla-get-TabOrder tab) tab) tabs))))
  (mapcar 'cdr (vl-sort tabs '(lambda (a b) (< (car a) (car b))))))

(defun cadlay:index (label n / answer)
  (initget 6)
  (setq answer (getint (strcat "\n" label " (1.." (itoa n) ", Enter для отмены): ")))
  (while (and answer (> answer n))
    (initget 6)
    (setq answer (getint (strcat "\nУкажите номер до " (itoa n) ": "))))
  answer)

(defun cadlay:reorder (tabs selected target / idx ordered tab)
  (setq ordered (vl-remove selected tabs) idx 1)
  (foreach tab ordered
    (if (= idx target) (setq idx (1+ idx)))
    (vla-put-TabOrder tab idx)
    (setq idx (1+ idx)))
  (vla-put-TabOrder selected target))

(defun cadlay:newname (/ name)
  (setq name (vl-string-trim " " (getstring T "\nНовое имя листа или Enter для отмены: ")))
  (cond
    ((= name "") nil)
    ((or (> (strlen name) 255)
         (vl-some '(lambda (ch) (vl-string-search ch name))
                  '("<" ">" "/" "\\" "\"" ":" ";" "?" "*" "|" "=")))
      (prompt "\nВ имени листа недопустимые знаки или превышена длина.") nil)
    ((or (= "MODEL" (strcase name)) (member (strcase name) (mapcar 'strcase (layoutlist))))
      (prompt "\nТакой лист уже существует. Введите другое имя.") nil)
    (T name)))

(defun c:CSTLAYOUTMANAGER (/ tabs n idx selected mode target name tab)
  (vl-load-com)
  (setq tabs (cadlay:tabs) n 0)
  (foreach tab tabs
    (setq n (1+ n))
    (prompt (strcat "\n" (itoa n) ". " (vla-get-Name tab)
      (if (= (getvar "CTAB") (vla-get-Name tab)) " (текущий)" ""))))
  (if (and (> n 0) (setq idx (cadlay:index "Выберите лист" n)))
    (progn
      (setq selected (nth (1- idx) tabs))
      (initget "Открыть Копия Имя Порядок _Open Copy Rename Order")
      (setq mode (getkword "\nДействие [Открыть/Копия/Имя/Порядок] <Открыть>: "))
      (cond
        ((= mode "Order")
          (if (setq target (cadlay:index "Новая позиция вкладки" n))
            (if (/= target idx) (cadlay:edit 'cadlay:reorder (list tabs selected target)))))
        ((= mode "Rename")
          (if (setq name (cadlay:newname)) (cadlay:edit 'vla-put-Name (list selected name))))
        ((= mode "Copy")
          (if (setq name (cadlay:newname))
            (command-s "_.LAYOUT" "_Copy" (vla-get-Name selected) name)))
        (T (setvar "CTAB" (vla-get-Name selected))))))
  (princ))

(defun c:CSTMERGELAYOUTS (/ *error* oldFiledia total before more)
  (defun *error* (msg)
    (if oldFiledia (setvar "FILEDIA" oldFiledia))
    (if (not (wcmatch (strcase msg) "*CANCEL*,*QUIT*,*BREAK*"))
      (prompt (strcat "\nИмпорт листов прерван. " msg)))
    (princ))
  (vl-load-com)
  (prompt (strcat "\nИмпорт копирует листы и их объекты. Геометрия модели и файлы внешних ссылок не переносятся."
                  "\nДля экспорта из Revit проверьте видовые экраны. Исходные DWG не изменяются."))
  (initget "Да Нет _Yes No")
  (setq more (= "Yes" (getkword "\nДобавить листы из DWG [Да/Нет] <Нет>: "))
        total 0 oldFiledia (getvar "FILEDIA"))
  (while more
    (setq before (length (layoutlist)))
    (setvar "FILEDIA" 1)
    (initdia)
    (command "_.LAYOUT" "_Template")
    (while (/= 0 (logand 1 (getvar "CMDACTIVE"))) (command pause))
    (setvar "FILEDIA" oldFiledia)
    (setq total (+ total (- (length (layoutlist)) before)))
    (initget "Да Нет _Yes No")
    (setq more (= "Yes" (getkword "\nДобавить листы из другого DWG [Да/Нет] <Нет>: "))))
  (prompt (strcat "\nДобавлено листов " (itoa total) "."))
  (princ))

(defun cadlay:locked (ed / layer)
  (setq layer (tblsearch "LAYER" (cdr (assoc 8 ed))))
  (and layer (/= 0 (logand 4 (cdr (assoc 70 layer))))))

(defun cadlay:project (entity / ed flags closed next vertex xyz xy pts props pair)
  (setq ed (entget entity) flags (cdr (assoc 70 ed)))
  (cond
    ((or (/= (cdr (assoc 0 ed)) "POLYLINE") (/= 8 (logand flags 126)))
      (prompt "\nВыберите простую 3D-полилинию без сглаживания и сетки."))
    ((cadlay:locked ed) (prompt "\nИсходный слой заблокирован."))
    (T
      (setq closed (= 1 (logand 1 flags)) next (entnext entity))
      (while (and next (= (cdr (assoc 0 (setq vertex (entget next)))) "VERTEX"))
        (setq xyz (cdr (assoc 10 vertex)) xy (list (car xyz) (cadr xyz)))
        (if (not (equal xy (car pts) 1e-9)) (setq pts (cons xy pts)))
        (setq next (entnext next)))
      (if (and closed pts (equal (car pts) (last pts) 1e-9)) (setq pts (cdr pts)))
      (if (< (length pts) (if closed 3 2))
        (prompt "\nПроекция вырождается. Копия не создана.")
        (progn
          (foreach pair ed
            (if (member (car pair) '(8 6 62 420 430 440 48 370)) (setq props (cons pair props))))
          (if (entmake
                (append '((0 . "LWPOLYLINE") (100 . "AcDbEntity")) (reverse props)
                        (list '(100 . "AcDbPolyline") (cons 90 (length pts))
                              (cons 70 (logand flags 129)) '(38 . 0.0))
                        (mapcar '(lambda (p) (cons 10 p)) (reverse pts))
                        '((210 0.0 0.0 1.0))))
            (prompt "\nСоздана копия в плоскости XY мировой системы координат. Оригинал сохранён.")
            (prompt "\nAutoCAD не создал полилинию.")))))))

(defun c:CSTPLINE3D (/ pick)
  (vl-load-com)
  (if (setq pick (entsel "\nВыберите 3D-полилинию для проекции на XY (Z=0): "))
    (cadlay:edit 'cadlay:project (list (car pick))))
  (princ))

(defun cadlay:collect-text (ss / i en obj text result)
  (setq i 0)
  (repeat (sslength ss)
    (setq en (ssname ss i) i (1+ i))
    (if (not (cadlay:locked (entget en)))
      (progn
        (setq obj (vlax-ename->vla-object en) text (vla-get-TextString obj))
        (if (and (not (vl-string-search "%<" text)) (< (strlen text) 256))
          (setq result (cons (list obj text) result))))))
  (reverse result))

(defun cadlay:write-text (rows / done row failed result)
  (while (and rows (not failed))
    (setq row (car rows) rows (cdr rows)
          result (vl-catch-all-apply 'vla-put-TextString (list (car row) (caddr row))))
    (if (vl-catch-all-error-p result)
      (setq failed T)
      (setq done (cons row done))))
  (if failed
    (progn
      (foreach row done (vl-catch-all-apply 'vla-put-TextString (list (car row) (cadr row))))
      (prompt "\nНе удалось изменить один из текстов. Проверьте прежние значения."))
    (prompt (strcat "\nПронумеровано объектов " (itoa (length done)) "."))))

(defun cadlay:number-text (/ sel rows start step prefix suffix mode changes row number new ok)
  (prompt "\nУкажите тексты по очереди в порядке нумерации.")
  (if (and (setq sel (ssget '((0 . "TEXT,MTEXT"))))
           (setq rows (cadlay:collect-text sel)))
    (progn
      (if (< (length rows) (sslength sel))
        (prompt "\nПропущены длинные тексты, поля или объекты на заблокированных слоях."))
      (setq start (getint "\nНачальный номер <1>: "))
      (initget 2)
      (setq step (getint "\nШаг нумерации <1>: ")
            prefix (getstring T "\nПрефикс или Enter: ")
            suffix (getstring T "\nСуффикс или Enter: "))
      (initget "Перед После Заменить _Before After Replace")
      (setq mode (getkword "\nРазместить номер [Перед/После/Заменить] <Перед>: ")
            start (if start start 1) step (if step step 1) ok T)
      (foreach row rows
        (setq number (strcat prefix (itoa start) suffix)
              new (cond ((= mode "Replace") number)
                        ((= mode "After") (strcat (cadr row) " " number))
                        (T (strcat number " " (cadr row))))
              start (+ start step))
        (if (> (strlen new) 255) (setq ok nil))
        (setq changes (cons (append row (list new)) changes)))
      (if ok (cadlay:edit 'cadlay:write-text (list (reverse changes)))
        (prompt "\nПосле нумерации текст длиннее 255 символов. Изменения не внесены.")))
    (prompt "\nНет доступных текстов без полей.")))

(defun c:CSTNUMBERING (/ mode)
  (vl-load-com)
  (if (member cstui:mode '("Text" "Cells"))
    (setq mode cstui:mode)
    (progn
      (initget "Тексты Ячейки _Text Cells")
      (setq mode (getkword "\nЧто нумеровать [Тексты/Ячейки] <Тексты>: "))))
  (if (= mode "Cells") (c:CSTTABLENUM) (cadlay:number-text))
  (princ))

(princ)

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

;;; Local product cards. cadcatalog:open is called by CSTPRODUCTINSERT.
;;; A card is (kind source position title designation unit mass).
;;; The last five strings map directly to cadprod:insert, CADSTUDIO_ITEM v1.

(defun cadcatalog:path (/ base root dir)
  (if (and (setq base (getenv "LOCALAPPDATA")) (/= base "")
           (setq root (strcat base "\\SheetStudio") dir (strcat root "\\catalog"))
           (or (vl-file-directory-p root) (vl-mkdir root))
           (or (vl-file-directory-p dir) (vl-mkdir dir)))
    (strcat dir "\\products-v1.tsv")))

(defun cadcatalog:file (path mode)
  (if (= (getvar "LISPSYS") 0)
    (open path mode)
    (open path mode "utf8")))

(defun cadcatalog:split (s / at out)
  (while (setq at (vl-string-search "\t" s))
    (setq out (cons (substr s 1 at) out) s (substr s (+ at 2))))
  (reverse (cons s out)))

(defun cadcatalog:line (card / s field)
  (setq s (car card))
  (foreach field (cdr card) (setq s (strcat s "\t" field)))
  s)

(defun cadcatalog:valid (card / src)
  (and (= (length card) 7)
       (vl-every '(lambda (s)
                    (and (eq (type s) 'STR)
                         (not (vl-string-search "\t" s))
                         (not (vl-string-search "\n" s))
                         (not (vl-string-search "\r" s)))) card)
       (setq src (cadr card)) (/= src "") (/= (vl-string-trim " " (nth 3 card)) "")
       (vl-every '(lambda (s) (<= (strlen s) 60)) (cddr card))
       (cond
         ((= (car card) "DWG")
          (and (= (substr src 2 2) ":\\") (wcmatch (strcase (substr src 1 1)) "[A-Z]")
               (not (vl-string-search ":" src 2))
               (equal (vl-filename-extension (strcase src)) ".DWG")))
         ((= (car card) "BLOCK")
          (and (not (vl-string-search "\\" src)) (not (vl-string-search "/" src))
               (not (vl-string-search ":" src)) (not (vl-string-search "|" src))
               (/= (substr src 1 1) "*"))))))

(defun cadcatalog:key (card)
  (mapcar 'strcase (list (car card) (cadr card) (nth 3 card) (nth 4 card))))

(defun cadcatalog:read (path / file s card cards seen key unique)
  (if (and (findfile path) (setq file (cadcatalog:file path "r")))
    (progn
      (while (setq s (read-line file))
        (if (cadcatalog:valid (setq card (cadcatalog:split s)))
          (setq cards (cons card cards))))
      (close file)))
  ;; Newest complete revision wins. Never evaluate text from a catalog.
  (foreach card cards
    (setq key (cadcatalog:key card))
    (if (not (member key seen))
      (setq seen (cons key seen) unique (cons card unique))))
  (reverse unique))

(defun cadcatalog:save (path card / file result)
  (if (setq file (cadcatalog:file path "a"))
    (progn
      (setq result (vl-catch-all-apply 'write-line (list (cadcatalog:line card) file)))
      (close file)
      (and (not (vl-catch-all-error-p result))
           (equal card (car (cadcatalog:read path)))))))

;;; Only static DCL is written to a session temp file. User data is passed via
;;; set_tile and add_list, never interpolated into dialog code or callbacks.
(defun cadcatalog:dialog (/ path file line)
  (setq path (vl-filename-mktemp "cadstudio-products-" nil ".dcl"))
  (if (and path (setq file (open path "w")))
    (progn
      (foreach line
        '("cadcatalog : dialog { label = \"Чертежи  |  Мои изделия\";"
          " : edit_box { label = \"Поиск\"; key = \"filter\"; edit_width = 56; }"
          " : list_box { key = \"items\"; width = 70; height = 8; }"
          " : row {"
          "  : button { label = \"Выбрать DWG...\"; key = \"file\"; }"
          "  : button { label = \"Взять блок с чертежа...\"; key = \"pick\"; }"
          " }"
          " : boxed_column { label = \"Карточка изделия\";"
          "  : text { key = \"source\"; width = 68; fixed_width = true; }"
          "  : edit_box { label = \"Наименование\"; key = \"title\"; edit_width = 46; edit_limit = 60; }"
          "  : edit_box { label = \"Обозначение\"; key = \"mark\"; edit_width = 46; edit_limit = 60; }"
          "  : row {"
          "   : edit_box { label = \"Позиция\"; key = \"pos\"; edit_width = 9; edit_limit = 60; }"
          "   : edit_box { label = \"Ед. изм.\"; key = \"unit\"; edit_width = 8; edit_limit = 60; }"
          "   : edit_box { label = \"Масса, кг\"; key = \"mass\"; edit_width = 10; edit_limit = 60; }"
          "  }"
          " }"
          " : text { key = \"status\"; width = 70; fixed_width = true; }"
          " : row {"
          "  : button { label = \"Сохранить в каталог\"; key = \"save\"; }"
          "  : button { label = \"Вставить\"; key = \"insert\"; is_default = true; }"
          "  : button { label = \"Закрыть\"; key = \"cancel\"; is_cancel = true; }"
          " }"
          "}")
        (write-line line file))
      (close file)
      (load_dialog path))))

(defun cadcatalog:show (card / src key)
  (setq cadcatalog:current card)
  (if card
    (progn
      (setq src (cadr card))
      (set_tile "source" (strcat (if (= (car card) "DWG") "DWG   " "Блок   ")
                                  (if (> (strlen src) 58) (strcat "..." (substr src (- (strlen src) 54))) src)))
      (mapcar 'set_tile '("pos" "title" "mark" "unit" "mass") (cddr card)))
    (progn
      (set_tile "source" "Выберите файл DWG или блок на чертеже.")
      (foreach key '("pos" "title" "mark" "unit" "mass") (set_tile key ""))))
  (mode_tile "save" (if card 0 1))
  (mode_tile "insert" (if card 0 1)))

(defun cadcatalog:list (query / row)
  (setq cadcatalog:shown
    (vl-remove-if-not
      '(lambda (r) (or (= query "") (vl-string-search (strcase query) (strcase (cadcatalog:line r)))))
      cadcatalog:cards))
  (start_list "items")
  (foreach row cadcatalog:shown
    (add_list (strcat (nth 3 row) "    " (nth 4 row) "    ["
                      (if (= (car row) "DWG") (vl-filename-base (cadr row)) (cadr row)) "]")))
  (end_list)
  (if cadcatalog:shown (set_tile "items" "0"))
  (cadcatalog:show (car cadcatalog:shown)))

(defun cadcatalog:accept (code / row)
  (setq row (append (list (car cadcatalog:current) (cadr cadcatalog:current))
                    (mapcar '(lambda (k) (vl-string-trim " " (get_tile k)))
                            '("pos" "title" "mark" "unit" "mass"))))
  (if (cadcatalog:valid row)
    (progn (setq cadcatalog:current row) (done_dialog code))
    (set_tile "status" "Заполните наименование. Нужен локальный DWG или обычный блок.")))

(defun cadcatalog:pick (/ pick obj item)
  (if (setq pick (cadprod:pick))
    (progn
      (setq obj (vlax-ename->vla-object (car pick)) item (cadr pick))
      (list "BLOCK" (if (vlax-property-available-p obj 'EffectiveName)
                      (vla-get-EffectiveName obj) (vla-get-Name obj))
            (nth 0 item) (nth 1 item) (nth 2 item) (nth 5 item) (nth 6 item)))))

(defun cadcatalog:source (card / src name)
  (setq src (cadr card))
  (cond
    ((= "BLOCK" (car card))
     (if (cadprod:block-ok src) src
       (progn (prompt "\nВ этом чертеже нет такого блока. Для переноса используйте DWG.") nil)))
    ((tblsearch "BLOCK" (setq name (vl-filename-base src)))
     (if (cadprod:block-ok name)
       (progn
         (initget "Да Нет _Yes No")
         (if (= "Yes" (getkword (strcat "\nВ чертеже уже есть блок «" name
              "». Использовать его вместо файла [Да/Нет] <Нет>: "))) name))
       (progn (prompt "\nИмя занято внешней ссылкой или служебным блоком.") nil)))
    ((findfile src) src)
    (T (prompt (strcat "\nФайл не найден. Выберите DWG заново. " src)) nil)))

(defun cadcatalog:place (card / src point)
  (if (and (setq src (cadcatalog:source card))
           (setq point (getpoint "\nТочка вставки изделия: ")))
    (cadprod:run 'cadprod:insert (list src (trans point 1 0) 1.0 0.0 (cddr card)))))

(defun cadcatalog:open (/ *error* path dialog code cadcatalog:shown cadcatalog:current
                          cadcatalog:cards draft picked status)
  (defun *error* (message)
    (if (and dialog (> dialog 0)) (unload_dialog dialog))
    (if message (prompt (strcat "\nКаталог закрыт. " message)))
    (princ))
  (vl-load-com)
  (cond
    ((not (setq path (cadcatalog:path))) (prompt "\nПапка локального каталога недоступна."))
    ((or (not (setq dialog (cadcatalog:dialog))) (< dialog 0))
     (prompt "\nНе удалось загрузить окно каталога изделий."))
    (T
     (setq cadcatalog:cards (cadcatalog:read path) code 2
           status "Сохраните изделие для повторной вставки или вставьте разово.")
     (while (and (> code 1) (new_dialog "cadcatalog" dialog))
       (cadcatalog:list "")
       (if draft (progn (set_tile "items" "") (cadcatalog:show draft)))
       (set_tile "status" status)
       (action_tile "filter" "(cadcatalog:list $value)")
       (action_tile "items" "(cadcatalog:show (nth (atoi $value) cadcatalog:shown))")
       (action_tile "file" "(done_dialog 2)")
       (action_tile "pick" "(done_dialog 3)")
       (action_tile "save" "(cadcatalog:accept 4)")
       (action_tile "insert" "(cadcatalog:accept 1)")
       (action_tile "cancel" "(done_dialog 0)")
       (setq code (start_dialog) draft cadcatalog:current)
       (cond
         ((= code 2)
          (if (setq picked (getfiled "Локальный файл изделия" "" "dwg" 0))
            (setq draft (list "DWG" picked "" (substr (vl-filename-base picked) 1 60) "" "шт." "")
                  status "Измените свойства, затем сохраните карточку или вставьте изделие.")))
         ((= code 3)
          (if (setq picked (cadcatalog:pick))
            (setq draft picked status "Блок доступен в чертежах с таким же определением блока.")))
         ((= code 4)
          (cond
            ((member draft cadcatalog:cards) (setq status "Эта карточка уже есть в каталоге."))
            ((cadcatalog:save path draft)
             (setq cadcatalog:cards (cadcatalog:read path) draft nil status "Карточка сохранена."))
            (T (setq status "Не удалось записать каталог. Проверьте доступ к папке."))))))
     (unload_dialog dialog)
     (setq dialog nil)
     (if (= code 1) (cadcatalog:place draft))))
  (princ))

(princ)

;;; LWPolyline tools. One entmod per successful edit. Input geometry is
;;; evaluated in WCS XY at the original elevation, never in the current UCS.
(vl-load-com)

(defun cadvx:xy (pt) (list (car pt) (cadr pt)))
(defun cadvx:pt (v) (cdr (assoc 10 v)))
(defun cadvx:value (v code / pair)
  (if (setq pair (assoc code v)) (cdr pair) 0.0))
(defun cadvx:put (v code val / old)
  (if (setq old (assoc code v)) (subst (cons code val) old v)
    (append v (list (cons code val)))))
(defun cadvx:straight (v) (equal (cadvx:value v 42) 0.0 1e-12))
(defun cadvx:same (a b) (equal (cadvx:pt a) (cadvx:pt b) 1e-8))
(defun cadvx:delta (a b) (mapcar '- a b))
(defun cadvx:dot (a b) (+ (* (car a) (car b)) (* (cadr a) (cadr b))))
(defun cadvx:cross (a b) (- (* (car a) (cadr b)) (* (cadr a) (car b))))

;;; Keep the original attribute order, widths, vertex identifiers and extrusion.
(defun cadvx:parse (data / head current verts tail pair code)
  (foreach pair data
    (setq code (car pair))
    (cond
      ((= code 10)
       (if current (setq verts (cons (reverse current) verts)))
       (setq current (list pair)))
      ((not current) (setq head (cons pair head)))
      ((member code '(40 41 42 91)) (setq current (cons pair current)))
      (T (setq tail (cons pair tail)))))
  (if current (setq verts (cons (reverse current) verts)))
  (list (reverse head) (reverse verts) (reverse tail)))

(defun cadvx:save (parts verts / head data v)
  (setq head (cadvx:put (car parts) 90 (length verts)) data (caddr parts))
  (foreach v (reverse verts) (setq data (append v data)))
  (if (entmod (append head data))
    (progn (entupd (cdr (assoc -1 head))) T)))

(defun cadvx:redundant (a b c / u v w)
  (setq u (cadvx:delta (cadvx:pt b) (cadvx:pt a))
        v (cadvx:delta (cadvx:pt c) (cadvx:pt b))
        w (cadvx:value a 40))
  (and (cadvx:straight a) (cadvx:straight b)
       (equal w (cadvx:value a 41) 1e-10)
       (equal w (cadvx:value b 40) 1e-10)
       (equal w (cadvx:value b 41) 1e-10)
       (> (cadvx:dot u v) 0.0)
       (<= (abs (cadvx:cross u v)) (* 1e-8 (distance (cadvx:pt a) (cadvx:pt c))))))

(defun cadvx:clean (verts closed dup / stack v)
  (foreach v verts
    (cond
      ((and dup stack (cadvx:same (car stack) v) (cadvx:straight (car stack)))
       (setq stack (cdr stack)))
      ((and (not dup) (cdr stack) (cadvx:redundant (cadr stack) (car stack) v))
       (setq stack (cdr stack))))
    (setq stack (cons v stack)))
  (if (and closed (cdr stack))
    (if dup
      (if (and (cadvx:straight (car stack)) (cadvx:same (car stack) (last stack)))
        (setq stack (cdr stack)))
      (progn
        (while (and (cddr stack) (cadvx:redundant (cadr stack) (car stack) (last stack)))
          (setq stack (cdr stack)))
        (setq stack (reverse stack))
        (while (and (cddr stack) (cadvx:redundant (last stack) (car stack) (cadr stack)))
          (setq stack (cdr stack)))
        (setq stack (reverse stack)))))
  (if (>= (length stack) (if closed 3 2)) (reverse stack)))

;;; Sign and magnitude of tan(sweep/4) for the arc from a to b through q.
(defun cadvx:arc (a b q / u v det half)
  (setq u (cadvx:delta a q) v (cadvx:delta b q) det (cadvx:cross u v))
  (if (and (> (distance a b) 1e-8)
           (> (abs det) (* 1e-8 (distance a q) (distance b q))))
    (progn
      (setq half (* 0.5 (- pi (atan (abs det) (cadvx:dot u v)))))
      (* (if (< det 0.0) 1.0 -1.0) (/ (sin half) (cos half))))))

(defun cadvx:replace (verts index replacement / result i v)
  (setq i 0)
  (foreach v verts
    (setq result (if (= i index) (append (reverse replacement) result) (cons v result))
          i (1+ i)))
  (reverse result))

(defun cadvx:move (verts closed pick / idx n i d best v pt prev next)
  (setq i 0 n (length verts))
  (foreach v verts
    (setq d (distance pick (cadvx:pt v)))
    (if (or (not best) (< d best)) (setq best d idx i))
    (setq i (1+ i)))
  (setq prev (if (or closed (> idx 0)) (nth (rem (+ idx n -1) n) verts))
        next (if (or closed (< idx (1- n))) (nth (rem (1+ idx) n) verts)))
  (if (setq pt (getpoint (trans (cadvx:base (nth idx verts)) 0 1) "\nНовое положение вершины: "))
    (progn
      (setq pt (cadvx:xy (trans pt 1 0)))
      (if (or (and prev (equal pt (cadvx:pt prev) 1e-8))
              (and next (equal pt (cadvx:pt next) 1e-8)))
        (prompt "\nВершина совпадает с соседней.")
        (cadvx:replace verts idx (list (cadvx:put (nth idx verts) 10 pt)))))))

(defun cadvx:base (v) (append (cadvx:pt v) (list cadvx:z)))

;;; Split both the sweep and the interpolated width in proportion to arc length.
(defun cadvx:add (name verts idx nearest / a ds de d ratio angle w new item maxid)
  (setq a (nth idx verts)
        ds (vlax-curve-getDistAtParam name idx)
        de (vlax-curve-getDistAtParam name (1+ idx))
        d (vlax-curve-getDistAtPoint name nearest))
  (if (and ds de d (> (- d ds) 1e-8) (> (- de d) 1e-8))
    (progn
      (setq ratio (/ (- d ds) (- de ds))
            angle (atan (cadvx:value a 42))
            w (+ (* (- 1.0 ratio) (cadvx:value a 40)) (* ratio (cadvx:value a 41)))
            new (cadvx:put a 10 (cadvx:xy nearest)))
      (if (assoc 91 a)
        (progn
          (setq maxid 0)
          (foreach item verts (setq maxid (max maxid (fix (cadvx:value item 91)))))
          (setq new (cadvx:put new 91 (if (zerop maxid) 0 (1+ maxid))))))
      (if (not (cadvx:straight a))
        (setq a (cadvx:put a 42 (/ (sin (* ratio angle)) (cos (* ratio angle))))
              new (cadvx:put new 42 (/ (sin (* (- 1.0 ratio) angle)) (cos (* (- 1.0 ratio) angle))))))
      (if (or (assoc 40 a) (assoc 41 a))
        (setq a (cadvx:put a 41 w) new (cadvx:put new 40 w)))
      (cadvx:replace verts idx (list a new)))
    (prompt "\nУкажите место внутри сегмента, вдали от его концов.")))

(defun cadvx:segment (mode name verts closed pick / nearest param idx a b q bulge)
  (setq nearest (vlax-curve-getClosestPointTo name pick)
        param (vlax-curve-getParamAtPoint name nearest)
        idx (min (fix param) (- (length verts) (if closed 1 2)))
        a (nth idx verts) b (nth (rem (1+ idx) (length verts)) verts))
  (cond
    ((eq mode 'add) (cadvx:add name verts idx nearest))
    ((eq mode 'straight) (cadvx:replace verts idx (list (cadvx:put a 42 0.0))))
    ((not (cadvx:straight a)) (prompt "\nДля новой дуги выберите прямой сегмент."))
    ((setq q (getpoint "\nУкажите точку на будущей дуге: "))
     (if (setq bulge (cadvx:arc (cadvx:pt a) (cadvx:pt b) (cadvx:xy (trans q 1 0))))
       (cadvx:replace verts idx (list (cadvx:put a 42 bulge)))
       (prompt "\nДля дуги нужны три разные точки вне одной прямой.")))))

(defun cadvx:copies (source verts base / v point obj)
  (foreach v verts
    (setq point (cadvx:base v))
    (if (not (equal base point 1e-8))
      (progn
        (setq obj (vla-Copy source) cadvx:created (cons obj cadvx:created))
        (vla-Move obj (vlax-3d-point base) (vlax-3d-point point)))))
  (prompt (strcat "\nСоздано копий " (itoa (length cadvx:created)))))

(defun cadvx:object (verts / sel source base doc res cadvx:created item)
  (if (and (setq sel (entsel "\nВыберите копируемый объект: "))
           (setq base (getpoint "\nЕго базовая точка: ")))
    (progn
      (setq source (vlax-ename->vla-object (car sel))
            doc (vla-get-ActiveDocument (vlax-get-acad-object)))
      (if (not (vlax-write-enabled-p source))
        (prompt "\nСлой копируемого объекта заблокирован.")
        (progn
          (vla-StartUndoMark doc)
          (setq res (vl-catch-all-apply 'cadvx:copies (list source verts (trans base 1 0))))
          (if (vl-catch-all-error-p res)
            (progn
              (foreach item cadvx:created (vl-catch-all-apply 'vla-Delete (list item)))
              (prompt (strcat "\nКопирование прервано. " (vl-catch-all-error-message res)))))
          (vla-EndUndoMark doc))))))

(defun cadvx:edit (mode / sel name data parts verts closed pick cadvx:z result)
  (if (setq sel (entsel (cond
                     ((eq mode 'move) "\nУкажите полилинию рядом с нужной вершиной: ")
                     ((eq mode 'add) "\nЩёлкните в месте добавления вершины на полилинии: ")
                     ((member mode '(straight arc)) "\nУкажите нужный сегмент полилинии: ")
                     (T "\nВыберите полилинию: "))))
    (progn
      (setq name (car sel) data (entget name))
      (cond
        ((not (and (= "LWPOLYLINE" (cdr (assoc 0 data)))
                   (or (not (assoc 210 data)) (equal (cdr (assoc 210 data)) '(0.0 0.0 1.0) 1e-8))))
         (prompt "\nТребуется лёгкая полилиния в плоскости XY с нормалью +Z."))
        ((and (not (eq mode 'object)) (not (vlax-write-enabled-p (vlax-ename->vla-object name))))
         (prompt "\nПолилиния недоступна для изменения."))
        (T
         (setq parts (cadvx:parse data) verts (cadr parts)
               closed (= 1 (logand 1 (cdr (assoc 70 data))))
               cadvx:z (cadvx:value data 38) pick (trans (cadr sel) 1 0))
         (cond
           ((< (length verts) 2) (prompt "\nНедостаточно вершин."))
           ((eq mode 'object) (cadvx:object verts))
           (T
            (setq result
              (cond
                ((member mode '(dup collinear)) (cadvx:clean verts closed (eq mode 'dup)))
                ((eq mode 'flat) (mapcar '(lambda (v) (cadvx:put v 42 0.0)) verts))
                ((eq mode 'move) (cadvx:move verts closed (cadvx:xy pick)))
                (T (cadvx:segment mode name verts closed pick))))
            (cond
              ((or (not result) (equal verts result)) (prompt "\nПолилиния не изменена."))
              ((cadvx:save parts result)
               (prompt (strcat "\nВершин было " (itoa (length verts)) ", стало " (itoa (length result)) ".")))
              (T (prompt "\nAutoCAD не принял изменение полилинии.")))))))))
  (princ))

(defun c:CSTPLDUP () (cadvx:edit 'dup))
(defun c:CSTPLCOLLINEAR () (cadvx:edit 'collinear))
(defun c:CSTPLOBJECT () (cadvx:edit 'object))
(defun c:CSTPLSTRAIGHT () (cadvx:edit 'straight))
(defun c:CSTPLARC () (cadvx:edit 'arc))
(defun c:CSTPLADD () (cadvx:edit 'add))
(defun c:CSTPLFLAT () (cadvx:edit 'flat))
(defun c:CSTPLMOVE () (cadvx:edit 'move))
(princ)

;;; Independent curve tools. Keep every source entity unchanged.

(defun cadcurve:space (/ doc)
  (setq doc (vla-get-ActiveDocument (vlax-get-acad-object)))
  (if (= (getvar "CVPORT") 1) (vla-get-PaperSpace doc) (vla-get-ModelSpace doc)))

(defun cadcurve:track (obj)
  (if obj (setq cadcurve:created (cons obj cadcurve:created)))
  obj)

(defun cadcurve:make (data)
  (if (entmake data)
    (cadcurve:track (vlax-ename->vla-object (entlast)))))

(defun cadcurve:run (fn args / doc cadcurve:created result obj)
  (setq doc (vla-get-ActiveDocument (vlax-get-acad-object)))
  (vla-StartUndoMark doc)
  (setq result (vl-catch-all-apply fn args))
  (if (or (not result) (vl-catch-all-error-p result))
    (progn
      (foreach obj cadcurve:created (vl-catch-all-apply 'vla-Delete (list obj)))
      (prompt "\nНе удалось построить все объекты. Проверьте кривые и доступ к слоям."))
    (prompt (strcat "\nСоздано объектов " (itoa (length cadcurve:created)) ". Исходные объекты сохранены.")))
  (vla-EndUndoMark doc))

(defun cadcurve:lw (vertices normal elevation closed props)
  (cadcurve:make
    (append '((0 . "LWPOLYLINE") (100 . "AcDbEntity")) props
      (list '(100 . "AcDbPolyline") (cons 90 (length vertices))
            (cons 70 (if closed 1 0)) (cons 38 elevation))
      (apply 'append (mapcar '(lambda (v) (list (cons 10 (list (car v) (cadr v)))
                                               (cons 42 (caddr v)))) vertices))
      (list (cons 210 normal)))))

(defun cadcurve:flatten (p z) (list (car p) (cadr p) z))

(defun cadcurve:polygon (pts / normal ocs)
  (setq normal (trans '(0.0 0.0 1.0) 1 0 T)
        ocs (mapcar '(lambda (p) (trans (cadcurve:flatten p (caddar pts)) 1 normal)) pts))
  (cadcurve:lw (mapcar '(lambda (p) (cadcurve:flatten p 0.0)) ocs)
               normal (caddar ocs) T nil))

(defun c:CSTPLRECT (/ a b side dx dy len2 ratio off)
  (vl-load-com)
  (if (and (setq a (getpoint "\nПервый угол прямоугольника: "))
           (setq b (getpoint a "\nВторой угол на первой стороне: "))
           (setq side (getpoint b "\nТочка на противоположной стороне: ")))
    (progn
      (setq dx (- (car b) (car a)) dy (- (cadr b) (cadr a)) len2 (+ (* dx dx) (* dy dy)))
      (if (> len2 1e-16)
        (setq ratio (/ (- (* dx (- (cadr side) (cadr a))) (* dy (- (car side) (car a)))) len2)
              off (list (* (- dy) ratio) (* dx ratio) 0.0)))
      (if (and off (> (distance off '(0.0 0.0 0.0)) 1e-8))
        (cadcurve:run 'cadcurve:polygon (list (list a b (mapcar '+ b off) (mapcar '+ a off))))
        (prompt "\nТочки не задают прямоугольник в плоскости текущей ПСК."))))
  (princ))

(defun cadcurve:turn (a b c)
  (- (* (- (car b) (car a)) (- (cadr c) (cadr a)))
     (* (- (cadr b) (cadr a)) (- (car c) (car a)))))

(defun c:CSTPLQUAD (/ a b c d)
  (vl-load-com)
  (if (and (setq a (getpoint "\nПервый угол четырёхугольника: "))
           (setq b (getpoint a "\nВторой угол: "))
           (setq c (getpoint b "\nТретий угол: "))
           (setq d (getpoint c "\nЧетвёртый угол: ")))
    (progn
      (setq b (cadcurve:flatten b (caddr a)) c (cadcurve:flatten c (caddr a)) d (cadcurve:flatten d (caddr a)))
      (if (or (inters a b c d T) (inters b c d a T)
              (vl-some '(lambda (x) (< (abs x) 1e-12))
                       (list (cadcurve:turn a b c) (cadcurve:turn b c d)
                             (cadcurve:turn c d a) (cadcurve:turn d a b))))
        (prompt "\nУкажите четыре разных угла по контуру без пересечения сторон.")
        (cadcurve:run 'cadcurve:polygon (list (list a b c d))))))
  (princ))

(defun cadcurve:len (en)
  (vlax-curve-getDistAtParam en (vlax-curve-getEndParam en)))

(defun cadcurve:pick (label / en len)
  (if (setq en (car (entsel label)))
    (progn
      (setq len (vl-catch-all-apply 'cadcurve:len (list en)))
      (if (and (numberp len) (> len 1e-8)) en
        (progn (prompt "\nНужна конечная кривая положительной длины.") nil)))))

(defun cadcurve:at (en dist len)
  (cond ((<= dist 0.0) (vlax-curve-getStartPoint en))
        ((>= dist len) (vlax-curve-getEndPoint en))
        (T (vlax-curve-getPointAtDist en dist))))

(defun cadcurve:mid (a b n / la lb closed offset reverse-dir a0 b0 a1 b1 sample idx f pos pt pts z obj)
  (setq la (cadcurve:len a) lb (cadcurve:len b)
        closed (and (vlax-curve-isClosed a) (vlax-curve-isClosed b))
        a0 (vlax-curve-getStartPoint a) b0 (vlax-curve-getStartPoint b)
        a1 (vlax-curve-getEndPoint a) b1 (vlax-curve-getEndPoint b)
        offset 0.0 idx 0)
  (if closed
    (setq offset (/ (vlax-curve-getDistAtPoint b (vlax-curve-getClosestPointTo b a0)) lb)
          sample (cadcurve:at a (* 0.01 la) la)
          reverse-dir (< (distance sample (cadcurve:at b (* lb (rem (+ offset 0.99) 1.0)) lb))
                         (distance sample (cadcurve:at b (* lb (rem (+ offset 0.01) 1.0)) lb))))
    (setq reverse-dir (< (+ (distance a0 b1) (distance a1 b0))
                          (+ (distance a0 b0) (distance a1 b1)))))
  (repeat n
    (setq f (/ (float idx) (if closed n (1- n)))
          pos (if reverse-dir (- 1.0 f) f)
          pos (if closed (rem (+ pos offset) 1.0) pos)
          pt (mapcar '(lambda (x y) (* 0.5 (+ x y)))
                     (cadcurve:at a (* la f) la) (cadcurve:at b (* lb pos) lb))
          idx (1+ idx))
    (if (not (equal pt (car pts) 1e-8)) (setq pts (cons pt pts))))
  (setq pts (reverse pts) z (caddar pts))
  (if (>= (length pts) (if closed 3 2))
    (if (vl-every '(lambda (p) (equal (caddr p) z 1e-8)) pts)
      (cadcurve:lw (mapcar '(lambda (p) (cadcurve:flatten p 0.0)) pts) '(0.0 0.0 1.0) z closed nil)
      (progn
        (setq obj (cadcurve:track (vlax-invoke (cadcurve:space) 'Add3DPoly (apply 'append pts))))
        (if closed (vla-put-Closed obj :vlax-true))
        obj))))

(defun c:CSTPLMID (/ a b n)
  (vl-load-com)
  (if (and (setq a (cadcurve:pick "\nПервая кривая: "))
           (setq b (cadcurve:pick "\nВторая кривая: ")))
    (if (or (eq a b) (not (eq (vlax-curve-isClosed a) (vlax-curve-isClosed b))))
      (prompt "\nВыберите две разные кривые, обе замкнутые или обе открытые.")
      (progn
        (initget 6)
        (setq n (getint "\nЧисло точек по долям длины каждой кривой <32>: "))
        (if (null n) (setq n 32))
        (if (<= (if (vlax-curve-isClosed a) 3 2) n 2000)
          (cadcurve:run 'cadcurve:mid (list a b n))
          (prompt "\nУкажите от 2 до 2000 точек, для замкнутых кривых от 3.")))))
  (princ))

(defun cadcurve:hits (en / source ss i target coords p pts)
  (setq source (vlax-ename->vla-object en) i 0)
  (prompt "\nВыберите пересекающие объекты.")
  (if (setq ss (ssget))
    (repeat (sslength ss)
      (setq target (ssname ss i) i (1+ i))
      (if (not (eq en target))
        (progn
          (setq coords (vl-catch-all-apply 'vlax-invoke
                        (list source 'IntersectWith (vlax-ename->vla-object target) 0)))
          (while (and (listp coords) (cddr coords))
            (setq p (list (car coords) (cadr coords) (caddr coords)) coords (cdddr coords))
            (if (not (vl-some '(lambda (q) (equal p q 1e-8)) pts)) (setq pts (cons p pts))))))))
  (if (not pts) (prompt "\nПересечения в пространстве не найдены. Проверьте отметки Z."))
  pts)

(defun cadcurve:markers (pts source base / pt obj)
  (foreach pt pts
    (if source
      (progn
        (setq obj (cadcurve:track (vla-Copy source)))
        (vla-Move obj (vlax-3d-point base) (vlax-3d-point pt)))
      (cadcurve:track (vla-AddPoint (cadcurve:space) (vlax-3d-point pt)))))
  T)

(defun c:CSTPLCROSS (/ en pts mode source base)
  (vl-load-com)
  (if (and (setq en (cadcurve:pick "\nИсходная кривая: ")) (setq pts (cadcurve:hits en)))
    (progn
      (initget "Точки Копии _Points Copies")
      (setq mode (getkword "\nСоздать на пересечениях [Точки/Копии] <Точки>: "))
      (if (= mode "Copies")
        (if (and (setq source (car (entsel "\nВыберите объект для копирования: ")))
                 (setq base (getpoint "\nЕго базовая точка: ")))
          (cadcurve:run 'cadcurve:markers (list pts (vlax-ename->vla-object source) (trans base 1 0))))
        (cadcurve:run 'cadcurve:markers (list pts nil nil)))))
  (princ))

(defun cadcurve:cuts (en pts / p d len cuts)
  (setq len (cadcurve:len en))
  (foreach p pts
    (setq d (vlax-curve-getDistAtPoint en (vlax-curve-getClosestPointTo en p)))
    (if (and (numberp d) (or (vlax-curve-isClosed en) (< 1e-8 d (- len 1e-8))))
      (progn
        (if (equal d len 1e-8) (setq d 0.0))
        (if (not (vl-some '(lambda (x) (equal d x 1e-8)) cuts)) (setq cuts (cons d cuts))))))
  (setq cuts (vl-sort cuts '<))
  (cond
    ((vlax-curve-isClosed en)
      (if (cdr cuts) (append cuts (list (+ len (car cuts))))))
    (cuts (append (list 0.0) cuts (list len)))))

;;; Split a bulged LW segment by actual arc length, preserving arc curvature.
(defun cadcurve:fragment (en start finish / i d1 d2 part ang bulge pt vertices)
  (setq i (fix (vlax-curve-getParamAtDist en start)))
  (while (< start (- finish 1e-9))
    (setq d1 (vlax-curve-getDistAtParam en i)
          d2 (vlax-curve-getDistAtParam en (1+ i))
          part (min finish d2))
    (if (> (- part start) 1e-9)
      (progn
        (setq bulge (vla-GetBulge (vlax-ename->vla-object en) i)
              ang (* (atan bulge) (/ (- part start) (- d2 d1)))
              pt (trans (vlax-curve-getPointAtDist en start) 0 en)
              vertices (cons (cadcurve:flatten pt (/ (sin ang) (cos ang))) vertices))))
    (setq i (1+ i) start (max start part)))
  (reverse vertices))

(defun cadcurve:part (en ed props kind len start finish / p q vertices center)
  (setq p (cadcurve:at en start len)
        q (cadcurve:at en (if (> finish len) (- finish len) finish) len))
  (cond
    ((= kind "LINE")
      (cadcurve:make (append '((0 . "LINE") (100 . "AcDbEntity")) props
        (list '(100 . "AcDbLine") (cons 10 p) (cons 11 q)))))
    ((member kind '("ARC" "CIRCLE"))
      (setq center (cdr (assoc 10 ed)))
      (cadcurve:make (append '((0 . "ARC") (100 . "AcDbEntity")) props
        (list '(100 . "AcDbCircle") (assoc 10 ed) (assoc 40 ed)
              (if (assoc 210 ed) (assoc 210 ed) '(210 0.0 0.0 1.0)) '(100 . "AcDbArc")
              (cons 50 (cadcurve:angle center (trans p 0 en)))
              (cons 51 (cadcurve:angle center (trans q 0 en)))))))
    (T
      (setq vertices (cadcurve:fragment en start (min finish len)))
      (if (> finish len)
        (setq vertices (append vertices (cadcurve:fragment en 0.0 (- finish len)))))
      (if vertices
        (cadcurve:lw (append vertices (list (cadcurve:flatten (trans q 0 en) 0.0)))
                     (if (assoc 210 ed) (cdr (assoc 210 ed)) '(0.0 0.0 1.0))
                     (if (assoc 38 ed) (cdr (assoc 38 ed)) 0.0) nil
                     (if (assoc 43 ed) (cons (assoc 43 ed) props) props))))))

(defun cadcurve:angle (center pt)
  (atan (- (cadr pt) (cadr center)) (- (car pt) (car center))))

(defun cadcurve:split (en cuts / ed props kind len ok)
  (setq ed (entget en) kind (cdr (assoc 0 ed)) len (cadcurve:len en) ok T
        props (vl-remove-if-not '(lambda (pair) (member (car pair) '(8 6 62 420 430 440 48 370 39))) ed))
  (while (and ok (cdr cuts))
    (setq ok (cadcurve:part en ed props kind len (car cuts) (cadr cuts)) cuts (cdr cuts)))
  ok)

(defun c:CSTPLSPLIT (/ en ed pts cuts)
  (vl-load-com)
  (if (setq en (cadcurve:pick "\nКривая для разбиения с сохранением оригинала: "))
    (progn
      (setq ed (entget en))
      (cond
        ((not (member (cdr (assoc 0 ed)) '("LINE" "ARC" "CIRCLE" "LWPOLYLINE")))
          (prompt "\nПоддерживаются отрезок, дуга, окружность и лёгкая полилиния."))
        ((/= 0 (logand 4 (cdr (assoc 70 (tblsearch "LAYER" (cdr (assoc 8 ed)))))))
          (prompt "\nСлой исходной кривой заблокирован."))
        ((and (= "LWPOLYLINE" (cdr (assoc 0 ed)))
              (vl-some '(lambda (pair) (and (member (car pair) '(40 41)) (/= 0.0 (cdr pair)))) ed))
          (prompt "\nПолилиния с переменной шириной не поддерживается."))
        ((setq pts (cadcurve:hits en))
          (if (setq cuts (cadcurve:cuts en pts))
            (cadcurve:run 'cadcurve:split (list en cuts))
            (prompt "\nНужна внутренняя точка, для замкнутого контура два разных пересечения."))))))
  (princ))

(princ)

;;; (cstui:choose "Заголовок" '(("First" "Вариант 1") ("Second" "Вариант 2")))
;;; Return the selected code, "Cancel" on dismiss, or nil if DCL is unavailable.
;;; Only generated integer indices enter action expressions, never caller data.

(defun cstui:label (value / i ch result)
  (setq i 0 result "")
  (repeat (strlen value)
    (setq i (1+ i) ch (substr value i 1)
          result (strcat result
            (cond ((= ch "\"") "\\\"")
                  ((= ch "\\") "\\\\")
                  ((< (ascii ch) 32) " ")
                  (T ch)))))
  result)

(defun cstui:pair (pair)
  (and (listp pair) (= 2 (length pair))
       (eq (type (car pair)) 'STR) (/= "" (car pair)) (/= "Cancel" (car pair))
       (eq (type (cadr pair)) 'STR) (/= "" (cadr pair))))

(defun cstui:build (file title pairs / i pair)
  (write-line (strcat "cstchoice : dialog { label = \"" (cstui:label title) "\";") file)
  (setq i 0)
  (foreach pair pairs
    (setq i (1+ i))
    (write-line
      (strcat " : button { key = \"pick" (itoa i) "\"; label = \""
              (cstui:label (cadr pair)) "\"; width = 46; height = 2; }") file))
  (write-line " spacer;" file)
  (write-line " : button { key = \"cancel\"; label = \"Отмена\"; is_cancel = true; }" file)
  (write-line "}" file))

(defun cstui:run (title pairs / path i code)
  (if (and (eq (type title) 'STR) (listp pairs) (<= 1 (length pairs) 8)
           (vl-every 'cstui:pair pairs)
           (setq path (vl-filename-mktemp "cadstudio-choices-" nil ".dcl"))
           (setq cstui:handle (open path "w")))
    (progn
      (cstui:build cstui:handle title pairs)
      (close cstui:handle)
      (setq cstui:handle nil)
      (if (and (setq cstui:id (load_dialog path)) (> cstui:id 0)
               (new_dialog "cstchoice" cstui:id))
        (progn
          (setq i 0)
          (repeat (length pairs)
            (setq i (1+ i))
            (action_tile (strcat "pick" (itoa i)) (strcat "(done_dialog " (itoa i) ")")))
          (action_tile "cancel" "(done_dialog 0)")
          (setq code (start_dialog))
          (if (and (numberp code) (<= 1 code (length pairs)))
            (car (nth (1- code) pairs))
            "Cancel"))))))

(defun cstui:choose (title pairs / cstui:id cstui:handle result)
  (setq result (vl-catch-all-apply 'cstui:run (list title pairs)))
  (if cstui:handle (vl-catch-all-apply 'close (list cstui:handle)))
  (if (and (numberp cstui:id) (> cstui:id 0))
    (vl-catch-all-apply 'unload_dialog (list cstui:id)))
  (if (not (vl-catch-all-error-p result)) result))

(princ)

;;; Ribbon-only dialogs. Direct command invocations keep their scriptable prompts.
;;; User strings go through list_box and edit_box values, never through callbacks.

(defun cstui:chooser (items / path line current index code)
  (if (and (setq path (vl-filename-mktemp "cadstudio-list-" nil ".dcl"))
           (setq cstui:stream (open path "w")))
    (progn
      (foreach line
        (append
          (if cstui:layouts
            '("cstlist : dialog { label = \"Менеджер листов\";"
              " : list_box { label = \"Листы в порядке вкладок\"; key = \"list\"; width = 60; height = 11; }"
              " : row {"
              "  : button { key = \"up\"; label = \"Выше\"; }"
              "  : button { key = \"down\"; label = \"Ниже\"; }"
              "  : button { key = \"open\"; label = \"Открыть\"; is_default = true; }"
              " }"
              " : boxed_column { label = \"Изменить лист\";"
              "  : edit_box { label = \"Новое имя\"; key = \"value\"; edit_width = 40; edit_limit = 255; }"
              "  : row {"
              "   : button { key = \"rename\"; label = \"Переименовать\"; }"
              "   : button { key = \"copy\"; label = \"Создать копию\"; }"
              "  }"
              " }")
            '("cstlist : dialog { label = \"Примечания\";"
              " : list_box { label = \"Мои примечания\"; key = \"list\"; width = 72; height = 9; }"
              " : edit_box { label = \"Текст\"; key = \"value\"; edit_width = 57; edit_limit = 250; }"
              " : row {"
              "  : button { key = \"save\"; label = \"Сохранить в списке\"; }"
              "  : button { key = \"open\"; label = \"Вставить\"; is_default = true; }"
              " }"))
          '(" : text { key = \"msg\"; width = 58; fixed_width = true; }"
            " : button { key = \"cancel\"; label = \"Закрыть\"; is_cancel = true; }"
            "}"))
        (write-line line cstui:stream))
      (close cstui:stream)
      (setq cstui:stream nil cstui:dlg (load_dialog path))
      (if (and (> cstui:dlg 0) (new_dialog "cstlist" cstui:dlg))
        (progn
          (start_list "list") (mapcar 'add_list items) (end_list)
          (setq index (if cstui:selected (vl-position cstui:selected items)))
          (cstui:highlight (if index index 0))
          (action_tile "list" "(cstui:highlight (atoi $value))")
          (action_tile "open" "(cstui:accept 1)")
          (action_tile "cancel" "(done_dialog 0)")
          (if cstui:layouts
            (progn
              (action_tile "up" "(cstui:accept 2)")
              (action_tile "down" "(cstui:accept 3)")
              (action_tile "rename" "(cstui:accept 4)")
              (action_tile "copy" "(cstui:accept 5)"))
            (action_tile "save" "(cstui:accept 6)"))
          (setq code (start_dialog))
          (if (and (> code 0) cstui:result) cstui:result "Cancel"))))))

(defun cstui:highlight (i)
  (if (nth i items)
    (progn
      (set_tile "list" (itoa i))
      (set_tile "value" (nth i items))
      (set_tile "msg" "")
      (if cstui:layouts
        (progn
          (mode_tile "up" (if (zerop i) 1 0))
          (mode_tile "down" (if (= (1+ i) (length items)) 1 0)))))))

(defun cstui:accept (code / pos value)
  (setq pos (atoi (get_tile "list")) value (vl-string-trim " " (get_tile "value")))
  (cond
    ((and (or (not cstui:layouts) (member code '(4 5))) (= value ""))
     (set_tile "msg" "Заполните поле."))
    ((and (not cstui:layouts) (vl-string-search "%<" value))
     (set_tile "msg" "Для примечания нужен простой текст без полей."))
    ((and (= code 6) (member value items)) (set_tile "msg" "Запись уже есть в списке."))
    ((and (= code 6) (>= (length items) 45)) (set_tile "msg" "В профиле уже 40 своих записей."))
    ((and (member code '(4 5))
          (or (= "MODEL" (strcase value))
              (member (strcase value) (mapcar 'strcase items))
              (vl-some '(lambda (ch) (vl-string-search ch value))
                       '("<" ">" "/" "\\" "\"" ":" ";" "?" "*" "|" "="))))
     (set_tile "msg" "Укажите новое допустимое имя листа."))
    (T (setq cstui:result (list code pos value)) (done_dialog code))))

(defun cstui:list (items cstui:layouts cstui:selected / cstui:dlg cstui:stream cstui:result result)
  (setq result (vl-catch-all-apply 'cstui:chooser (list items)))
  (if cstui:stream (vl-catch-all-apply 'close (list cstui:stream)))
  (if (and (numberp cstui:dlg) (> cstui:dlg 0))
    (vl-catch-all-apply 'unload_dialog (list cstui:dlg)))
  (if (not (vl-catch-all-error-p result)) result))

(defun cstui:manager (/ tabs names selected running response idx tab value code target)
  (setq running T selected (getvar "CTAB"))
  (while (and running (setq tabs (cadlay:tabs)))
    (setq names (mapcar 'vla-get-Name tabs) running nil
          response (cstui:list names T selected))
    (cond
      ((null response) (c:CSTLAYOUTMANAGER))
      ((listp response)
       (setq code (car response) idx (cadr response) tab (nth idx tabs)
             value (caddr response) selected (nth idx names))
       (cond
         ((= code 1) (setvar "CTAB" selected))
         ((member code '(2 3))
          (setq target (if (= code 2) idx (+ idx 2)))
          (if (<= 1 target (length tabs)) (cadlay:edit 'cadlay:reorder (list tabs tab target)))
          (setq running T))
         ((= code 4) (cadlay:edit 'vla-put-Name (list tab value))
                     (setq selected (vla-get-Name tab) running T))
         ((= code 5) (command-s "_.LAYOUT" "_Copy" selected value)
                     (setq selected value running T)))))))

(defun cstui:notes (/ items selected running response value key result scale pt)
  (setq running T)
  (while running
    (setq items (cadoff:notes) response (cstui:list items nil selected) running nil)
    (cond
      ((null response) (c:CSTNOTES))
      ((listp response)
       (setq value (caddr response))
       (cond
         ((= (car response) 6)
          (setq key (cadoff:slot (- (length items) 4))
                result (vl-catch-all-apply 'setenv (list key value)))
          (if (or (vl-catch-all-error-p result) (/= value (getenv key)))
            (alert "Не удалось записать примечание в профиль AutoCAD.")
            (setq selected value running T)))
         ((and (= (car response) 1) (setq scale (cadoff:scale))
               (setq pt (getpoint "\nТочка вставки примечания: ")))
          (cadoff:run 'cadoff:note (list (trans pt 1 0) scale value))))))))

(defun cstui:launch (name / cstui:mode)
  (vl-load-com)
  (cond
    ((= name "CADSTUDIOBOOK")
     (setq cstui:mode (cstui:choose "Общие данные"
       '(("Book" "Ведомость рабочих чертежей") ("Specs" "Ведомость спецификаций")
         ("Refs" "Ведомость ссылочных документов"))))
     (cond ((member cstui:mode '("Specs" "Refs")) (cadreg:run cstui:mode))
           ((/= cstui:mode "Cancel") (cadstudio-open "book"))))
    ((= name "CSTPRODUCTINSERT")
     (setq cstui:mode (cstui:choose "Вставить изделие"
       '(("Catalog" "Мои изделия") ("Block" "Блок из чертежа")
         ("File" "Файл DWG") ("Edit" "Изменить свойства изделия"))))
     (if (/= cstui:mode "Cancel") (c:CSTPRODUCTINSERT)))
    ((= name "CSTTABLES")
     (setq cstui:mode (cstui:choose "Таблицы"
       '(("Sheets" "Ведомость рабочих чертежей") ("Spec" "Спецификация оборудования")
         ("Rooms" "Экспликация помещений") ("Specs" "Ведомость спецификаций")
         ("Refs" "Ведомость ссылочных документов") ("Custom" "Своя таблица"))))
     (if (/= cstui:mode "Cancel") (c:CSTTABLES)))
    ((= name "CSTSTANDARDS")
     (setq cstui:mode (cstui:choose "Слои и стили"
       '(("Create" "Добавить стандартные слои и стили") ("Import" "Импортировать из другого DWG"))))
     (if (/= cstui:mode "Cancel") (c:CSTSTANDARDS)))
    ((= name "CSTNUMBERING")
     (setq cstui:mode (cstui:choose "Нумерация"
       '(("Text" "Тексты") ("Cells" "Ячейки таблицы") ("Book" "Номера листов"))))
     (cond ((= cstui:mode "Book") (cadstudio-open "book"))
           ((/= cstui:mode "Cancel") (c:CSTNUMBERING))))
    ((= name "CSTLAYERAUTO")
     (setq cstui:mode (cstui:choose "Автослои"
       '(("Dim" "Размеры") ("Hatch" "Штриховка") ("Text" "Текст")
         ("Leader" "Выноски") ("Center" "Оси") ("Xref" "Внешние ссылки"))))
     (if (/= cstui:mode "Cancel") (c:CSTLAYERAUTO)))
    ((= name "CSTLAYOUTMANAGER") (cstui:manager))
    ((= name "CSTNOTES") (cstui:notes)))
  (princ))

(princ)

(setq *cadstudio-version* "2026.12.12.2")
(princ)
