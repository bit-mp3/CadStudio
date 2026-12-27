// C# 5, shared by the independent tray process and its headless checks.
using System;
using System.Collections.Generic;
using System.IO;
using System.Web.Script.Serialization;

namespace CadStudio
{
    internal sealed class TrayStrings
    {
        private const int Limit = 1024;
        private static readonly string[] Languages = { "ru", "en", "de", "es", "fr", "pt", "zh", "hi", "ar", "bn", "ur" };
        private readonly int column;

        internal TrayStrings(string languageCode)
        {
            column = Math.Max(0, Array.IndexOf(Languages, languageCode));
        }

        internal string Language { get { return Languages[column]; } }
        internal bool Rtl { get { return Language == "ar" || Language == "ur"; } }

        internal string this[string key]
        {
            get
            {
                string[] translations;
                return key != null && Messages.TryGetValue(key, out translations)
                    ? translations[column] : key ?? "";
            }
        }

        internal static TrayStrings Current()
        {
            try
            {
                var file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "SheetStudio", "language.json");
                // Leave the service free to replace its preferences file atomically.
                using (var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
                {
                    if (stream.Length <= Limit)
                        using (var reader = new StreamReader(stream))
                            return Parse(reader.ReadToEnd());
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            catch (System.Security.SecurityException) { }
            return new TrayStrings("ru");
        }

        internal static TrayStrings Parse(string json)
        {
            if (!string.IsNullOrEmpty(json) && json.Length <= Limit)
            {
                try
                {
                    var parser = new JavaScriptSerializer { MaxJsonLength = Limit, RecursionLimit = 4 };
                    var root = parser.DeserializeObject(json) as IDictionary<string, object>;
                    object code;
                    if (root != null && root.TryGetValue("language", out code))
                        return new TrayStrings(code as string);
                }
                catch (ArgumentException) { }
                catch (InvalidOperationException) { }
            }
            return new TrayStrings("ru");
        }

        // Every row follows the column order in Languages. Keep placeholders unchanged.
        private static readonly Dictionary<string, string[]> Messages = new Dictionary<string, string[]>(StringComparer.Ordinal)
        {
            { "title", new[]
                { "Центр обновлений",
                  "Update center",
                  "Update-Center",
                  "Centro de actualizaciones",
                  "Centre de mise à jour",
                  "Central de atualizações",
                  "更新中心",
                  "अपडेट केंद्र",
                  "مركز التحديثات",
                  "আপডেট কেন্দ্র",
                  "اپ ڈیٹ مرکز" } },
            { "core", new[]
                { "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio",
                  "CadStudio" } },
            { "sheets", new[]
                { "Листы и штампы",
                  "Sheets and title blocks",
                  "Blätter und Schriftfelder",
                  "Planos y cajetines",
                  "Feuilles et cartouches",
                  "Folhas e carimbos",
                  "图纸和标题栏",
                  "शीट और शीर्षक ब्लॉक",
                  "الأوراق وخانات العنوان",
                  "শিট ও টাইটেল ব্লক",
                  "شیٹس اور ٹائٹل بلاکس" } },
            { "ventilation", new[]
                { "Вентиляция",
                  "Ventilation",
                  "Lüftung",
                  "Ventilación",
                  "Ventilation",
                  "Ventilação",
                  "通风",
                  "वेंटिलेशन",
                  "التهوية",
                  "বায়ুচলাচল",
                  "وینٹیلیشن" } },
            { "areas", new[]
                { "Площадь помещений",
                  "Room areas",
                  "Raumflächen",
                  "Áreas de salas",
                  "Surfaces des pièces",
                  "Áreas dos cômodos",
                  "房间面积",
                  "कमरों का क्षेत्रफल",
                  "مساحات الغرف",
                  "ঘরগুলোর ক্ষেত্রফল",
                  "کمروں کا رقبہ" } },
            { "languages", new[]
                { "Языки",
                  "Languages",
                  "Sprachen",
                  "Idiomas",
                  "Langues",
                  "Idiomas",
                  "语言",
                  "भाषाएँ",
                  "اللغات",
                  "ভাষা",
                  "زبانیں" } },
            { "open", new[]
                { "Открыть",
                  "Open",
                  "Öffnen",
                  "Abrir",
                  "Ouvrir",
                  "Abrir",
                  "打开",
                  "खोलें",
                  "فتح",
                  "খুলুন",
                  "کھولیں" } },
            { "check", new[]
                { "Проверить обновления",
                  "Check for updates",
                  "Updates suchen",
                  "Buscar actualizaciones",
                  "Vérifier les mises à jour",
                  "Buscar atualizações",
                  "检查更新",
                  "अपडेट जाँचें",
                  "فحص التحديثات",
                  "আপডেট খুঁজুন",
                  "اپ ڈیٹ چیک کریں" } },
            { "checking", new[]
                { "Проверяю обновления…",
                  "Checking for updates…",
                  "Suche nach Updates…",
                  "Buscando actualizaciones…",
                  "Vérification en cours…",
                  "Buscando atualizações…",
                  "正在检查更新…",
                  "अपडेट की जाँच जारी है…",
                  "جارٍ فحص التحديثات…",
                  "আপডেট খোঁজা হচ্ছে…",
                  "اپ ڈیٹ کی جانچ جاری ہے…" } },
            { "auto", new[]
                { "Проверять раз в день",
                  "Check daily",
                  "Täglich prüfen",
                  "Buscar a diario",
                  "Vérifier chaque jour",
                  "Verificar diariamente",
                  "每天检查一次",
                  "रोज़ जाँचें",
                  "فحص يومي",
                  "প্রতিদিন খুঁজুন",
                  "روزانہ چیک کریں" } },
            { "exit", new[]
                { "Выйти из трея",
                  "Exit tray app",
                  "Tray-App beenden",
                  "Salir de la bandeja",
                  "Quitter l’application",
                  "Sair da bandeja",
                  "退出托盘程序",
                  "ट्रे ऐप बंद करें",
                  "إنهاء تطبيق العلبة",
                  "ট্রে অ্যাপ বন্ধ করুন",
                  "ٹرے ایپ بند کریں" } },
            { "hide", new[]
                { "Свернуть в трей",
                  "Hide in tray",
                  "In den Tray",
                  "Ocultar en la bandeja",
                  "Réduire près de l’horloge",
                  "Minimizar na bandeja",
                  "最小化到托盘",
                  "ट्रे में भेजें",
                  "تصغير إلى العلبة",
                  "ট্রেতে রাখুন",
                  "ٹرے میں چھپائیں" } },
            { "notes", new[]
                { "Что нового",
                  "What’s new",
                  "Neuerungen",
                  "Novedades",
                  "Nouveautés",
                  "Novidades",
                  "更新内容",
                  "नया क्या है",
                  "ما الجديد",
                  "নতুন কী",
                  "نیا کیا ہے" } },
            { "get", new[]
                { "Скачать",
                  "Download",
                  "Herunterladen",
                  "Descargar",
                  "Télécharger",
                  "Baixar",
                  "下载",
                  "डाउनलोड",
                  "تنزيل",
                  "ডাউনলোড",
                  "ڈاؤن لوڈ" } },
            { "install", new[]
                { "Установить",
                  "Install",
                  "Installieren",
                  "Instalar",
                  "Installer",
                  "Instalar",
                  "安装",
                  "इंस्टॉल करें",
                  "تثبيت",
                  "ইনস্টল",
                  "انسٹال کریں" } },
            { "ready", new[]
                { "Можно установить без интернета",
                  "Ready to install offline",
                  "Offline installierbar",
                  "Listo para instalar sin conexión",
                  "Installation hors ligne possible",
                  "Pode instalar sem internet",
                  "可以离线安装",
                  "ऑफ़लाइन इंस्टॉल कर सकते हैं",
                  "جاهز للتثبيت دون اتصال",
                  "অফলাইনে ইনস্টল করা যাবে",
                  "آف لائن انسٹال کر سکتے ہیں" } },
            { "current", new[]
                { "Установлено",
                  "Installed",
                  "Installiert",
                  "Instalado",
                  "Installé",
                  "Instalado",
                  "已安装",
                  "इंस्टॉल हो चुका है",
                  "مثبّت",
                  "ইনস্টল করা আছে",
                  "انسٹال ہو چکا ہے" } },
            { "available", new[]
                { "Доступны обновления",
                  "Updates available",
                  "Updates verfügbar",
                  "Actualizaciones disponibles",
                  "Mises à jour disponibles",
                  "Atualizações disponíveis",
                  "有可用更新",
                  "अपडेट उपलब्ध हैं",
                  "تحديثات متاحة",
                  "আপডেট পাওয়া গেছে",
                  "اپ ڈیٹس دستیاب ہیں" } },
            { "latest", new[]
                { "Обновлений нет",
                  "Up to date",
                  "Alles aktuell",
                  "Todo al día",
                  "Tout est à jour",
                  "Tudo atualizado",
                  "已是最新版本",
                  "कोई नया अपडेट नहीं",
                  "لا توجد تحديثات",
                  "নতুন আপডেট নেই",
                  "کوئی نیا اپ ڈیٹ نہیں" } },
            { "noCheck", new[]
                { "Ещё не проверяли",
                  "Not checked yet",
                  "Noch nicht geprüft",
                  "Sin comprobar",
                  "Pas encore vérifié",
                  "Ainda não verificado",
                  "尚未检查",
                  "अभी जाँच नहीं हुई",
                  "لم يتم الفحص بعد",
                  "এখনও যাচাই হয়নি",
                  "ابھی جانچ نہیں ہوئی" } },
            { "last", new[]
                { "Последняя проверка",
                  "Last checked",
                  "Letzte Prüfung",
                  "Última revisión",
                  "Dernière vérification",
                  "Última verificação",
                  "上次检查",
                  "पिछली जाँच",
                  "آخر فحص",
                  "শেষ যাচাই",
                  "آخری جانچ" } },
            { "offline", new[]
                { "Нет связи с GitHub. Скачанные пакеты доступны.",
                  "Can't reach GitHub. Downloaded packages are available.",
                  "GitHub nicht erreichbar. Geladene Pakete sind verfügbar.",
                  "Sin conexión a GitHub. Puedes usar los paquetes descargados.",
                  "GitHub est inaccessible. Les paquets téléchargés restent disponibles.",
                  "Sem conexão com o GitHub. Os pacotes baixados estão disponíveis.",
                  "无法连接 GitHub。仍可使用已下载的包。",
                  "GitHub से कनेक्ट नहीं हुआ। डाउनलोड किए पैकेज उपलब्ध हैं।",
                  "تعذّر الاتصال بـ GitHub. الحزم المنزلة متاحة.",
                  "GitHub সংযোগ নেই। ডাউনলোড করা প্যাকেজগুলো ব্যবহার করা যাবে।",
                  "GitHub سے رابطہ نہیں ہو سکا۔ ڈاؤن لوڈ شدہ پیکیج دستیاب ہیں۔" } },
            { "blocked", new[]
                { "Сохраните чертежи и закройте AutoCAD, nanoCAD и палитру CadStudio перед установкой.",
                  "Save your drawings and close AutoCAD, nanoCAD and the CadStudio palette before installing.",
                  "Zeichnungen speichern und AutoCAD, nanoCAD und die CadStudio-Palette vor der Installation schließen.",
                  "Guarda los dibujos y cierra AutoCAD, nanoCAD y la paleta de CadStudio antes de instalar.",
                  "Enregistrez les dessins et fermez AutoCAD, nanoCAD et la palette CadStudio avant l’installation.",
                  "Salve os desenhos e feche o AutoCAD, o nanoCAD e a paleta do CadStudio antes de instalar.",
                  "安装前请保存图形并关闭 AutoCAD、nanoCAD 和 CadStudio 面板。",
                  "इंस्टॉल करने से पहले ड्रॉइंग सहेजें और AutoCAD, nanoCAD और CadStudio पैलेट बंद करें।",
                  "احفظ الرسومات وأغلق AutoCAD وnanoCAD ولوحة CadStudio قبل التثبيت.",
                  "ইনস্টল করার আগে ড্রয়িং সংরক্ষণ করে AutoCAD, nanoCAD ও CadStudio প্যালেট বন্ধ করুন।",
                  "انسٹال کرنے سے پہلے ڈرائنگ محفوظ کریں اور AutoCAD، nanoCAD اور CadStudio پیلیٹ بند کریں۔" } },
            { "invalid", new[]
                { "Не удалось проверить подлинность обновления. Установка недоступна.",
                  "Could not verify the update. Installation blocked.",
                  "Update nicht verifizierbar. Installation gesperrt.",
                  "No se pudo verificar la actualización. Instalación bloqueada.",
                  "Mise à jour non vérifiée. Installation bloquée.",
                  "Não foi possível verificar a atualização. Instalação bloqueada.",
                  "无法验证更新，安装已阻止。",
                  "अपडेट की पुष्टि नहीं हुई। इंस्टॉलेशन रोक दिया गया है।",
                  "تعذّر التحقق من التحديث. التثبيت محظور.",
                  "আপডেট যাচাই করা যায়নি। ইনস্টল বন্ধ রাখা হয়েছে।",
                  "اپ ڈیٹ کی تصدیق نہیں ہو سکی۔ انسٹالیشن روک دی گئی ہے۔" } },
            { "failed", new[]
                { "Не удалось скачать пакет. Повторите попытку.",
                  "Download failed. Try again.",
                  "Download fehlgeschlagen. Erneut versuchen.",
                  "Error al descargar. Vuelve a intentarlo.",
                  "Échec du téléchargement. Réessayez.",
                  "Falha ao baixar. Tente novamente.",
                  "下载失败，请重试。",
                  "डाउनलोड विफल। फिर कोशिश करें।",
                  "فشل التنزيل. أعد المحاولة.",
                  "ডাউনলোড হয়নি। আবার চেষ্টা করুন।",
                  "ڈاؤن لوڈ نہیں ہوا۔ دوبارہ کوشش کریں۔" } },
            { "canceled", new[]
                { "Установка отменена или не завершена.",
                  "Installation canceled or incomplete.",
                  "Installation abgebrochen oder unvollständig.",
                  "Instalación cancelada o incompleta.",
                  "Installation annulée ou incomplète.",
                  "Instalação cancelada ou incompleta.",
                  "安装已取消或未完成。",
                  "इंस्टॉलेशन रद्द हुआ या अधूरा है।",
                  "أُلغي التثبيت أو لم يكتمل.",
                  "ইনস্টল বাতিল হয়েছে বা শেষ হয়নি।",
                  "انسٹالیشن منسوخ یا نامکمل ہے۔" } },
            { "installing", new[]
                { "Идёт установка…",
                  "Installing…",
                  "Installation läuft…",
                  "Instalando…",
                  "Installation en cours…",
                  "Instalando…",
                  "正在安装…",
                  "इंस्टॉल हो रहा है…",
                  "جارٍ التثبيت…",
                  "ইনস্টল হচ্ছে…",
                  "انسٹال ہو رہا ہے…" } },
            { "updated", new[]
                { "Обновление установлено",
                  "Update installed",
                  "Update installiert",
                  "Actualización instalada",
                  "Mise à jour installée",
                  "Atualização instalada",
                  "更新已安装",
                  "अपडेट इंस्टॉल हो गया",
                  "تم تثبيت التحديث",
                  "আপডেট ইনস্টল হয়েছে",
                  "اپ ڈیٹ انسٹال ہو گیا" } },
            { "coreFirst", new[]
                { "Обновите CadStudio целиком",
                  "Update all of CadStudio first",
                  "Zuerst ganz CadStudio aktualisieren",
                  "Actualiza CadStudio completo",
                  "Mettez à jour tout CadStudio",
                  "Atualize o CadStudio completo",
                  "请先更新整个 CadStudio",
                  "पहले पूरा CadStudio अपडेट करें",
                  "حدّث CadStudio بالكامل أولًا",
                  "আগে পুরো CadStudio আপডেট করুন",
                  "پہلے پورا CadStudio اپ ڈیٹ کریں" } },
            { "repair", new[]
                { "Проверьте установку CadStudio.",
                  "Check your CadStudio installation.",
                  "CadStudio-Installation prüfen.",
                  "Comprueba la instalación de CadStudio.",
                  "Vérifiez l’installation de CadStudio.",
                  "Verifique a instalação do CadStudio.",
                  "请检查 CadStudio 的安装。",
                  "CadStudio का इंस्टॉलेशन जाँचें।",
                  "تحقق من تثبيت CadStudio.",
                  "CadStudio-এর ইনস্টলেশন যাচাই করুন।",
                  "CadStudio کی انسٹالیشن چیک کریں۔" } },
            { "autoFail", new[]
                { "Не удалось сохранить настройку.",
                  "Could not save this setting.",
                  "Einstellung nicht gespeichert.",
                  "No se guardó el ajuste.",
                  "Réglage non enregistré.",
                  "Falha ao salvar a opção.",
                  "无法保存此设置。",
                  "सेटिंग सहेज नहीं पाए।",
                  "تعذر حفظ الإعداد.",
                  "সেটিংটি সংরক্ষণ হয়নি।",
                  "ترتیب محفوظ نہیں ہوئی۔" } },
            { "module", new[]
                { "Компонент",
                  "Component",
                  "Komponente",
                  "Componente",
                  "Composant",
                  "Componente",
                  "组件",
                  "घटक",
                  "المكوّن",
                  "উপাদান",
                  "جزو" } },
            { "installed", new[]
                { "Версия",
                  "Version",
                  "Version",
                  "Versión",
                  "Version",
                  "Versão",
                  "版本",
                  "संस्करण",
                  "الإصدار",
                  "সংস্করণ",
                  "ورژن" } },
            { "kb", new[]
                { "КБ",
                  "KB",
                  "KB",
                  "KB",
                  "Ko",
                  "KB",
                  "KB",
                  "KB",
                  "ك.ب",
                  "কেবি",
                  "کے بی" } },
            { "mb", new[]
                { "МБ",
                  "MB",
                  "MB",
                  "MB",
                  "Mo",
                  "MB",
                  "MB",
                  "MB",
                  "م.ب",
                  "এমবি",
                  "ایم بی" } },
            { "opening", new[]
                { "Открываю установщик…",
                  "Opening installer…",
                  "Setup wird geöffnet…",
                  "Abriendo instalador…",
                  "Ouverture de l’installeur…",
                  "Abrindo instalador…",
                  "正在打开安装程序…",
                  "इंस्टॉलर खुल रहा है…",
                  "جارٍ فتح المثبّت…",
                  "ইনস্টলার খুলছে…",
                  "انسٹالر کھل رہا ہے…" } },
            { "active", new[]
                { "Дождитесь окончания операции.",
                  "Wait for the operation to finish.",
                  "Bitte den Vorgang abwarten.",
                  "Espera a que termine la operación.",
                  "Attendez la fin de l’opération.",
                  "Aguarde a conclusão da operação.",
                  "请等待操作完成。",
                  "प्रक्रिया पूरी होने दें।",
                  "انتظر اكتمال العملية.",
                  "কাজ শেষ হওয়া পর্যন্ত অপেক্ষা করুন।",
                  "عمل مکمل ہونے کا انتظار کریں۔" } },
            { "offer", new[]
                { "Нажмите, чтобы выбрать обновления.",
                  "Click to choose updates.",
                  "Klicken, um Updates auszuwählen.",
                  "Haz clic para elegir actualizaciones.",
                  "Cliquez pour choisir les mises à jour.",
                  "Clique para escolher as atualizações.",
                  "单击以选择更新。",
                  "अपडेट चुनने के लिए क्लिक करें।",
                  "انقر لاختيار التحديثات.",
                  "আপডেট বাছতে ক্লিক করুন।",
                  "اپ ڈیٹ منتخب کرنے کے لیے کلک کریں۔" } },
            { "openFail", new[]
                { "Не удалось открыть ссылку или установщик.",
                  "Could not open the link or installer.",
                  "Link oder Setup ließ sich nicht öffnen.",
                  "No se pudo abrir el enlace o el instalador.",
                  "Impossible d’ouvrir le lien ou l’installeur.",
                  "Falha ao abrir o link ou o instalador.",
                  "无法打开链接或安装程序。",
                  "लिंक या इंस्टॉलर नहीं खुला।",
                  "تعذر فتح الرابط أو المثبّت.",
                  "লিংক বা ইনস্টলার খোলা যায়নি।",
                  "لنک یا انسٹالر نہیں کھل سکا۔" } },
            { "restart", new[]
                { "Запустите CadStudio ещё раз после обновления.",
                  "Restart CadStudio after the update.",
                  "CadStudio nach dem Update neu starten.",
                  "Reinicia CadStudio tras actualizar.",
                  "Redémarrez CadStudio après la mise à jour.",
                  "Reabra o CadStudio após atualizar.",
                  "更新后请重新启动 CadStudio。",
                  "अपडेट के बाद CadStudio फिर शुरू करें।",
                  "أعد تشغيل CadStudio بعد التحديث.",
                  "আপডেটের পর CadStudio আবার চালান।",
                  "اپ ڈیٹ کے بعد CadStudio دوبارہ چلائیں۔" } },
            { "noInternet", new[]
                { "Для проверки нужен доступ к GitHub. Установить скачанное можно без сети.",
                  "Checking requires GitHub. Downloaded updates work offline.",
                  "Prüfung über GitHub. Geladene Updates sind offline installierbar.",
                  "La comprobación requiere GitHub. Instala las descargas sin conexión.",
                  "La vérification nécessite GitHub. Installez les paquets téléchargés hors ligne.",
                  "A verificação requer acesso ao GitHub. Instale os pacotes baixados sem internet.",
                  "检查更新需要访问 GitHub。已下载的包可离线安装。",
                  "जाँच के लिए GitHub चाहिए। डाउनलोड किए अपडेट ऑफ़लाइन इंस्टॉल कर सकते हैं।",
                  "يلزم الاتصال بـ GitHub للفحص. يمكن تثبيت الحزم المنزّلة دون اتصال.",
                  "যাচাইয়ে GitHub সংযোগ লাগে। ডাউনলোড করা প্যাকেজ অফলাইনে ইনস্টল করা যায়।",
                  "جانچ کے لیے GitHub درکار ہے۔ ڈاؤن لوڈ شدہ اپ ڈیٹ آف لائن انسٹال کر سکتے ہیں۔" } },
        };
    }
}
