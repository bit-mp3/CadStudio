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
