;;; (cstui:choose "Заголовок" '(("First" "Вариант 1") ("Second" "Вариант 2")))
;;; Return the selected code, "Cancel" on dismiss, or nil if DCL is unavailable.
;;; Only generated integer indices enter action expressions, never caller data.

(defun cstui:label (value / i ch result)
  (setq i 0 result "")
  (repeat (strlen value)
    (setq i (1+ i) ch (substr value i 1)
          result (strcat result
            (cond ((= ch "\"") "\\\"")
                  ((= ch "\\") "\\\\")
                  ((< (ascii ch) 32) " ")
                  (T ch)))))
  result)

(defun cstui:pair (pair)
  (and (listp pair) (= 2 (length pair))
       (eq (type (car pair)) 'STR) (/= "" (car pair)) (/= "Cancel" (car pair))
       (eq (type (cadr pair)) 'STR) (/= "" (cadr pair))))

(defun cstui:build (file title pairs / i pair)
  (write-line (strcat "cstchoice : dialog { label = \"" (cstui:label title) "\";") file)
  (setq i 0)
  (foreach pair pairs
    (setq i (1+ i))
    (write-line
      (strcat " : button { key = \"pick" (itoa i) "\"; label = \""
              (cstui:label (cadr pair)) "\"; width = 46; height = 2; }") file))
  (write-line " spacer;" file)
  (write-line " : button { key = \"cancel\"; label = \"Отмена\"; is_cancel = true; }" file)
  (write-line "}" file))

(defun cstui:run (title pairs / path i code)
  (if (and (eq (type title) 'STR) (listp pairs) (<= 1 (length pairs) 8)
           (vl-every 'cstui:pair pairs)
           (setq path (vl-filename-mktemp "cadstudio-choices-" nil ".dcl"))
           (setq cstui:handle (open path "w")))
    (progn
      (cstui:build cstui:handle title pairs)
      (close cstui:handle)
      (setq cstui:handle nil)
      (if (and (setq cstui:id (load_dialog path)) (> cstui:id 0)
               (new_dialog "cstchoice" cstui:id))
        (progn
          (setq i 0)
          (repeat (length pairs)
            (setq i (1+ i))
            (action_tile (strcat "pick" (itoa i)) (strcat "(done_dialog " (itoa i) ")")))
          (action_tile "cancel" "(done_dialog 0)")
          (setq code (start_dialog))
          (if (and (numberp code) (<= 1 code (length pairs)))
            (car (nth (1- code) pairs))
            "Cancel"))))))

(defun cstui:choose (title pairs / cstui:id cstui:handle result)
  (setq result (vl-catch-all-apply 'cstui:run (list title pairs)))
  (if cstui:handle (vl-catch-all-apply 'close (list cstui:handle)))
  (if (and (numberp cstui:id) (> cstui:id 0))
    (vl-catch-all-apply 'unload_dialog (list cstui:id)))
  (if (not (vl-catch-all-error-p result)) result))

(princ)
