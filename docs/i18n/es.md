<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · **Español** · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Planos e instalaciones para AutoCAD y nanoCAD 25 en Windows x64

### [Descargar CadStudio para Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guía de comandos](./commands-es.md) · [Versiones](https://github.com/bit-mp3/CadStudio/releases) · [Guía ilustrada · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-ES.pdf)

</div>

CadStudio 3.0 reúne ventilación, abastecimiento de agua, saneamiento y calefacción en un solo modelo. Permite detectar interferencias, trasladar el caudal de cada estancia al cálculo de calefacción y exportar una lista conjunta de materiales. nanoCAD 25 tiene ahora su propia paleta.

> Las capturas muestran el código actualizado con ejemplos traducidos. Los instaladores originales de 3.0.0 aún muestran algunos textos en ruso. Los nombres introducidos en el DWG se mantienen.

![Modelo de instalaciones · Interferencias](../images/es/model.png)

**Proyecto → Modelo de instalaciones → Ejemplo**

En Proyecto, abra Modelo de instalaciones y pulse Ejemplo. Alterne entre planta y axonometría. Oculte uno de los cuatro sistemas para seguir los recorridos por las dos estancias.

Elija la tercera interferencia. Entre los tramos hay 13,98 mm frente a los 50 mm exigidos. Los dos primeros pares se solapan. Añada al radio de las tuberías el espesor de la pared y del aislamiento.

## Idioma de la interfaz

Use el globo junto al buscador para elegir entre 11 idiomas. Reinicie AutoCAD para actualizar el título de la paleta.

La preferencia se guarda en el equipo para su cuenta de Windows y funciona sin conexión. Busque por el nombre traducido, el nombre ruso o el código de AutoCAD. El cambio de idioma mantiene el contenido de los cajetines y los nombres de capas y bloques del DWG.

![Idioma de la interfaz](../images/es/languages.png)

El instalador ofrece ruso, inglés, alemán, español, francés, portugués de Brasil y árabe. La cinta de AutoCAD (CUIX) y las indicaciones de AutoLISP siguen en ruso. Algunos mensajes pueden aparecer en inglés o ruso.

## Compatibilidad

Un solo instalador para la edición completa de AutoCAD en Windows 10 y 11 x64. Compruebe antes que su versión de AutoCAD funcione en el equipo.

| CAD | Cómo abrir CadStudio |
| --- | --- |
| AutoCAD 2015-2027 | El instalador elige la biblioteca correspondiente. Abra un DWG y escriba `CADSTUDIOPALETTE`. |
| AutoCAD 2012-2014 | AutoLISP abre el editor sobre el dibujo. Si falta la ficha, cargue `Start.lsp` manualmente. |
| AutoCAD 2010-2011 | Cargue `Start.lsp` manualmente para activar la paleta y la cinta. |
| AutoCAD 2007-2009 | Cargue `Start.lsp` a mano para usar la paleta y los comandos. Estas versiones carecen de pestaña de CadStudio en la cinta. |
| nanoCAD 25 x64 | Abra un DWG en una sola instancia de nanoCAD 25 x64. Inicie **CadStudio nanoCAD** desde Inicio de Windows. Seleccione los objetos y vuelva a leerlos tras cada cambio. La paleta requiere .NET Framework 4.8. |

AutoCAD 2007-2024 requiere .NET Framework 4.8. Para los textos en ruso de AutoCAD 2007-2020 se necesita la página de códigos del sistema Windows-1251.

