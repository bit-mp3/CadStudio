<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · **Français** · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Plans et réseaux techniques pour AutoCAD et nanoCAD 25 sous Windows x64

### [Télécharger CadStudio pour Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guide des commandes](./commands-fr.md) · [Versions](https://github.com/bit-mp3/CadStudio/releases) · [Guide illustré · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-FR.pdf)

</div>

CadStudio 3.0 réunit ventilation, alimentation en eau, évacuation et chauffage dans un même modèle. Repérez les conflits, transférez les débits d’air vers le calcul du chauffage et exportez une nomenclature commune. nanoCAD 25 dispose désormais de sa propre palette.

> Les captures montrent les sources actualisées et des exemples traduits. Quelques libellés restent en russe dans les installateurs 3.0.0 d’origine. Les textes saisis dans votre DWG sont conservés.

![Modèle technique · Conflits](../images/fr/model.png)

**Projet → Modèle technique → Exemple**

Sous Projet, ouvrez Modèle technique puis Exemple. Passez du plan à l’axonométrie. Masquez un des quatre réseaux pour suivre le passage des conduites dans les deux locaux.

Sélectionnez le troisième conflit. Le dégagement est de 13,98 mm pour un minimum de 50 mm. Les deux premières paires se chevauchent. Pour les canalisations, ajoutez au rayon l’épaisseur de paroi et d’isolant.

## Langue de l’interface

Cliquez sur le globe près de la recherche pour choisir parmi 11 langues. Redémarrez AutoCAD pour actualiser le titre de la palette.

Le choix est enregistré sur ce poste pour votre compte Windows et fonctionne hors ligne. Recherchez le nom traduit, le nom russe ou le code de commande AutoCAD. Les cartouches, les noms de calques et les noms de blocs du DWG restent intacts.

![Langue de l’interface](../images/fr/languages.png)

Le programme d’installation propose le russe, l’anglais, l’allemand, l’espagnol, le français, le portugais du Brésil et l’arabe. Le ruban AutoCAD (CUIX) et les invites AutoLISP restent en russe. Certains messages peuvent apparaître en anglais ou en russe.

## Compatibilité

Un même programme d’installation couvre l’édition complète d’AutoCAD sous Windows 10 et 11 x64. Vérifiez d’abord que votre version d’AutoCAD fonctionne sur votre système.

| CAD | Ouvrir CadStudio |
| --- | --- |
| AutoCAD 2015-2027 | L’installateur choisit la bibliothèque adaptée. Ouvrez un DWG et saisissez `CADSTUDIOPALETTE`. |
| AutoCAD 2012-2014 | AutoLISP ouvre l’éditeur au-dessus du dessin. Si l’onglet manque, chargez `Start.lsp` manuellement. |
| AutoCAD 2010-2011 | Chargez `Start.lsp` manuellement pour activer la palette et le ruban. |
| AutoCAD 2007-2009 | Chargez `Start.lsp` manuellement pour accéder à la palette et aux commandes. Ces versions n’ont pas d’onglet CadStudio. |
| nanoCAD 25 x64 | Ouvrez un DWG dans une seule instance de nanoCAD 25 x64. Lancez **CadStudio nanoCAD** depuis le menu Démarrer de Windows. Sélectionnez les objets et relisez-les après modification. La palette nécessite .NET Framework 4.8. |

AutoCAD 2007-2024 nécessite .NET Framework 4.8. Pour les textes russes dans AutoCAD 2007-2020, la page de codes système doit être Windows-1251.

