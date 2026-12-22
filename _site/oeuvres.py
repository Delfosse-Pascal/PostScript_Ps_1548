# -*- coding: utf-8 -*-
"""Pentafil — titre, partie, compositeur et famille de chaque œuvre, tirés du PostScript (DOCINFO, sinon texte de la 1re page) et du nom de fichier.

python _site\\oeuvres.py  → auto-test et liste des œuvres sans compositeur."""
import json
import os
import re
import sys
import unicodedata

SITE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SITE)
import partitions  # noqa: E402

# (motif cherché sans accents ni casse, nom affiché)
COMPOSITEURS = [
    (r"c\.? ?p\.? ?e\.? bach|carl philipp", "Carl Philipp Emanuel Bach"), (r"w\.? ?f\.? bach|wilhelm friedemann", "Wilhelm Friedemann Bach"),
    (r"j\.? ?c\.? bach|johann christian bach", "Johann Christian Bach"), (r"\bbach\b|\bbwv", "Johann Sebastian Bach"),
    (r"leopold mozart", "Leopold Mozart"), (r"mozart|\bkv? ?\d{2,3}\b", "Wolfgang Amadeus Mozart"), (r"h[aä]e?ndel|\bhwv|nireno|achilla|tolomeo|cleopatra", "Georg Friedrich Haendel"),
    (r"dvor.?ak", "Antonín Dvořák"), (r"beethoven", "Ludwig van Beethoven"), (r"telemann|\btwv", "Georg Philipp Telemann"),
    (r"mendels?sohn", "Felix Mendelssohn"), (r"moussorgsky|mussorgsky|musorgsky", "Modeste Moussorgski"), (r"tcha[iï]kovs?k|tschaikow", "Piotr Ilitch Tchaïkovski"),
    (r"\brolla\b", "Alessandro Rolla"), (r"vivaldi|\brv ?\d", "Antonio Vivaldi"), (r"elgar", "Edward Elgar"), (r"donizetti", "Gaetano Donizetti"),
    (r"pachelbel", "Johann Pachelbel"), (r"gounod", "Charles Gounod"), (r"giuliani", "Mauro Giuliani"), (r"keyper", "Franz Keyper"), (r"paganini", "Niccolò Paganini"),
    (r"haydn|\bhob\b", "Joseph Haydn"), (r"grieg", "Edvard Grieg"), (r"tarrega", "Francisco Tárrega"), (r"gossec", "François-Joseph Gossec"),
    (r"ugolino", "Vincenzo Ugolino"), (r"rieding", "Oskar Rieding"), (r"schubert|\bd\. ?\d{3}\b", "Franz Schubert"), (r"clara schumann", "Clara Schumann"), (r"schumann", "Robert Schumann"),
    (r"brahms", "Johannes Brahms"), (r"buxtehude|\bbuxwv", "Dietrich Buxtehude"), (r"m[eé]hul", "Étienne Méhul"), (r"rossini", "Gioachino Rossini"), (r"boismortier", "Joseph Bodin de Boismortier"),
    (r"delmet", "Paul Delmet"), (r"japart", "Jean Japart"), (r"sousa", "John Philip Sousa"), (r"victoria", "Tomás Luis de Victoria"), (r"tallis", "Thomas Tallis"),
    (r"purcell", "Henry Purcell"), (r"corelli", "Arcangelo Corelli"), (r"albinoni", "Tomaso Albinoni"), (r"faur[eé]", "Gabriel Fauré"), (r"debussy", "Claude Debussy"),
    (r"\bravel\b", "Maurice Ravel"), (r"satie", "Erik Satie"), (r"chopin", "Frédéric Chopin"), (r"liszt", "Franz Liszt"), (r"saint.sa[eë]ns", "Camille Saint-Saëns"),
    (r"bizet", "Georges Bizet"), (r"verdi\b", "Giuseppe Verdi"), (r"puccini", "Giacomo Puccini"), (r"wagner", "Richard Wagner"), (r"weber\b", "Carl Maria von Weber"),
    (r"fernando sor|\bf\. sor\b", "Fernando Sor"), (r"carulli", "Ferdinando Carulli"), (r"carcassi", "Matteo Carcassi"), (r"aguado", "Dionisio Aguado"), (r"monteverdi", "Claudio Monteverdi"),
    (r"palestrina", "Giovanni Pierluigi da Palestrina"), (r"byrd", "William Byrd"), (r"dowland", "John Dowland"), (r"gibbons", "Orlando Gibbons"), (r"scarlatti", "Domenico Scarlatti"),
    (r"couperin", "François Couperin"), (r"rameau", "Jean-Philippe Rameau"), (r"lully", "Jean-Baptiste Lully"), (r"boccherini", "Luigi Boccherini"), (r"hoffmeister", "Franz Anton Hoffmeister"),
    (r"stamitz", "Carl Stamitz"), (r"danzi", "Franz Danzi"), (r"joplin", "Scott Joplin"), (r"schein\b", "Johann Hermann Schein"), (r"sch[uü]tz", "Heinrich Schütz"), (r"praetorius", "Michael Praetorius"),
    (r"quantz", "Johann Joachim Quantz"), (r"loeillet", "Jean-Baptiste Loeillet"), (r"marcello", "Benedetto Marcello"), (r"sweelinck", "Jan Pieterszoon Sweelinck"), (r"biber\b", "Heinrich Biber"),
    (r"borodin", "Alexandre Borodine"), (r"rimsky", "Nikolaï Rimski-Korsakov"), (r"holst", "Gustav Holst"), (r"franck\b", "César Franck"), (r"bruckner", "Anton Bruckner"), (r"sibelius", "Jean Sibelius"),
    (r"gershwin", "George Gershwin"), (r"schmelzer", "Johann Heinrich Schmelzer"), (r"anonymous|anonyme", "Anonyme"), (r"\bblake\b", "Blake"), (r"\bhall\b", "Hall"),
]
FAMILLES = [("conducteur", "Conducteur"), ("cordes", "Cordes frottées"), ("bois", "Bois"), ("cuivres", "Cuivres"), ("clavier", "Clavier"),
            ("voix", "Voix"), ("pincees", "Cordes pincées"), ("percussions", "Percussions"), ("autre", "Ensembles et divers")]
