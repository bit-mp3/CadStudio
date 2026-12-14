;;; Loaded on demand, in the document that will own the inserted block.
(vl-load-com)

(defun cstvi:local (path / fso drive node ok dir)
  (if (and (wcmatch (strcase (substr path 1 1)) "[A-Z]")
           (= (substr path 2 2) ":\\")
           (not (vl-string-search ":" path 2))
           (= (strcase (vl-filename-extension path)) ".DWG"))
    (progn
      (setq fso (vlax-create-object "Scripting.FileSystemObject")
            drive (vlax-invoke fso 'GetDrive (substr path 1 2))
            ok (member (vlax-get drive 'DriveType) '(1 2)))
      (vlax-release-object drive)
      ;; Reject reparse points, including directory links onto a network share.
      (while (and ok path (> (strlen path) 3))
        (setq node (vlax-invoke fso (if dir 'GetFolder 'GetFile) path)
              ok (= 0 (logand 1024 (vlax-get node 'Attributes)))
              dir T path (vl-filename-directory path))
        (vlax-release-object node))
      (vlax-release-object fso)
      ok)))

;; A name must also be selectable afterwards. Keep in step with vent_blocks._named.
(defun cstvi:bound (name / i j hit)
  (setq i 0)
  (while (and (not hit) (setq i (vl-string-search "$" name i)))
    (setq i (1+ i) j i)
    (while (and (< j (strlen name)) (wcmatch (substr name (1+ j) 1) "#"))
      (setq j (1+ j)))
    (setq hit (and (> j i) (< j (strlen name)) (= "$" (substr name (1+ j) 1)))))
  hit)

(defun cstvi:named (name / chars spaces)
  (setq spaces '(32 133 160 5760 8192 8193 8194 8195 8196 8197 8198 8199 8200 8201 8202
                 8232 8233 8239 8287 12288))
  (and name (< 0 (strlen name) 256) (snvalid name) (/= "." (substr name (strlen name) 1))
       (not (wcmatch (strcase name) "CST_OV_*,SHEET_STUDIO_*,EPSHEET_*,CST_TGV_*,*`.DWG,*`.DXF,*`.DWT"))
       (not (cstvi:bound name))
       (setq chars (vl-string->list name))
       (not (member (car chars) spaces)) (not (member (last chars) spaces))
       (not (vl-some '(lambda (n) (or (< n 32) (member n '(127 60 62 47 92 34 58 59 63 42 124 61)))) chars))))

(defun cstvi:inspect (db path / ok item blocks layers)
  (vla-Open db path)
  (setq ok (> (vla-get-Count (vla-get-ModelSpace db)) 0))
  (vlax-for item (vla-get-Blocks db)
    (cond
      ((= (vla-get-IsXRef item) :vlax-true) (setq ok nil))
      ((= (vla-get-IsLayout item) :vlax-false)
       (setq blocks (cons (vla-get-Name item) blocks)))))
  (vlax-for item (vla-get-Layers db) (setq layers (cons (vla-get-Name item) layers)))
  (if ok (list blocks layers)))

(defun cstvi:check (path / db result)
  (setq db (vla-GetInterfaceObject (vlax-get-acad-object)
             (strcat "ObjectDBX.AxDbDocument." (itoa (atoi (getvar "ACADVER")))))
        result (vl-catch-all-apply 'cstvi:inspect (list db path)))
  (vlax-release-object db)
  (if (not (vl-catch-all-error-p result)) result))

(defun cstvi:valid (doc expected / normal)
  (setq normal (trans '(0.0 0.0 1.0) 1 0 T))
  (and (= expected (vl-princ-to-string (vla-get-HWND doc)))
       (= :vlax-false (vla-get-ReadOnly doc))
       (> (getvar "CVPORT") 1)
       (member (getvar "INSUNITS") '(0 4))
       (equal normal '(0.0 0.0 1.0) 1e-8)))

(defun cstvi:available (doc name / layer)
  (or (not (tblsearch "LAYER" name))
      (and (setq layer (vla-Item (vla-get-Layers doc) name))
           (= (vla-get-Lock layer) :vlax-false)
           (= (vla-get-Freeze layer) :vlax-false)
           (= (vla-get-LayerOn layer) :vlax-true)
           (= (vla-get-Plottable layer) :vlax-true))))

(defun cstvi:layer (doc name color / obj)
  (if (tblsearch "LAYER" name)
    (vla-Item (vla-get-Layers doc) name)
    (progn
      (setq obj (vla-Add (vla-get-Layers doc) name))
      (setq cstvi:created (cons obj cstvi:created))
      (vla-put-Color obj color)
      (vla-put-Lineweight obj 35)
      (vla-put-Linetype obj "Continuous")
      obj)))

(defun cstvi:missing (table names / name missing)
  (foreach name names
    (if (and (/= "*" (substr name 1 1)) (not (tblsearch table name)))
      (setq missing (cons name missing))))
  missing)

;; Only touch source records absent immediately before this InsertBlock.
;; ActiveX refuses deletion of referenced records. Try children after parents.
(defun cstvi:discard (collection names / name item retry)
  (while names
    (setq retry nil)
    (foreach name names
      (setq item (vl-catch-all-apply 'vla-Item (list collection name)))
      (if (and (not (vl-catch-all-error-p item))
               (vl-catch-all-error-p (vl-catch-all-apply 'vla-Delete (list item))))
        (setq retry (cons name retry))))
    (setq names (if (< (length retry) (length names)) retry))))

(defun cstvi:rollback (doc / obj)
  (if cstvi:ref (vl-catch-all-apply 'vla-Delete (list cstvi:ref)))
  (if cstvi:blocks (cstvi:discard (vla-get-Blocks doc) cstvi:blocks))
  (if cstvi:layers (cstvi:discard (vla-get-Layers doc) cstvi:layers))
  (foreach obj cstvi:created (vl-catch-all-apply 'vla-Delete (list obj))))

(defun cstvi:place (doc path point scale rotation target records / name)
  (cstvi:layer doc "Вентиляция - Вытяжка" 4)
  (cstvi:layer doc "Вентиляция - Приток" 30)
  (setq name (vl-filename-base path))
  (if (and (cstvi:available doc target) (not (tblsearch "BLOCK" name)))
    (progn
      (setq cstvi:blocks (cons name (cstvi:missing "BLOCK" (car records)))
            cstvi:layers (cstvi:missing "LAYER" (cadr records)))
      (setq cstvi:ref (vla-InsertBlock (vla-get-ModelSpace doc)
                          (vlax-3d-point (trans point 1 0)) path scale scale scale rotation))
      (vla-put-Layer cstvi:ref target)
      T)))

(defun cstvi:run (expected supply scale degrees / doc path point name x result target records
                  cstvi:ref cstvi:created cstvi:blocks cstvi:layers)
  (setq doc (vla-get-ActiveDocument (vlax-get-acad-object))
        target (if (= supply 1) "Вентиляция - Приток" "Вентиляция - Вытяжка"))
  (cond
    ((not (cstvi:valid doc expected)) (prompt "\nПроверьте чертёж, единицы и ПСК."))
    ((not (setq path (getfiled "Вставить вентиляционный блок из DWG" "" "dwg" 128))) nil)
    ((not (eq T (vl-catch-all-apply 'cstvi:local (list path))))
     (prompt "\nВыберите DWG на локальном диске."))
    ((or (not (cstvi:named (setq name (vl-filename-base path))))
         (= (strcase name) (strcase (vl-filename-base (getvar "DWGNAME")))))
     (prompt "\nВыберите другой DWG с допустимым именем блока."))
    ((tblsearch "BLOCK" name)
     (prompt "\nИмя уже занято. Выберите готовый блок в чертеже или другой DWG."))
    ((or (not (setq records (vl-catch-all-apply 'cstvi:check (list path))))
         (vl-catch-all-error-p records))
     (prompt "\nНе удалось прочитать модель. Нужен закрытый DWG совместимой версии без внешних ссылок."))
    ((not (setq point (getpoint "\nУкажите базовую точку блока: "))) nil)
    ((or (not (cstvi:valid (vla-get-ActiveDocument (vlax-get-acad-object)) expected))
         (tblsearch "BLOCK" name))
     (prompt "\nЧертёж или список блоков изменился. Повторите вставку."))
    ((not (cstvi:available doc target))
     (prompt "\nВключите слой вентиляции, разрешите печать и снимите блокировку."))
    (T
     (setq x (trans '(1.0 0.0 0.0) 1 0 T))
     (vla-StartUndoMark doc)
     (setq result (vl-catch-all-apply 'cstvi:place
                    (list doc path point scale (+ (atan (cadr x) (car x)) (* pi (/ degrees 180.0))) target records)))
     (if (not (eq result T))
       (progn
         (cstvi:rollback doc)
         (prompt "\nAutoCAD не смог завершить вставку. Проверьте блок и его слой.")))
     (vla-EndUndoMark doc)))
  (princ))

T
