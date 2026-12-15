<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · **Français** · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Mise en page et ventilation dans AutoCAD sous Windows x64

### [Télécharger CadStudio pour Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guide des commandes](./commands-fr.md) · [Versions](https://github.com/bit-mp3/CadStudio/releases)

</div>

![Éditeur de cartouche avec cellule sélectionnée et liste des signataires](../images/fr/stamp.png)

Le nom du vérificateur doit changer sur vingt feuilles ? Ouvrez **Cartouches**, dépliez **Feuilles** et cochez les feuilles concernées. Modifiez le nom dans l’aperçu puis cliquez sur **Appliquer aux feuilles**. **Relisez toute la ligne avant de confirmer.** Les champs vides effacent les anciennes valeurs. [Choisir les champs à modifier en série (russe)](../commands.md#как-обновить-несколько-штампов)

## Langue de l’interface

Depuis CadStudio 1.6, vous avez le choix entre 11 langues au premier démarrage. Pour en changer, utilisez le sélecteur à côté du champ de recherche de la palette. Le titre natif de la palette s’actualise au redémarrage d’AutoCAD.

Le bouton en forme de globe permet de changer de langue en cours de travail. Le choix est enregistré sur ce poste pour votre compte Windows et fonctionne hors ligne. Recherchez le nom traduit, le nom russe ou le code de commande AutoCAD. Les cartouches, les noms de calques et les noms de blocs du DWG restent intacts.

Le programme d’installation propose le russe, l’anglais, l’allemand, l’espagnol, le français, le portugais du Brésil et l’arabe. Le ruban AutoCAD (CUIX) et les invites AutoLISP restent en russe. Certains messages peuvent apparaître en anglais ou en russe.

## Norme et langue du plan

Dans **Cadres** ou **Cartouches**, choisissez séparément la **Norme de dessin** et la **Langue du plan**. Vous pouvez par exemple associer un format américain (ANSI A-E) à des libellés en français. Les libellés prédéfinis tels que « Conçu par » et « Vérifié par » s’affichent dans la langue choisie dans l’aperçu et dans le DWG. Les noms et les textes saisis restent inchangés.

Pour un nouveau brouillon vierge, le modèle par défaut dépend de la langue de l’interface. Le russe sélectionne SPDS, le chinois un modèle inspiré de GB/T et les autres langues le modèle international ISO. Le Brésil et les États-Unis ont leurs propres réglages de papier. Plusieurs pays partagent le modèle ISO. Vérifiez que le modèle répond aux exigences du projet. [Normes et sources (en russe)](../drawing-standards.md)

À partir d’AutoCAD 2021, la traduction des en-têtes des tableaux AutoLISP intégrés nécessite le mode Unicode (`LISPSYS` réglé sur `1` ou `2`).

## Compatibilité

Un même programme d’installation couvre l’édition complète d’AutoCAD sous Windows 10 et 11 x64. Vérifiez d’abord que votre version d’AutoCAD fonctionne sur votre système.

| AutoCAD | Ouvrir CadStudio |
| --- | --- |
| 2015-2027 | Une bibliothèque est installée pour chaque version. Ouvrez un DWG et sélectionnez l’onglet **Чертежи** du ruban. |
| 2012-2014 | AutoLISP ouvre l’éditeur au-dessus du dessin. Si l’onglet manque, chargez `Start.lsp` manuellement. |
| 2010-2011 | Chargez `Start.lsp` manuellement pour activer la palette et le ruban. |
| 2007-2009 | Le chargement manuel donne accès à la palette et aux commandes. Ces versions n’ont pas d’onglet **Чертежи**. |

Pour AutoCAD 2027, nous avons testé la connexion et les commandes dans Core Console. Pour 2007-2026, nous avons vérifié la sélection des fichiers et les composants sans lancer AutoCAD. L’installation complète et l’ouverture des fenêtres dans AutoCAD restent à valider. [Résultats par version (russe)](../build.md#проверки)

AutoCAD 2007-2024 nécessite .NET Framework 4.8. Pour les textes russes dans AutoCAD 2007-2020, la page de codes système doit être Windows-1251.

AutoCAD LT, macOS, les navigateurs, Windows 32 bits et les versions d’AutoCAD antérieures à 2007 ne sont pas pris en charge. [Interfaces Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Installation

1. Enregistrez vos dessins, fermez AutoCAD et téléchargez [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). Le fichier ne porte pas de signature numérique. Comparez sa somme de contrôle à la valeur [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publiée avant de l’exécuter.
2. Lancez l’EXE et cliquez sur Installer. Vous devez disposer des droits d’administrateur et de [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python est fourni. CadStudio ne requiert ni compte ni abonnement.
3. Lancez une seule instance d’AutoCAD et ouvrez une copie du DWG. Si la palette est fermée, saisissez `CADSTUDIOPALETTE`.

### Chargement manuel

Saisissez `APPLOAD`, collez ce chemin dans la boîte de dialogue et cliquez sur Charger.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Le dossier est aussi accessible via CadStudio dans le menu Démarrer de Windows. Le chargeur est prévu pour 2007-2020. Si une commande est inconnue dans un autre DWG, répétez le chargement pour ce dessin. Conservez les réglages de sécurité globaux.

## Créer une première feuille

<img src="../images/fr/palette.png" align="right" width="270" alt="Palette de recherche des commandes">

Dans **Mise en page**, ouvrez **Cadres**. Choisissez le format et l’orientation du papier. Pour insérer le cadre seul, laissez **Insérer le cartouche avec le cadre** décoché.

Cochez cette option pour renseigner le nom du projet, la phase et le numéro de feuille. À la feuille suivante, activez la reprise des données et la numérotation automatique. Il ne reste que le titre à modifier.

Dans **Cartouches**, cliquez sur une cellule de l’aperçu. Modifiez les fonctions, déplacez les lignes et enregistrez des groupes de signataires.

Recherchez une partie du nom de la commande, par exemple **Numérotation**. Si AutoCAD attend un point ou une sélection d’objets, terminez l’opération ou cliquez sur **Annuler la commande**.

<br clear="right">

[Préparer une feuille (russe)](../commands.md#лист-с-рамкой) · [Éditeur de cartouche (russe)](../commands.md#редактор-штампа)

| Cadres | Liste des feuilles |
| --- | --- |
| ![Format, orientation et marges du papier](../images/fr/frame.png) | ![Vérification des noms et des numéros de feuille](../images/fr/book.png) |

## Ventilation et surfaces

Vérifiez une cote connue. Une unité du modèle doit correspondre à un millimètre. Dans **Surface de pièce**, sélectionnez le contour intérieur, les axes des murs ou les deux contours. Comparez la surface nette à la surface mesurée à l’axe des murs, puis placez l’étiquette sur le plan.

Vous pouvez lancer le relevé depuis **Ventilation des logements**. Saisissez les données des logements, enregistrez le tableau en CSV et transmettez le débit à **Dimensionnement de gaine**.

Tracez l’axe de la gaine avec une polyligne ouverte ou des segments. Sélectionnez-le, ouvrez **Tracé sur axe** et cliquez sur **Lire les axes**. Vérifiez la section, réglez les sorties puis cliquez sur **Tracer**.

### Des grilles différentes sur un même tracé

Choisissez le style **Détaillé**, ouvrez **Sorties** et cliquez sur un numéro dans l’aperçu. Pour chaque sortie, choisissez l’un des cinq symboles ou un bloc du DWG actif. Réglez sa rotation et son échelle. Les numéros restent dans l’aperçu.

| Éléments | Sorties |
| --- | --- |
| ![Cinq symboles de ventilation](../images/fr/nodes.png) | ![Bloc du dessin associé à la troisième sortie](../images/fr/outlets.png) |

Pour un bloc stocké dans un fichier distinct, ouvrez **Éléments** et choisissez **Fichier DWG**. [Exemple avec trois blocs (russe)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### Contrôler un tracé

Ouvrez **Contrôle des tracés**. Pour les gaines CadStudio, choisissez **Réseau existant** et cliquez sur **Vérifier**. Pour les tuyaux, sélectionnez les axes dans l’espace objet et choisissez **Axes choisis**. Placez l’aller et le retour sur des calques distincts.

La liste indique les écarts, les superpositions et les raccordements à des altitudes différentes. Spécifiez le calque des murs pour vérifier les traversées en plan. Sélectionnez une ligne puis cliquez sur **Sur le plan** pour zoomer. **Vue précédente** rétablit la vue d’origine.

![Écart de 12 mm dans les résultats](../images/fr/check.png)

Le contrôle préserve la géométrie. Vérifiez les altitudes et les réservations dans les murs. Relancez le contrôle après toute modification. [Limites du contrôle (russe)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### Relevés et dimensionnement

| Surface de pièce | Ventilation des logements | Tracé sur axe |
| --- | --- | --- |
| ![Deux contours d’une pièce](../images/fr/area.png) | ![Tableau des débits par logement](../images/fr/air.png) | ![Paramètres du tracé](../images/fr/route.png) |

Le débit et la vitesse permettent de préestimer la section. Vérifiez séparément les pertes de charge, le bruit et les exigences du projet. L’axonométrie automatique de la ventilation est désactivée.

[Créer une gaine à partir d’une polyligne (russe)](../commands.md#от-полилинии-до-воздуховода) · [Guide de ventilation (russe)](../../sheet-studio/Вентиляция.md)

## Aperçu des outils

Le ruban comporte 73 entrées, dont le bouton de la palette. La recherche dans la palette donne accès à sept autres outils de ventilation et de mesure. [Guide des commandes](./commands-fr.md)

- **Annotation et mise en page**. Copier avec numérotation, coter, aligner du texte et créer des cadres, cartouches, tableaux et listes.
- **Édition et utilitaires**. Modifier des polylignes, remplacer des blocs, transformer des sélections et gérer les calques, les présentations et l’ordre de tracé.
- **Calculs, produits et dessins**. Additionner les longueurs et les surfaces, calculer les armatures et les treillis, gérer les repères et les nomenclatures, ajouter des axes, niveaux, lignes de repère et fenêtres, puis imprimer en PDF.

[Catalogue personnel (russe)](../../sheet-studio/catalog/README.md)

## Mise à jour et désinstallation

### Centre de mise à jour

La version 1.8.1 adapte les outils à la taille de la fenêtre et ajoute une coupe cotée de la gaine. Pour les nouvelles annotations, le logiciel choisit une police installée sous Windows selon le profil du dessin et l’écriture. Les polices sont fournies séparément.

**CadStudio 1.8.1** nécessite le programme d’installation complet. Dans la version 1.7.0, ouvrez le Centre de mise à jour depuis la zone de notification de Windows. Pour les versions antérieures, téléchargez le programme complet via le lien en haut de page. L’icône apparaît dans la zone de notification au lancement de l’éditeur dans AutoCAD. Elle reste accessible après la fermeture d’AutoCAD. Vous pouvez aussi passer par **Démarrer > CadStudio > CadStudio Centre de mise à jour**.

1. CadStudio interroge GitHub une fois par jour sans transmettre de données de vos dessins. Vous pouvez désactiver **Vérifier chaque jour** et cliquer à tout moment sur **Vérifier les mises à jour**.
2. Choisissez **Feuilles et cartouches**, **Ventilation**, **Surfaces des pièces** ou **Langues**. Cliquez sur **Télécharger** pour enregistrer le programme d’installation du composant choisi et l’utiliser hors ligne. Si un composant commun change, utilisez la version complète.
3. Enregistrez vos dessins, fermez AutoCAD et cliquez sur **Installer**. Accordez les droits d’administrateur demandés par Windows et confirmez l’installation.

CadStudio vérifie la signature RSA du manifeste et la somme de contrôle SHA-256 de chaque paquet. Les fichiers EXE ne portent pas de signature Authenticode.

### Anciennes versions, paramètres et désinstallation

Si vous utilisez `1.1.2`, le programme peut proposer de déplacer l’ancien dossier dans une sauvegarde. Confirmez pour continuer. Si deux copies sont détectées, déplacez la copie superflue hors de `ApplicationPlugins`.

Les paramètres et les brouillons sont dans `%LOCALAPPDATA%\SheetStudio`. L’éditeur utilise le port local 8766. Si une autre instance l’occupe, enregistrez votre travail dans celle-ci et fermez-la.

Fermez AutoCAD et désinstallez CadStudio depuis les applications installées de Windows. Si vous avez chargé le ruban manuellement, déchargez-le avec `CUIUNLOAD`.

## Aide

[Compiler les sources (russe)](../build.md) · [Signaler un problème](https://github.com/bit-mp3/CadStudio/issues/new)

Précisez la version d’AutoCAD, le numéro de mise à jour et l’étape à laquelle survient le problème. Retirez les dessins de production et les données personnelles des exemples.
