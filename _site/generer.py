# -*- coding: utf-8 -*-
"""Pentafil — générateur du site des 789 partitions PostScript (1 548 fichiers .ps, A4 et Letter). Prompt v8, palette Royal.

Relance (depuis n'importe où) :  python _site\\generer.py            (tout, inscription comprise)
                                  python _site\\generer.py --sans-inscription
Lit   : les caches de partitions.py (cache/oeuvres/*.json, trames/, partitions/, miniatures/, grandes/), oeuvres.py (titres, compositeurs,
        familles) et medias.py (musique/*.mp3). Aucun fichier .ps ni .mp3 n'est jamais modifié.
Écrit : index.html, pages/*.html (16 lés de 50 œuvres + métier + carte + écoute), _site/ambiances.js, donnees.js, incipits.js,
        spectres/p*.js, musique.html, puis contrôle le contraste (échec = code de sortie 1) et inscrit le site.
"""
import base64
import bisect
import colorsys
import datetime
import html
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from urllib.parse import quote

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SITE = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(SITE)
BUREAU = os.path.normpath(os.path.join(RACINE, ".."))
BIBLIO = os.path.join(BUREAU, "11111111", "_Bibliotheque_Sites")
PAGES = os.path.join(RACINE, "pages")
ID = os.path.basename(RACINE)
AUJOURDHUI = datetime.date.today().isoformat()
PALETTE = "royal"      # réponse de l'utilisateur (prompt §6.0)
PAR_LE = 50            # plus de 300 éléments : galeries paginées par 50, visionneuse et console (prompt §3)
# Les 10 palettes du prompt (§6.0) : slug, nom, couleurs dominantes (départ, ajustées par ajuster()), fond nuit.
PALETTES = [
    ("inferno", "Inferno", ["#e3261c", "#ff7a1a", "#ffd23f"], "#1a0604"),
    ("volcan", "Volcan", ["#c8141e", "#ff6a13", "#0e0a09"], "#0e0a09"),
    ("neon", "Néon futuriste", ["#8b2cf5", "#ff1fc4", "#ff7ad1"], "#12061f"),
    ("ocean", "Océan", ["#19d3c5", "#00b4f0", "#0b3a7a"], "#03121c"),
    ("nature", "Nature", ["#12b886", "#1f5c3a", "#d9a930"], "#07130c"),
    ("royal", "Royal", ["#4a1782", "#d4af37", "#0b0710"], "#0b0710"),
    ("glacial", "Glacial", ["#f4f9ff", "#b9c3cf", "#7cc6ee"], "#0a141c"),
    ("sunset", "Sunset", ["#ff7b1c", "#ff5e62", "#ff8fb8", "#7a3fa3"], "#1a0a14"),
    ("elegance", "Élégance", ["#c8783a", "#2f3137", "#0c0c0e"], "#0c0c0e"),
    ("galaxie", "Galaxie", ["#2e1d7a", "#7c3aed", "#ff5fd2"], "#07051a"),
]
# Les partitions sont en noir sur blanc : graines de secours de l'annexe A (16 des 28).
GRAINES = [("minuit-dore", "Minuit doré", "#e8c060", "#d8b050"), ("lavande", "Lavande de Provence", "#6b3fa0", "#3e5a80"), ("plasma", "Plasma", "#7b2cff", "#ff2bd6"),
           ("barbe-a-papa", "Barbe à papa", "#9a1e66", "#5a3cb0"), ("vin-de-bourgogne", "Vin de Bourgogne", "#ff8fb0", "#e8c06a"), ("cerise", "Cerise", "#a3132c", "#6a2050"),
           ("reacteur", "Réacteur", "#ff5a1f", "#ffd23f"), ("braise", "Braise", "#ff8a5c", "#ffc24a"), ("coucher-de-soleil", "Coucher de soleil", "#a63a17", "#8a3060"),
           ("cire-ivoire", "Cire ivoire", "#8a3a16", "#3f5e47"), ("cire-brulee", "Cire brûlée", "#eba46c", "#9cc7a4"), ("chocolat-chaud", "Chocolat chaud", "#e8a86a", "#b8d898"),
           ("sable-du-desert", "Sable du désert", "#6e4b0c", "#5a4a20"), ("foret-profonde", "Forêt profonde", "#a8d98a", "#e2c27a"), ("menthe-glacee", "Menthe glacée", "#11654d", "#2a5e70"),
           ("aurore-boreale", "Aurore boréale", "#6ee8b0", "#c09aff")]
NUIT, IVOIRE, OR = "#0b0710", "#fff6dc", "#d4af37"   # couleurs fixes de l'univers : velours de nuit, soie ivoire, fil d'or

sys.path.insert(0, SITE)
import medias  # noqa: E402  (mesures audio et cache)
import oeuvres  # noqa: E402  (titres, compositeurs, familles)

MODULES = {
    "galaxie": True, "curseur": True, "dock": True, "roue": True, "inondation": True, "lumiere": True, "aurore": True,
    "revelations": True, "camera": True, "decodage": True, "barre": True, "console": True, "allumage": True, "veille": True,
    "mur": True, "carte": True, "spectacle": True, "spectre": True, "onde": True, "ruban": True, "du_jour": True,
    "visionneuse": True, "garde_fou": True, "metier": True, "incipit": True, "lampas": True,
    "narration": False, "png": False, "calendrier": False, "eclipse": False, "sillage": False, "suite": False,
    "forge": False, "croquis": False, "sextuors": False, "carotte": False, "eclate": False, "rosace": False, "verrier": False,
    "eventail": False, "maillage": False, "atelier": False, "laboratoire": False, "synesthesie": False, "pupitre": False,
    "capteurs": False, "ia_locale": False, "sons": False, "hud": False, "verre": False, "inclinaison": False,
}
# Un fil par famille d'instruments (même ordre que oeuvres.FAMILLES) ; aucun bleu.
FILS = ["#d4af37", "#e08a3c", "#2fae7a", "#d0354f", "#9b5de0", "#f08cb4", "#b9c94a", "#c9a68a", "#e9dcc0"]
NOMS_FILS = ["or", "ambre", "émeraude", "grenat", "améthyste", "rose", "tilleul", "chanvre", "ivoire"]
FAMILLES = oeuvres.FAMILLES
assert len(FILS) == len(FAMILLES) == len(NOMS_FILS)