# instrument affiché, famille, motif (mots, sans accents ni casse) ; le premier qui convient gagne
INSTRUMENTS = [
    ("Clarinette basse", 2, r"bass?.?clar\w*"), ("Trombone basse", 3, r"bass?.?trombone"), ("Saxophone", 2, r"sax\w*"), ("Cor anglais", 2, r"english.?horn|cor.?anglais|corno.?inglese"),
    ("Hautbois de chasse", 2, r"oboe.?d.?a.?caccia"), ("Hautbois d’amour", 2, r"oboe.?d.?amore"),
    ("Violon piccolo", 1, r"viol[io]no? ?piccolo"), ("Piccolo", 2, r"piccolo|petite.?flute|ottavino"), ("Flûte", 2, r"fl[aoeu]+t\w*|flute\w*|traverso|\bfl\d?\b"), ("Flûte à bec", 2, r"recorder"), ("Hautbois", 2, r"ob[oe]+\w*|hautbois\w*|\bob\d?\b"),
    ("Clarinette", 2, r"clar\w*|\bcl\d?\b"), ("Basson", 2, r"bass?oo?n\w*|fagott?\w*|\bbsn?\b|\bfg\d?\b"), ("Contrebasson", 2, r"contra.?(bassoon|fagotto)|kontrafagott"),
    ("Cor", 3, r"horn\w*|corn[io]\w*|\bcors?\b|\bcor\d\b|\bhrn\w*|\bcorno?\d"), ("Trompette", 3, r"trump\w*|trom(ba|be|bae)\b|tromba\w*|trompett?e\w*|clarin[io]\b|\btpt\d?\b|\btr\d\b"), ("Cornet", 3, r"cornett?s?\d?\b"),
    ("Trombone", 3, r"trombon\w*|posaune\w*|\btbn\d?\b"), ("Tuba", 3, r"tuba\w*|euphonium\w*|baritone\w*"),
    ("Timbales", 7, r"timpan\w*|timbal\w*|pauken"), ("Percussions", 7, r"triang\w*|piatti\w*|cassa\b|drums?\b|\w*drums\b|percussion\w*|cymbal\w*|triangle"),
    ("Violoncelle", 1, r"v(io|)lonc?ell\w*|cello\w*|celli|violonchelo|\bvc\d?\b|\bvlc\b"), ("Contrebasse", 1, r"contr[ae]?.?bass\w*|contrabb?ass\w*|kontrabass|double.?bass|violone|\bcb\b|\bdb\b"), ("Viole de gambe", 1, r"gamb\w*"),
    ("Alto", 1, r"viol[ae]s?\d?\b|viola\w*|bratsche|violetta|\bvla\d?\b|\bva\d?\b"), ("Violon", 1, r"viol[io]n\w*|vionlino|violin\w*|geige|\bvln?i?\d?\b|\bvn\d?\b|\bvl\d\b"),
    ("Continuo", 4, r"continuo|\bbc\b"), ("Orgue", 4, r"organ\w*|orgue\w*|orgel"), ("Clavecin", 4, r"clavecin|cembalo|harpsichord|keyboard|clavier\w*"), ("Piano", 4, r"piano\w*|two.?hands|klavier|\bpf\b|reduction"),
    ("Harpe", 6, r"harp[ae]?\w*"), ("Luth", 6, r"lute|luth|laute"), ("Guitare", 6, r"guit\w*|chitarra"), ("Mandoline", 6, r"mandolin\w*"),
    ("Soprano", 5, r"soprano\w*|\bdiscantus"), ("Ténor", 5, r"tenor\w*|tenore\w*"), ("Chœur", 5, r"cho(ir|r|eur|eurs|rus)\b|satb|catb|voices"), ("Voix", 5, r"voice|vocal\w*|\bvoix\b|canto|\blied\b|\bsong\b"),
    ("Contralto", 5, r"\baltus|\balto\d?\b|contralto"), ("Basse", 5, r"\bbassus|\bbass\d?\b|\bbasso?\d?\b"),
    ("Conducteur", 0, r"conduct(or|eur)|full.?score|partitur\b|partitura|\bscore|orchestra\b|pocket|study.?score|quatuor|quartet\b|partiturina"),
    ("Cordes", 1, r"strings?\b"), ("Cuivres", 3, r"brass\b"), ("Bois", 2, r"wood\w*"),
]
INSTRUMENTS = [(n, f, re.compile(r"(?<![a-z])(?:" + m + ")")) for n, f, m in INSTRUMENTS]
COMPOSITEURS = [(re.compile(m), n) for m, n in COMPOSITEURS]
RE_MVT = re.compile(r"(?:mvt?|mov(?:ement)?|movt)[ ._-]*(\d+|[ivx]+)\b")
ROMAINS = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7}


