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
