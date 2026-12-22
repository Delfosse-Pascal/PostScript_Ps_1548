# Pentafil — 1 548 partitions PostScript retissées en fils d'or

Site statique en français, entièrement hors ligne. Il présente les 1 548 fichiers PostScript du dossier `PostScript_Ps_1548` :
**789 partitions** (la plupart en deux formats, A4 et Letter), 6 639 pages, 41 compositeurs, et 13 musiques.

Une partition PostScript est un programme : il dit quel trait poser, où, et dans quel ordre. Le site relit ces gestes et redessine la page
sous vos yeux, comme un métier à tisser.

## Ce que contient ce dépôt, et ce qu'il ne contient pas
Le dépôt garde **seulement les fichiers texte** de la racine et des sous-dossiers directs : pages HTML, styles, scripts, données, générateur.

**Les médias n'y sont pas.** Restent sur le disque, dans le dossier local :
- les originaux `.ps` et le dossier `musique/` ;
- `_site/partitions/` (PDF), `_site/trames/` (tracés du métier), `_site/miniatures/` et `_site/grandes/` (images) ;
- `_site/spectres/`, `_site/cache/` et `_site/tests/` (le banc d'essai), trop profonds pour la règle de publication.

Le site complet s'ouvre donc **depuis le dossier local**. Une copie du dépôt seule affiche les pages et les textes, sans images, sans tissage et sans musique.

## Ouvrir le site
Double-cliquer sur `index.html`. Aucun serveur, aucune installation. Chrome ou Edge récents donnent toutes les fonctions.
Le bouton ♫ ouvre le lecteur dans une petite fenêtre : si rien ne vient, autoriser les fenêtres pop-up pour cette page.

## Les pages
| Page | Contenu |
|---|---|
| `index.html` | le cadre du métier, le grand lampas, la partition du jour, le mur des 789 partitions (filtres, tri, recherche) |
| `pages/le-01.html` … `le-16.html` | les partitions par lés de 50 |
| `pages/metier.html` | le Métier : une partition se retisse, page après page (`metier.html#nom` ouvre une œuvre) |
| `pages/carte.html` | la carte des empreintes : les partitions placées selon leur ressemblance |
| `pages/ecoute.html` | la salle d'écoute des 13 musiques |
| `_site/musique.html` | le lecteur en fenêtre |

## La barre de commandes
⌂ Accueil · Aa Police (9 polices) · ◐ Thèmes · ♫ Musique · ⌘ Console · ⚄ Hasard · ✺ Spectacle

- **Console** : `Ctrl+K` ou `/`. Un titre, un instrument, un compositeur, un numéro, ou une commande (« nuit », « thème inferno », « hasard »…). Les mots se tapent dans n'importe quel ordre, une faute de frappe est tolérée.
- **Au métier** : `Espace` tisse ou suspend, `←` `→` changent de partition, `C` chante l'incipit.
- **Grand lampas** : `←` `→` avancent d'un motif, `↑` `↓` d'un lé, `Entrée` ouvre.

## Thèmes
Palette par défaut : **Royal** (violet `#4a1782`, or `#d4af37`, velours `#0b0710`). Dix palettes et seize graines, chacune de jour et de nuit.
Le générateur calcule tous les contrastes et refuse d'écrire le site si un texte passe sous 4,5:1 (3:1 pour les grands textes et les éléments d'interface).

## Trois modules propres à ce site
1. **Le Métier** : la page se redessine geste après geste, dans l'ordre exact du fichier PostScript.
2. **Le fil chanté** : les notes, lues dans le dessin, sont jouées par des oscillateurs et s'allument sur la page. Hauteurs écrites, sans correction des instruments transpositeurs ; 11 partitions n'ont pas de notes lisibles.
3. **Le grand lampas** : une étoffe de 789 motifs, chacun tracé par la mélodie du début de l'œuvre.

L'univers complet est décrit dans `_site/univers.md`.

## Capacités du navigateur et replis
| Capacité | Repli |
|---|---|
| WebGL2 (fond de velours et fils vibrants) | dégradés animés en CSS |
| View Transitions entre les pages | navigation simple |
| Animations liées au défilement (`animation-timeline`) | lés affichés d'emblée |
| `popover` (curseur au-dessus des fenêtres) | curseur du système |
| `backdrop-filter` avec réfraction | flou, puis fond uni |
| Web Audio (fil chanté) | rien n'est joué, la page reste lisible |

Mouvement réduit, contraste renforcé, couleurs forcées et transparence réduite sont respectés.

## Régénérer
Python 3 avec `numpy`, `Pillow` et `pymupdf` ; `ffmpeg` pour l'analyse des musiques. Depuis le dossier local, qui contient les `.ps` :

```
python _site/partitions.py                    # lit les .ps, écrit PDF, trames et images (long la première fois)
python _site/medias.py sondes
python _site/medias.py analyses
python _site/generer.py                       # écrit les pages, contrôle les contrastes, inscrit le site dans la bibliothèque
python _site/generer.py --sans-inscription    # pages seulement
```
Les originaux ne sont jamais modifiés.

## Tester (dossier local seulement)
Node 22 ou plus et Chrome :

```
node _site/tests/banc.mjs tout                # ou socle, modules, reduit, contraste, optique, perf, a11y, horsligne, retouches, capacites
python _site/tests/verifier_liens.py
```
Résultats et captures dans `_site/tests/captures/`.

## Technologies
HTML, CSS et JavaScript sans bibliothèque ni étape de construction ; WebGL2 ; Web Audio ; générateur en Python avec un interpréteur PostScript écrit pour ce site (`_site/postscript.py`).