AutoCAD LT, macOS, les navigateurs, Windows 32 bits et les versions d’AutoCAD antérieures à 2007 ne sont pas pris en charge. [Interfaces Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Installation

Passez directement de 1.8.1 à 3.0.0 avec l’installateur complet. Le noyau commun a changé. Enregistrez votre travail et fermez les applications de CAO et la palette. Pour une installation manuelle, quittez aussi CadStudio dans la zone de notification. Les quatre modules nécessitent un noyau compatible.

1. Enregistrez vos dessins, fermez AutoCAD et téléchargez [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). Le fichier ne porte pas de signature numérique. Comparez sa somme de contrôle à la valeur [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publiée avant de l’exécuter.
2. Lancez l’EXE et cliquez sur Installer. Vous devez disposer des droits d’administrateur et de [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python est fourni. CadStudio ne requiert ni compte ni abonnement.
3. Lancez une seule instance d’AutoCAD et ouvrez une copie du DWG. Si la palette est fermée, saisissez `CADSTUDIOPALETTE`.

### Chargement manuel

Saisissez `APPLOAD`, collez ce chemin dans la boîte de dialogue et cliquez sur Charger.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Le dossier est aussi accessible via CadStudio dans le menu Démarrer de Windows. Le chargeur est prévu pour 2007-2020. Si une commande est inconnue dans un autre DWG, répétez le chargement pour ce dessin. Conservez les réglages de sécurité globaux.

### nanoCAD 25 x64

Les réglages et l’historique sont distincts de ceux d’AutoCAD. Transférez les calculs par JSON et relisez la géométrie pour lier un autre DWG. Préparez axes et blocs dans le dessin. AutoLISP, le ruban AutoCAD, le tracé par points et les bibliothèques de blocs DWG externes sont indisponibles.

![nanoCAD 25 · Alimentation en eau](../images/fr/nano-water.png)

## Nouveautés depuis la version 1.8.1

### 3.0 · Modèle technique

Vérifiez l’affectation des terminaux. Dans Locaux, sélectionnez le séjour et cliquez sur Utiliser le débit. Passer de 45 à 120 m³/h porte la charge totale de 2 173,05 à 3 278,55 W et le nombre d’éléments de 18 à 27. Contrôlez l’air neuf et la récupération de chaleur.

![Utiliser le débit](../images/fr/model-review.png)

Chaque dessin conserve ses dix dernières versions. Une restauration crée une nouvelle version. Insérez le tableau récapitulatif dans le DWG ou exportez un classeur Excel de sept feuilles. Enregistrez une copie indépendante au format JSON.

Le contrôle couvre les tronçons droits et les corps de radiateur. Vérifiez séparément murs, structures, raccords et branchements de chauffage. Affectez manuellement les points situés en limite de local.

### 3.0 · CADBereit

Exportez le modèle exact en `.ap` ou une copie avec plans et axonométries. Vérifiez la position des réductions et les cotes du fil d’eau avant validation. Importez `report.json` dans un nouveau modèle ou actualisez les seuls débits après contrôle de la géométrie et des sections.

![CADBereit · AP](../images/fr/model-cadbereit.png)

Dans S1, le diamètre du tronçon N3-N4 passe de 160 à 180 mm. Le déplacement de la transition à 450 mm du té ne concerne que la copie exportée.

### 2.3 · Déperditions et radiateurs

Délimitez chaque local. Vérifiez parois, fenêtres, températures et coefficients de transmission. Comparez les déperditions par transmission et ventilation à la puissance et au nombre d’éléments des radiateurs.

Vérifiez les dégagements et les pertes de charge des branches en parallèle. Placez les radiateurs dans le DWG et exportez le rapport Excel à six feuilles.

| Déperditions et radiateurs | Murs et fenêtres |
| --- | --- |
| ![Déperditions et radiateurs](../images/fr/heating.png) | ![Murs et fenêtres](../images/fr/heat-wall.png) |

Avant l’import du débit d’air, il faut 11 éléments dans le séjour et 7 dans le bureau. Vérifiez le total de 18 éléments au-dessus du plan.

### 2.2 · Alimentation en eau

Pour V1, T3 et T4, vérifiez l’arrivée, les niveaux, le nombre d’appareils, les débits de calcul, les diamètres intérieurs et les pertes. Relevez le débit et la hauteur manométrique nécessaires.

Comparez le point de fonctionnement à la courbe de pompe. Collez les données depuis Excel ou chargez un CSV ou TSV. Validez les conditions d’usage et la courbe du fabricant.

| Alimentation en eau | Courbe de pompe |
| --- | --- |
| ![Alimentation en eau](../images/fr/water.png) | ![Courbe de pompe](../images/fr/pump-curve.png) |

Pour un débit de 1,872 m³/h, la hauteur requise dans cet exemple est de 14,552 m. La courbe indique 19,58 m. Vérifiez l’écart de 5,028 m.

### 2.2 · Évacuation

Pour K1 et K2, contrôlez pentes, fils d’eau, remplissage, vitesses et dénivelés. Vérifiez les chutes séparément. Placez les blocs de raccordement et tracez les fils d’eau en 3D selon les pentes prévues. Contrôlez l’axonométrie.

| Évacuation | Axonométrie |
| --- | --- |
| ![Évacuation](../images/fr/drain.png) | ![Évacuation · Axonométrie](../images/fr/drain-axon.png) |

Suivez le raccordement de la douche de N9 (+3.194 m) à N1 (+0.000 m). Les flèches indiquent le sens de l’écoulement vers la chute.

### 2.1 · Pertes de charge et quantités

Lisez les axes sélectionnés. Indiquez le raccordement et les débits aux bouches, puis choisissez des conduits ronds ou rectangulaires. Suivez la branche critique et contrôlez vitesses, pertes de charge linéaires et singulières et écarts de pression.

![Axonométrie](../images/fr/axon.png)

Vérifiez l’axonométrie, les longueurs, les surfaces, les coudes et les tés. Exportez la nomenclature vers Excel ou insérez-la dans le dessin.

| Pertes de charge et quantités | Nomenclature |
| --- | --- |
| ![Pertes de charge et quantités](../images/fr/network.png) | ![Nomenclature](../images/fr/network-spec.png) |

Suivez le parcours le plus défavorisé de N1 à N8. Sélectionnez un tronçon pour le repérer sur le schéma et vérifier sa perte de charge.

### 2.0 · Publier les feuilles

Lancez `CADSTUDIOISSUE` pour détecter les numéros manquants, les doublons et les défauts de tracé dans les dessins ouverts. Vérifiez l’aperçu du sommaire lié. Les notes des feuilles sont conservées. `CSTSHEETBOOK` ouvre toujours la fenêtre `PUBLISH` d’AutoCAD.

![Publier les feuilles](../images/fr/release.png)

Exportez les cartouches du DWG actif en XLSX. Modifiez deux cellules, rechargez le classeur et vérifiez chaque ligne avant de valider.

![Vérifier les modifications · Excel](../images/fr/excel-review.png)

Créez un PDF avec signets ou plusieurs PDF dans un ZIP. Après validation du premier jeu, comparez les nouveaux tracés pour ne publier que les feuilles modifiées. Définissez le format et le traceur PDF de chaque feuille. Limite de 100 feuilles et 96 Mo par lot.

### 1.9 · Cartouches

Sélectionnez plusieurs feuilles et cochez uniquement les colonnes à modifier. Pour remplacer un nom, laissez les signatures et dates décochées. Comparez les valeurs avant validation. Les champs vides sont ignorés par défaut et tout effacement exige confirmation.

![Cartouches · Vérifier les modifications](../images/fr/compare-stamps.png)

Marquez une commande d’une étoile pour la retrouver dans toutes les langues. Les brouillons de ventilation des logements sont enregistrés par DWG. Rouvrez le dessin ou transférez le brouillon en JSON. Résolvez les conflits avant de remplacer une révision.

![Ventilation des logements](../images/fr/air-draft.png)

### 3.0.0 · Contrôles

Si AutoCAD est occupé, la palette retente la connexion sans rejouer les modifications. Elle vérifie dessin et présentation à chaque changement d’onglet. Les polices intégrées provoquent moins de faux écarts. La dernière modification est conservée à la fermeture.

La version 3.0.0 a réussi 599 tests automatisés. Les réglages ont été conservés et les 348 fichiers installés correspondent au paquet. Les essais dans AutoCAD 2027 et nanoCAD 25 ont couvert calculs, cartouches, listes, Excel, impression, enregistrement et réouverture. Pour les versions antérieures d’AutoCAD, la sélection des composants a été vérifiée.

> Travaillez sur une copie du DWG. Une unité doit correspondre à un millimètre. Utilisez des réseaux ramifiés sans boucle. Les calculs sont préliminaires. Vérifiez données, matériel et résultats avant publication.

## Norme et langue du plan

Dans **Cadres** ou **Cartouches**, choisissez séparément la **Norme de dessin** et la **Langue du plan**. Vous pouvez par exemple associer un format américain (ANSI A-E) à des libellés en français. Les libellés prédéfinis tels que « Conçu par » et « Vérifié par » s’affichent dans la langue choisie dans l’aperçu et dans le DWG. Les noms et les textes saisis restent inchangés.

Pour un nouveau brouillon vierge, le modèle par défaut dépend de la langue de l’interface. Le russe sélectionne SPDS, le chinois un modèle inspiré de GB/T et les autres langues le modèle international ISO. Le Brésil et les États-Unis ont leurs propres réglages de papier. Plusieurs pays partagent le modèle ISO. Vérifiez que le modèle répond aux exigences du projet.

À partir d’AutoCAD 2021, la traduction des en-têtes des tableaux AutoLISP intégrés nécessite le mode Unicode (`LISPSYS` réglé sur `1` ou `2`).

## Créer une première feuille

<img src="../images/fr/palette.png" align="right" width="270" alt="Palette de recherche des commandes">

Dans **Mise en page**, ouvrez **Cadres**. Choisissez le format et l’orientation du papier. Pour insérer le cadre seul, laissez **Insérer le cartouche avec le cadre** décoché.

Cochez cette option pour renseigner le nom du projet, la phase et le numéro de feuille. À la feuille suivante, activez la reprise des données et la numérotation automatique. Il ne reste que le titre à modifier.

Dans **Cartouches**, cliquez sur une cellule de l’aperçu. Modifiez les fonctions, déplacez les lignes et enregistrez des groupes de signataires.

Recherchez une partie du nom de la commande, par exemple **Numérotation**. Si AutoCAD attend un point ou une sélection d’objets, terminez l’opération ou cliquez sur **Annuler la commande**.

<br clear="right">

![Éditeur de cartouche avec cellule sélectionnée et liste des signataires](../images/fr/stamp.png)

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

Pour un bloc stocké dans un fichier distinct, ouvrez **Éléments** et choisissez **Fichier DWG**.

### Contrôler un tracé

Ouvrez **Contrôle des tracés**. Pour les gaines CadStudio, choisissez **Réseau existant** et cliquez sur **Vérifier**. Pour les tuyaux, sélectionnez les axes dans l’espace objet et choisissez **Axes choisis**. Placez l’aller et le retour sur des calques distincts.

La liste indique les écarts, les superpositions et les raccordements à des altitudes différentes. Spécifiez le calque des murs pour vérifier les traversées en plan. Sélectionnez une ligne puis cliquez sur **Sur le plan** pour zoomer. **Vue précédente** rétablit la vue d’origine.

![Écart de 12 mm dans les résultats](../images/fr/check.png)

Le contrôle préserve la géométrie. Vérifiez les altitudes et les réservations dans les murs. Relancez le contrôle après toute modification.

### Relevés et dimensionnement

| Surface de pièce | Ventilation des logements | Tracé sur axe |
| --- | --- | --- |
| ![Deux contours d’une pièce](../images/fr/area.png) | ![Tableau des débits par logement](../images/fr/air.png) | ![Paramètres du tracé](../images/fr/route.png) |

Le débit et la vitesse permettent de préestimer la section.

![Dimensionnement de gaine](../images/fr/section.png)

## Aperçu des outils

[Guide des commandes](./commands-fr.md) · Recherchez le nom traduit, le nom russe ou le code. Le ruban AutoCAD affiche les noms russes. Certaines commandes demandent une saisie en ligne de commande.

- **Annotation et mise en page**. Copier avec numérotation, coter, aligner du texte et créer des cadres, cartouches, tableaux et listes.
- **Édition et utilitaires**. Modifier des polylignes, remplacer des blocs, transformer des sélections et gérer les calques, les présentations et l’ordre de tracé.
- **Calculs, produits et dessins**. Additionner les longueurs et les surfaces, calculer les armatures et les treillis, gérer les repères et les nomenclatures, ajouter des axes, niveaux, lignes de repère et fenêtres, puis imprimer en PDF.

## Mise à jour et désinstallation

### Centre de mise à jour

![CadStudio 1.8.1 → 3.0.0](../images/fr/updates.png)

1. CadStudio interroge GitHub une fois par jour sans transmettre de données de vos dessins. Vous pouvez désactiver **Vérifier chaque jour** et cliquer à tout moment sur **Vérifier les mises à jour**.
2. Choisissez **Feuilles et cartouches**, **Ventilation**, **Surfaces des pièces** ou **Langues**. Cliquez sur **Télécharger** pour enregistrer le programme d’installation du composant choisi et l’utiliser hors ligne. Si un composant commun change, utilisez la version complète.
3. Enregistrez vos dessins, fermez AutoCAD, nanoCAD et la palette et cliquez sur **Installer**. Accordez les droits d’administrateur demandés par Windows et confirmez l’installation.

CadStudio vérifie la signature RSA du manifeste et la somme de contrôle SHA-256 de chaque paquet. Les fichiers EXE ne portent pas de signature Authenticode.

### Anciennes versions, paramètres et désinstallation

Si vous utilisez `1.1.2`, le programme peut proposer de déplacer l’ancien dossier dans une sauvegarde. Confirmez pour continuer. Si deux copies sont détectées, déplacez la copie superflue hors de `ApplicationPlugins`.

Les paramètres et les brouillons sont séparés. AutoCAD utilise `%LOCALAPPDATA%\SheetStudio` et le port local 8766. nanoCAD utilise `%LOCALAPPDATA%\SheetStudio\nanoCAD` et le port 8767. Si le port est occupé, enregistrez votre travail dans l’autre instance et fermez-la.

Si vous avez chargé le ruban AutoCAD manuellement, déchargez-le avec `CUIUNLOAD`. Enregistrez les dessins, fermez AutoCAD, nanoCAD et la palette. Quittez CadStudio depuis la zone de notification, puis désinstallez-le dans les paramètres de Windows.

## Aide

[Signaler un problème](https://github.com/bit-mp3/CadStudio/issues/new)

Précisez la version d’AutoCAD ou de nanoCAD, le numéro de mise à jour et l’étape à laquelle survient le problème. Retirez les dessins de production et les données personnelles des exemples.