# ce que ni DOCINFO ni le nom de fichier ne disent, lu à l'œil sur la première page : (motif sur l'identifiant, champs)
A_LA_MAIN = [
    (r"^harpa(andantino|rondeu)$", {"titre": "Concerto in C for Flute and Harp", "compositeur": "Wolfgang Amadeus Mozart", "instrument": "Harpe", "famille": 6, "opus": "K 299"}),
    (r"^bassoon$", {"titre": "Concerto for Bassoon and Orchestra in B-flat major", "compositeur": "Wolfgang Amadeus Mozart", "opus": "K 191"}),
    (r"^op10$", {"titre": "String quartets Op. 10 (couverture)", "compositeur": "Wolfgang Amadeus Mozart", "opus": "Op 10"}),
    (r"^tchai-op35$", {"titre": "Violin Concerto in D Major (couverture)", "opus": "Op 35"}),
    (r"^(letter-)?part[1-9]$", {"titre": "Giulio Cesare in Egitto", "compositeur": "Georg Friedrich Haendel", "instrument": "Conducteur", "famille": 0}),
    (r"^elgar-[sabt]\d$|^elgar-skupne", {"instrument": "Chœur", "famille": 5}), (r"^tallis", {"instrument": "Chœur", "famille": 5}),
    (r"-hands", {"instrument": "Piano à quatre mains", "famille": 4}), (r"^(autumn|winter|spring|summer)-solo$", {"instrument": "Violon solo", "famille": 1}),
    (r"french-suite|^bwv-8\d\d", {"instrument": "Clavecin", "famille": 4}), (r"chopin", {"instrument": "Piano", "famille": 4}), (r"^bwv1007", {"instrument": "Violoncelle", "famille": 1}),
    (r"^tenthregbells", {"instrument": "Cloches", "famille": 7}), (r"^tenthregbasses", {"instrument": "Basses", "famille": 3}), (r"^basse$", {"instrument": "Basse d’orchestre", "famille": 1}),
    (r"^wiegenlied$|^ansylvia", {"instrument": "Voix et piano", "famille": 5}), (r"^mozartwa-kv525-mov|^mvt\d|^dvorak-o96", {"instrument": "Conducteur", "famille": 0}),
    (r"^dvoraksymph7-(conductor|pocket)$", {"titre": "Symphony nr 7", "opus": "Op 70"}), (r"^grossecaisse", {"instrument": "Grosse caisse", "famille": 7}), (r"^violincello|^mozartwa-kv488-score", {}),
    (r"^bach-french-suite-3-", {"suite": "Suite française n° 3"}),
    (r"^mozart-kv488$", {"titre": "Piano Concerto 23 in A major", "opus": "KV 488"}), (r"^mozartwa-kv525$", {"titre": "Eine Kleine Nachtmusik", "opus": "K 525"}),
    (r"^buxwv4-score", {"titre": "Alles was ihr tut"}), (r"^buxwv69-score", {"titre": "Laudate pueri Dominum"}), (r"^gloriainexcelsisdeo-score", {"titre": "Gloria in Excelsis Deo"}),
    (r"^ninegermanarias-score", {"titre": "Nine German Arias"}), (r"^membrajesunostri-score", {"titre": "Membra Jesu nostri"}), (r"^sonataduodecima-score", {"titre": "Sonata XII"}),
    (r"^bwv1055-conductor", {"titre": "Keyboard Concerto Nº 4"}), (r"^mozart-hrn3", {"titre": "Konzert Nr. 3 Es dur", "opus": "K 447"}), (r"^bach-air", {"titre": "Air", "opus": "BWV 1068"}),
    (r"^premier-balet-de-village", {"titre": "Premier Balet de Village"}), (r"^elgar", {"opus": "Op 53"}),
    (r"canons.*-alto$", {"instrument": "Alto", "famille": 1}),
    (r"dvorakamericanquartet-voix[12]$", {"instrument": "Violon", "famille": 1}), (r"dvorakamericanquartet-voix3$", {"instrument": "Alto", "famille": 1, "partie": "Alto"}),
    (r"dvorakamericanquartet-voix4$", {"instrument": "Violoncelle", "famille": 1, "partie": "Violoncelle"}),
]


