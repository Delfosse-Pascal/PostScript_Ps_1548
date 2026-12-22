# Pentafil — l'univers du site

**An 2076.** Une manufacture royale tisse la musique. Chaque programme PostScript est une carte perforée : le métier la lit et pose,
dans l'ordre exact du fichier, les cinq fils d'or d'une portée, les notes, les liaisons et les mots, sur un velours violet.

- **Collection** : 1 548 fichiers `.ps` (23 dossiers) = 789 partitions, 6 639 pages, 1 772 260 notes lues dans le dessin, 41 compositeurs. 13 musiques.
- **Palette** : Royal — violet `#4a1782`, or `#d4af37`, velours `#0b0710`. Nuit par défaut, jour sur papier lilas.
- **Vocabulaire** : les *lés* (bandes de 50 partitions), le *lampas* (l'étoffe entière), le *fil* (la famille d'instruments), la *navette* (le curseur), l'*ourdissage* (l'allumage).
- **Formes** : bobine à huit pans, cadre d'or, portée de cinq filets. Aucune forme reprise d'un site précédent (verre, lune, cryotube…).

## Le curseur « navette »
| Champ | Choix |
|---|---|
| Forme | navette de tisserand (fuseau) qui tourne dans le sens du geste, bobine au cœur |
| Centre | point ivoire de 4 px dans un anneau d'or, posé exactement sur le point visé |
| Couleur | or, puis le fil de la famille de la partition survolée (éclairci la nuit, assombri le jour) |
| Traînée | un seul fil continu de 28 nœuds (corde de Verlet) qui pend, se tend et vibre avec le son |
| Survol | cinq fils de portée se tendent sous la carte + étiquette « ≣ Tisser · titre · partie · pages · armure » |
| Clic | coup de peigne : neuf dents s'abattent, 8 à 14 brins coupés, les cinq fils du fond sont pincés |

Il s'efface devant le curseur du système : tactile, couleurs forcées, module coupé. Mouvement réduit : ni fil ni inertie.

## Le shader « Pentafil » (`lumiere.js`)
Velours à trame fine, cinq fils tendus d'un bord à l'autre qui vibrent sur les seize bandes du son en cours, poussière d'or, flamme basse aux
couleurs du thème, pincement au clic. Repli sans WebGL2 : aurore CSS.

## Trois modules signature
1. **Le Métier** (`Toile` et `Metier` dans `effets.js`, `pages/metier.html` et fenêtre). La page se redessine geste après geste depuis la *trame*
   extraite du PostScript par notre propre interpréteur (`postscript.py`) : glyphes, segments, tracés, images. Réglette, vitesse, pages, reprise.
   Capacité d'avance : le site **rejoue un programme**, il ne montre pas une image.
2. **Le fil chanté** (`incipit` dans `effets.js`). Les notes ont été **lues dans le dessin** (tête de note, clef, armure, altérations, durées), puis
   jouées par des oscillateurs. Chaque note s'allume sur la page à sa place et fait vibrer en direct les cinq fils du fond. Hauteurs écrites :
   la transposition des instruments (clarinette, cor…) n'est pas corrigée. 11 partitions sans notes lisibles : le bouton le dit.
3. **Le grand lampas** (`lampas` dans `effets.js`). Une seule étoffe : 16 lés, 789 motifs ; chaque motif est la vraie ligne mélodique du début de
   l'œuvre et son reflet, dans le fil de sa famille. Un seul arrêt de tabulation, flèches ±1 et ±50 ; les lés se déroulent au défilement.

## D'où viennent les données
`partitions.py` lit les `.ps` (jamais modifiés) → `partitions/*.pdf`, `trames/*.js`, `miniatures/`, `grandes/`, `cache/` ; `oeuvres.py` donne titres,
parties et compositeurs ; `medias.py` analyse les musiques ; `generer.py` écrit les pages et bloque si un contraste échoue.
