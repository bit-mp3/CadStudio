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