# Titres français : motif sur le titre gravé → titre affiché ({1} = groupe 1). Le titre gravé reste affiché à côté.
TITRES = [(re.compile(m, re.I), f) for m, f in [
    (r"tenth regiment march", "Marche du dixième régiment"), (r"^the magic flute", "La Flûte enchantée"), (r"symphony no\. 9 in e minor", "Symphonie n° 9 en mi mineur « Du Nouveau Monde »"),
    (r"^psalm 42", "Psaume 42"), (r"^symphony nr\.? 7", "Symphonie n° 7 en ré mineur"), (r"there is sweet music", "Il est une douce musique"), (r"hallelujah chorus", "Chœur de l’Alléluia (Le Messie)"),
    (r"second sett of six duetts", "Second recueil de six duos pour violon et alto"), (r"^giulio cesare", "Jules César en Égypte"), (r"fairest of the fair", "La Plus Belle des belles (marche)"),
    (r"keyboard partita in e minor", "Partita pour clavier en mi mineur"), (r"keyboard partita in a minor", "Partita pour clavier en la mineur"), (r"piano concerto 23", "Concerto pour piano n° 23 en la majeur"),
    (r"symphony nr\. 18", "Symphonie n° 18 en fa majeur"), (r"masonic funeral", "Musique funèbre maçonnique"), (r"sommernachtstraum", "Le Songe d’une nuit d’été"), (r"^string quartet no\.12", "Quatuor à cordes n° 12 « Américain »"),
    (r"^serenade in d", "Sérénade en ré"), (r"kleine nachtmusik", "Une petite musique de nuit"), (r"andante in c major", "Andante en do majeur"), (r"^octet", "Octuor à cordes"), (r"die freude reget", "La joie s’éveille"),
    (r"brandenburg concerto no\. (\d)", "Concerto brandebourgeois n° {1}"), (r"^violin concerto in d major", "Concerto pour violon en ré majeur"), (r"^et[uü]de f-moll|^etüde f-moll", "Étude en fa mineur"),
    (r"4 violini concertati", "Concerto pour quatre violons"), (r"flute and harp", "Concerto pour flûte et harpe en do majeur"), (r"^anitra", "La Danse d’Anitra"), (r"la primavera", "Le Printemps"), (r"l'inverno", "L’Hiver"), (r"^estate", "L’Été"), (r"^autumno", "L’Automne"),
    (r"horn concerto ?in e major,? k\. ?495|concerto in e major, k\. 495", "Concerto pour cor en mi bémol majeur, K. 495"), (r"k\. ?447|konzert nr\. 3 es dur", "Concerto pour cor n° 3 en mi bémol majeur, K. 447"), (r"k\. ?417", "Concerto pour cor en mi bémol majeur, K. 417"), (r"horn in d major", "Concerto pour cor en ré majeur, K. 412"),
    (r"sei duetti|6 duetti", "Six duos pour deux altos"), (r"^quintet kv", "Quintette avec clarinette, KV 581"), (r"concerto in g minor", "Concerto en sol mineur"), (r"geliebter jesu", "Air « Geliebter Jesu »"),
    (r"adagio e fuga", "Adagio et fugue en do mineur"), (r"^trio in e-flat", "Trio en mi bémol majeur « Les Quilles »"), (r"quartet nr\. 18 in e minor", "Quatuor à cordes n° 18 en mi mineur"),
    (r"kv\. 465", "Quatuor n° 19 « Les Dissonances », KV 465"), (r"kv\. 458", "Quatuor n° 17 « La Chasse », KV 458"), (r"kv\. (\d+) \(nr\. (\d+)\)", "Quatuor à cordes n° {2}, KV {1}"), (r"^quartet n° ?14", "Quatuor n° 14"), (r"sonata â iv", "Sonate à quatre violons"),
    (r"piano quartet kv ?478", "Quatuor avec piano en sol mineur, KV 478"), (r"^passacaglia", "Passacaille"), (r"^ouvert[uü]re|^overture", "Ouverture"), (r"^gigue$", "Gigue"), (r"l'estro armonico", "L’Estro armonico, op. 3"),
    (r"keyboard concerto nº 4", "Concerto pour clavier n° 4"), (r"f[uü]nftes quartett", "Cinquième quatuor"), (r"fugue in g minor", "Fugue en sol mineur, KV 401"), (r"drei equali", "Trois Equali pour quatre trombones"),
    (r"^divertimento in b", "Divertimento en si bémol majeur"), (r"^concerto in d minor", "Concerto en ré mineur"), (r"deh vieni alla finestra", "Canzonetta de Don Giovanni"), (r"canon per 3 violini", "Canon à trois violons et basse"),
    (r"symphony no\. 3 ?in e", "Symphonie n° 3 « Héroïque »"), (r"orchestral suite number 3|^air$", "Air de la Suite n° 3"), (r"^wiegenlied", "Berceuse"), (r"suite 1 for cello", "Suite n° 1 pour violoncelle seul"),
    (r"sonate for violin and piano k 379", "Sonate pour violon et piano, K 379"), (r"auf dem strom", "Sur le fleuve"), (r"^an sylvia", "À Sylvia"), (r"sonata for violin and piano hwv (\d+)", "Sonate pour violon et piano, HWV {1}"), (r"^sonata xii", "Sonate XII"),
    (r"^sonata no\. 10 in a", "Sonate n° 10 en la"), (r"^string quartet in e-flat", "Quatuor à cordes en mi bémol majeur"), (r"string quartets op\. 10", "Quatuors à cordes op. 10 (couverture)"), (r"aase's death", "La Mort d’Åse"),
    (r"french suite 3$", "Suite française n° 3"), (r"french suite v: bourr.e", "Suite française n° 5 : Bourrée"), (r"french suite v: (\w+)", "Suite française n° 5 : {1}"), (r"french suite vi: (.+)", "Suite française n° 6 : {1}"), (r"^horn quintet", "Quintette avec cor, K. 407"),
    (r"concert in h moll|^sonate h moll", "{0}"), (r"^b minor mass", "Messe en si mineur : Quoniam tu solus sanctus"), (r"nine german arias", "Neuf airs allemands"), (r"alles was ihr tut", "Tout ce que vous faites (Alles was ihr tut)"),
    (r"concerto per mandolino", "Concerto pour mandoline, deux violons et basse"), (r"trio a due mandolini", "Trio pour deux mandolines et basse"), (r"bassoon and orchestra", "Concerto pour basson en si bémol majeur"), (r"^partita ([iv]+)$", "Partita {1}"),
    (r"pianowith horn|piano with horn", "Sonate pour piano et cor, op. 17"), (r"^14 kanons", "Quatorze canons (Goldberg)"), (r"künft'ger zeiten", "Künft’ger Zeiten eitler Kummer"), (r"^menuet bwv", "Menuets BWV Anh. 114 à 116"),
    (r"^concerto in e major", "Concerto en mi majeur"), (r"premier balet", "Premier Ballet de village"), (r"^canzonetta", "Canzonetta"),
]]
TABLEAUX = {"gnomus": "Gnomus", "il-vecchio-castello": "Il vecchio castello", "tuileries": "Tuileries", "bydlo": "Bydło", "ballet": "Ballet des poussins dans leurs coques", "two-jews": "Deux juifs, l’un riche et l’autre pauvre",
            "limoges": "Limoges, le marché", "catacombae": "Catacombes", "baba": "La cabane sur des pattes de poule", "great-gate": "La grande porte de Kiev", "pictures-at-an-exhibition-all": "recueil complet"}


