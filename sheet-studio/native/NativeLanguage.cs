// Shared by the WPF palette and the compatibility window (C# 5).
// Only built-in UI strings go through this lookup. Never pass DWG field data.
using System;
using System.Collections.Generic;
using System.IO;
#if NET
using System.Text.Json;
#else
using System.Web.Script.Serialization;
#endif

namespace CadStudio
{
    internal sealed class NativeLanguage
    {
        private const int PreferenceLimit = 1024;
        private static readonly string[] Languages = { "en", "de", "es", "fr", "pt", "zh", "hi", "ar", "bn", "ur" };
        private readonly int column;

        private NativeLanguage(string code)
        {
            column = Array.IndexOf(Languages, code);
        }

        internal static NativeLanguage Current()
        {
            return ForHost(false);
        }

        internal static NativeLanguage ForHost(bool nano)
        {
            // The local service replaces this tiny file atomically. Read it when
            // opening a window, never on a background timer or a drawing event.
            try
            {
                string path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "SheetStudio", nano ? "nanoCAD" : "", "language.json");
                if (File.Exists(path))
                    using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
                    {
                        if (file.Length <= PreferenceLimit)
                            using (var reader = new StreamReader(file))
                                return Parse(reader.ReadToEnd());
                    }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            catch (System.Security.SecurityException) { }
            return new NativeLanguage("ru");
        }

