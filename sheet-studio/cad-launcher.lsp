;;; Opens the title-block editor inside AutoCAD without writing to the drawing.
(defun cadstudio-open (tool / result)
  (setq result (vl-catch-all-apply 'CadStudioShowTool (list (if tool tool ""))))
  (if (vl-catch-all-error-p result)
    (prompt "\nПанель не загрузилась. Открой её кнопкой «Панель чертежей» на вкладке «Чертежи»."))
  (princ)
)

(defun c:EPSHEETSTUDIO ()
  (cadstudio-open nil)
)

;; The floating search palette can invoke these by name as well as the ribbon.
(defun c:EPSELSIM () (command "_.SELECTSIMILAR") (princ))
(defun c:EPCALC () (command "_.QUICKCALC") (princ))
(defun c:EPDWGBASE () (command "_.ADCENTER") (princ))