def titre_fr(d, ident):
    if d["compositeur"].startswith("Modeste"):
        nom = TABLEAUX.get(ident) or ("Promenade " + re.sub(r"\D", "", ident) if "promenade" in ident else "Promenade")
        return "Tableaux d’une exposition : " + nom
    if d.get("suite"):
        return d.pop("suite") + " : " + d["titre"].replace("Anglaise", "Anglaise (Gavotte)")
    for m, f in TITRES:
        x = m.search(d["titre"])
        if x:
            return f.format(x.group(0), *[(g[:1].upper() + g[1:]) if g else "" for g in x.groups()])
    return d["titre"]


def plat(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[_\-–—/]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s))).strip().lower()


def decoller(s):
    """« StringQuartetsOp.10 » → « String Quartets Op. 10 » (les polices dvips n'écrivent pas les espaces)."""
    s = re.sub(r"\s+", " ", s).strip()
    if re.fullmatch(r"(?:\S ){4,}\S\.?", s):      # « H A N D E L » : lettres espacées
        s = s.replace(" ", "")
    if s.count(" ") < len(s) / 14:
        s = re.sub(r"(?<=[a-zà-ÿ])(?=[A-ZÀ-Þ(])", " ", s)
        s = re.sub(r"(?<=[A-Za-z][,.])(?=[A-Z0-9])", " ", s)
        s = re.sub(r"(?<=[a-z])(?=\d)", " ", s)
    s = re.sub(r"(?<=[a-z])(?=I{1,3}$)", " ", s)
    s = re.sub(r"(?<=[a-z\d])in (?=[A-G]\b|[A-G]M)", " in ", s)
    s = re.sub(r"\b([A-G])(?=(Major|Minor|major|minor)\b)", r"\1 ", s)
    return s.strip(" -–—")


