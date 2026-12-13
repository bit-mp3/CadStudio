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