# ------------------------------------------------------------------------------------------------ couleurs
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexa(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def lin(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def lum(c):
    r, g, b = (lin(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def oklab(c):
    r, g, b = (lin(x) for x in c)
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (x ** (1 / 3) for x in (l_, m_, s_))
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def chroma(c):
    _, a, b = oklab(c)
    return math.hypot(a, b)


def oklch_rgb(L, C, h):
    """OKLCH → sRGB 0–255, chroma réduite jusqu'à entrer dans la gamme."""
    for _ in range(40):
        a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
        l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
               -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
               -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
        if all(-1e-4 <= v <= 1.0001 for v in rgb):
            return tuple(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) for v in (max(0, min(1, x)) for x in rgb))
        C *= 0.9
    return (L * 255,) * 3


def dist(a, b):
    return math.dist(oklab(a), oklab(b))


def hls(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return hx(hexa((r * 255, g * 255, b * 255)))


def vers_hls(c):
    return colorsys.rgb_to_hls(*(x / 255 for x in c))


assert abs(ratio((255, 255, 255), (0, 0, 0)) - 21) < 1e-6 and hexa(hx("#13547a")) == "#13547a"

def nombre(x, d=1):
    s = f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")
    return s[:-2] if d == 1 and s.endswith(",0") else s


def duree_fr(s):
    if s < 60:
        return f"{nombre(s, 1 if s < 10 else 0)} s"
    if s < 3600:
        return f"{int(s // 60)} min {int(round(s % 60)):02d} s"
    return f"{int(s // 3600)} h {int(s % 3600 // 60):02d} min"


def mmss(s):
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


assert duree_fr(4.24) == "4,2 s" and duree_fr(131) == "2 min 11 s" and nombre(1771, 0) == "1\u202f771" and mmss(4596) == "1:16:36"



# ------------------------------------------------------------------------------------------------ œuvres
# Tempo écrit en tête de partition → noires à la minute (usage courant ; 96 si rien n'est écrit).
TEMPI = [("prestissimo", 188), ("presto", 168), ("vivacissimo", 168), ("vivace", 152), ("allegretto", 112), ("allegro", 132), ("moderato", 104), ("andantino", 88), ("andante", 78),
         ("adagietto", 66), ("adagio", 58), ("larghetto", 60), ("largo", 48), ("lento", 52), ("grave", 46), ("sostenuto", 66), ("maestoso", 88), ("menuet", 116), ("march", 116),
         ("allemande", 80), ("courante", 120), ("sarabande", 60), ("gigue", 126), ("bourr", 144), ("gavott", 126), ("polonaise", 100), ("ave maria", 60), ("berceuse", 66), ("wiegenlied", 66)]


def tempo(o):
    texte = oeuvres.plat(" ".join(t[3] for t in o["entete"]) + " " + o["titre"] + " " + o["id"]).lower()
    trouves = [(texte.find(m), v) for m, v in TEMPI if m in texte]
    return min(trouves)[1] if trouves else 96


assert tempo({"entete": [[0, 0, 9, "Allegretto Grazioso"]], "titre": "", "id": ""}) == 112


def registre(o):
    return (o["bas"] + o["haut"]) / 2 if o["notes"] else 64


def teinter(o):
    """Trois couleurs tirées des mesures : fil de la famille, même fil selon le registre (grave sombre, aigu clair), tonalité sur le cercle des quintes (rose → or → vert, jamais bleu)."""
    c1 = hx(FILS[o["famille"]])
    _, a, b = oklab(c1)
    t = max(0.0, min(1.0, (registre(o) - 42) / 40))
    o["c1"], o["c2"] = FILS[o["famille"]], hexa(oklch_rgb(0.5 + 0.34 * t, math.hypot(a, b) * 0.95, math.degrees(math.atan2(b, a))))
    o["c3"] = hexa(oklch_rgb(0.74, 0.12, (300 + (o["armure"] + 7) / 14 * 210) % 360))


def lire_oeuvres():
    T = oeuvres.toutes()
    assert T, "cache absent : lancer python _site/partitions.py"
    comp = {}
    for k, o in enumerate(T):
        for f in (o["fichiers"] or {}).values():
            assert os.path.isfile(os.path.join(RACINE, f)), f
        o.update(k=k, num=k + 1, le=k // PAR_LE, comp=comp.setdefault(o["compositeur"], len(comp)))
        o["armure"] = o["armure"] or 0
        o["fr"] = o["fr"].replace("« ", "«\xa0").replace(" »", "\xa0»").replace("n° ", "n°\xa0") + (f", mvt\xa0{o['mvt']}" if o["mvt"] else "")
        teinter(o)
    return T, list(comp)


def contour(o, n=24):
    """Le début de la mélodie en n points, de 0 (note la plus grave) à 35 (la plus aiguë), écrits en base 36."""
    m = o["melodie"]
    if len(m) < 4:
        return ""
    v = np.interp(np.linspace(0, len(m) - 1, n), range(len(m)), m)
    b, h = min(m), max(m)
    return "".join("0123456789abcdefghijklmnopqrstuvwxyz"[int(round((x - b) / ((h - b) or 1) * 35))] for x in v)


def carte(T):
    """ACP de l'empreinte de chaque partition → 2 axes ; 3 cousins = plus proches voisins d'un autre titre, sur 12 axes.
    Empreinte : douze classes de hauteurs, contour mélodique, registre, ambitus, armure, mesure, densité, longueur, famille."""
    X = []
    for o in T:
        h = np.sqrt(np.array(o["hauteurs"], float) / (sum(o["hauteurs"]) or 1))
        m = np.array(o["melodie"] if len(o["melodie"]) > 3 else [64] * 4, float)
        v = np.interp(np.linspace(0, len(m) - 1, 16), range(len(m)), m)
        n, d = o["mesure"] or (4, 4)
        fam = np.eye(len(FILS))[o["famille"]] * 0.55
        X.append(list(h * 1.5) + list((v - v.mean()) / 24) + [registre(o) / 9, (o["haut"] - o["bas"]) / 24 if o["notes"] else 0, o["armure"] / 3, float(n % 3 == 0) * 0.6, float(d == 8) * 0.4,
                 math.log1p(o["notes"] / o["pages"]) / 2, math.log(o["pages"]) / 2, float(np.abs(np.diff(m)).mean()) / 6] + list(fam))
    X = np.array(X)
    X -= X.mean(0)
    U, sv, Vt = np.linalg.svd(X, full_matrices=False)
    P = X @ Vt[:12].T
    rang = P[:, :2].argsort(0).argsort(0) / (len(P) - 1) * 2 - 1   # le rang étale les foules, l'écart réel garde les distances
    xy = 0.6 * rang + 0.4 * np.tanh(P[:, :2] / P[:, :2].std(0) / 1.6)
    var = sv ** 2 / (sv ** 2).sum()
    traits = {("grave", "aigu"): [registre(o) for o in T], ("bémols", "dièses"): [o["armure"] for o in T], ("court", "long"): [math.log(o["pages"]) for o in T],
              ("clairsemé", "dense"): [math.log1p(o["notes"] / o["pages"]) for o in T], ("ambitus étroit", "ambitus large"): [o["haut"] - o["bas"] if o["notes"] else 0 for o in T]}
    carte.axes = []
    for ax in (0, 1):
        r = {k: float(np.corrcoef(xy[:, ax], v)[0, 1]) for k, v in traits.items() if k not in carte.axes and k[::-1] not in carte.axes}
        k = max(r, key=lambda k: abs(r[k]))
        carte.axes.append(k if r[k] > 0 else k[::-1])
    n2 = (P ** 2).sum(1)
    D = n2[:, None] + n2[None, :] - 2 * P @ P.T
    for k, o in enumerate(T):
        o["cousins"], vus = [], {(o["titre"], o["comp"])}
        for j in np.argsort(D[k]):
            cle = (T[j]["titre"], T[j]["comp"])
            if cle not in vus:
                vus.add(cle)
                o["cousins"].append(int(j))
                if len(o["cousins"]) == 3:
                    break
        # A4 d'un côté, Letter de l'autre : deux gravures de la même partie tombent au même point ; léger écart pour les séparer
        o["x"], o["y"] = int(round((xy[k, 0] + 1) * 500 + (k * 7919 % 13 - 6) * 1.2)), int(round((xy[k, 1] + 1) * 500 + (k * 104729 % 13 - 6) * 1.2))
    return float(var[0] + var[1])


# ------------------------------------------------------------------------------------------------ musiques
RE_GUID = re.compile(r"^[0-9A-Fa-f+\-]{24,}$")


def lire_sons(T):
    sondes, analyses = medias.lire_json("sondes.json", {}), medias.lire_json("analyses.json", {})
    assert sondes and len(analyses) == len(sondes), "cache incomplet : lancer python _site/medias.py sondes puis analyses"
    sons = []
    for rel in sorted(sondes, key=lambda r: -sondes[r]["duree"]):   # du plus long au plus court
        s, a = sondes[rel], analyses[rel]
        e = a["empreinte"]
        b = np.array(e["bandes"])
        t = s["tags"]
        titre = "".join(ch for ch in (t.get("title") or "") if ord(ch) < 0x1F000).strip()
        nom = nom_musique(rel)
        if RE_GUID.match(titre) or (titre and titre.lower() == nom.lower()):
            titre = ""
        sons.append({"id": f"m{len(sons) + 1}", "cache": s["id"], "rel": rel, "nom": nom, "artiste": re.sub(r"\s*-\s*Topic$", "", t.get("artist") or "").strip() or None, "titre": titre or None,
                     "duree": e["duree"] or s["duree"], "poids": s["poids"], "bandes": b, "reg": float((b * np.arange(16)).sum() / (b.sum() or 1)), "pic": int(b.argmax()),
                     "plat": e["platitude"], "rms": e["rms_db"], "pics": a["pics"]})
    teinte = lambda idx: (300 + max(0.0, min(1.0, (idx - 2) / 11)) * 210) % 360   # registre → rose, or, vert (jamais bleu)
    pris = set()
    for s in sons:
        ton = max(0.0, min(1.0, 1 - math.sqrt(max(s["plat"], 0)) / 0.6))
        L, C = 0.64 + 0.16 * max(0.0, min(1.0, (s["rms"] + 40) / 30)), 0.06 + 0.1 * ton
        s["c1"], s["c2"] = hexa(oklch_rgb(L, C, teinte(s["reg"]))), hexa(oklch_rgb(L - 0.08, C * 0.9, teinte(s["pic"]) + 40))
        s["flocon"] = [round(float(x), 3) for x in np.sqrt(b_ / (b_.max() + 1e-9))] if (b_ := s["bandes"]) is not None else []
        o = min((o for o in T if o["titre"] not in pris), key=lambda o: min(dist(hx(o[c]), hx(s["c1"])) for c in ("c2", "c3")))   # partition accordée : couleur la plus proche
        pris.add(o["titre"])
        s["oeuvre"] = o["k"]
    return sons


def nom_musique(rel):
    b = os.path.splitext(os.path.basename(rel))[0]
    b = re.sub(r"^0\s+", "", b)                     # « 0 A les mots » : le 0 ne sert qu'au classement
    return re.sub(r"\s*\(\d+kbit_\w+\)$", "", b).strip()


# ------------------------------------------------------------------------------------------------ ambiances (thèmes)
AURORE = 0.16    # voile du moteur de lumière / de l'aurore au fond de page
VERRE = 0.12     # transparence des panneaux de verre


def lum_np(rgb):
    v = rgb / 255
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return v @ np.array([0.2126, 0.7152, 0.0722])


def lums(fonds, T=None):
    """Luminances triées (dédoublonnées) des fonds fixes + des voiles de lumière et de verre teintés par chaque couleur de T."""
    L = [lum(f) for f in fonds]
    if T is not None:
        f, c = np.array(fonds[0], float), np.array(fonds[1], float)
        L += lum_np(f * (1 - AURORE) + T * AURORE).tolist() + lum_np(c * (1 - VERRE) + T * VERRE).tolist()
    return sorted(set(round(x, 7) for x in L))


def pire(c, L):
    """Ratio minimal de c contre une liste triée de luminances de fond (le pire fond est celui de luminance la plus proche)."""
    lc = lum(c)
    i = bisect.bisect(L, lc)
    return min((max(lc, l) + 0.05) / (min(lc, l) + 0.05) for l in L[max(0, i - 1):i + 1])


def ajuster(c, L, cible, sens):
    h, l, s = vers_hls(c)
    for _ in range(120):
        col = hls(h, l, s)
        if pire(col, L) >= cible:
            return col
        l = min(1.0, max(0.0, l + 0.01 * sens))
    col = (255, 255, 255) if sens > 0 else (0, 0, 0)
    assert pire(col, L) >= cible, (hexa(c), cible)
    return col


def ambiance(c1, c2, T, fond_nuit=None, or_la_nuit=False):
    if chroma(c2) > chroma(c1):
        c1, c2 = c2, c1
    h0, _, s0 = vers_hls(c1)
    res = {}
    for mode in ("jour", "nuit"):
        if or_la_nuit and mode == "nuit":   # Royal : violet le jour, or la nuit ; le velours reste violet
            c1, c2 = c2, c1
        if mode == "nuit":   # atelier de nuit (fond imposé par une palette : son « fond nuit »)
            fond, carte_, sens = hls(h0, 0.065, min(s0, 0.55)), hls(h0, 0.12, min(s0, 0.45)), +1
            if fond_nuit:
                fond = hx(fond_nuit)
                carte_ = mix(mix(fond, (255, 255, 255), 0.05), c2 if or_la_nuit else c1, 0.16 if or_la_nuit else 0.08)
            texte0, bord0 = hls(h0, 0.93, 0.35), hls(h0, 0.5, 0.3)
        else:                # atelier en plein jour
            fond, carte_, sens = hls(h0, 0.95, min(s0, 0.55)), hls(h0, 0.985, 0.5), -1
            texte0, bord0 = hls(h0, 0.13, 0.5), hls(h0, 0.5, 0.3)
        L = lums([fond, carte_], T)
        texte = ajuster(texte0, L, 7.0, sens)
        a1 = ajuster(c1, L, 4.8, sens)
        a2 = ajuster(c2, L, 3.3, sens)
        Lb = lums([fond, carte_])
        bord = ajuster(bord0, Lb, 3.0, sens)
        res[mode] = [hexa(x) for x in (fond, carte_, texte, a1, a2, bord)]
        res[mode + "_min"] = {"texte": pire(texte, L), "accent1": pire(a1, L), "accent2": pire(a2, L),
                              "bordure": pire(bord, Lb), "fond/accent1": ratio(fond, a1)}
    return res



def palettes(T):
    res = {}
    for slug, nom, cs, fn in PALETTES:
        tri = sorted(cs, key=lambda c: -chroma(hx(c)))
        res[slug] = {"n": f"Palette {nom}", "g": cs, "a": ambiance(hx(tri[0]), hx(tri[1]), T, fn, slug == "royal"), "p": 1}
    return res


def familles_graines(T, nb):
    """Caméléon : chaque lé prend la graine la plus proche du fil de sa famille la plus caractéristique (fréquence dans le lé ÷ fréquence dans la collection)."""
    G = np.array([oklab(hx(g[2])) for g in GRAINES])
    total, res = Counter(o["famille"] for o in T), []
    for s in range(nb):
        lot = Counter(o["famille"] for o in T if o["le"] == s)
        f = max(lot, key=lambda k: lot[k] ** 2 / total[k])
        res.append(GRAINES[int(np.argmin(np.linalg.norm(G - np.array(oklab(hx(FILS[f]))), axis=1)))][0])
    return res


# ------------------------------------------------------------------------------------------------ spectres (paquets chargés à la demande)
def paquets(pistes):
    """Un paquet par piste : les chansons (id m…) ."""
    dossier = os.path.join(SITE, "spectres")
    os.makedirs(dossier, exist_ok=True)
    actuels = set()
    for k, s in enumerate(pistes):
        sp = open(os.path.join(medias.CACHE, "spectres", s["cache"] + ".b64"), encoding="ascii").read()
        pics = base64.b64encode(bytes(min(255, round(v * 255)) for v in s["pics"])).decode("ascii")
        nom = f"p{k:03d}.js"
        cle = s["id"]
        ecrire(os.path.join(dossier, nom), "/* Généré par generer.py — spectre (20 trames/s × 16 bandes, base64) et onde. Chargé à la demande par <script>. */\n"
               f'(window.SPECTRES=window.SPECTRES||{{}});window.SPECTRES["{cle}"]={{"i":20,"b":16,"d":"{sp}","p":"{pics}"}};\n')
        s["pack"] = k
        actuels.add(nom)
    for f in os.listdir(dossier):
        if f.endswith(".js") and f not in actuels:
            os.remove(os.path.join(dossier, f))
    return len(actuels), sum(os.path.getsize(os.path.join(dossier, f)) for f in actuels)


# ------------------------------------------------------------------------------------------------ HTML commun
E = html.escape
EXT = """<link rel="canonical" href="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/">
<link rel="icon" href="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/favicondepascal.png" type="image/png">
<link rel="icon" href="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/favicondepascal.ico" type="image/x-icon">
<link rel="stylesheet" href="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/style.css">
<link rel="stylesheet" href="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/basedusite.css">
<script src="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/script.js" defer></script>
<script src="https://filedn.eu/llN3kr5vmyEBPIWCwFj3O6h/Site_Web/menu.js" defer></script>"""
SOCIAL = """<nav class="social-menu" aria-label="Réseaux sociaux">
  <ul>
    <li><a href="https://fr.pinterest.com/pascal509/mes-tableaux-tous-genre/" target="_blank" rel="noopener">Pinterest</a></li>
    <li><a href="https://www.flickr.com/photos/delfossepascal" target="_blank" rel="noopener">Flickr</a></li>
    <li><a href="https://www.tumblr.com/lestoilesdepascal" target="_blank" rel="noopener">Tumblr</a></li>
    <li><a href="https://x.com/PascalDelfossee" target="_blank" rel="noopener">X</a></li>
    <li><a href="https://www.youtube.com/c/DelfossePascal" target="_blank" rel="noopener">YouTube</a></li>
  </ul>
</nav>"""


def bouton_dock(ident, glyphe, lib, extra=""):
    return (f'<button id="{ident}" class="dock-btn" type="button"{extra}><span class="dock-ico" aria-hidden="true">'
            f'<span class="glyphe">{glyphe}</span></span><span class="dock-lib">{lib}</span></button>')


def dock(R):
    """Barre de commandes fixée en haut ; ordre imposé (prompt §8-D) : Accueil, Police, Thèmes, Musique, puis Console, Hasard, Spectacle."""
    b = [f'<a id="btn-accueil" class="dock-btn" href="{R}index.html" aria-label="Accueil"><span class="dock-ico" aria-hidden="true"><span class="glyphe">⌂</span></span><span class="dock-lib">Accueil</span></a>',
         '<button id="btn-police" class="dock-btn" type="button" aria-label="Changer de police"><span class="dock-ico" aria-hidden="true"><span class="glyphe glyphe-police">Aa</span></span><span class="dock-lib">Calligraphie</span></button>',
         bouton_dock("btn-ambiances", "◐", "Thèmes", ' aria-haspopup="dialog" aria-expanded="false" aria-label="Thèmes : ouvrir la roue des thèmes"'),
         '<button id="btn-musique" class="dock-btn" type="button" aria-label="Musique : ouvrir le lecteur en fenêtre"><span class="dock-ico" aria-hidden="true"><i class="eq"><b></b><b></b><b></b></i><span class="glyphe">♫</span></span><span class="dock-lib">Musique</span></button>',
         bouton_dock("btn-console", "⌘", "Console", ' aria-haspopup="dialog" aria-expanded="false" aria-label="Console de bord (Ctrl+K)" aria-keyshortcuts="Control+K /"'),
         bouton_dock("btn-hasard", "⚄", "Hasard", ' aria-label="Une partition au hasard"'),
         bouton_dock("btn-spectacle", "✺", "Spectacle", ' aria-haspopup="dialog" aria-label="Spectacle : les partitions en plein écran"')]
    return '<div class="dock" role="toolbar" aria-label="Outils du site">\n  ' + "\n  ".join(b) + "\n</div>"


def page(titre, desc, R, B, corps, attrs="", lecteur=False, classe="", scripts=""):
    corps = corps.replace("« ", "«\u00a0").replace(" »", "\u00a0»").replace(" · ", " ·\u00a0")  # jamais de « ou de · orphelin en bout de ligne
    tete = f"""<!DOCTYPE html>
<html lang="fr" data-racine="{R}" data-bureau="{B}"{attrs}{' data-lecteur' if lecteur else ''}>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(titre)}</title>
<meta name="description" content="{E(desc)}">
{EXT}
<!-- Nos fichiers APRÈS les externes : ils ont le dernier mot. capacites.js et ambiances.js sont synchrones (radar, anti-flash) -->
<script src="{R}_site/capacites.js"></script>
<script src="{R}_site/ambiances.js"></script>
<link rel="stylesheet" href="{R}_site/site.css">
<script src="{B}11111111/_Bibliotheque_Sites/sites.js" defer></script>
<script src="{R}_site/donnees.js" defer></script>
<script src="{R}_site/site.js" defer></script>"""
    if lecteur:
        return tete + f'\n</head>\n<body class="{classe}">\n{corps}\n</body>\n</html>\n'
    return tete + f"""
<script src="{R}_site/effets.js" defer></script>
<script src="{R}_site/lumiere.js" defer></script>{scripts}
</head>
<body class="{classe}">
<a class="saut" href="#contenu">Aller au contenu</a>
{dock(R)}
{SOCIAL}
<header class="ancre-menu"></header>
<canvas id="lumiere" aria-hidden="true"></canvas>
<div id="aurore" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
<div id="barre-lecture" aria-hidden="true"></div>
<svg class="filtres" width="0" height="0" aria-hidden="true" focusable="false"><filter id="chaleur"><feTurbulence type="fractalNoise" baseFrequency=".02 .06" numOctaves="2" seed="3"><animate attributeName="baseFrequency" dur="7s" values=".02 .06;.026 .09;.02 .06" repeatCount="indefinite"/></feTurbulence><feDisplacementMap in="SourceGraphic" scale="1.5"/></filter><filter id="verre" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".008 .013" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="22" xChannelSelector="R" yChannelSelector="G"/></filter></svg>
{corps}
<footer class="ruban" aria-label="Ruban de fils : toutes les partitions"></footer>
</body>
</html>
"""


def ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte)


GLYPHES = "♩♪♫♬♭♮♯≡✦"   # signes de musique du décodage des titres


def graphemes(texte):
    out = []
    for ch in texte:
        if out and unicodedata.category(ch).startswith("M"):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def titre_cinetique(texte, balise="h1", ident="titre-site"):
    """Lettres groupées par mot (la ligne ne se coupe qu'entre deux mots) ; data-g = signe de musique (calque ::before)."""
    i, mots = 0, []
    for mot in texte.split(" "):
        g = graphemes(mot)
        mots.append('<span class="mot">' + "".join(
            f'<span class="l" style="--i:{i + k}" data-g="{GLYPHES[(i + k) * 7 % len(GLYPHES)]}">{E(ch)}</span>' for k, ch in enumerate(g)) + "</span>")
        i += len(g) + 1
    return f'<{balise} id="{ident}" class="titre-cinetique" aria-label="{E(texte)}"><span aria-hidden="true">{" ".join(mots)}</span></{balise}>'



def fil(R, *etapes):
    t = f'<nav class="fil" aria-label="Fil d’Ariane"><a href="{R}index.html">Accueil</a>'
    for nom, lien in etapes:
        t += '<span aria-hidden="true"> › </span>' + (f'<a href="{lien}">{E(nom)}</a>' if lien else f'<span aria-current="page">{E(nom)}</span>')
    return t + "</nav>"



# ------------------------------------------------------------------------------------------------ morceaux de page
def nommes(comps):
    return sum(1 for c in comps if c not in ("Anonyme", "Compositeur non indiqué"))


def mini_url(o, R):
    return f"{R}_site/miniatures/{o['id']}.webp"


def lien(o, R):
    return f"{R}pages/metier.html#{o['id']}"


def court(o):
    return " · ".join(x for x in (o["partie"], o["compositeur"]) if x)


def carte_oeuvre(o, R, k, tot):
    p = f"{o['pages']} p."
    return f"""<article class="icone revele" id="i{o['num']}" data-i="{o['k']}" style="--c1:{o['c1']};--c2:{o['c2']};--c3:{o['c3']};--i:{k % 10}">
  <a class="icone-fig encre" href="{lien(o, R)}" aria-label="Ouvrir n° {o['num']} : {E(o['fr'])}, {E(court(o))}"><img src="{mini_url(o, R)}" alt="" width="440" height="622" loading="lazy" decoding="async"></a>
  <h3 class="icone-nom"><a href="{lien(o, R)}">{E(o['fr'])}</a></h3>
  <p class="icone-meta"><span>{E(o['partie'] or 'Ensemble')}</span> · <span>{E(o['compositeur'])}</span> · <span>{p}</span></p>
</article>"""


def etiquette_le(lot):
    return f"n° {lot[0]['num']} à {lot[-1]['num']}"


def nav_les(R, nb, ici=None):
    return ('<nav class="les" aria-label="Les lés de la collection"><ul>' + "".join(
        f'<li><a class="mini" href="{R}pages/le-{k + 1:02d}.html"{" aria-current=" + chr(34) + "page" + chr(34) if k == ici else ""}>Lé {k + 1}</a></li>' for k in range(nb)) + "</ul></nav>")


def page_accueil(T, comps, sons, les, titre):
    R, B = "", "../"
    n, pages, notes = len(T), sum(o["pages"] for o in T), sum(o["notes"] for o in T)
    rangs = "".join(
        f'<li class="rang" data-le="{k}"><a class="rang-nom" href="pages/le-{k + 1:02d}.html">Lé {k + 1} <small>{etiquette_le(lot)}</small></a>'
        f'<canvas class="rang-toile" data-le="{k}" height="56" aria-hidden="true"></canvas></li>' for k, lot in enumerate(les))
    legende = "".join(f'<li style="--p:{FILS[k]}">{E(f[1])}</li>' for k, f in enumerate(FAMILLES))
    salles = [("metier.html", "𝄆", "Le Métier", "une partition se retisse trait par trait, dans l’ordre de son programme"),
              ("carte.html", "✦", "La carte des empreintes", f"{n} partitions rangées par ressemblance"),
              ("ecoute.html", "◎", "La salle d’écoute", f"{len(sons)} morceaux, onde et spectre")]
    salles_h = "".join(f'<li><a class="porte" href="pages/{f}"><span class="porte-ico" aria-hidden="true">{g}</span><span class="porte-nom">{E(t)}</span><span class="porte-desc">{E(d)}</span></a></li>' for f, g, t, d in salles)
    salles_h = salles_h.replace("𝄆", "≣")
    corps = f"""<main id="contenu" class="accueil">
<section class="hero" aria-labelledby="titre-site">
  <div class="hero-texte">
    <p class="sur-titre">An 2076 · manufacture royale · métier programmable</p>
    {titre_cinetique("Pentafil")}
    <p class="sous-titre"><strong>Cinq fils d’or</strong> suffisent à écrire la musique. Dans cet atelier, chaque programme PostScript est une carte perforée :
    le métier la lit et tisse sa partition sur un velours violet.</p>
    <div class="actions">
      <a class="bouton bouton-plein" href="#lampas">Dérouler le grand lampas</a>
      <a class="bouton" href="pages/metier.html">≣ Entrer au métier</a>
    </div>
  </div>
  <div class="hero-bloc" aria-hidden="true">
    <div class="cadre" id="zone-plaque"><canvas id="hero-toile" width="680" height="800"></canvas><span class="cadre-navette"></span></div>
    <span class="bloc-etiquette"></span>
  </div>
  <ul class="chiffres" aria-label="La collection en chiffres">
    <li><b data-compte="{n}">{nombre(n, 0)}</b><span>partitions</span></li>
    <li><b data-compte="{pages}">{nombre(pages, 0)}</b><span>pages</span></li>
    <li><b data-compte="{notes}">{nombre(notes, 0)}</b><span>notes lues</span></li>
    <li><b data-compte="{nommes(comps)}">{nommes(comps)}</b><span>compositeurs</span></li>
  </ul>
</section>

<section class="presentation panneau revele" aria-labelledby="t-presentation">
  <h2 id="t-presentation" class="titre-section">L’atelier en trois gestes</h2>
  <ol class="lecons">
    <li><h3>Le Métier</h3><p>Ouvrez une partition : la navette rejoue les tracés du fichier <code>.ps</code> dans leur ordre exact, portée, clef, note après note.
    Vitesse, retour en arrière et pages se règlent à la main.</p></li>
    <li><h3>Le fil chanté</h3><p>Les notes ont été lues dans le dessin même. Le bouton « Chanter l’incipit » joue les premières mesures ;
    chaque note s’allume sur la page et les cinq fils du fond vibrent avec elle.</p></li>
    <li><h3>La console</h3><p>Toujours en haut : ⌂ accueil, Aa police, ◐ thèmes, ♫ lecteur en fenêtre, ⌘ console
    (<kbd>Ctrl</kbd>+<kbd>K</kbd> ou <kbd>/</kbd>), ⚄ une partition au hasard, ✺ spectacle.</p></li>
  </ol>
</section>

<section id="lampas" class="lampas panneau revele" aria-labelledby="t-lampas">
  <h2 id="t-lampas" class="titre-section">Le grand lampas</h2>
  <p class="intro">La collection entière en une seule étoffe : {len(les)} lés, {n} motifs. Chaque motif est la vraie ligne mélodique du début de l’œuvre, tissée dans le fil
  de sa famille. Passez dessus pour lire son nom, cliquez pour l’ouvrir ; au clavier, les flèches parcourent l’étoffe.</p>
  <ul class="legende-fils" aria-label="Un fil par famille">{legende}</ul>
  <ol class="rangs">{rangs}</ol>
  <p class="lampas-info"><a id="lampas-lien" href="{lien(T[0], R)}">n° 1 · {E(T[0]['fr'])}</a><span id="lampas-annonce" class="visuellement-cache" aria-live="polite"></span></p>
</section>

<section class="du-jour panneau revele" aria-labelledby="t-jour">
  <h2 id="t-jour" class="titre-section">La partition du jour</h2>
  <div id="icone-du-jour" class="jour-carte"></div>
</section>

<section class="salles panneau revele" aria-labelledby="t-portes">
  <h2 id="t-portes" class="titre-section">Les salles de l’atelier</h2>
  <ul class="portes">{salles_h}</ul>
  <h3 class="sous-section">Les {len(les)} lés, {PAR_LE} partitions chacun</h3>
  {nav_les(R, len(les))}
</section>

<section id="mur" class="mur-section" aria-labelledby="t-mur">
  <h2 id="t-mur" class="titre-section">Le mur des partitions</h2>
  <div class="mur-outils panneau">
    <div class="filtres" role="group" aria-label="Familles d’instruments"></div>
    <div class="mur-champs">
      <label class="champ">Rechercher <input id="mur-recherche" type="search" autocomplete="off" placeholder="titre, instrument, compositeur, opus ou n°"></label>
      <label class="champ">Compositeur <select id="mur-comp"><option value="-1">tous</option>{''.join(f'<option value="{k}">{E(c)}</option>' for c, k in sorted((c, k) for k, c in enumerate(comps)))}</select></label>
      <label class="champ">Trier <select id="mur-tri">
        <option value="num">par numéro</option><option value="nom">par titre</option><option value="comp">par compositeur</option><option value="grave">du plus grave</option>
        <option value="aigu">du plus aigu</option><option value="pages">du plus long</option><option value="notes">du plus fourni en notes</option><option value="armure">par armure, des bémols aux dièses</option>
      </select></label>
    </div>
  </div>
  <p class="mur-compte" aria-live="polite"></p>
  <div class="mur" id="mur-grille"></div>
  <p class="mur-plus"><button type="button" class="bouton" id="mur-plus">Afficher 48 partitions de plus</button></p>
</section>
</main>"""
    ecrire(os.path.join(RACINE, "index.html"),
           page(titre, f"{n} partitions PostScript retissées trait par trait : {pages} pages, {nommes(comps)} compositeurs.", R, B, corps, ' data-page="accueil"', classe="page-accueil"))


def page_le(k, les):
    R, B = "../", "../../"
    lot, nb = les[k], len(les)
    fam = Counter(o["famille"] for o in lot).most_common(3)
    noms = [f"{n} en « {FAMILLES[f][1].lower()} »" for f, n in fam]
    cartes = "\n".join(carte_oeuvre(o, R, j, 0) for j, o in enumerate(lot))
    av, ap = (k - 1) % nb, (k + 1) % nb
    corps = f"""<main id="contenu" class="galerie">
{fil(R, ("Le grand lampas", R + "index.html#lampas"), (f"Lé {k + 1}", None))}
<section class="tete panneau" aria-labelledby="titre-le">
  {titre_cinetique(f"Lé {k + 1}", "h1", "titre-le")}
  <p class="intro">{len(lot)} partitions, {etiquette_le(lot)}, dans l’ordre des noms de fichiers : {", ".join(noms)}. {nombre(sum(o["pages"] for o in lot), 0)} pages
  et {nombre(sum(o["notes"] for o in lot), 0)} notes. Un clic ouvre la partition sur le métier.</p>
</section>
{nav_les(R, nb, k)}
<section class="mur" aria-label="Partitions du lé {k + 1}">
{cartes}
</section>
<nav class="voisins" aria-label="Lés précédent et suivant"><a class="bouton" href="le-{av + 1:02d}.html" rel="prev">← Lé {av + 1}</a><a class="bouton" href="le-{ap + 1:02d}.html" rel="next">Lé {ap + 1} →</a></nav>
</main>"""
    ecrire(os.path.join(PAGES, f"le-{k + 1:02d}.html"),
           page(f"Lé {k + 1} · Pentafil", f"Partitions {etiquette_le(lot)} de la collection PostScript.", R, B, corps, f' data-page="le" data-famille="le-{k + 1:02d}"', classe="page-le"))


def page_metier(T):
    R, B = "../", "../../"
    corps = f"""<main id="contenu" class="page-metier-main">
{fil(R, ("Le Métier", None))}
<section class="tete panneau" aria-labelledby="titre-metier">
  {titre_cinetique("Le Métier", "h1", "titre-metier")}
  <p class="intro">Le fichier PostScript est un programme : il dit quel trait poser, où, et dans quel ordre. Le métier relit ces gestes et tisse la page sous vos yeux.
  <kbd>Espace</kbd> : tisser ou suspendre ; <kbd>←</kbd> <kbd>→</kbd> : partition voisine ; <kbd>C</kbd> : chanter l’incipit.</p>
  <form id="metier-choix" class="metier-choix"><label class="champ">Partition n° <input id="metier-num" type="number" min="1" max="{len(T)}" value="1" inputmode="numeric"></label>
  <button type="submit" class="mini">Monter sur le métier</button><button type="button" class="mini" id="metier-chercher">⌘ Chercher un titre</button></form>
</section>
<div id="metier" class="panneau metier-place"><noscript><p>Le métier a besoin de JavaScript. Les partitions en PDF sont dans le dossier <code>_site/partitions</code>.</p></noscript></div>
</main>"""
    ecrire(os.path.join(PAGES, "metier.html"), page("Le Métier · Pentafil", "Rejouer le tracé d’une partition PostScript, geste après geste.", R, B, corps, ' data-page="metier"', classe="page-metier"))


def page_carte(T, variance):
    R, B = "../", "../../"
    n = len(T)
    corps = f"""<main id="contenu" class="page-carte-main">
{fil(R, ("La carte des empreintes", None))}
<section class="carte-tete panneau tete" aria-labelledby="titre-carte">
  {titre_cinetique("La carte des empreintes", "h1", "titre-carte")}
  <p class="intro">Les {n} partitions placées selon leur ressemblance. L’empreinte de chacune réunit la part des douze notes de la gamme, le contour de sa mélodie, son registre, son armure,
  sa mesure, sa densité, sa longueur et sa famille ; une analyse en composantes principales la réduit à deux axes ({nombre(variance * 100, 0)} % de l’information gardée).
  Deux voisines se ressemblent. Molette ou pincement pour zoomer : de près, les points deviennent des pages. Glisser pour voyager, clic pour ouvrir.</p>
</section>
<div class="carte-cadre">
  <canvas id="carte" tabindex="0" role="img" aria-label="Constellation des {n} partitions ; la liste plus bas donne les mêmes au clavier"></canvas>
  <div class="carte-outils"><button type="button" class="mini" id="carte-zoom-plus" aria-label="Zoomer">+</button><button type="button" class="mini" id="carte-zoom-moins" aria-label="Dézoomer">−</button><button type="button" class="mini" id="carte-recentrer">Recentrer</button></div>
  <p class="carte-info" aria-live="polite"></p>
  <p class="carte-axe y" aria-hidden="true">↑ {carte.axes[1][1]} · ↓ {carte.axes[1][0]}</p><p class="carte-axe x" aria-hidden="true">← {carte.axes[0][0]} · {carte.axes[0][1]} →</p>
</div>
<details class="carte-liste" id="carte-liste-boite">
  <summary>La carte au clavier : les partitions rangées de gauche à droite, par famille</summary>
  <div id="carte-liste"></div>
</details>
</main>"""
    ecrire(os.path.join(PAGES, "carte.html"), page("La carte des empreintes · Pentafil", "Constellation des partitions rangées par ressemblance.", R, B, corps, ' data-page="carte"', classe="page-carte"))


def piste(m, R, T, k):
    o = T[m["oeuvre"]]
    pics = "".join("0123456789abcdefghijklmnopqrstuvwxyz"[min(35, round(x * 35))] for x in m["pics"])
    meta = f'<span class="duree">{mmss(m["duree"])}</span> · {nombre(m["poids"] / 1e6)} Mo' + (f" · {E(m['artiste'])}" if m["artiste"] else "")
    orig = f'<p class="piste-orig">Titre d’origine : « {E(m["titre"])} »</p>' if m["titre"] else ""
    return f"""<article class="piste revele" id="{m['id']}" data-son="{m['id']}" style="--i:{k % 10};--c1:{m['c1']};--c2:{m['c2']}">
  <div class="disque" aria-hidden="true"><canvas width="160" height="160"></canvas><span class="disque-etiquette"></span></div>
  <div class="piste-corps">
    <h2 class="piste-titre">{E(m['nom'])}</h2>
    <p class="piste-meta">{meta}</p>{orig}
    <p class="piste-vitre">Partition accordée (couleur la plus proche) : <a href="{lien(o, R)}" data-i="{o['k']}">n° {o['num']} · {E(o['fr'])}</a></p>
    <div class="onde onde-cliquable" data-pics="{pics}" role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" aria-label="Position dans « {E(m['nom'])} » : cliquez sur l’onde ou flèches ← →"></div>
    <div class="piste-commandes"><button type="button" class="son-jouer piste-jouer" aria-label="Écouter « {E(m['nom'])} »"><span aria-hidden="true">▶</span></button><span class="piste-temps">0:00 / {mmss(m["duree"])}</span></div>
    <audio preload="none" data-son="{m['id']}" src="{R}{quote(m['rel'])}"></audio>
  </div>
</article>"""


def page_ecoute(sons, T):
    R, B = "../", "../../"
    total = sum(m["duree"] for m in sons)
    corps = f"""<main id="contenu" class="ecoute">
{fil(R, ("La salle d’écoute", None))}
<section class="ecoute-tete panneau tete" aria-labelledby="titre-ecoute">
  {titre_cinetique("La salle d’écoute", "h1", "titre-ecoute")}
  <p class="intro">{len(sons)} morceaux du dossier <code>musique</code> ({duree_fr(total)}), du plus long au plus court. Chaque bobine porte seize fils dont la longueur suit les seize bandes
  de fréquence mesurées sur le morceau. L’onde est calculée sur le vrai son ; un clic dessus vous place dans le morceau. Pendant la lecture, les cinq fils du fond vibrent sur le spectre.
  Pour écouter en naviguant : <button type="button" class="bouton" id="btn-musique-page">♫ Lecteur en fenêtre</button></p>
</section>
<section class="pistes">{"".join(piste(m, R, T, i) for i, m in enumerate(sons))}</section>
</main>"""
    ecrire(os.path.join(PAGES, "ecoute.html"), page("La salle d’écoute · Pentafil", f"{len(sons)} morceaux avec onde et spectre réels.", R, B, corps, ' data-page="ecoute"', classe="page-ecoute"))


def lecteur(sons, T):
    R, B = "../", "../../"
    pl = [{"t": m["nom"], "s": "../" + quote(m["rel"]), "o": round(m["duree"], 2), "z": mmss(m["duree"]), "pics": [round(v, 2) for v in m["pics"][::2]],
           "g": [m["c1"], m["c2"]], "f": m["flocon"], "v": [T[m["oeuvre"]][c] for c in ("c1", "c2", "c3")], "sp": m["id"], "pk": m["pack"]} for m in sons]
    corps = f"""<main class="lecteur platine" aria-label="Lecteur de musique">
  <h1 class="platine-titre">♫ Platine de Pentafil</h1>
  <div class="platine-scene" aria-hidden="true">
    <svg class="platine-onde" viewBox="-160 -160 320 320"><g id="onde-anneau"></g><circle class="platine-progres" r="152" pathLength="1000"></circle></svg>
    <div class="platine-disque"><canvas id="platine-figure" width="220" height="220" aria-hidden="true"></canvas><span class="disque-etiquette"></span></div>
  </div>
  <p id="titre-piste" class="titre-piste" aria-live="polite">—</p>
  <div class="temps"><span id="temps-ecoule">0:00</span><input id="progression" type="range" min="0" max="1000" value="0" aria-label="Position dans le morceau"><span id="temps-total">0:00</span></div>
  <div class="commandes">
    <button type="button" id="btn-alea" aria-pressed="false" aria-label="Aléatoire">⤮</button>
    <button type="button" id="btn-prec" aria-label="Précédent">⏮&#xFE0E;</button>
    <button type="button" id="btn-lecture" class="btn-lecture" aria-label="Lecture">▶</button>
    <button type="button" id="btn-suiv" aria-label="Suivant">⏭&#xFE0E;</button>
    <button type="button" id="btn-repet" aria-pressed="false" aria-label="Répéter la liste">↻</button>
  </div>
  <label class="volume">Volume <input id="volume" type="range" min="0" max="1" step="0.01" value="1"><span id="volume-val">100 %</span></label>
  <p id="vide" class="vide" hidden>Aucune musique dans ce dossier.</p>
  <ol id="liste" class="liste-pistes"></ol>
  <audio id="audio" preload="metadata"></audio>
</main>
<script>window.PLAYLIST = {json.dumps(pl, ensure_ascii=False)};</script>
<script src="lecteur.js" defer></script>
<script src="platine.js" defer></script>"""
    ecrire(os.path.join(SITE, "musique.html"), page("♫ Platine de Pentafil", "Lecteur de musique en fenêtre.", R, B, corps, lecteur=True, classe="page-lecteur"))


# ------------------------------------------------------------------------------------------------ données JS
POLICES = [["Calligraphie", "'Segoe Script','Brush Script MT',cursive"], ["Georgia", "Georgia,'Times New Roman',serif"], ["Segoe UI", "'Segoe UI',system-ui,sans-serif"],
           ["Cambria", "Cambria,Georgia,serif"], ["Palatino", "'Palatino Linotype','Book Antiqua',Palatino,serif"], ["Trebuchet", "'Trebuchet MS',sans-serif"],
           ["Garamond", "Garamond,'EB Garamond',Georgia,serif"], ["Verdana", "Verdana,Geneva,sans-serif"], ["Consolas", "Consolas,'Courier New',monospace"]]


def donnees(T, comps, sons, les, pals, ambs, titre):
    l = {k: {"n": v["n"], "g": v["g"], "p": 1, "j": v["a"]["jour"], "s": v["a"]["nuit"]} for k, v in pals.items()}
    l.update({s: {"n": n, "g": [a, b], "j": ambs[s]["jour"], "s": ambs[s]["nuit"]} for s, n, a, b in GRAINES})
    amb = {"defaut": PALETTE, "ordre": list(pals) + [g[0] for g in GRAINES], "l": l, "familles": {f"le-{k + 1:02d}": g for k, g in enumerate(familles_graines(T, len(les)))}}
    js = f"""/* Généré par generer.py — les 10 palettes du prompt (défaut : {PALETTE}) + {len(GRAINES)} graines de l'annexe A, × jour/nuit (contraste vérifié), et polices.
   SYNCHRONE : anti-flash. */
window.AMBIANCES = {json.dumps(amb, ensure_ascii=False, separators=(",", ":"))};
window.POLICES = {json.dumps(POLICES, ensure_ascii=False)};
(function () {{
  "use strict";
  var H = document.documentElement, A = window.AMBIANCES;
  function lire(k) {{ try {{ return localStorage.getItem(k); }} catch (e) {{ return null; }} }}
  var NOMS = ["--fond", "--fond-carte", "--texte", "--accent1", "--accent2", "--bordure"];
  var auto = window.matchMedia ? matchMedia("(prefers-color-scheme: dark)") : null;
  /* Applique une ambiance : 6 couleurs de thème + 2 couleurs de la graine (moteur de lumière, titres) sur <html>. */
  window.appliquerAmbiance = function (slug, mode) {{
    if (!A.l[slug]) slug = A.defaut;
    var a = A.l[slug], choisi = mode === "jour" || mode === "nuit" || mode === "auto" ? mode : "auto";
    var reel = choisi === "auto" ? (auto && auto.matches ? "nuit" : "jour") : choisi;
    var v = reel === "jour" ? a.j : a.s, g = a.g;
    for (var i = 0; i < 6; i++) H.style.setProperty(NOMS[i], v[i]);
    H.style.setProperty("--g1", g[0]); H.style.setProperty("--g2", g[1]); H.style.setProperty("--g3", v[3]);
    H.style.setProperty("--ambiance", "linear-gradient(135deg," + g[0] + "," + g[1] + ")");
    H.setAttribute("data-ambiance", slug); H.setAttribute("data-mode", reel); H.setAttribute("data-mode-choisi", choisi);
  }};
  window.ambianceVoulue = function () {{
    var mode = lire("mode");
    if (mode !== "jour" && mode !== "nuit" && mode !== "auto") mode = "nuit"; // l'or se voit mieux sur le velours de nuit
    var slug = lire("ambiance") || A.defaut, fam = H.getAttribute("data-famille");
    if (fam && A.familles[fam] && lire("cameleon") === "1") slug = A.familles[fam];
    return [slug, mode];
  }};
  var v = window.ambianceVoulue();
  window.appliquerAmbiance(v[0], v[1]);
  if (auto && auto.addEventListener) auto.addEventListener("change", function () {{ var w = [H.getAttribute("data-ambiance"), H.getAttribute("data-mode-choisi")]; if (w[1] === "auto") {{ window.appliquerAmbiance(w[0], w[1]); document.dispatchEvent(new CustomEvent("ambiance")); }} }});
  var p = lire("police"), P = window.POLICES, k = 0;
  for (var j = 0; j < P.length; j++) if (P[j][0] === p) k = j;
  H.style.setProperty("--police", P[k][1]);
}})();
"""
    ecrire(os.path.join(SITE, "ambiances.js"), js)
    dossiers, moteurs = sorted({o["dossier"] for o in T}), sorted({o["moteur"] or "" for o in T})
    I = [[dossiers.index(o["dossier"]), o["id"], o["famille"], o["c1"][1:], o["c2"][1:], o["c3"][1:], o["x"], o["y"], o["cousins"], o["le"], o["pages"], o["notes"], o["armure"],
          "/".join(map(str, o["mesure"])) if o["mesure"] else "", o["bas"] or 0, o["haut"] or 0, moteurs.index(o["moteur"] or ""), 1 if "seul" in o["fichiers"] else 0, o["opus"], 1 if o["chant"] else 0,
          o["nom"], o["fr"], "" if o["titre"] == o["fr"] else o["titre"], o["partie"], o["comp"], o["ops"], round(o["trame"] / 1000), contour(o)] for o in T]
    info = {"id": ID, "titre": titre, "icones": len(T), "musiques": len(sons), "pages": sum(o["pages"] for o in T)}
    musiques = [{"id": m["id"], "nom": m["nom"], "d": round(m["duree"], 2), "g": [m["c1"], m["c2"]], "f": m["flocon"], "v": m["oeuvre"], "pk": m["pack"], "rel": m["rel"]} for m in sons]
    js2 = f"""/* Généré par generer.py — données du site (aucun fetch : lisible en file://).
   ICONES[k] = [dossier, id, famille, c1, c2, c3, x 0–1000, y 0–1000, cousins, lé, pages, notes, armure (−7 bémols … 7 dièses), mesure, note grave, note aiguë (midi),
                moteur, un seul format, opus, incipit lisible, nom du fichier, titre, titre gravé, partie, compositeur, gestes, trame (ko), contour mélodique] */
window.ICONES = {json.dumps(I, ensure_ascii=False, separators=(",", ":"))};
window.DOSSIERS = {json.dumps(dossiers)};
window.MOTEURS = {json.dumps(moteurs, ensure_ascii=False)};
window.COMPOSITEURS = {json.dumps(comps, ensure_ascii=False)};
window.FAMILLES = {json.dumps([[f[0], f[1], FILS[k], NOMS_FILS[k]] for k, f in enumerate(FAMILLES)], ensure_ascii=False)};
window.STRATES = {json.dumps([[f"le-{k + 1:02d}", f"Lé {k + 1}", f"le-{k + 1:02d}.html"] for k in range(len(les))], ensure_ascii=False)};
window.REMARQUABLES = {json.dumps([o["k"] for o in T if o["chant"] and 1 <= o["pages"] <= 12 and o["trame"] < 420000])};
window.MUSIQUES = {json.dumps(musiques, ensure_ascii=False, separators=(",", ":"))};
window.MODULES = {json.dumps(MODULES)};
window.SITE_INFO = {json.dumps(info, ensure_ascii=False)};
"""
    ecrire(os.path.join(SITE, "donnees.js"), js2)
    inc = {o["id"]: [o["chant"]["page"], round(o["chant"]["h"]), tempo(o), [v for t, d, m, x, y in o["chant"]["notes"] for v in (round(t * 48), round(d * 48), m, round(x), round(y))]] for o in T if o["chant"]}
    ecrire(os.path.join(SITE, "incipits.js"), "/* Généré par generer.py — début de chaque œuvre, lu dans le dessin : id → [page, hauteur, noires/min, [début ×48, durée ×48, midi, x, y]…]. Chargé au premier chant. */\n"
           f"window.INCIPITS = {json.dumps(inc, separators=(',', ':'))};\n")
    return len(js2.encode("utf-8")), os.path.getsize(os.path.join(SITE, "incipits.js"))


# ------------------------------------------------------------------------------------------------ contrôle du contraste
def controle(ambs):
    echecs, lignes = [], []
    seuils = {"texte": 7.0, "accent1": 4.5, "accent2": 3.0, "bordure": 3.0, "fond/accent1": 4.5}
    for gid, a in ambs.items():
        for mode in ("jour", "nuit"):
            m = a[mode + "_min"]
            for k, s in seuils.items():
                if m[k] < s:
                    echecs.append(f"{gid}/{mode} {k} {m[k]:.2f} < {s}")
            lignes.append((gid, mode, m))
    blanc = (255, 255, 255)
    fixes = [("Accueil pastels / encre #1f1020", ["#fbc2eb", "#a6c1ee", "#d4fc79", "#ffecd2", "#89f7fe", "#e0c3fc", "#ffd56b"], "#1f1020", 4.5),
             ("Musique miel / brun #2a1410", ["#f6c3cf", "#f3d9a0", "#f0cd72"], "#2a1410", 4.5),
             (f"Toast, allumage, carte : ivoire {IVOIRE} sur velours {NUIT}", [NUIT], IVOIRE, 4.5),
             (f"Curseur : étiquette velours {NUIT} sur ivoire {IVOIRE}", [IVOIRE], NUIT, 4.5),
             (f"Curseur : anneau d'or {OR} sur velours {NUIT} (élément d'interface)", [NUIT], OR, 3.0),
             (f"Légende du spectacle {IVOIRE} sur voile velours 86 % au-dessus du blanc", [hexa(mix(blanc, hx(NUIT), 0.86))], IVOIRE, 4.5),
             (f"Carte : info {IVOIRE} sur velours 90 % au-dessus du blanc", [hexa(mix(blanc, hx(NUIT), 0.9))], IVOIRE, 4.5),
             ("Pastille de famille : fils sur velours (élément d'interface)", [NUIT], min(FILS, key=lambda c: ratio(hx(c), hx(NUIT))), 3.0)]
    for nom, fonds, txt, s in fixes:
        r = min(ratio(hx(txt), hx(f)) for f in fonds)
        lignes.append((nom, "fixe", {"ratio": r}))
        if r < s:
            echecs.append(f"{nom} {r:.2f} < {s}")
    for k in seuils:
        p = min((l for l in lignes if l[1] != "fixe"), key=lambda l: l[2][k])
        print(f"  {k:<13} pire {p[2][k]:5.2f}:1  ({p[0]} / {p[1]})")
    for l in lignes:
        if l[1] == "fixe":
            print(f"  {l[0]:<78} {l[2]['ratio']:5.2f}:1")
    return echecs


def sans_bleu(pals):
    """Le bleu n'est jamais imposé (prompt §6.0) : aucune couleur du thème par défaut dans les teintes OKLCH 200–265°."""
    for mode in ("jour", "nuit"):
        for c in pals[PALETTE]["a"][mode] + pals[PALETTE]["g"]:
            _, a, b = oklab(hx(c))
            t = math.degrees(math.atan2(b, a)) % 360
            assert math.hypot(a, b) < 0.012 or not 200 <= t <= 265, f"bleu dans le thème par défaut : {c} ({t:.0f}°)"
    for c in FILS:
        _, a, b = oklab(hx(c))
        assert not 200 <= math.degrees(math.atan2(b, a)) % 360 <= 265, c


# ------------------------------------------------------------------------------------------------ inscription
CURSEUR = {
    "forme": "navette de tisserand en fuseau de 38 px qui tourne dans le sens du mouvement, bobine au cœur",
    "centre": "point ivoire #fff6dc de 4 px dans un anneau d'or #d4af37 cerclé de velours #0b0710, exactement sur le point visé",
    "couleur": "fil d'or ; sur une partition, le fil de sa famille d'instruments (or, ambre, émeraude, grenat, améthyste, rose, tilleul, chanvre, ivoire)",
    "trainee": "un seul fil d'or continu attaché à la navette, qui pend et ondule sous son poids (corde de 28 nœuds)",
    "survol": "cinq fils de portée se tendent sous la carte + étiquette « ≣ Tisser · titre · partie · pages · armure »",
    "clic": "coup de peigne : neuf dents parallèles s'abattent + 8 à 14 brins de fil coupés + pincement des cinq fils dans le shader",
}


def inscrire(T, sons, titre):
    man = {"id": ID, "titre": titre, "date": AUJOURDHUI, "palette": PALETTE, "medias": len(T) + len(sons),
           "types": ["partitions", "PostScript", "musique", "audio"], "apercu": "_site/apercu.jpg", "curseur": CURSEUR}
    ecrire(os.path.join(SITE, "site.json"), json.dumps(man, ensure_ascii=False, indent=1))
    reg = os.path.join(BIBLIO, "curseurs.json")
    if os.path.isfile(reg):
        r = json.load(open(reg, encoding="utf-8"))
        champs = ("forme", "centre", "couleur", "trainee", "survol", "clic")
        mini = len(champs)
        for c in r["curseurs"]:
            if c["site"] != ID:
                diff = [k for k in champs if c.get(k) != CURSEUR[k]]
                assert len(diff) >= 3, f"curseur trop proche de {c['site']}"
                mini = min(mini, len(diff))
        r["curseurs"] = [c for c in r["curseurs"] if c["site"] != ID] + [dict(site=ID, date=AUJOURDHUI, univers="Pentafil : manufacture royale de 2076, 789 partitions PostScript retissées trait par trait en fils d'or sur velours violet", reference="_site/univers.md du site", **CURSEUR)]
        ecrire(reg, json.dumps(r, ensure_ascii=False, indent=2))
        print(f"Curseur inscrit dans curseurs.json ({len(r['curseurs'])} curseurs, au moins {mini} champs sur 6 différents de chaque autre).")


def apercu():
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome):
        return print("Chrome introuvable : apercu.jpg non produit")
    png = os.path.join(SITE, "apercu.png")
    url = "file:///" + os.path.join(RACINE, "index.html").replace("\\", "/")
    subprocess.run([chrome, "--headless=new", "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--hide-scrollbars", "--window-size=1280,800",
                    "--virtual-time-budget=8000", "--host-resolver-rules=MAP * ~NOTFOUND", "--force-prefers-reduced-motion", f"--screenshot={png}", url],
                   capture_output=True, timeout=120)  # mouvement réduit : état final, sans entrée animée
    if os.path.exists(png):
        from PIL import Image
        im = Image.open(png).convert("RGB")
        im.thumbnail((640, 640))
        im.save(os.path.join(SITE, "apercu.jpg"), quality=86)
        os.remove(png)
        print("Aperçu : _site/apercu.jpg")



# ------------------------------------------------------------------------------------------------ principal
def main():
    T, comps = lire_oeuvres()
    sons = lire_sons(T)
    les = [T[k:k + PAR_LE] for k in range(0, len(T), PAR_LE)]
    titre = f"Pentafil — {len(T)} partitions tissées d’or"
    variance = carte(T)
    # thèmes
    V = np.unique(np.array([hx(o[c]) for o in T for c in ("c1", "c2", "c3")] + [hx(m[k]) for m in sons for k in ("c1", "c2")], dtype=float), axis=0)
    ambs = {s: ambiance(hx(a), hx(b), V) for s, _, a, b in GRAINES}
    pals = palettes(V)
    sans_bleu(pals)
    nb_paquets, poids_sp = paquets(sons)
    print(f"Profil : {len(T)} partitions ({sum(len(o['fichiers']) for o in T)} fichiers .ps, {sum(o['pages'] for o in T)} pages, {nombre(sum(o['notes'] for o in T), 0)} notes), "
          f"{nommes(comps)} compositeurs ; {len(sons)} musiques ({duree_fr(sum(m['duree'] for m in sons))})")
    print("Familles : " + ", ".join(f"{f[1]} {sum(1 for o in T if o['famille'] == k)}" for k, f in enumerate(FAMILLES)))
    print(f"Carte : {len(T)} points, variance expliquée {variance * 100:.1f} % ; axes {carte.axes}")
    print(f"Spectres : {nb_paquets} paquets, {poids_sp / 1e6:.1f} Mo")
    print("donnees.js : %.0f ko ; incipits.js : %.0f ko" % tuple(x / 1e3 for x in donnees(T, comps, sons, les, pals, ambs, titre)))
    os.makedirs(PAGES, exist_ok=True)
    page_accueil(T, comps, sons, les, titre)
    for k in range(len(les)):
        page_le(k, les)
    page_metier(T)
    page_carte(T, variance)
    page_ecoute(sons, T)
    lecteur(sons, T)
    print(f"Pages : index.html · pages/ ({len(les)} lés + métier + carte + écoute) · _site/musique.html ({len(sons)} pistes)")
    print("Modules : " + ", ".join(k for k, v in MODULES.items() if v))
    print("Écartés : " + ", ".join(k for k, v in MODULES.items() if not v))
    print(f"Palette choisie : {PALETTE} ; thèmes : {len(pals)} palettes + {len(GRAINES)} graines × jour/nuit")
    print(f"  {pals[PALETTE]['n']} : nuit {' '.join(pals[PALETTE]['a']['nuit'])} ; jour {' '.join(pals[PALETTE]['a']['jour'])}")
    print(f"Contraste (pire cas lumière {AURORE:.0%} / verre {VERRE:.0%} sur les {len(V)} couleurs distinctes de la collection) :")
    echecs = controle({**ambs, **{k: v["a"] for k, v in pals.items()}})
    if echecs:
        print("ÉCHECS :\n  " + "\n  ".join(echecs))
        sys.exit(1)
    print("Contraste : 0 échec")
    if "--sans-inscription" not in sys.argv:
        inscrire(T, sons, titre)
        apercu()
        a = os.path.join(BIBLIO, "actualiser_sites.py")
        if os.path.isfile(a):
            subprocess.run([sys.executable, a])


if __name__ == "__main__":
    main()