def oeuvre(o, r):
    """→ {titre, partie, compositeur, famille, instrument, mvt}"""
    inf = r["infos"]
    H = r["taille"][1]
    tete = sorted((t for t in r["entete"] if t[1] > H * .7 and any(c.isalpha() for c in t[3]) and "@" not in t[3] and "http" not in t[3]), key=lambda t: (-t[1], t[0]))
    grand = max((t[2] for t in tete), default=0)
    titre = inf.get("Title") or ""
    if not re.search(r"[A-Za-zÀ-ÿ]{3}", titre):
        L = sorted((t for t in tete if len(decoller(t[3])) > 3), key=lambda t: -round(t[2]))
        titre = next((t[3] for t in L if t[2] >= 10 and not re.fullmatch(r".*(bach|handel|buxtehude|schmelzer|mozart)", plat(decoller(t[3])))), "")
    titre = decoller(titre) or o["nom"].replace("_", " ")
    haut = [decoller(t[3]) for t in tete[:9] if t[3] != titre]
    # le nom de fichier prime (il nomme la partie), puis l'instrument de DOCINFO, le sous-titre, la première page
    comp = None
    for source in (inf.get("Composer"), titre, " | ".join(haut), o["nom"], " | ".join(decoller(t[3]) for t in r["entete"])):
        p = plat(source or "")
        comp = next((n for m, n in COMPOSITEURS if m.search(p)), None)
        if comp:
            break
    inst = None
    vus = {n for t in haut for n, f, m in INSTRUMENTS if m.search(plat(t))}
    for source in [o["nom"], inf.get("Instrument"), inf.get("Subtitle")] + (["score"] if len(vus) > 2 else haut[:4]):
        p = plat(source or "")
        p = re.sub(r"(?<=[a-z])\d+|(?<=[a-z])(?:i{1,3})(?= |$)", " ", p) if source == o["nom"] else p
        inst = next(((n, f) for n, f, m in INSTRUMENTS if m.search(p)), None)
        if inst:
            break
    inst = inst or ("", 8)
    p = plat(o["nom"])
    m = re.search(r"(?:" + "|".join(["violon", "violin", "viol", "voix", "cor", "horn", "corno", "flute", "oboe", "oboi", "clarinet", "clarinette", "bassoon", "basson", "trompette", "tromba", "trumpet", "trombone", "viola", "hautbois", "fagotto", "flauto", "clarinetto", "cello", "part", "tenor", "bass", "soprano", "alto", "vl"]) + r")[a-z]{0,3} ?(\d|i{1,3})(?![a-z0-9])", p)
    num = (ROMAINS.get(m.group(1)) or int(m.group(1))) if m else 0
    mv = RE_MVT.search(p)
    mvt = (ROMAINS.get(mv.group(1)) or (int(mv.group(1)) if mv.group(1).isdigit() else 0)) if mv else 0
    partie = (inst[0] + (f" {num}" if num and num < 9 else "")) if inst[0] else (f"Partie {num}" if num else "")
    opus = re.search(r"\b(BWV|BuxWV|HWV|RV|KV?|TWV|Op|Hob|D)\b[. ]*(?:Anh\. ?)?(\d[\d:/a-z.]*)", " | ".join([titre] + haut + [inf.get("Subtitle", "")]))
    d = {"titre": titre[:90], "partie": partie, "compositeur": comp or "Compositeur non indiqué", "famille": inst[1], "instrument": inst[0],
            "mvt": mvt, "opus": (opus.group(1) + " " + opus.group(2).rstrip(".")) if opus else ""}
    for motif, champs in A_LA_MAIN:
        if re.search(motif, o.get("id", "")):
            d.update(champs)
            if "partie" not in champs and d["instrument"]:
                d["partie"] = d["instrument"] + (f" {num}" if num and d["famille"] == 1 else "")
    if d["titre"] == "Giulio Cesare in Egitto":
        d["partie"] = f"Conducteur, cahier {num or o['id'][-1]}"
        d["opus"] = "HWV 17"
    if d["compositeur"].startswith("Modeste"):
        d.update(instrument="Piano", famille=4, partie="Piano")
    d["fr"] = titre_fr(d, o.get("id", ""))
    return d


