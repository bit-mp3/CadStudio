[Русский](../commands.md) · [English](./commands-en.md) · [Deutsch](./commands-de.md) · [Español](./commands-es.md) · [Français](./commands-fr.md) · [Português](./commands-pt.md) · [简体中文](./commands-zh.md) · [हिन्दी](./commands-hi.md) · **العربية** · [বাংলা](./commands-bn.md) · [اردو](./commands-ur.md)

<div dir="rtl">

# [CadStudio](./ar.md) · دليل الأوامر

ابحث بالاسم المترجم أو الروسي أو برمز الأمر. يحتفظ شريط AutoCAD بالأسماء الروسية. قد تتطلب بعض الأوامر إدخال بيانات في سطر الأوامر.

## فتح نافذة

| الاسم في اللوحة | الأمر |
| --- | --- |
| لوحة أدوات الرسم | `CADSTUDIOPALETTE` |
| إطارات | `CADSTUDIOFRAMES` |
| محرر خانة العنوان | `CADSTUDIOSTAMP` |
| فهرس الأوراق | `CADSTUDIOBOOK` |
| نشر الأوراق | `CADSTUDIOISSUE` |

شغّل `CADSTUDIOISSUE` لفحص الأرقام الناقصة والمكررة وإعدادات الطباعة في الرسومات المفتوحة. عاين الفهرس المرتبط قبل تحديثه. تُحفظ ملاحظات اللوحات. يفتح `CSTSHEETBOOK` نافذة `PUBLISH` الأصلية في AutoCAD.

## أدوات اللوحة

| المجموعة | الاسم في اللوحة |
| --- | --- |
| التنسيق | مساحة الغرفة |
| التهوية | تجديد هواء الشقق |
| التهوية | تحديد مقطع المجرى |
| التهوية | مسار على المحور |
| التهوية | وحدة التهوية والمنور |
| التهوية | وسوم المجاري |
| التهوية | فحص المسارات |
| التنسيق | نشر الأوراق |
| المشروع | النموذج الهندسي |
| التهوية | رسم محوري |
| التهوية | فقد الضغط والكميات |
| المياه والصرف | إمدادات المياه |
| المياه والصرف | الصرف |
| التدفئة | فقد الحرارة والمشعات |

## التعليقات

| الاسم في اللوحة | الأمر |
| --- | --- |
| نسخ مع ترقيم | `CSTNUMBERCOPY` |
| أبعاد على طول الخط | `CSTDIMBYLINE` |
| تقسيم الأبعاد | `CSTDIMBREAK` |
| محاذاة الأبعاد | `CSTDIMJUSTIF` |
| نسخ النص السريع | `CSTTEXTTRANSFER` |
| أبعاد معدلة | `CSTDIMOVERRIDES` |
| توسيط النص | `CSTCENTERTEXT` |
| مسح التنسيق | `CSTSTRIPMTEXT` |
| إضافة نص | `CSTADDTEXT` |

## التنسيق

| الاسم في اللوحة | الأمر |
| --- | --- |
| إطارات | `CSTSHEETFRAME` |
| خانات العنوان | `CSTSHEETSTAMP` |
| بيانات عامة | `CADSTUDIOBOOK` |
| ترقيم الأوراق | `CSTSHEETNUMBER` |
| الجداول | `CSTTABLES` |
| إنشاء جدول من الخطوط | `CSTTABLEBUILD` |
| إنشاء خط إشارة متعدد | `CSTLEADERBUILD` |
| فرز الجداول | `CSTTABLESORT` |
| المعايير | `CSTSTANDARDS` |
| ملاحظات | `CSTNOTES` |
| قوالب مرحلة التصميم | `CSTDOCS` |

## تحرير

| الاسم في اللوحة | الأمر |
| --- | --- |
| نسخ متعدد | `CSTMULTICOPY` |
| تغيير مقياس كل عنصر | `CSTMULTISCALE` |
| تدوير كل عنصر | `CSTMULTIROTATE` |
| عكس كل عنصر | `CSTMULTIMIRROR` |
| إزاحات متعددة | `CSTMULTIOFFSET` |
| تحويل متعدد الخطوط من 3D إلى LW | `CSTPLINE3D` |
| حذف الرؤوس المكررة | `CSTPLDUP` |
| حذف الرؤوس على استقامة واحدة | `CSTPLCOLLINEAR` |
| وضع عند رؤوس الخط المتعدد | `CSTPLOBJECT` |
| قوس إلى خط | `CSTPLSTRAIGHT` |
| خط إلى قوس | `CSTPLARC` |
| إضافة رأس | `CSTPLADD` |
| مستطيل بثلاث نقاط | `CSTPLRECT` |
| تحويل كل الأقواس إلى خطوط | `CSTPLFLAT` |
| خط المنتصف | `CSTPLMID` |
| تحريك الرأس | `CSTPLMOVE` |
| تقسيم عند التقاطعات | `CSTPLSPLIT` |
| عناصر عند التقاطعات | `CSTPLCROSS` |
| رباعي الأضلاع بالنقاط | `CSTPLQUAD` |
| تهشير الميول | `CSTSLOPE` |
| تحديد المنسوب | `CSTSETZ` |
| استبدال الكتل | `CSTBLKREPLACE` |
| تدوير السمات | `CSTATTRROTATE` |

## أدوات

| الاسم في اللوحة | الأمر |
| --- | --- |
| الترقيم | `CSTNUMBERING` |
| تحديد العناصر المتقاطعة | `CSTSELECTCROSS` |
| طبقات تلقائية | `CSTLAYERAUTO` |
| ترتيب حسب الطبقة | `CADSTUDIOLAYERORDER` |
| دمج لوحات Revit | `CSTMERGELAYOUTS` |
| تحديد العناصر المشابهة | `CSTSELSIM` |
| تنظيف المقاييس | `CSTREMOVESCALES` |
| مدير اللوحات | `CSTLAYOUTMANAGER` |

## القياسات والحسابات

| الاسم في اللوحة | الأمر |
| --- | --- |
| الطول الإجمالي | `CADSTUDIOLENGTH` |
| المساحة الإجمالية | `CSTTOTALAREA` |
| حديد التسليح | `CSTARTMASS` |
| شبكات التسليح | `CSTMESHMASS` |
| الحاسبة | `CSTCALC` |

## المنتجات

| الاسم في اللوحة | الأمر |
| --- | --- |
| إدراج منتج | `CSTPRODUCTINSERT` |
| قوائم المواد | `CSTSPDSSPEC` |
| مكتبة DWG | `CSTDWGBASE` |
| أرقام العناصر | `CSTPRPOSITION` |
| المنتجات إلى الجدول | `CSTPRTOTABLE` |

## الرسومات

| الاسم في اللوحة | الأمر |
| --- | --- |
| لوحة أدوات الرسم | `CADSTUDIOOPEN` |
| لوحة جديدة | `CSTSHEETNEW` |
| تغيير مقاس اللوحة | `CSTSHEETFORMAT` |
| منفذ العرض | `CSTSHEETVIEW` |
| لوحة إلى PDF | `CSTSHEETPDF` |
| مجموعة اللوحات إلى PDF | `CSTSHEETBOOK` |
| محور الشبكة | `CSTSPDSAXIS` |
| علامة المنسوب | `CSTSPDSLEVEL` |
| خط الإشارة | `CSTSPDSLEADER` |
| علامة المقطع | `CSTSPDSSECTION` |
| مقياس الرموز | `CSTSPDSSCALE` |
| ترقيم الخلايا | `CSTTABLENUM` |

</div>
