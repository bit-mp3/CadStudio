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
