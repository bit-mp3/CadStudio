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
