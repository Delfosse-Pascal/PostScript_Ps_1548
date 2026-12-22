# -*- coding: utf-8 -*-
"""Prépare les partitions .ps (lues, jamais modifiées) : PDF, trames vectorielles, miniatures et vraies notes.

    python _site/partitions.py            → tout ce qui a changé (cache par taille + date)
    python _site/partitions.py essai X_A4 → une partition, avec le détail de la lecture
    python _site/partitions.py test       → auto-test de la lecture musicale

Une œuvre = les fichiers NOM_A4.ps et NOM_Let.ps du même dossier ; on lit la version A4 (sinon la seule).
Sorties : _site/partitions/<id>.pdf, _site/trames/<id>.js, _site/miniatures/<id>.webp, _site/grandes/<id>.webp, _site/cache/oeuvres/<id>.json
"""
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

from postscript import Interprete, fax  # noqa: F401  (fax : images CCITT des trames)

SITE = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(SITE)
CACHE = os.path.join(SITE, "cache", "oeuvres")
VERSION = 3                                    # à changer si la lecture change : tout est refait


def slug(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


def lister():
    """[{id, nom, dossier, fichiers: {A4|Let|seul: chemin relatif}}], ordre alphabétique naturel."""
    g = {}
    for d in sorted(os.listdir(RACINE)):
        p = os.path.join(RACINE, d)
        if d.startswith(("_", ".")) or not os.path.isdir(p):
            continue
        for f in sorted(os.listdir(p)):
            if f.lower().endswith(".ps"):
                nom = f[:-3]
                m = re.search(r"_(A4|Let)$", nom)
                g.setdefault((d, nom[:m.start()] if m else nom), {})[m[1] if m else "seul"] = d + "/" + f
    res, vus = [], set()
    for (d, nom), fs in g.items():
        i = slug(nom)
        while i in vus:
            i += "-bis"
        vus.add(i)
        res.append({"id": i, "nom": nom, "dossier": d, "fichiers": fs})
    nat = lambda o: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", slug(o["nom"]))]
    return sorted(res, key=lambda o: [(isinstance(t, str), t) for t in nat(o)])


# ---------------------------------------------------------------- lecture musicale
TETES = {"wholehead": 4, "halfhead": 2, "quarthead": 1, "noteheads.s0": 4, "noteheads.s1": 2, "noteheads.s2": 1, "noteheads.0": 4, "noteheads.1": 2, "noteheads.2": 1,
         "noteheads.sM1": 8, "noteheads.M1": 8}
SILENCES = {"wholerest": 4, "halfrest": 2, "quartrest": 1, "eighthrest": .5, "sixteenthrest": .25, "rests.0": 4, "rests.1": 2, "rests.2": 1, "rests.3": .5, "rests.4": .25,
            "rests.5": .125, "rests.6": .0625, "rests.0o": 4, "rests.1o": 2, "rests.2classical": 1}
CROCHETS = {"eighthflag": 1, "deighthflag": 1, "sixteenthflag": 2, "dsixteenthflag": 2, "thirtysecondflag": 3, "dthirtysecondflag": 3}
CROCHETS.update({f"flags.{s}{n}": n - 2 for s in "ud" for n in range(3, 8)})
# clé : (degré diatonique de sa ligne de référence, nom) — do4 = 28
CLES = {"clefs.G": 32, "clefs.F": 24, "clefs.C": 28, "trebleclef": 32, "bassclef": 24, "altoclef": 28, "gclef": 32, "fclef": 24, "cclef": 28}
ALTER = {"sharp": 1, "flat": -1, "natural": 0, "doublesharp": 2, "flatflat": -2, "0": 0, "2": 1, "M2": -1, "4": 2, "M4": -2}
DEMI = (0, 2, 4, 5, 7, 9, 11)
DIESES, BEMOLS = (3, 0, 4, 1, 5, 2, 6), (6, 2, 5, 1, 4, 0, 3)   # fa do sol ré la mi si / si mi la ré sol do fa


def alteration(nom):
    n = nom[12:] if nom.startswith("accidentals.") else nom
    return ALTER.get(n)


def cle_de(nom):
    n = nom.replace("_change", "")
    if n.startswith("clefs.petrucci."):        # musique ancienne : même ligne de référence
        return {"c": 28, "f": 24, "g": 32}[n[15]]
    return CLES.get(n)


def musique_page(ops, mes=None):
    """Portées et notes d'une page : [{x0, x1, bas, haut, d, cles, armure, ev: [(x, durée, [(midi, x, y)…])…], mesures, …}]"""
    tr, polys, G = [], [], []
    for o in ops:
        if o[0] == "g":
            G.append(o)
        elif o[0] == "p" and sum(o[4][:3]) < 1.5 * len(o[4][:3]) / 3 + .3:
            ch, lw = o[1], o[3]
            if any(s[0] == "c" for s in ch):
                continue
            P = [q for s in ch for q in s[1:]]
            if len(P) < 2:
                continue
            x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
            fin = lw / 2
            if min(x1 - x0, y1 - y0) < .02 or (len(P) in (4, 5) and all(min(abs(p[0] - x0), abs(p[0] - x1)) < .02 and min(abs(p[1] - y0), abs(p[1] - y1)) < .02 for p in P)):
                if x1 - x0 >= y1 - y0:
                    if y1 - y0 + lw > 1.3 and x1 - x0 < 260:   # ligature horizontale
                        polys.append([(x0, y0), (x0, y1), (x1, y0), (x1, y1)])
                    tr.append((x0, y0 - fin, x1, y1 + fin))
                else:
                    tr.append((x0 - fin, y0, x1 + fin, y1))
            elif len(P) in (4, 5):
                polys.append(P)
    # 1. portées : cinq lignes longues, fines, également espacées
    hor = sorted({(round((t[1] + t[3]) / 2, 2), round(t[0], 1), round(t[2], 1)) for t in tr if t[2] - t[0] > 40 and t[3] - t[1] < 1.3})
    lignes = []
    for y, x0, x1 in hor:                      # fusionne les morceaux d'une même ligne
        for l in lignes:
            if abs(l[0] - y) < .15 and x0 <= l[2] + 1 and x1 >= l[1] - 1:
                l[1], l[2] = min(l[1], x0), max(l[2], x1)
                break
        else:
            lignes.append([y, x0, x1])
    lignes.sort()
    portees, pris = [], set()
    for i, l in enumerate(lignes):
        if i in pris:
            continue
        suite = [i]
        for j in range(i + 1, len(lignes)):
            m = lignes[j]
            dy = m[0] - lignes[suite[-1]][0]
            if dy > 12:
                break
            if j in pris or abs(m[1] - l[1]) > 3 or dy < 1.5:
                continue
            if len(suite) == 1 or abs(dy - (lignes[suite[1]][0] - l[0])) < .25:
                suite.append(j)
        if len(suite) == 5:
            pris.update(suite)
            d = (lignes[suite[4]][0] - l[0]) / 4
            portees.append({"x0": l[1], "x1": l[2], "bas": l[0], "haut": l[0] + 4 * d, "d": d, "g": []})
    if not portees:
        return [], 0
    portees.sort(key=lambda p: (-p["haut"], p["x0"]))
    # 2. chaque glyphe musical à la portée la plus proche
    tetes = 0
    for o in G:
        n = o[1]
        if n in TETES or n.startswith("noteheads"):
            tetes += 1
        elif not (n in SILENCES or n in CROCHETS or cle_de(n) is not None or alteration(n) is not None or n in ("dots.dot", "dot", "eight") or (n in ("three", "six") and "tal" in o[2]) or n.startswith(("timesig", "clefs.", "rests"))
                  or (n in ("one", "two", "three", "four", "five", "six", "seven", "nine", "zero") and ("mment" in o[2] or "feta" in o[2]))):
            continue
        x, y = o[4], o[5]
        c = [p for p in portees if p["x0"] - 12 <= x <= p["x1"] + 4]
        if c:
            p = min(c, key=lambda p: max(p["bas"] - y, y - p["haut"], 0))
            if max(p["bas"] - y, y - p["haut"], 0) < 9 * p["d"]:
                p["g"].append((x, y, n, abs(o[3][3]) or abs(o[3][1]), o[2]))
    vert = sorted({(round((t[0] + t[2]) / 2, 2), round(t[1], 2), round(t[3], 2)) for t in tr if t[3] - t[1] > 4 and t[2] - t[0] < 5})
    # 3. systèmes : portées reliées par une barre verticale à leur bord gauche
    s = 0
    for k, p in enumerate(portees):
        if k:
            q = portees[k - 1]
            lie = any(abs(v[0] - p["x0"]) < 3 and v[1] < p["haut"] - p["d"] and v[2] > q["bas"] + p["d"] for v in vert)
            s += not lie
        p["sys"] = s
    for p in portees:
        lire_portee(p, vert, polys, mes)
        mes = p["mesure"] or mes               # le chiffrage vaut jusqu'au suivant, d'une portée et d'une page à l'autre
    return portees, tetes


def lire_portee(p, vert, polys, mes=None):
    d, g = p["d"], sorted(p.pop("g"))
    corps = Counter(round(q[3], 1) for q in g if q[2] in TETES)
    grand = max((s for s, n in corps.items() if n >= max(1, sum(corps.values()) * .15)), default=0)
    p["cles"], p["armure"], p["ev"], p["mesure"], p["perc"] = [], 0, [], None, False
    tete = lambda v: any(q[2] in TETES and q[0] - .2 * d < v[0] < q[0] + 1.5 * d and v[1] - .7 * d < q[1] < v[2] + .7 * d for q in g)
    barres = sorted({v[0] for v in vert if v[2] > p["haut"] - d * .3 and v[1] < p["bas"] + d * .3 and p["x0"] + d < v[0] < p["x1"] + 2 and not tete(v)})   # une hampe touche une note, une barre jamais
    for x, y, n, t, f in g:
        c = cle_de(n)
        if c is not None:
            huit = [q for q in g if q[2] == "eight" and abs(q[0] - x) < 3 * d and "mment" not in q[4] and "feta" not in q[4]]
            dec = -7 if any(q[1] < p["bas"] - d * .8 for q in huit) else 7 if any(q[1] > p["haut"] + d for q in huit) else 0
            p["cles"].append((x, c + dec - (y - p["bas"]) / (d / 2), n.replace("_change", "").split(".")[-1][:1].upper()))
        elif n.startswith("clefs.perc"):
            p["perc"] = True
    if not p["cles"]:
        return
    xc = p["cles"][0][0]
    notes = [q for q in g if q[2] in TETES and q[3] >= grand * .86]
    sil = [q for q in g if q[2] in SILENCES]
    debut = min([q[0] for q in notes + sil] + [p["x1"]])
    alt = [(x, y, alteration(n)) for x, y, n, t, f in g if alteration(n) is not None]
    degre = lambda x, y: round((y - p["bas"]) / (d / 2) + [c for c in p["cles"] if c[0] <= x + d][-1][1]) if any(c[0] <= x + d for c in p["cles"]) else None
    # 4. armure : les altérations qui suivent la clé, dans l'ordre des quintes
    arm, avant = [], xc + 2.9 * d
    for x, y, a in alt:
        if x < xc or x > debut or a not in (1, -1):
            continue
        ordre = DIESES if a == 1 else BEMOLS
        k = degre(x, y)
        if len(arm) < 7 and k is not None and k % 7 == ordre[len(arm)] and x - avant < 1.7 * d and (not arm or arm[-1][1] == a):
            arm.append((k % 7, a, x))
            avant = x + (1.0 if a == 1 else .8) * d
        else:
            break
    p["armure"] = sum(a for _, a, _ in arm)
    ton = {k: a for k, a, _ in arm}
    fin_arm = arm[-1][2] if arm else xc
    # 5. chiffrage : deux nombres superposés dans la portée
    ch = sorted((x, y, n) for x, y, n, t, f in g if xc < x < debut and n in CHIFFRES and ("mment" in f or "feta" in f) and p["bas"] - .3 * d < y < p["haut"] - .5 * d)
    ch = [c for i, c in enumerate(ch) if i == 0 or c[0] - ch[0][0] < 2.6 * d]
    haut, bas = (list(dict.fromkeys((round(x / d * 2), n) for x, y, n in ch if (y > p["bas"] + 1.2 * d) == h)) for h in (True, False))
    if haut and bas:
        haut, bas = (int("".join(str(CHIFFRES[n]) for _, n in q)) for q in (haut, bas))
        if bas in (1, 2, 4, 8, 16, 32) and haut <= 24:
            p["mesure"] = (haut, bas)
    elif any(n.startswith("timesig.C44") for _, _, n, _, _ in g):
        p["mesure"] = (4, 4)
    elif any(n.startswith("timesig.C22") or n == "allabreve" for _, _, n, _, _ in g):
        p["mesure"] = (2, 2)
    p["mesure"] = p["mesure"] or mes
    # 6. hampes, crochets, ligatures, points
    croch = [(x, y, CROCHETS[n]) for x, y, n, t, f in g if n in CROCHETS and t >= grand * .86]
    points = [(x, y) for x, y, n, t, f in g if n in ("dots.dot", "dot")]
    hampes = [v for v in vert if p["x0"] <= v[0] <= p["x1"] + 2 and v[2] - v[1] > 1.6 * d and v[0] not in barres and v[1] < p["haut"] + 9 * d and v[2] > p["bas"] - 9 * d]
    ligs = {}
    for P in polys:                            # fond puis contour : une seule ligature
        xs = sorted(q[0] for q in P)
        if xs[-1] - xs[0] > .9 * d:
            ligs[(round(xs[0]), round(xs[-1]), round(sum(q[1] for q in P) / len(P), 0))] = P
    ligs = list(ligs.values())

    def duree(x, y, n):
        base = TETES[n]
        if base == 1:
            h = [v for v in hampes if x - .35 * d <= v[0] <= x + 1.65 * d and v[1] - .7 * d <= y <= v[2] + .7 * d]
            if h:
                v = min(h, key=lambda v: min(abs(v[0] - x), abs(v[0] - x - 1.25 * d)))
                c = max((k for a, b, k in croch if abs(a - v[0]) < .5 * d and v[1] - 1.5 * d <= b <= v[2] + 1.5 * d), default=0)
                if not c:
                    ys = []                    # hauteurs des ligatures au droit de la hampe ; fond et contour se confondent
                    for P in ligs:
                        a, b = min(q[0] for q in P), max(q[0] for q in P)
                        if a - .35 * d <= v[0] <= b + .35 * d:
                            g_ = [q[1] for q in P if q[0] < (a + b) / 2]
                            d_ = [q[1] for q in P if q[0] >= (a + b) / 2]
                            if g_ and d_:
                                f = (v[0] - a) / (b - a)
                                yy = sum(g_) / len(g_) * (1 - f) + sum(d_) / len(d_) * f
                                if v[1] - .6 * d <= yy <= v[2] + .6 * d and all(abs(yy - w) > .4 * d for w in ys):
                                    ys.append(yy)
                    c = len(ys)
                base = 1 / 2 ** min(c, 5)
        return base * pointe(x, y, 1.2)

    def pointe(x, y, large):
        k = len([1 for a, b in points if x + large * d * .8 < a < x + (large + 2.2) * d and abs(b - y) < .8 * d])
        return (1, 1.5, 1.75, 1.875)[min(k, 3)]

    # 7. notes : hauteur (clé, armure, altérations de la mesure), regroupées en colonnes
    ev, memo, ib, libres = [], {}, 0, sorted(alt)
    for x, y, n, t, f in notes:
        while ib < len(barres) and barres[ib] < x:
            ib += 1
            memo = {}
        k = degre(x, y)
        if k is None:
            continue
        proches = [a for a in libres if a[0] > fin_arm + .1 and x - 5.2 * d < a[0] < x and abs(a[1] - y) < .3 * d and not any(q[0] < x - .2 * d and q[0] > a[0] and abs(q[1] - y) < .3 * d for q in notes)]
        if proches:
            memo[k] = proches[-1][2]
        m = 12 * (k // 7) + 12 + DEMI[k % 7] + memo.get(k, ton.get(k % 7, 0))
        ev.append((x, duree(x, y, n), m, y))
    col = []
    for x, dur, m, y in ev:
        if col and x - col[-1][0] < 1.05 * d and m is not None:
            col[-1][1] = min(col[-1][1], dur)
            col[-1][2].append((m, x, y))
        else:
            col.append([x, dur, [(m, x, y)]])
    for x, y, n, t, f in sil:                  # les silences avancent le temps ; silence d'une autre voix : ignoré
        pleine = n in ("rests.0", "wholerest") and p["mesure"]
        dur = 4 * p["mesure"][0] / p["mesure"][1] if pleine else SILENCES[n] * pointe(x, y, 1)
        if not any(abs(c[0] - x) < 1.3 * d for c in col):
            col.append([x, dur, []])
    col.sort(key=lambda c: c[0])
    for x, y, n, t, f in g:                    # triolets et sextolets : chiffre italique posé sur sa ligature (ou au milieu de trois notes)
        if n in ("three", "six") and "tal" in f:
            v = [P for P in ligs if min(q[0] for q in P) < x < max(q[0] for q in P) and min(abs(q[1] - y) for q in P) < 4 * d]
            if v:
                a, b = min(min(q[0] for q in P) for P in v) - 1.6 * d, max(max(q[0] for q in P) for P in v) + .3 * d
                lot = [c for c in col if a < c[0] < b]
            else:
                lot = sorted(col, key=lambda c: abs(c[0] + .6 * d - x))[:3]
            if len(lot) % 3 == 0 or n == "six":
                for c in lot:
                    if len(c) == 3:            # une seule fois par note
                        c[1] *= 2 / 3
                        c.append("t")
    p["ev"] = [c[:3] for c in col]
    p["barres"] = barres


CHIFFRES = {n: i for i, n in enumerate("zero one two three four five six seven eight nine".split())}


def chant(portees, mini=12, maxi=48):
    """Le début joué : toutes les portées du premier système (puis du suivant s'il est court), alignées par colonnes."""
    systemes = defaultdict(list)
    for p in portees:
        if p["ev"] and not p["perc"]:
            systemes[p["sys"]].append(p)
    if not systemes:
        return None
    sortie, t = [], 0.0
    for s in sorted(systemes):
        ps = systemes[s]
        d = ps[0]["d"]
        cols = []
        seul = len(ps) == 1                    # le silence d'une mesure entière est centré : ignoré si d'autres portées donnent le temps
        for x, dur, notes in sorted((e for p in ps for e in p["ev"] if seul or e[2] or e[1] < 3), key=lambda e: e[0]):
            if cols and x - cols[-1][0] < 1.1 * d:
                cols[-1][1].append((dur, notes))
            else:
                cols.append([x, [(dur, notes)]])
        actifs = []                            # fins des événements encore tenus
        for x, voix in cols:
            if actifs:
                t = min(max(t, min(actifs)), t + 4)
            actifs = [a for a in actifs if a > t + 1e-6] + [t + dur for dur, _ in voix]
            for dur, notes in voix:
                for m, nx, ny in notes:
                    if 12 < m < 116:
                        sortie.append((round(t, 3), dur, m, nx, ny))
        if actifs:
            t = max(t, max(actifs))
        if len(sortie) >= mini:
            break
    while len({n[0] for n in sortie}) > maxi:
        sortie.pop()
    if sortie:
        t0 = sortie[0][0]                      # les mesures vides du début ne se jouent pas
        sortie = [(round(n[0] - t0, 3), *n[1:]) for n in sortie]
        for i in range(1, len(sortie)):        # un long silence est ramené à deux temps
            trou = sortie[i][0] - max(n[0] + n[1] for n in sortie[:i])
            if trou > 2:
                sortie = sortie[:i] + [(round(n[0] - trou + 2, 3), *n[1:]) for n in sortie[i:]]
    return sortie


# ---------------------------------------------------------------- textes de la page
SPEC = {n: c for n, c in zip(
    "exclam quotedbl numbersign dollar percent ampersand parenleft parenright asterisk plus comma hyphen period slash colon semicolon less equal greater question at bracketleft "
    "bracketright underscore bar asciitilde quoteright quoteleft quotesingle quotedblleft quotedblright quotedblbase endash emdash bullet copyright registered degree section "
    "guillemotleft guillemotright fi fl germandbls ae AE oe OE oslash Oslash lslash Lslash dotlessi ordmasculine ordfeminine minus periodcentered".split(),
    ["!", '"', "#", "$", "%", "&", "(", ")", "*", "+", ",", "-", ".", "/", ":", ";", "<", "=", ">", "?", "@", "[", "]", "_", "|", "~", "’", "‘", "'", "“", "”", "„", "–", "—",
     "•", "©", "®", "°", "§", "«", "»", "fi", "fl", "ß", "æ", "Æ", "œ", "Œ", "ø", "Ø", "ł", "Ł", "ı", "º", "ª", "-", "·"])}
ACCENTS = {"acute": "\u0301", "grave": "\u0300", "circumflex": "\u0302", "dieresis": "\u0308", "tilde": "\u0303", "cedilla": "\u0327", "caron": "\u030c", "ring": "\u030a",
           "ogonek": "\u0328", "dotaccent": "\u0307", "breve": "\u0306", "macron": "\u0304", "hungarumlaut": "\u030b", "commaaccent": "\u0327"}


def car(nom):
    """Nom PostScript d'un caractère → le caractère."""
    if len(nom) == 1:
        return nom
    if nom in SPEC:
        return SPEC[nom]
    if nom in CHIFFRES:
        return str(CHIFFRES[nom])
    m = re.fullmatch(r"uni([0-9A-Fa-f]{4})", nom)
    if m:
        return chr(int(m[1], 16))
    if nom[1:] in ACCENTS:
        return unicodedata.normalize("NFC", nom[0] + ACCENTS[nom[1:]])
    return ""


def textes(ops):
    """Lignes de texte : [(x, y, corps, texte)], dans l'ordre du dessin."""
    res, cur = [], None
    for o in ops:
        if o[0] == "s" and cur:
            cur[3] += " " if not cur[3].endswith(" ") else ""
        elif o[0] == "g" and "mment" not in o[2] and "feta" not in o[2] and "Aybabtu" not in o[2]:
            c, y, x, s = car(o[1]), o[5], o[4], (o[3][2] ** 2 + o[3][3] ** 2) ** .5
            if cur and abs(y - cur[1]) < .2 and abs(s - cur[2]) < s * .3 and -s * .4 < x - cur[4] < 2.2 * s:
                cur[3] += c
                cur[4] = x
            else:
                if cur and cur[3].strip():
                    res.append((cur[0], cur[1], cur[2], cur[3].strip()))
                cur = [x, y, s, c, x]
    if cur and cur[3].strip():
        res.append((cur[0], cur[1], cur[2], cur[3].strip()))
    return res


# ---------------------------------------------------------------- trames : la page rejouable, trait par trait
def contours(it):
    """Contour de chaque glyphe employé, lu dans les polices de la partition elle-même : {(police, glyphe): « M… »} en millièmes de cadratin."""
    import pymupdf
    gl = [(p, n) for p, d in it.usages.items() for n in d]
    if not gl:
        return {}
    from types import SimpleNamespace
    pas, larg = 10, 40
    faux = SimpleNamespace(flux=[(p, it.usages[p][n], f"1 0 0 1 {(i % larg) * pas + 5} {(i // larg) * pas + 5} Tm") for i, (p, n) in enumerate(gl)])
    garde = it.pages, it.taille
    it.pages, it.taille = [{"flux": faux.flux}], (larg * pas, (len(gl) // larg + 1) * pas)
    svg = pymupdf.open("pdf", it.pdf(None))[0].get_svg_image(text_as_path=True)
    h = it.taille[1]
    it.pages, it.taille = garde
    d = dict(re.findall(r'<path id="(font_\d+_\d+)" d="([^"]*)"', svg))
    res = {}
    for ref, e, f in re.findall(r'<use[^>]*xlink:href="#(font_\d+_\d+)" transform="matrix\([^,]+,[^,]+,[^,]+,[^,]+,([\d.]+),([\d.]+)\)"', svg):
        i = round((float(e) - 5) / pas) + round((h - float(f) - 5) / pas) * larg
        t = re.sub(r"-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", lambda m: str(round(float(m[0]) * 1000)) + " ", d.get(ref, ""))
        res[gl[i]] = re.sub(r" (?=[A-Zz]|$)", "", t)
    return res


U = 16                                         # unité des trames : 1/16 de point


def trame(it):
    """{w, h, g: contours, m: matrices, i: images, p: [[nombres, tracés]…]} — ordre exact du programme."""
    cont = contours(it)
    noms, mats, H = {}, {}, it.taille[1]
    pages = []
    for pg in it.pages:
        L, D, prec = [], [], None
        for o in pg["ops"]:
            if o[0] == "g":
                c = cont.get((o[2], o[1]))
                if not c or sum(o[6][:3]) > 2.4 and len(o[6]) == 3 or o[6] == (1.0,):
                    continue
                g = noms.setdefault(c, len(noms))
                m = mats.setdefault(tuple(round(v, 3) for v in o[3]), len(mats))
                L += (0, g, m, round(o[4] * U), round((H - o[5]) * U))
            elif o[0] == "i":
                L += (3, o[1], *(round(v * U) for v in o[2][:4]), round(o[2][4] * U), round((H - o[2][5]) * U))
            elif o[0] == "p":
                ch, op, lw, col = o[1:]
                if len(ch) < 2 or (min(col[:3]) > .93 and len(col) != 4):
                    continue
                P = [q for s in ch for q in s[1:]]
                if not any(s[0] == "c" for s in ch) and len(ch) <= 6:
                    x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
                    droit = all(min(abs(p[0] - x0), abs(p[0] - x1)) < .03 and min(abs(p[1] - y0), abs(p[1] - y1)) < .03 for p in P)
                    if droit or (len(P) == 2 and op == "S"):
                        if droit:
                            e = lw / 2 if op == "S" and len(P) > 2 else 0
                            if x1 - x0 >= y1 - y0:
                                t = (x0 - e, (y0 + y1) / 2, x1 + e, (y0 + y1) / 2, (y1 - y0) + (lw if op == "S" else 0))
                            else:
                                t = ((x0 + x1) / 2, y0 - e, (x0 + x1) / 2, y1 + e, (x1 - x0) + (lw if op == "S" else 0))
                        else:
                            t = (*P[0], *P[1], lw)
                        v = (round(t[0] * U), round((H - t[1]) * U), round(t[2] * U), round((H - t[3]) * U), max(1, round(t[4] * U)))
                        if prec and prec[0] == "l" and prec[1] == (round(x0), round(y0), round(x1), round(y1)):
                            L[-5:] = v           # fond puis contour du même trait : un seul, au plus large
                        else:
                            L += (1, *v)
                        prec = ("l", (round(x0), round(y0), round(x1), round(y1)))
                        continue
                s = "".join("Z" if q[0] == "h" else {"m": "M", "l": "L", "c": "C"}[q[0]] + " ".join(f"{round(a * U)} {round((H - b) * U)}" for a, b in q[1:]) for q in ch)
                if prec == ("d", s):             # même tracé : contour ajouté au fond
                    L[-2] = max(L[-2], round(lw * U)) * (1 if op == "S" and L[-2] == 0 else 1)
                    L[-1] = 2
                    continue
                L += (2, len(D), round(lw * U), 1 if op == "S" else 0)
                D.append(s)
                prec = ("d", s)
                continue
            prec = None
        pages.append([" ".join(map(str, L)), D])
    images = [None] * len(it.images)
    if images:
        import base64
        for (w, h, b, pol, masque, bpc), k in it.images.items():
            images[k] = [w, h, 1 if pol else 0, base64.b64encode(b).decode()] if masque else [0, 0, 0, ""]
    return {"w": round(it.taille[0], 2), "h": round(H, 2), "g": list(noms), "m": [list(m) for m in mats], "i": images, "p": pages}


# ---------------------------------------------------------------- une œuvre
def cle(o):
    c = VERSION,
    for f in o["fichiers"].values():
        st = os.stat(os.path.join(RACINE, f))
        c += (st.st_size, int(st.st_mtime))
    return list(c)


def sorties(i):
    return [os.path.join(SITE, *p) for p in (("partitions", i + ".pdf"), ("trames", i + ".js"), ("miniatures", i + ".webp"), ("grandes", i + ".webp"))]


def travail(o):
    import io
    import pymupdf
    from PIL import Image, ImageOps
    pymupdf.TOOLS.mupdf_display_errors(False)
    t0 = time.time()
    src = o["fichiers"].get("A4") or o["fichiers"].get("seul") or o["fichiers"]["Let"]
    with open(os.path.join(RACINE, src), "rb") as f:
        donnees = f.read()
    it = Interprete(donnees)
    it.executer()
    pdf, tra, mini, grande = sorties(o["id"])
    doc = pymupdf.open("pdf", it.pdf(None))
    # miniature et grande image : encre blanche sur noir (la feuille de style leur donne la couleur du thème)
    pg = doc[0]
    pm = pg.get_pixmap(matrix=pymupdf.Matrix(1100 / pg.rect.width, 1100 / pg.rect.width), colorspace=pymupdf.csGRAY, alpha=False)
    im = ImageOps.invert(Image.frombytes("L", (pm.width, pm.height), pm.samples))
    im.save(grande, quality=62, method=4)
    im.resize((440, round(440 * im.height / im.width)), Image.LANCZOS).point(lambda v: min(255, round(v * 1.35))).save(mini, quality=58, method=4)
    try:
        doc.subset_fonts()
    except Exception:                          # police refusée par le réducteur : elle reste entière
        doc = pymupdf.open("pdf", it.pdf(None))
    info = it.infos
    doc.set_metadata({"title": info.get("Title") or o["nom"].replace("_", " "), "author": info.get("Composer") or "", "subject": info.get("Subtitle") or "", "producer": "PostScript → PDF, Pentafil"})
    doc.save(pdf, garbage=3, deflate=True, use_objstms=1)
    T = trame(it)
    with open(tra, "w", encoding="utf-8") as f:
        f.write("TRAME(" + json.dumps(o["id"]) + "," + json.dumps(T, separators=(",", ":")) + ");\n")
    # lecture musicale
    total, bas, haut, premier, melodie, cl, arm, mes = 0, 999, 0, None, [], Counter(), Counter(), None
    justes = bouts = 0
    chiffre = None
    hauteurs = [0] * 12
    for k, pg in enumerate(it.pages):
        ps, n = musique_page(pg["ops"], chiffre)
        total += n
        for p in ps:
            if p["cles"]:
                cl[p["cles"][0][2]] += 1
                arm[p["armure"]] += 1
            chiffre = p["mesure"] or chiffre
            mes = mes or p["mesure"]
            for e in p["ev"]:
                for m, _, _ in e[2]:
                    if 12 < m < 116:
                        bas, haut = min(bas, m), max(haut, m)
                        hauteurs[m % 12] += 1
        if premier is None and any(e[2] for p in ps for e in p["ev"] if not p["perc"]):
            c = chant(ps)
            if c and len(c) >= 3:
                premier = {"page": k, "h": it.taille[1], "notes": c}
        if len(melodie) < 96:
            tete = ps and next((p["sys"] for p in ps), 0)
            for p in ps:                       # contour : la note la plus haute de la première portée de chaque système
                if p is ps[0] or p["sys"] != tete:
                    tete = p["sys"]
                    melodie += [max(m for m, _, _ in e[2]) for e in p["ev"] if e[2] and not p["perc"]]
        if k < 4:                      # justesse du rythme lu : mesures complètes dont la durée égale le chiffrage
            for p in ps:
                b = p.get("barres") or []
                for a, z in zip(b, b[1:]):
                    v = [e for e in p["ev"] if a < e[0] < z]
                    if v and p["mesure"]:
                        bouts += 1
                        justes += abs(sum(e[1] for e in v) - 4 * p["mesure"][0] / p["mesure"][1]) < .01
    v = re.search(rb"%%Creator: *([^\r\n]+)", donnees[:3000])
    entete = textes(it.pages[0]["ops"]) if it.pages else []
    r = {"cle": cle(o), "id": o["id"], "pages": len(it.pages), "taille": [round(v, 1) for v in it.taille], "infos": {k: x for k, x in info.items() if k in ("Title", "Subtitle", "Composer", "Arranger", "Copyright") and x},
         "moteur": v[1].decode("latin1").strip() if v else "", "entete": [[round(a, 1), round(b, 1), round(c, 1), t[:120]] for a, b, c, t in entete[:60]],
         "notes": total, "bas": bas if haut else 0, "haut": haut, "cles": dict(cl), "armure": arm.most_common(1)[0][0] if arm else 0, "mesure": mes, "hauteurs": hauteurs,
         "melodie": melodie[:96], "chant": premier, "justes": justes, "mesures_lues": bouts, "ops": sum(len(p["ops"]) for p in it.pages), "erreurs": dict(list(it.erreurs.items())[:6]),
         "nerr": sum(it.erreurs.values()), "poids": sum(os.path.getsize(os.path.join(RACINE, f)) for f in o["fichiers"].values()), "pdf": os.path.getsize(pdf), "trame": os.path.getsize(tra),
         "encre": round(sum(i * n for i, n in enumerate(im.histogram())) / (255 * im.width * im.height), 4), "s": round(time.time() - t0, 1)}
    with open(os.path.join(CACHE, o["id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, separators=(",", ":"))
    return r


def lire(i):
    p = os.path.join(CACHE, i + ".json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return None


def preparer(filtre=None, travailleurs=14):
    for d in ("partitions", "trames", "miniatures", "grandes", os.path.join("cache", "oeuvres")):
        os.makedirs(os.path.join(SITE, d), exist_ok=True)
    tout = lister()
    a_faire = [o for o in tout if (not filtre or re.search(filtre, o["nom"])) and ((lire(o["id"]) or {}).get("cle") != cle(o) or not all(map(os.path.isfile, sorties(o["id"]))))]
    print(f"{len(tout)} œuvres, {len(a_faire)} à préparer", flush=True)
    a_faire.sort(key=lambda o: -max(os.path.getsize(os.path.join(RACINE, f)) for f in o["fichiers"].values()))   # les plus lourdes d'abord
    t0, ko = time.time(), []
    with ProcessPoolExecutor(min(travailleurs, max(1, len(a_faire)))) as ex:
        fs = {ex.submit(travail, o): o for o in a_faire}
        for i, f in enumerate(as_completed(fs), 1):
            try:
                f.result()
            except Exception as e:             # une partition illisible ne bloque pas les autres : elle est signalée
                ko.append((fs[f]["nom"], repr(e)[:200]))
            if i % 100 == 0:
                print(f"  {i}/{len(a_faire)} en {time.time() - t0:.0f} s", flush=True)
    print(f"Terminé en {time.time() - t0:.0f} s, {len(ko)} échec(s)", flush=True)
    for n, e in ko:
        print("  ÉCHEC", n, e)
    return ko


def test():
    """Une portée fabriquée : clé de sol, un dièse, 4/4, noire sol, deux croches la-si liées, blanche fa (dièse à la clé)."""
    d, bas = 5.0, 100.0
    N = (0.0,)
    ops = [("p", [("m", (50, bas + i * d)), ("l", (400, bas + i * d))], "S", .5, N) for i in range(5)]
    g = lambda n, x, k: ops.append(("g", n, "Emmentaler-20", (20, 0, 0, 20), x, bas + k * d / 2, N))
    v = lambda x, a, b: ops.append(("p", [("m", (x, a)), ("l", (x, b))], "S", .6, N))
    g("clefs.G", 54, 2), g("accidentals.sharp", 70, 8), g("four", 80, 4), g("four", 80, 0)
    g("noteheads.s2", 100, 2), v(106.3, 105, 122)
    g("noteheads.s2", 130, 3), v(136.3, 107.5, 125), g("noteheads.s2", 150, 4), v(156.3, 110, 125)
    ops.append(("p", [("m", (136, 125)), ("l", (156.5, 125)), ("l", (156.5, 127)), ("l", (136, 127)), ("h",), ("l", (136, 126))], "f", 0, N))
    ops[-1] = ("p", [("m", (136, 124)), ("l", (156.5, 125)), ("l", (156.5, 127)), ("l", (136, 126)), ("h",)], "f", 0, N)
    g("noteheads.s1", 180, 1), v(186.3, 102.5, 120), v(220, 100, 120)
    ps, n = musique_page(ops)
    assert n == 4 and len(ps) == 1 and ps[0]["armure"] == 1 and ps[0]["mesure"] == (4, 4), (n, len(ps), ps[0]["armure"], ps[0]["mesure"])
    assert [(e[1], e[2][0][0]) for e in ps[0]["ev"]] == [(1, 67), (.5, 69), (.5, 71), (2, 66)], ps[0]["ev"]
    print("partitions.py : auto-test réussi")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["test"]:
        test()
    elif a[:1] == ["essai"]:
        o = next(o for o in lister() if o["nom"] == re.sub(r"_(A4|Let)$", "", a[1]))
        for d in ("partitions", "trames", "miniatures", "grandes", os.path.join("cache", "oeuvres")):
            os.makedirs(os.path.join(SITE, d), exist_ok=True)
        r = travail(o)
        ch = r.pop("chant")
        print({k: v for k, v in r.items() if k != "entete"})
        for t in r["entete"][:14]:
            print("  ", t)
        nom = lambda m: "do do# ré mib mi fa fa# sol lab la sib si".split()[m % 12] + str(m // 12 - 1)
        print(ch and [(n[0], n[1], nom(n[2])) for n in ch["notes"]][:60])
    else:
        sys.exit(1 if preparer(a[0] if a else None) else 0)
