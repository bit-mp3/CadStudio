<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · **Español** · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Presentación de planos y ventilación en AutoCAD para Windows x64

### [Descargar CadStudio para Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guía de comandos](./commands-es.md) · [Versiones](https://github.com/bit-mp3/CadStudio/releases)

</div>

![Editor de cajetines con una celda seleccionada y la lista de firmantes](../images/es/stamp.png)

¿Hay que cambiar el apellido del revisor en veinte planos? Abra **Cajetines**, despliegue **Planos** y seleccione los planos. Cambie el apellido en la vista previa y pulse **Aplicar a planos**. **Revise toda la fila antes de confirmar.** Los campos vacíos borran los valores anteriores. [Campos que se actualizan en lote (ruso)](../commands.md#как-обновить-несколько-штампов)

## Idioma de la interfaz

Desde CadStudio 1.6 puede elegir entre 11 idiomas al iniciar la aplicación por primera vez. Para cambiar el idioma use el selector situado junto al buscador de la paleta. Reinicie AutoCAD para actualizar el título nativo de la paleta.

El botón del globo permite cambiar el idioma mientras trabaja. La preferencia se guarda en el equipo para su cuenta de Windows y funciona sin conexión. Busque por el nombre traducido, el nombre ruso o el código de AutoCAD. El cambio de idioma mantiene el contenido de los cajetines y los nombres de capas y bloques del DWG.

El instalador ofrece ruso, inglés, alemán, español, francés, portugués de Brasil y árabe. La cinta de AutoCAD (CUIX) y las indicaciones de AutoLISP siguen en ruso. Algunos mensajes pueden aparecer en inglés o ruso.

## Norma e idioma del plano

En **Marcos** o **Cajetines** puede elegir por separado la **Norma de dibujo** y el **Idioma del plano**. Por ejemplo, combine un formato estadounidense (ANSI A-E) con rótulos en francés. Los rótulos predefinidos, como «Diseñó» y «Revisó», aparecen en el idioma elegido tanto en la vista previa como en el DWG. Los nombres y los textos que escriba se conservan.

En un borrador nuevo y vacío, la plantilla inicial depende del idioma de la interfaz. El ruso selecciona SPDS, el chino una plantilla basada en GB/T y los demás idiomas la plantilla internacional ISO. Brasil y Estados Unidos tienen ajustes de papel propios. Varios países comparten la plantilla ISO. Compruebe que se ajuste a los requisitos del proyecto. [Normas y fuentes (en ruso)](../drawing-standards.md)

A partir de AutoCAD 2021, los encabezados traducidos de las tablas integradas de AutoLISP requieren el modo Unicode (`LISPSYS` en `1` o `2`).

## Compatibilidad

Un solo instalador para la edición completa de AutoCAD en Windows 10 y 11 x64. Compruebe antes que su versión de AutoCAD funcione en el equipo.

| AutoCAD | Cómo abrir CadStudio |
| --- | --- |
| 2015-2027 | Se instala una biblioteca para cada versión. Abra un DWG y busque la ficha **Чертежи** en la cinta. |
| 2012-2014 | AutoLISP abre el editor sobre el dibujo. Si falta la ficha, cargue `Start.lsp` manualmente. |
| 2010-2011 | Cargue `Start.lsp` manualmente para activar la paleta y la cinta. |
| 2007-2009 | La carga manual habilita la paleta y los comandos. Estas versiones carecen de la ficha **Чертежи**. |

En AutoCAD 2027 se probaron la conexión y los comandos en Core Console. Para 2007-2026 se verificaron la selección de archivos y los componentes sin ejecutar AutoCAD. Queda pendiente comprobar la instalación completa y la apertura de las ventanas dentro de AutoCAD. [Pruebas por versión (ruso)](../build.md#проверки)

AutoCAD 2007-2024 requiere .NET Framework 4.8. Para los textos en ruso de AutoCAD 2007-2020 se necesita la página de códigos del sistema Windows-1251.

No se admiten AutoCAD LT, macOS, navegadores, Windows de 32 bits ni AutoCAD anterior a 2007. [Interfaces de Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Instalación

1. Guarde los dibujos, cierre AutoCAD y descargue [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). El archivo no tiene firma digital. Antes de ejecutarlo, compare su suma de verificación con el valor [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publicado.
2. Ejecute el EXE y pulse Instalar. Se necesitan permisos de administrador y [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python está incluido. CadStudio no requiere cuenta ni suscripción.
3. Abra una sola instancia de AutoCAD y trabaje con una copia del DWG. Si la paleta está cerrada, escriba `CADSTUDIOPALETTE`.

### Carga manual

Escriba `APPLOAD`, pegue esta ruta en el cuadro de selección y pulse Cargar.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

También puede abrir la carpeta desde CadStudio en el menú Inicio de Windows. El cargador sirve para 2007-2020. Si otro DWG no reconoce un comando, repita la carga en ese dibujo. Mantenga la configuración general de seguridad.

## Crear el primer plano

<img src="../images/es/palette.png" align="right" width="270" alt="Paleta con búsqueda de comandos">

En **Presentación** abra **Marcos**. Elija tamaño y orientación del papel. Si solo desea el marco, deje desmarcada la opción **Insertar cajetín con el marco**.

Actívela para introducir el nombre del proyecto, la fase y el número de plano. Al crear el siguiente, active la transferencia de datos y la numeración automática. Solo tendrá que cambiar el título.

En **Cajetines** haga clic en una celda de la vista previa. Puede modificar los cargos, reordenar filas y guardar grupos de firmantes.

Busque por parte del nombre, por ejemplo **Numeración**. Si AutoCAD espera un punto o una selección de objetos, termine la operación o pulse **Cancelar comando**.

<br clear="right">

[Preparar un plano (ruso)](../commands.md#лист-с-рамкой) · [Editor de cajetines (ruso)](../commands.md#редактор-штампа)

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

Para usar un bloque guardado por separado, abra **Nodos** y seleccione **Archivo DWG**. [Ejemplo con tres bloques (ruso)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### Revisar trazados

Abra **Revisión de trazados**. Para conductos de CadStudio elija **Red existente** y pulse **Revisar**. Para tuberías seleccione los ejes en el espacio modelo y elija **Ejes elegidos**. Separe la ida y el retorno en capas distintas.

La lista muestra huecos, solapes y uniones a distinta cota. Indique la capa de muros para comprobar los cruces en planta. Seleccione una fila y pulse **En plano** para acercar la vista. **Vista anterior** recupera la vista anterior.

![Separación de 12 mm seleccionada en la lista](../images/es/check.png)

La revisión conserva la geometría. Compruebe las cotas y los huecos de paso en los muros. Repita la revisión después de editar. [Límites de la revisión (ruso)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### Medición y dimensionamiento

| Área de la sala | Ventilación de viviendas | Trazado por eje |
| --- | --- | --- |
| ![Dos contornos de la misma habitación](../images/es/area.png) | ![Caudal por vivienda](../images/es/air.png) | ![Parámetros del trazado](../images/es/route.png) |

El caudal y la velocidad permiten estimar la sección. Verifique aparte las pérdidas de presión, el ruido y los requisitos del proyecto. La axonometría automática de ventilación está desactivada.

[Crear un conducto desde una polilínea (ruso)](../commands.md#от-полилинии-до-воздуховода) · [Guía de ventilación (ruso)](../../sheet-studio/Вентиляция.md)

## Herramientas disponibles

La cinta contiene 73 entradas, incluido el botón de la paleta. El buscador de la paleta ofrece otras siete herramientas de ventilación y medición. [Guía de comandos](./commands-es.md)

- **Anotación y presentación**. Copiar con numeración, acotar, alinear texto y crear marcos, cajetines, tablas y listados.
- **Edición y utilidades**. Editar polilíneas, sustituir bloques, transformar selecciones y gestionar capas, presentaciones y orden de dibujo.
- **Cálculos, productos y planos**. Sumar longitudes y áreas, calcular armaduras y mallas, gestionar partidas y especificaciones, añadir ejes, niveles, directrices y ventanas gráficas e imprimir en PDF.

[Catálogo personal (ruso)](../../sheet-studio/catalog/README.md)

## Actualizar o desinstalar

### Centro de actualizaciones

La versión 1.8.1 adapta los controles al tamaño de la ventana y muestra las cotas de la sección del conducto. Para las nuevas anotaciones, CadStudio elige una fuente instalada en Windows según el perfil del dibujo y la escritura. El instalador no incluye fuentes.

**CadStudio 1.8.1** requiere el instalador completo. En la versión 1.7.0, abra el Centro de actualizaciones desde el área de notificación de Windows. Si usa una versión anterior, descargue el instalador completo desde el enlace de arriba. El icono aparece en el área de notificación al abrir el editor en AutoCAD y sigue disponible al cerrar AutoCAD. También puede abrir el centro desde **Inicio > CadStudio > CadStudio Centro de actualizaciones**.

1. CadStudio consulta GitHub una vez al día sin enviar datos de los dibujos. Puede desactivar **Buscar a diario** y pulsar **Buscar actualizaciones** en cualquier momento.
2. Elija **Planos y cajetines**, **Ventilación**, **Áreas de salas** o **Idiomas**. Pulse **Descargar** para guardar el instalador elegido y usarlo sin conexión. Si cambian los componentes compartidos, necesitará el instalador completo.
3. Guarde los dibujos, cierre AutoCAD y pulse **Instalar**. Conceda los permisos de administrador que solicita Windows y confirme la instalación.

CadStudio verifica la firma RSA del manifiesto y la suma de comprobación SHA-256 de cada paquete. Los archivos EXE no llevan firma Authenticode.

### Versiones anteriores, ajustes y desinstalación

Al actualizar desde `1.1.2`, el instalador puede proponer trasladar la carpeta anterior a una copia de seguridad. Confirme para continuar. Si detecta dos copias, mueva la sobrante fuera de `ApplicationPlugins`.

Los ajustes y borradores se guardan en `%LOCALAPPDATA%\SheetStudio`. El editor usa el puerto local 8766. Si lo ocupa otra instancia, guarde su trabajo y ciérrela.

Cierre AutoCAD y desinstale CadStudio desde Aplicaciones instaladas de Windows. Para descargar la cinta cargada manualmente, use `CUIUNLOAD`.

## Ayuda

[Compilar desde el código fuente (ruso)](../build.md) · [Notificar un error](https://github.com/bit-mp3/CadStudio/issues/new)

Indique la versión de AutoCAD, el número de actualización y el paso en que se produjo el fallo. Retire los dibujos de trabajo y los datos personales de los ejemplos.
