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