def test():
    assert decoller("StringQuartetsOp.10") == "String Quartets Op. 10" and decoller("Canon per 3 violini") == "Canon per 3 violini" and decoller("H A N D E L") == "HANDEL"
    b = {"infos": {"Title": "Canon", "Composer": "J. Pachelbel"}, "entete": [], "taille": [595, 842]}
    x = oeuvre({"nom": "Canon_Violino2"}, b)
    assert (x["partie"], x["compositeur"], x["famille"]) == ("Violon 2", "Johann Pachelbel", 1), x
    for nom, att in {"horn1inf": "Cor", "cor2": "Cor", "bwv0036b-conductor": "Conducteur", "k581-violin1": "Violon", "strings-viola": "Alto", "Oboe_da_caccia": "Hautbois de chasse", "contrabass": "Contrebasse",
                     "violone-score": "Contrebasse", "winter-score": "Conducteur", "triangolopart": "Percussions", "brass-horn3": "Cor", "violoncello": "Violoncelle", "Trombone_1": "Trombone", "timpani": "Timbales", "tromba": "Trompette", "Violin_Piccolo": "Violon piccolo", "clarinet-in-a": "Clarinette"}.items():
        y = oeuvre({"nom": nom}, b)
        assert y["instrument"] == att, (nom, y)
    print("oeuvres.py : auto-test réussi")


def toutes():
    res = []
    for o in partitions.lister():
        r = partitions.lire(o["id"])
        res.append(dict(o, **r, **oeuvre(o, r)))
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    test()
    from collections import Counter
    T = toutes()
    if "liste" in sys.argv:
        for o in T:
            print(o["id"], "|", o["titre"], "|", o["partie"], "|", o["opus"], "|", o["compositeur"], "|", o["mvt"] or "")
    print(Counter(FAMILLES[o["famille"]][1] for o in T))
    print(Counter(o["compositeur"] for o in T).most_common(90))
    for o in T:
        if o["compositeur"].startswith("Compositeur") or o["famille"] == 8 or o["fr"] == o["titre"]:
            print(o["id"], "|", o["titre"], "|", o["partie"], "|", o["compositeur"])