No se admiten AutoCAD LT, macOS, navegadores, Windows de 32 bits ni AutoCAD anterior a 2007. [Interfaces de Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Instalación

Actualice directamente desde 1.8.1 con el instalador completo. El núcleo común ha cambiado. Guarde el trabajo y cierre las aplicaciones CAD y la paleta. Para instalar a mano, salga antes de CadStudio desde la bandeja del sistema. Los cuatro instaladores de módulos requieren un núcleo compatible.

1. Guarde los dibujos, cierre AutoCAD y descargue [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). El archivo no tiene firma digital. Antes de ejecutarlo, compare su suma de verificación con el valor [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publicado.
2. Ejecute el EXE y pulse Instalar. Se necesitan permisos de administrador y [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python está incluido. CadStudio no requiere cuenta ni suscripción.
3. Abra una sola instancia de AutoCAD y trabaje con una copia del DWG. Si la paleta está cerrada, escriba `CADSTUDIOPALETTE`.

### Carga manual

Escriba `APPLOAD`, pegue esta ruta en el cuadro de selección y pulse Cargar.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

También puede abrir la carpeta desde CadStudio en el menú Inicio de Windows. El cargador sirve para 2007-2020. Si otro DWG no reconoce un comando, repita la carga en ese dibujo. Mantenga la configuración general de seguridad.

### nanoCAD 25 x64

La configuración y el historial se guardan aparte de AutoCAD. Transfiera los cálculos mediante JSON y vuelva a leer la geometría para vincular otro DWG. Prepare los ejes y bloques en el dibujo. Aquí no están disponibles AutoLISP, la cinta de AutoCAD, el trazado por puntos ni las bibliotecas DWG externas.

![nanoCAD 25 · Suministro de agua](../images/es/nano-water.png)

## Novedades desde la versión 1.8.1

### 3.0 · Modelo de instalaciones

Revise la asignación de los terminales. En Estancias, seleccione Sala de estar y pulse Usar caudal. Al pasar de 45 a 120 m³/h, la carga total sube de 2.173,05 a 3.278,55 W y el número total de elementos pasa de 18 a 27. Compruebe el aire exterior y la recuperación de calor.

![Usar caudal](../images/es/model-review.png)

Se conservan las diez últimas versiones de cada dibujo. Restaurar crea una nueva versión. Inserte la tabla conjunta en el DWG o exporte un libro de Excel de siete hojas. Guarde un JSON como copia independiente.

Se comprueban los tramos rectos y los cuerpos de los radiadores. Revise por separado los muros, la estructura, los accesorios y las conexiones de los radiadores. Para un punto en el límite entre estancias, seleccione la estancia manualmente.

### 3.0 · CADBereit

Exporte el modelo exacto en `.ap` o una copia con plantas y axonometrías. Antes de confirmar, revise las transiciones y las cotas de solera. Importe `report.json` como modelo nuevo o, tras comprobar la geometría y las secciones, actualice solo los caudales.

![CADBereit · AP](../images/es/model-cadbereit.png)

En S1, el diámetro del tramo N3-N4 pasa de 160 a 180 mm. La transición se sitúa a 450 mm de la T solo en la copia exportada.

### 2.3 · Pérdidas de calor y radiadores

Defina cada estancia. Revise paredes, ventanas, temperaturas y transmitancias térmicas. Compare las pérdidas por transmisión y ventilación con la potencia y el número de elementos de los radiadores.

Verifique la separación de los radiadores y la pérdida de carga en los ramales paralelos. Coloque los radiadores en el DWG y exporte el informe de Excel con seis hojas.

| Pérdidas de calor y radiadores | Muros y ventanas |
| --- | --- |
| ![Pérdidas de calor y radiadores](../images/es/heating.png) | ![Muros y ventanas](../images/es/heat-wall.png) |

Antes de importar el caudal de aire, la sala de estar necesita 11 elementos y el estudio 7. Compruebe el total de 18 elementos sobre el plano.

### 2.2 · Suministro de agua

En V1, T3 y T4, revise acometida, cotas, número de aparatos, caudales de cálculo, diámetros interiores y pérdidas. Compruebe el caudal y la altura manométrica necesarios.

Compare el punto de servicio con la curva de la bomba. Pegue datos de Excel o cargue un CSV o TSV. Confirme el régimen de trabajo y la curva del fabricante.

| Suministro de agua | Curva de bomba |
| --- | --- |
| ![Suministro de agua](../images/es/water.png) | ![Curva de bomba](../images/es/pump-curve.png) |

Para un caudal de 1,872 m³/h, el ejemplo requiere una altura de 14,552 m. La curva indica 19,58 m. Compruebe la diferencia de 5,028 m.

### 2.2 · Saneamiento

En K1 y K2, verifique pendientes, cotas de solera, llenado, velocidades y desniveles. Compruebe las bajantes por separado. Coloque bloques de conexión y dibuje líneas de solera en 3D con las pendientes de proyecto. Revise la axonometría.

| Saneamiento | Axonometría |
| --- | --- |
| ![Saneamiento](../images/es/drain.png) | ![Saneamiento · Axonometría](../images/es/drain-axon.png) |

Siga la conexión de la ducha desde N9 (+3.194 m) hasta N1 (+0.000 m). Las flechas señalan el sentido del flujo hacia la bajante.

### 2.1 · Pérdidas y cantidades

Lea los ejes seleccionados. Defina la conexión y los caudales en las rejillas y elija conductos redondos o rectangulares. Siga el ramal crítico y revise velocidades, pérdidas por fricción, pérdidas locales y diferencias de presión.

![Axonometría](../images/es/axon.png)

Compruebe la axonometría, las longitudes, las superficies, los codos y las tes. Exporte la lista a Excel o insértela en el dibujo.

| Pérdidas y cantidades | Lista de materiales |
| --- | --- |
| ![Pérdidas y cantidades](../images/es/network.png) | ![Lista de materiales](../images/es/network-spec.png) |

Siga el recorrido crítico de N1 a N8. Seleccione un tramo para localizarlo en el esquema y comprobar su pérdida de presión.

### 2.0 · Publicar planos

Use `CADSTUDIOISSUE` para buscar huecos, duplicados y problemas de impresión en los dibujos abiertos. Compruebe la vista previa del índice vinculado. Se conservan las notas de cada hoja. `CSTSHEETBOOK` sigue abriendo `PUBLISH` de AutoCAD.

![Publicar planos](../images/es/release.png)

Exporte los cajetines del dibujo activo a XLSX. Cambie dos celdas, cargue el libro y revise cada fila antes de aplicarla.

![Revisar cambios · Excel](../images/es/excel-review.png)

Genere un PDF con marcadores o archivos PDF separados en un ZIP. Tras confirmar la primera entrega, compare las páginas recién trazadas para publicar solo las modificadas. Configure el papel y el trazador PDF por hoja. Máximo de 100 hojas y 96 MB por lote.

### 1.9 · Cajetines

Seleccione varias hojas y marque solo las columnas que desee cambiar. Para sustituir un apellido, desmarque firmas y fechas. Compare los valores anteriores con los nuevos. Se omiten los campos vacíos y el borrado requiere confirmación.

![Cajetines · Revisar cambios](../images/es/compare-stamps.png)

Marque un comando con la estrella para conservarlo al cambiar de idioma. El borrador de ventilación de viviendas se guarda por DWG. Vuelva a abrir el dibujo para continuar o transfiera el borrador con JSON. Resuelva los conflictos antes de sobrescribir cambios.

![Ventilación de viviendas](../images/es/air-draft.png)

### 3.0.0 · Comprobaciones

Si AutoCAD está ocupado, la paleta reintenta la conexión sin repetir ediciones. Al cambiar de pestaña verifica el dibujo y la presentación. La reimpresión con fuentes incrustadas genera menos falsos cambios. Al cerrar se guarda la última edición.

La versión 3.0.0 superó 599 pruebas automáticas. Se mantuvo la configuración y los 348 archivos instalados coincidieron con el paquete. En AutoCAD 2027 y nanoCAD 25 se probaron cálculos, cajetines, índices, Excel, impresión, guardado y reapertura. En versiones anteriores de AutoCAD se verificó la selección de componentes.

> Trabaje sobre una copia del DWG. Compruebe que cada unidad corresponde a un milímetro. Use redes ramificadas sin anillos. Los cálculos son preliminares. Revise datos, equipos y resultados antes de publicar.

## Norma e idioma del plano

En **Marcos** o **Cajetines** puede elegir por separado la **Norma de dibujo** y el **Idioma del plano**. Por ejemplo, combine un formato estadounidense (ANSI A-E) con rótulos en francés. Los rótulos predefinidos, como «Diseñó» y «Revisó», aparecen en el idioma elegido tanto en la vista previa como en el DWG. Los nombres y los textos que escriba se conservan.

En un borrador nuevo y vacío, la plantilla inicial depende del idioma de la interfaz. El ruso selecciona SPDS, el chino una plantilla basada en GB/T y los demás idiomas la plantilla internacional ISO. Brasil y Estados Unidos tienen ajustes de papel propios. Varios países comparten la plantilla ISO. Compruebe que se ajuste a los requisitos del proyecto.

A partir de AutoCAD 2021, los encabezados traducidos de las tablas integradas de AutoLISP requieren el modo Unicode (`LISPSYS` en `1` o `2`).

## Crear el primer plano

<img src="../images/es/palette.png" align="right" width="270" alt="Paleta con búsqueda de comandos">

En **Presentación** abra **Marcos**. Elija tamaño y orientación del papel. Si solo desea el marco, deje desmarcada la opción **Insertar cajetín con el marco**.

Actívela para introducir el nombre del proyecto, la fase y el número de plano. Al crear el siguiente, active la transferencia de datos y la numeración automática. Solo tendrá que cambiar el título.

En **Cajetines** haga clic en una celda de la vista previa. Puede modificar los cargos, reordenar filas y guardar grupos de firmantes.

Busque por parte del nombre, por ejemplo **Numeración**. Si AutoCAD espera un punto o una selección de objetos, termine la operación o pulse **Cancelar comando**.

<br clear="right">

![Editor de cajetines con una celda seleccionada y la lista de firmantes](../images/es/stamp.png)

| Marcos | Índice de planos |
| --- | --- |
| ![Tamaño, orientación y márgenes del papel](../images/es/frame.png) | ![Revisión de nombres y números de plano](../images/es/book.png) |

## Ventilación y superficies

Compruebe una cota conocida. Una unidad de modelo debe equivaler a un milímetro. En **Área de la sala** seleccione el perímetro interior, los ejes de los muros o ambos contornos. Compare el área útil con la medida hasta los ejes e inserte la etiqueta en planta.

Desde **Ventilación de viviendas** puede abrir la herramienta de medición. Complete los datos de las viviendas, guarde la tabla en CSV y pase el caudal a **Dimensionar conducto**.

Trace el eje del conducto con una polilínea abierta o segmentos de recta. Selecciónelo, abra **Trazado por eje** y pulse **Leer ejes**. Revise la sección, configure las salidas y pulse **Dibujar**.

### Rejillas distintas en un mismo trazado

Elija el estilo **Detallado**, abra **Salidas** y seleccione un número en la vista previa. Para cada salida puede escoger uno de cinco símbolos o un bloque del DWG actual. Ajuste su giro y escala. Los números solo aparecen en la vista previa.

| Nodos | Salidas |
| --- | --- |
| ![Cinco símbolos de ventilación](../images/es/nodes.png) | ![Bloque del dibujo asignado a la tercera salida](../images/es/outlets.png) |

Para usar un bloque guardado por separado, abra **Nodos** y seleccione **Archivo DWG**.

### Revisar trazados

Abra **Revisión de trazados**. Para conductos de CadStudio elija **Red existente** y pulse **Revisar**. Para tuberías seleccione los ejes en el espacio modelo y elija **Ejes elegidos**. Separe la ida y el retorno en capas distintas.

La lista muestra huecos, solapes y uniones a distinta cota. Indique la capa de muros para comprobar los cruces en planta. Seleccione una fila y pulse **En plano** para acercar la vista. **Vista anterior** recupera la vista anterior.

![Separación de 12 mm seleccionada en la lista](../images/es/check.png)

La revisión conserva la geometría. Compruebe las cotas y los huecos de paso en los muros. Repita la revisión después de editar.

### Medición y dimensionamiento

| Área de la sala | Ventilación de viviendas | Trazado por eje |
| --- | --- | --- |
| ![Dos contornos de la misma habitación](../images/es/area.png) | ![Caudal por vivienda](../images/es/air.png) | ![Parámetros del trazado](../images/es/route.png) |

El caudal y la velocidad permiten estimar la sección.

![Dimensionar conducto](../images/es/section.png)

## Herramientas disponibles

[Guía de comandos](./commands-es.md) · Busque por nombre traducido, nombre ruso o código. La cinta de AutoCAD usa nombres rusos. Algunos comandos piden datos en la línea de comandos.

- **Anotación y presentación**. Copiar con numeración, acotar, alinear texto y crear marcos, cajetines, tablas y listados.
- **Edición y utilidades**. Editar polilíneas, sustituir bloques, transformar selecciones y gestionar capas, presentaciones y orden de dibujo.
- **Cálculos, productos y planos**. Sumar longitudes y áreas, calcular armaduras y mallas, gestionar partidas y especificaciones, añadir ejes, niveles, directrices y ventanas gráficas e imprimir en PDF.

## Actualizar o desinstalar

### Centro de actualizaciones

![CadStudio 1.8.1 → 3.0.0](../images/es/updates.png)

1. CadStudio consulta GitHub una vez al día sin enviar datos de los dibujos. Puede desactivar **Buscar a diario** y pulsar **Buscar actualizaciones** en cualquier momento.
2. Elija **Planos y cajetines**, **Ventilación**, **Áreas de salas** o **Idiomas**. Pulse **Descargar** para guardar el instalador elegido y usarlo sin conexión. Si cambian los componentes compartidos, necesitará el instalador completo.
3. Guarde los dibujos, cierre AutoCAD, nanoCAD y la paleta y pulse **Instalar**. Conceda los permisos de administrador que solicita Windows y confirme la instalación.

CadStudio verifica la firma RSA del manifiesto y la suma de comprobación SHA-256 de cada paquete. Los archivos EXE no llevan firma Authenticode.

### Versiones anteriores, ajustes y desinstalación

Al actualizar desde `1.1.2`, el instalador puede proponer trasladar la carpeta anterior a una copia de seguridad. Confirme para continuar. Si detecta dos copias, mueva la sobrante fuera de `ApplicationPlugins`.

Los ajustes y borradores se guardan por separado. AutoCAD utiliza `%LOCALAPPDATA%\SheetStudio` y el puerto local 8766. nanoCAD utiliza `%LOCALAPPDATA%\SheetStudio\nanoCAD` y el puerto 8767. Si el puerto está ocupado, guarde el trabajo en la otra instancia y ciérrela.

Si cargó la cinta de AutoCAD a mano, descárguela con `CUIUNLOAD`. Guarde los dibujos y cierre AutoCAD, nanoCAD y la paleta. Salga de CadStudio desde el área de notificación y desinstálelo en la configuración de Windows.

## Ayuda

[Notificar un error](https://github.com/bit-mp3/CadStudio/issues/new)

Indique la versión de AutoCAD o nanoCAD, el número de actualización y el paso en que se produjo el fallo. Retire los dibujos de trabajo y los datos personales de los ejemplos.
