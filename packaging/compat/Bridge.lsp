;;; For hosts without a compatible managed palette. No startup or trust changes.
(defun CadStudioShowTool (tool / root exe win args)
  (vl-load-com)
  (setq root (getenv "ProgramW6432"))
  (if (or (not root) (= root "")) (setq root (getenv "ProgramFiles")))
  (setq exe (strcat root "\\Autodesk\\ApplicationPlugins\\CadStudio.bundle\\Contents\\compat\\CadStudio.Window.exe"))
  (if (or (null tool) (= tool "")) (setq tool "palette"))
  (if (and (member tool '("palette" "frames" "stamp" "book" "release" "room" "size" "node" "route" "balance" "label" "axon" "network" "water" "drain" "heat" "model"
           "CSTMULTIROTATE" "CSTMULTISCALE" "CSTMULTIMIRROR" "CSTMULTIOFFSET" "CSTSETZ" "CADSTUDIOLENGTH" "CSTTOTALAREA"))
           (findfile exe))
    (progn
      (setq win (vla-get-HWND (vlax-get-acad-object))
            args (strcat (vl-princ-to-string win) " " tool))
      (if (startapp exe args) "OK" (prompt "\nCadStudio.Window.exe could not start.")))
    (prompt "\nCadStudio: check the installation and the requested tool.")))