        internal static NativeLanguage Parse(string json)
        {
            if (!string.IsNullOrEmpty(json) && json.Length <= PreferenceLimit)
            {
                try
                {
#if NET
                    using (var doc = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 4 }))
                    {
                        var root = doc.RootElement;
                        JsonElement code;
                        if (root.ValueKind == JsonValueKind.Object && root.TryGetProperty("language", out code)
                            && code.ValueKind == JsonValueKind.String)
                            return new NativeLanguage(code.GetString() ?? "ru");
                    }
#else
                    var parser = new JavaScriptSerializer { MaxJsonLength = PreferenceLimit, RecursionLimit = 4 };
                    var root = parser.DeserializeObject(json) as IDictionary<string, object>;
                    if (root != null && root.ContainsKey("language") && root["language"] is string)
                        return new NativeLanguage((string)root["language"]);
#endif
                }
#if NET
                catch (JsonException) { }
#else
                catch (ArgumentException) { }
                catch (InvalidOperationException) { }
                catch (FormatException) { }
                catch (OverflowException) { }
#endif
            }
            return new NativeLanguage("ru");
        }

        internal bool RightToLeft
        {
            get { return column >= 0 && (Languages[column] == "ar" || Languages[column] == "ur"); }
        }

        internal string Text(string source)
        {
            if (column < 0 || !Messages.ContainsKey(source)) return source;
            return Messages[source][column];
        }

        // Entries follow Languages above. The source string is also the fallback.
        private static readonly Dictionary<string, string[]> Messages = new Dictionary<string, string[]>(StringComparer.Ordinal)
        {
            { "Не удалось подключиться к nanoCAD. Запустите обе программы от одного пользователя с одинаковыми правами.", new[] { "Could not connect to nanoCAD. Run both applications as the same user with the same permissions.", "Keine Verbindung zu nanoCAD. Starten Sie beide Programme mit demselben Benutzerkonto und denselben Rechten.", "No se pudo conectar a nanoCAD. Ejecute ambos programas con el mismo usuario y los mismos permisos.",
                "Connexion à nanoCAD impossible. Lancez les deux applications avec le même compte et les mêmes droits.", "Não foi possível conectar ao nanoCAD. Execute os dois programas com o mesmo usuário e as mesmas permissões.", "无法连接到 nanoCAD。请使用相同的用户和权限运行两个程序。", "nanoCAD से कनेक्ट नहीं हो सका। दोनों ऐप एक ही उपयोगकर्ता और समान अनुमतियों से चलाएँ।",
                "تعذر الاتصال بـ nanoCAD. شغّل البرنامجين بالحساب نفسه والصلاحيات نفسها.", "nanoCAD এর সঙ্গে সংযোগ করা যায়নি। একই ব্যবহারকারী ও একই অনুমতি দিয়ে উভয় অ্যাপ চালান।", "nanoCAD سے رابطہ نہیں ہو سکا۔ دونوں پروگرام ایک ہی صارف اور یکساں اجازتوں کے ساتھ چلائیں۔" } },
            { "Откройте один экземпляр nanoCAD с чертежом и повторите запуск палитры.", new[] { "Open one instance of nanoCAD with a drawing and restart the palette.", "Öffnen Sie eine nanoCAD-Instanz mit Zeichnung und starten Sie die Palette erneut.", "Abra una instancia de nanoCAD con un dibujo y vuelva a iniciar la paleta.",
                "Ouvrez une instance de nanoCAD avec un dessin et relancez la palette.", "Abra uma instância do nanoCAD com um desenho e reinicie a paleta.", "请只在一个 nanoCAD 实例中打开图纸并重新启动面板。", "एक ड्रॉइंग के साथ nanoCAD की एक विंडो खोलें और पैलेट फिर से चलाएँ।",
                "افتح نسخة واحدة من nanoCAD مع رسم وأعد تشغيل اللوحة.", "একটি অঙ্কনসহ nanoCAD-এর একটি সেশন খুলে প্যালেটটি আবার চালু করুন।", "ایک ڈرائنگ کے ساتھ nanoCAD کی ایک ونڈو کھول کر پیلیٹ دوبارہ چلائیں۔" } },
            { "Инженерная модель", new[] { "Engineering model", "Fachmodell", "Modelo de instalaciones",
                "Modèle technique", "Modelo de instalações", "机电模型", "इंजीनियरिंग मॉडल",
                "النموذج الهندسي", "প্রকৌশল মডেল", "انجینئرنگ ماڈل" } },
            { "Отопление", new[] { "Heating", "Heizung", "Calefacción",
                "Chauffage", "Aquecimento", "采暖", "हीटिंग",
                "التدفئة", "উত্তাপন", "حرارت" } },
            { "Канализация", new[] { "Drainage", "Entwässerung", "Saneamiento",
                "Évacuation", "Esgoto", "排水", "जल निकासी",
                "الصرف", "নিষ্কাশন", "نکاسی" } },
            { "Водоснабжение", new[] { "Water supply", "Wasserversorgung", "Suministro de agua",
                "Alimentation en eau", "Abastecimento de água", "给水", "जल आपूर्ति",
                "إمدادات المياه", "জল সরবরাহ", "پانی کی فراہمی" } },
            { "Аэродинамика и спецификация", new[] { "Duct losses and quantities", "Druckverlust und Stückliste", "Pérdidas y cantidades",
                "Pertes de charge et quantités", "Perdas e quantitativos", "风管阻力和材料表", "वायु दाब हानि और सामग्री सूची",
                "فقد الضغط والكميات", "বায়ুচাপের ক্ষতি ও উপকরণ", "ہوا کا دباؤ اور فہرست" } },
            { "Аксонометрия", new[] { "Axonometry", "Axonometrie", "Axonometría",
                "Axonométrie", "Axonometria", "轴测图", "अक्षीय दृश्य",
                "رسم محوري", "অক্ষীয় চিত্র", "محوری منظر" } },
            { "Выпуск комплекта", new[] { "Publish sheets", "Plansatz ausgeben", "Publicar planos",
                "Publier les feuilles", "Publicar folhas", "图纸发布", "शीट प्रकाशित करें",
                "نشر الأوراق", "শিট প্রকাশ", "شیٹس شائع کریں" } },
            { "Листы и штампы", new[]
                { "Sheets and title blocks",
                  "Blätter und Schriftfelder",
                  "Planos y cajetines",
                  "Feuilles et cartouches",
                  "Folhas e carimbos",
                  "图纸和标题栏",
                  "शीट और शीर्षक ब्लॉक",
                  "الأوراق وخانات العنوان",
                  "শিট ও টাইটেল ব্লক",
                  "شیٹس اور ٹائٹل بلاکس" } },
            { "Чертежи", new[]
                { "Drawings",
                  "Zeichnungen",
                  "Dibujos",
                  "Dessins",
                  "Desenhos",
                  "图纸",
                  "ड्रॉइंग",
                  "الرسومات",
                  "ড্রয়িং",
                  "ڈرائنگز" } },
            { "Форматки", new[]
                { "Sheet borders",
                  "Zeichnungsrahmen",
                  "Marcos",
                  "Cadres",
                  "Quadros",
                  "图框",
                  "शीट फ़्रेम",
                  "إطارات",
                  "ফ্রেম",
                  "فریم" } },
            { "Штампы", new[]
                { "Title blocks",
                  "Schriftfelder",
                  "Cajetines",
                  "Cartouches",
                  "Carimbos",
                  "标题栏",
                  "शीर्षक ब्लॉक",
                  "خانات العنوان",
                  "টাইটেল ব্লক",
                  "ٹائٹل بلاک" } },
            { "Ведомость листов", new[]
                { "Sheet index",
                  "Blattliste",
                  "Índice de planos",
                  "Liste des feuilles",
                  "Índice de folhas",
                  "图纸目录",
                  "शीट सूची",
                  "فهرس الأوراق",
                  "শিটের সূচি",
                  "شیٹ فہرست" } },
            { "Площадь комнаты", new[]
                { "Room area",
                  "Raumfläche",
                  "Área de la sala",
                  "Surface de pièce",
                  "Área do cômodo",
                  "房间面积",
                  "कमरे का क्षेत्रफल",
                  "مساحة الغرفة",
                  "ঘরের ক্ষেত্রফল",
                  "کمرے کا رقبہ" } },
            { "Проверка трасс", new[]
                { "Route check",
                  "Trassenprüfung",
                  "Revisión de trazados",
                  "Contrôle des tracés",
                  "Verificar traçados",
                  "管线检查",
                  "मार्ग जाँच",
                  "فحص المسارات",
                  "পথ পরীক্ষা",
                  "راستے کی جانچ" } },
            { "Вентиляция", new[]
                { "Ventilation",
                  "Lüftung",
                  "Ventilación",
                  "Ventilation",
                  "Ventilação",
                  "通风",
                  "वेंटिलेशन",
                  "التهوية",
                  "বায়ুচলাচল",
                  "وینٹیلیشن" } },
            { "Мультиповорот", new[]
                { "Rotate individually",
                  "Einzeln drehen",
                  "Girar por separado",
                  "Rotation individuelle",
                  "Girar individualmente",
                  "分别旋转",
                  "अलग-अलग घुमाएँ",
                  "تدوير كل عنصر على حدة",
                  "আলাদাভাবে ঘোরান",
                  "الگ الگ گھمائیں" } },
            { "Мультимасштаб", new[]
                { "Scale individually",
                  "Einzeln skalieren",
                  "Escalar por separado",
                  "Échelle individuelle",
                  "Escalar individualmente",
                  "分别缩放",
                  "अलग-अलग स्केल करें",
                  "تغيير مقياس كل عنصر",
                  "আলাদাভাবে স্কেল করুন",
                  "الگ الگ اسکیل کریں" } },
            { "Мультизеркало", new[]
                { "Mirror individually",
                  "Einzeln spiegeln",
                  "Simetría individual",
                  "Symétrie individuelle",
                  "Espelhar individualmente",
                  "分别镜像",
                  "अलग-अलग प्रतिबिंब बनाएँ",
                  "عكس كل عنصر على حدة",
                  "আলাদাভাবে প্রতিফলন করুন",
                  "الگ الگ عکس بنائیں" } },
            { "Мультисмещение", new[]
                { "Multiple offsets",
                  "Mehrfach versetzen",
                  "Desfase múltiple",
                  "Décalages multiples",
                  "Deslocamentos múltiplos",
                  "多重偏移",
                  "एक से अधिक ऑफ़सेट",
                  "إزاحات متعددة",
                  "একাধিক অফসেট",
                  "متعدد آفسیٹ" } },
            { "Задать высоту", new[]
                { "Set elevation",
                  "Höhe festlegen",
                  "Definir elevación",
                  "Définir l’altitude",
                  "Definir elevação",
                  "设置标高",
                  "ऊँचाई तय करें",
                  "تعيين المنسوب",
                  "উচ্চতা নির্ধারণ",
                  "بلندی مقرر کریں" } },
            { "Сумма длин", new[]
                { "Total length",
                  "Gesamtlänge",
                  "Longitud total",
                  "Longueur totale",
                  "Comprimento total",
                  "总长度",
                  "कुल लंबाई",
                  "الطول الإجمالي",
                  "মোট দৈর্ঘ্য",
                  "کل لمبائی" } },
            { "Сумма площадей", new[]
                { "Total area",
                  "Gesamtfläche",
                  "Área total",
                  "Surface totale",
                  "Área total",
                  "总面积",
                  "कुल क्षेत्रफल",
                  "المساحة الإجمالية",
                  "মোট ক্ষেত্রফল",
                  "کل رقبہ" } },
            { "Повторить", new[]
                { "Retry",
                  "Erneut versuchen",
                  "Reintentar",
                  "Réessayer",
                  "Tentar novamente",
                  "重试",
                  "फिर कोशिश करें",
                  "إعادة المحاولة",
                  "আবার চেষ্টা করুন",
                  "دوبارہ کوشش کریں" } },
            { "Редактор листов и штампов", new[]
                { "Sheet and title block editor",
                  "Editor für Pläne und Schriftfelder",
                  "Editor de planos y cajetines",
                  "Éditeur de feuilles et de cartouches",
                  "Editor de folhas e carimbos",
                  "图纸与标题栏编辑器",
                  "शीट और शीर्षक ब्लॉक संपादक",
                  "محرر اللوحات وخانات العنوان",
                  "শিট ও টাইটেল ব্লক সম্পাদক",
                  "شیٹ اور ٹائٹل بلاک ایڈیٹر" } },
            { "Подключаю редактор к AutoCAD…", new[]
                { "Connecting the editor to AutoCAD…",
                  "Verbindung mit AutoCAD wird hergestellt…",
                  "Conectando el editor a AutoCAD…",
                  "Connexion de l’éditeur à AutoCAD…",
                  "Conectando o editor ao AutoCAD…",
                  "正在将编辑器连接到 AutoCAD…",
                  "संपादक को AutoCAD से जोड़ रहे हैं…",
                  "جار توصيل المحرر ببرنامج AutoCAD…",
                  "সম্পাদকটি AutoCAD-এর সাথে সংযুক্ত হচ্ছে…",
                  "ایڈیٹر کو AutoCAD سے جوڑا جا رہا ہے…" } },
            { "Файлы редактора не найдены. Проверь установку панели.", new[]
                { "Editor files are missing. Check the palette installation.",
                  "Editordateien fehlen. Installation der Palette prüfen.",
                  "Faltan archivos del editor. Revise la instalación de la paleta.",
                  "Fichiers de l’éditeur introuvables. Vérifiez l’installation de la palette.",
                  "Arquivos do editor ausentes. Verifique a instalação da paleta.",
                  "找不到编辑器文件。请检查选项板的安装。",
                  "संपादक की फ़ाइलें नहीं मिलीं। पैलेट की स्थापना जाँचें।",
                  "ملفات المحرر غير موجودة. تحقق من تثبيت اللوحة.",
                  "সম্পাদকের ফাইল পাওয়া যায়নি। প্যালেট ইনস্টলেশন পরীক্ষা করুন।",
                  "ایڈیٹر کی فائلیں نہیں ملیں۔ پیلیٹ کی تنصیب چیک کریں۔" } },
            { "Редактор пока недоступен. Попробуй подключиться снова.", new[]
                { "Editor unavailable. Try reconnecting.",
                  "Editor nicht verfügbar. Erneut verbinden.",
                  "Editor no disponible. Vuelva a conectarse.",
                  "Éditeur indisponible. Réessayez de vous connecter.",
                  "Editor indisponível. Tente reconectar.",
                  "编辑器暂不可用。请重新连接。",
                  "संपादक उपलब्ध नहीं है। फिर कनेक्ट करें।",
                  "المحرر غير متاح. حاول الاتصال مجددا.",
                  "সম্পাদকটি অনুপলব্ধ। আবার সংযোগ করুন।",
                  "ایڈیٹر دستیاب نہیں۔ دوبارہ رابطہ کریں۔" } },
            { "Связь с редактором прервалась. Попробуй подключиться снова.", new[]
                { "Connection to the editor lost. Try reconnecting.",
                  "Verbindung zum Editor verloren. Erneut verbinden.",
                  "Se perdió la conexión con el editor. Vuelva a conectarse.",
                  "Connexion à l’éditeur perdue. Reconnectez-vous.",
                  "Conexão com o editor perdida. Tente reconectar.",
                  "编辑器连接已断开。请重新连接。",
                  "संपादक से कनेक्शन टूट गया। फिर कनेक्ट करें।",
                  "انقطع الاتصال بالمحرر. أعد الاتصال.",
                  "সম্পাদকের সাথে সংযোগ বিচ্ছিন্ন হয়েছে। আবার সংযোগ করুন।",
                  "ایڈیٹر سے رابطہ منقطع ہو گیا۔ دوبارہ رابطہ کریں۔" } },
            { "Запущена другая версия редактора или отдельная копия без связи с AutoCAD. Закрой её и нажми «Повторить».", new[]
                { "Close the other editor version or standalone copy, then click Retry.",
                  "Andere Version oder eigenständige Kopie des Editors schließen und auf „Erneut versuchen“ klicken.",
                  "Cierre la otra versión o copia independiente del editor y haga clic en Reintentar.",
                  "Fermez l’autre version ou la copie autonome de l’éditeur et cliquez sur Réessayer.",
                  "Feche a outra versão ou cópia avulsa do editor e clique em Tentar novamente.",
                  "请关闭正在运行的其他版本或独立编辑器，再单击“重试”。",
                  "संपादक का दूसरा संस्करण या अलग प्रति बंद करें, फिर ‘फिर कोशिश करें’ दबाएँ।",
                  "أغلق النسخة الأخرى أو المستقلة من المحرر، ثم اختر إعادة المحاولة.",
                  "সম্পাদকের অন্য সংস্করণ বা আলাদা কপি বন্ধ করে আবার চেষ্টা করুন।",
                  "ایڈیٹر کا دوسرا ورژن یا الگ کاپی بند کریں اور دوبارہ کوشش کریں۔" } },
            { "Редактор уже открыт в другом экземпляре AutoCAD. Продолжи работу там или сохрани чертежи, закрой тот экземпляр и нажми «Повторить».", new[]
                { "The editor is running in another AutoCAD instance. Work there or save your drawings, close that instance and click Retry.",
                  "Der Editor läuft in einer anderen AutoCAD-Instanz. Dort weiterarbeiten oder Zeichnungen speichern, die Instanz schließen und erneut versuchen.",
                  "El editor está abierto en otra instancia de AutoCAD. Continúe allí o guarde los dibujos, cierre esa instancia y pulse Reintentar.",
                  "L’éditeur est ouvert dans une autre instance d’AutoCAD. Travaillez dans celle-ci ou enregistrez vos dessins, fermez cette instance et cliquez sur Réessayer.",
                  "O editor está em outra instância do AutoCAD. Continue lá ou salve os desenhos, feche essa instância e tente novamente.",
                  "编辑器已在另一个 AutoCAD 实例中打开。可继续在那里工作，或保存图纸并关闭该实例，然后重试。",
                  "संपादक दूसरे AutoCAD सत्र में खुला है। वहीं काम करें या ड्रॉइंग सहेजकर वह सत्र बंद करें और फिर कोशिश करें।",
                  "المحرر مفتوح في جلسة AutoCAD أخرى. تابع هناك أو احفظ رسوماتك وأغلق تلك الجلسة ثم أعد المحاولة.",
                  "সম্পাদকটি অন্য AutoCAD সেশনে খোলা। সেখানে কাজ করুন অথবা ড্রয়িং সংরক্ষণ করে সেই সেশন বন্ধ করুন ও আবার চেষ্টা করুন।",
                  "ایڈیٹر دوسرے AutoCAD سیشن میں کھلا ہے۔ وہیں کام کریں یا ڈرائنگز محفوظ کر کے وہ سیشن بند کریں اور دوبارہ کوشش کریں۔" } },
            { "Не удалось подключиться к редактору. Проверьте, открыт ли только один экземпляр AutoCAD и свободен ли порт 8766.", new[]
                { "Cannot connect to the editor. Make sure only one AutoCAD instance is running and port 8766 is free.",
                  "Verbindung zum Editor fehlgeschlagen. Prüfen Sie, ob nur eine AutoCAD-Instanz läuft und Port 8766 frei ist.",
                  "No se pudo conectar al editor. Compruebe que solo haya una instancia de AutoCAD abierta y que el puerto 8766 esté libre.",
                  "Connexion à l’éditeur impossible. Vérifiez qu’une seule instance d’AutoCAD est ouverte et que le port 8766 est libre.",
                  "Falha ao conectar ao editor. Verifique se há apenas uma instância do AutoCAD aberta e se a porta 8766 está livre.",
                  "无法连接到编辑器。请确保只运行一个 AutoCAD 实例且端口 8766 未被占用。",
                  "संपादक से कनेक्ट नहीं हो सका। केवल एक AutoCAD सत्र खुला हो और पोर्ट 8766 खाली हो।",
                  "تعذّر الاتصال بالمحرر. تحقق من فتح جلسة AutoCAD واحدة فقط ومن توفر المنفذ 8766.",
                  "সম্পাদকে সংযোগ করা যায়নি। একটি মাত্র AutoCAD সেশন চালু আছে এবং পোর্ট 8766 খালি আছে কি না পরীক্ষা করুন।",
                  "ایڈیٹر سے رابطہ نہیں ہو سکا۔ چیک کریں کہ صرف ایک AutoCAD سیشن کھلا ہے اور پورٹ 8766 خالی ہے۔" } },
        };
    }
}
