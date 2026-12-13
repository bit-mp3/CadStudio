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
