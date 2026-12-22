# -*- coding: utf-8 -*-
"""Mini-interpréteur PostScript : exécute une partition .ps (jamais modifiée), écrit un PDF vectoriel et relève ce qu'elle dessine.

    from postscript import Interprete
    it = Interprete(octets); it.executer(); it.pdf(chemin); it.pages[k]["ops"]; it.infos

Couvre ce qu'emploient LilyPond 2.8 à 2.19 (polices CFF, Type 1, Type 42), les EPS incorporés, et dvips / pswrite (polices Type 3).
Les glyphes gardent leur nom PostScript (noteheads.s2, clefs.G…) : c'est ce qui permet de lire les vraies notes.
"""
import base64
import math
import re
import struct
import zlib
from types import MethodType

BLANC = rb"\x00\t\n\x0c\r "
TOK = re.compile(
    rb"%[^\r\n]*|\((?:[^()\\]|\\.|\((?:[^()\\]|\\.|\((?:[^()\\]|\\.)*\))*\))*\)|<<|>>|<~.*?~>|<[0-9A-Fa-f\s]*>|[{}\[\]]|//?[^" + BLANC + rb"()<>\[\]{}/%]*|[^"
    + BLANC + rb"()<>\[\]{}/%]+", re.S)
ECHAP = re.compile(rb"\\(\r\n|[0-7]{1,3}|.)", re.S)
ECH = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"\n": b"", b"\r": b"", b"\r\n": b""}


class Nom(str):
    """Nom littéral (/nom) ; un nom exécutable est une str simple."""
    __slots__ = ()


class Proc(list):
    __slots__ = ()


class Chaine:
    """Chaîne PostScript modifiable."""
    __slots__ = ("b",)

    def __init__(self, b):
        self.b = bytearray(b)


class Flux:
    """Données d'un filtre (ASCII85, CCITT), décodées à la première lecture : le programme a pu avancer entre-temps."""
    __slots__ = ("b", "i")

    def __init__(self, b):
        self.b, self.i = b, 0

    def lire(self, n=None):
        if callable(self.b):
            self.b = self.b()
        if n is None:
            return self.b
        v = self.b[self.i:self.i + n]
        self.i += n
        return v


def fax(b, w, h):
    """CCITT groupe 4 → bits, par l'en-tête TIFF minimal que Pillow sait lire."""
    import io
    from PIL import Image
    tags = [(256, 4, w), (257, 4, h), (258, 3, 1), (259, 3, 4), (262, 3, 1), (273, 4, 8 + 2 + 8 * 12 + 4), (278, 4, h), (279, 4, len(b))]
    t = b"II*\0" + struct.pack("<I", 8) + struct.pack("<H", 8) + b"".join(struct.pack("<HHII", c, k, 1, v) for c, k, v in tags) + b"\0" * 4 + b
    try:
        return Image.open(io.BytesIO(t)).convert("1").tobytes()
    except OSError:
        return bytes((w + 7) // 8 * h)


class Police:
    __slots__ = ("nom", "m", "d")   # nom, matrice, dictionnaire (Type 3) ou None

    def __init__(self, nom, m, d=None):
        self.nom, self.m, self.d = nom, m, d


class Marque:
    pass


MARK, NUL = Marque(), Marque()


class Sortie(Exception):
    pass


class Arret(Exception):
    pass


class Fin(Exception):
    pass


def echappe(b):
    if b"\\" not in b:
        return b
    return ECHAP.sub(lambda m: ECH[m[1]] if m[1] in ECH else bytes([int(m[1], 8) & 255]) if m[1][:1] in b"01234567" else m[1], b)


def nombre(t):
    try:
        return int(t)
    except ValueError:
        try:
            v = float(t)
            return v if math.isfinite(v) else None
        except ValueError:
            m = re.fullmatch(rb"(\d+)#([0-9A-Za-z]+)", t)
            return int(m[2], int(m[1])) if m else None


def mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def inverse(m):
    d = m[0] * m[3] - m[1] * m[2] or 1e-12
    return (m[3] / d, -m[1] / d, -m[2] / d, m[0] / d, (m[2] * m[5] - m[3] * m[4]) / d, (m[1] * m[4] - m[0] * m[5]) / d)


IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
f3 = lambda v: ("%.3f" % v).rstrip("0").rstrip(".") if v else "0"

# noms des glyphes de l'encodage standard (polices non incorporées et chaînes « show »)
STD = {i: n for i, n in enumerate(
    "space exclam quotedbl numbersign dollar percent ampersand quoteright parenleft parenright asterisk plus comma hyphen period slash zero one two three four five six "
    "seven eight nine colon semicolon less equal greater question at A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash bracketright asciicircum "
    "underscore quoteleft a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright asciitilde".split(), 32)}


class Etat:
    __slots__ = ("ctm", "lw", "cap", "join", "dash", "mitre", "col", "police", "chemin", "cp", "deb", "clip", "ecrit")

    def copie(self):
        e = Etat()
        for k in Etat.__slots__:
            setattr(e, k, getattr(self, k))
        e.chemin = self.chemin[:]
        return e


class Interprete:
    def __init__(self, donnees):
        self.polices, self.infos, self.pages, self.erreurs = {}, {}, [], {}
        self.usages, self.images, self._inv = {}, {}, None
        m = re.search(rb"%%DocumentMedia: *\S+ +([\d.]+) +([\d.]+)", donnees[:6000]) or None
        b = re.search(rb"%%BoundingBox: *(-?\d+) +(-?\d+) +(\d+) +(\d+)", donnees[:6000])
        self.taille = (float(m[1]), float(m[2])) if m else (float(b[3]), float(b[4])) if b and int(b[3]) > 100 else (595.28, 841.89)
        self.src = self._extraire_polices(donnees)
        self.tex, self.t3 = b"TeXDict begin" in donnees[:60000], {}
        self.pos = 0
        self.st, self.cache = [], {}
        self.sys = {}
        for n in dir(self):
            if n.startswith("op_"):
                self.sys[n[3:]] = getattr(self, n)
        for ps, py in (("def", "define"), ("if", "si"), ("ifelse", "sisinon"), ("for", "pour"), ("and", "et"), ("or", "ou"), ("not", "non"), ("exec", "execu"), ("begin", "debut"),
                       ("[", "marque"), ("mark", "marque"), ("]", "tableau"), ("<<", "marque"), (">>", "dictio"), ("=", "pop"), ("==", "pop"), ("print", "pop"), ("in", "pop")):
            self.sys[ps] = getattr(self, "op_" + py)
        for vide in "setstrokeadjust setoverprint setflat setscreen settransfer setundercolorremoval setblackgeneration sethalftone setobjectformat setvmthreshold setglobal".split():
            self.sys[vide] = self.op_pop
        for rien in "a4 letter flush initclip erasepage readonly executeonly noaccess vmreclaim_ cvlit_ setcachedevice2".split():
            self.sys[rien] = self.op_rien
        self.sys.update({"true": True, "false": False, "null": NUL, "languagelevel": 2, "StandardEncoding": [Nom(STD.get(i, ".notdef")) for i in range(256)],
                         "ISOLatin1Encoding": [Nom(STD.get(i, ".notdef")) for i in range(256)], "product": Chaine(b"mini"), "version": Chaine(b"1")})
        self.sys["systemdict"] = self.sys
        self.user, self.fontdir = {}, {}
        self.sys["userdict"], self.sys["globaldict"], self.sys["statusdict"], self.sys["errordict"], self.sys["$error"] = self.user, {}, {}, {}, {}
        self.sys["FontDirectory"] = self.fontdir
        self.ds = [self.sys, {}, self.user]
        self.pile_g = []
        self._init_gs()
        self._page()

    # ------------------------------------------------------------ polices incorporées
    def _extraire_polices(self, d):
        """Retire les blocs de police du programme et les garde bruts : ils iront tels quels dans le PDF."""
        morceaux, i = [], 0
        for m in re.finditer(rb"%%BeginFont:?[^\r\n]*[\r\n]+", d):
            if m.start() < i:
                continue
            f = self._fin_police(d, m.end())
            bloc = d[m.end():f]
            for c in re.finditer(rb"/([^\s/]+)\s+(\d+)\s+StartData ", bloc):
                self.polices.setdefault(c[1].decode("latin1"), ("CFF", bloc[c.end():c.end() + int(c[2])]))
            k = bloc.find(b"currentfile eexec")
            if k >= 0:
                n = re.search(rb"/FontName\s*/(\S+)", bloc)
                deb = max(0, bloc.find(b"%!"))
                e = k + len(b"currentfile eexec")
                while bloc[e:e + 1] in b"\r\n ":
                    e += 1
                z = re.search(rb"(?:0{40,}\s*)+cleartomark", bloc[e:])
                corps = bloc[e:e + z.start()] if z else bloc[e:]
                if re.fullmatch(rb"[0-9A-Fa-f\s]*", corps[:200]):
                    h = re.sub(rb"[^0-9A-Fa-f]", b"", corps)
                    corps = bytes.fromhex(h[:len(h) // 2 * 2].decode())
                self.polices.setdefault(n[1].decode("latin1"), ("T1", bloc[deb:e], corps))
            k = bloc.find(b"/sfnts")
            if k >= 0:
                n = re.search(rb"/FontName\s*/(\S+)", bloc)
                fin = bloc.find(b"]", k)
                sf = b""
                for h in re.findall(rb"<([0-9A-Fa-f\s]*)>", bloc[k:fin]):
                    o = bytes.fromhex(re.sub(rb"\s", b"", h).decode())
                    sf += o[:-1] if len(o) % 2 else o
                cs = bloc.find(b"/CharStrings", fin)
                gid = {a.decode("latin1") or b_.decode("latin1"): int(g) for a, b_, g in re.findall(rb"(?:\(([^)]*)\) cvn|/(\S+))\s+(\d+) def", bloc[cs:])}
                self.polices.setdefault(n[1].decode("latin1"), ("T42", sf, gid))
            morceaux.append(d[i:m.start()])
            i = f
        morceaux.append(d[i:])
        return b"\n".join(morceaux)

    @staticmethod
    def _fin_police(d, i):
        """Fin du bloc : le %%EndFont qui suit les données binaires éventuelles."""
        while True:
            f = d.find(b"%%EndFont", i)
            s = re.compile(rb"\s(\d+)\s+StartData ").search(d, i, f if f > 0 else len(d))
            if not s:
                return f + 9 if f > 0 else len(d)
            i = s.end() + int(s[1])

    # ------------------------------------------------------------ état graphique et pages
    def _init_gs(self):
        g = self.g = Etat()
        g.ctm, g.lw, g.cap, g.join, g.dash, g.mitre, g.col = IDENT, 1.0, 0, 0, ((), 0), 10.0, (0.0,)
        g.police, g.chemin, g.cp, g.deb, g.clip, g.ecrit = None, [], None, None, 0, ()

    def _page(self):
        self.out, self.q = [], 0
        self.ops = []

    def _utile(self):
        """Une page compte si elle porte autre chose que des q / Q (les glyphes sont des tuples)."""
        return any(type(l) is tuple or l not in ("q", "Q") for l in self.out)

    # ------------------------------------------------------------ exécution
    def jetons(self):
        """Objets du programme, un à un ; self.pos suit la lecture (currentfile)."""
        src, cache, pile = self.src, self.cache, []
        balaye = TOK.scanner(src, self.pos).search
        while True:
            m = balaye()
            if not m:
                return
            t = m.group()
            o = cache.get(t)
            if o is None:
                c = t[:1]
                if c == b"%":
                    continue
                if c == b"{":
                    pile.append(Proc())
                    continue
                if c == b"}":
                    if not pile:
                        continue
                    o = pile.pop()
                    if pile:
                        pile[-1].append(o)
                    else:
                        self.pos = m.end()
                        yield o
                    continue
                if c == b"(":
                    o = Chaine(echappe(t[1:-1]))
                elif c == b"<" and t[:2] != b"<<":
                    h = re.sub(rb"[^0-9A-Fa-f]", b"", t)
                    o = Chaine(bytes.fromhex((h + b"0" * (len(h) % 2)).decode()))
                else:
                    if c == b"/":
                        o = Nom(t[1:].decode("latin1")) if t[:2] != b"//" else t[2:].decode("latin1")
                    else:
                        o = nombre(t) if c in b"0123456789+-." else None
                        if o is None:
                            o = t.decode("latin1")
                    cache[t] = o
            if pile:
                pile[-1].append(o)
            else:
                self.pos = m.end()
                yield o
                if self.saut is not None:      # currentfile a consommé des octets
                    balaye = TOK.scanner(src, self.saut).search
                    self.saut = None

    saut = None

    def executer(self):
        st = self.st
        for o in self.jetons():
            if type(o) is str:
                try:
                    self.nom(o)
                except Fin:
                    break
                except (Sortie, Arret):
                    pass
                except (IndexError, TypeError, KeyError, ValueError, AttributeError, ZeroDivisionError, RecursionError) as e:
                    k = f"{o}: {type(e).__name__} {e}"[:90]
                    self.erreurs[k] = self.erreurs.get(k, 0) + 1
            else:
                st.append(o)
        if self._utile():
            self.op_showpage()

    def nom(self, n):
        for d in reversed(self.ds):
            if n in d:
                v = d[n]
                break
        else:
            raise KeyError("indéfini")
        t = type(v)
        if t is Proc:
            self.appel(v)
        elif t is MethodType:
            v()
        else:
            self.st.append(v)

    def appel(self, p):
        st, ds = self.st, self.ds
        for o in p:
            t = type(o)
            if t is str:
                for d in reversed(ds):
                    if o in d:
                        v = d[o]
                        break
                else:
                    raise KeyError("indéfini " + o)
                t = type(v)
                if t is Proc:
                    self.appel(v)
                elif t is MethodType:
                    v()
                else:
                    st.append(v)
            elif t is MethodType:
                o()
            else:
                st.append(o)

    def faire(self, o):
        t = type(o)
        if t is Proc:
            self.appel(o)
        elif t is str:
            self.nom(o)
        elif t is MethodType:
            o()
        else:
            self.st.append(o)

    # ------------------------------------------------------------ pile, dictionnaires, contrôle
    def op_rien(self): pass
    def op_pop(self): self.st.pop()
    def op_exch(self): s = self.st; s[-1], s[-2] = s[-2], s[-1]
    def op_dup(self): self.st.append(self.st[-1])
    def op_clear(self): self.st.clear()
    def op_count(self): self.st.append(len(self.st))
    def op_marque(self): self.st.append(MARK)

    def _mark(self):
        s = self.st
        i = len(s) - 1
        while s[i] is not MARK:
            i -= 1
            if i < 0:
                raise IndexError("pas de marque")
        return i

    def op_counttomark(self): self.st.append(len(self.st) - 1 - self._mark())
    def op_cleartomark(self): del self.st[self._mark():]

    def op_tableau(self):
        i = self._mark()
        self.st[i:] = [self.st[i + 1:]]

    def op_dictio(self):
        i = self._mark()
        v = self.st[i + 1:]
        self.st[i:] = [{self._cle(v[k]): v[k + 1] for k in range(0, len(v) - 1, 2)}]

    @staticmethod
    def _cle(k):
        return str(k) if isinstance(k, str) else k.b.decode("latin1") if type(k) is Chaine else k

    def op_index(self): s = self.st; s[-1] = s[-2 - int(s[-1])]

    def op_copy(self):
        n = self.st.pop()
        if type(n) is int:
            if n:
                self.st.extend(self.st[-n:])
        elif isinstance(n, list):
            a = self.st.pop()
            n[:len(a)] = a
            self.st.append(n[:len(a)])
        elif isinstance(n, dict):
            n.update(self.st.pop())
            self.st.append(n)
        elif type(n) is Chaine:
            a = self.st.pop()
            n.b[:len(a.b)] = a.b
            self.st.append(Chaine(a.b))

    def op_roll(self):
        s = self.st
        j, n = int(s.pop()), int(s.pop())
        if n > 0:
            j %= n
            if j:
                a = s[-n:]
                s[-n:] = a[-j:] + a[:-j]

    def op_define(self):
        s = self.st
        v = s.pop()
        self.ds[-1][self._cle(s.pop())] = v

    def op_store(self):
        v = self.st.pop()
        k = self._cle(self.st.pop())
        for d in reversed(self.ds):
            if k in d:
                d[k] = v
                return
        self.ds[-1][k] = v

    def op_load(self):
        k = self._cle(self.st.pop())
        for d in reversed(self.ds):
            if k in d:
                self.st.append(d[k])
                return
        raise KeyError("load " + str(k))

    def op_where(self):
        k = self._cle(self.st.pop())
        for d in reversed(self.ds):
            if k in d:
                self.st += [d, True]
                return
        self.st.append(False)

    def op_known(self):
        k = self._cle(self.st.pop())
        self.st.append(k in self.st.pop())

    def op_undef(self):
        k = self._cle(self.st.pop())
        self.st.pop().pop(k, None)

    def op_dict(self): self.st[-1] = {}
    def op_debut(self): self.ds.append(self.st.pop())

    def op_end(self):
        if len(self.ds) > 3:
            self.ds.pop()

    def op_currentdict(self): self.st.append(self.ds[-1])
    def op_countdictstack(self): self.st.append(len(self.ds))
    def op_maxlength(self): self.st[-1] = 1000

    def op_bind(self):
        """Résout une fois pour toutes les opérateurs : gros gain de vitesse, même résultat."""
        def lier(p):
            for i, o in enumerate(p):
                t = type(o)
                if t is str:
                    for d in reversed(self.ds):
                        if o in d:
                            if type(d[o]) is MethodType:
                                p[i] = d[o]
                            break
                elif t is Proc:
                    lier(o)
        if type(self.st[-1]) is Proc:
            lier(self.st[-1])

    def op_execu(self): self.faire(self.st.pop())

    def op_si(self):
        p = self.st.pop()
        if self.st.pop():
            self.faire(p)

    def op_sisinon(self):
        b, a = self.st.pop(), self.st.pop()
        self.faire(a if self.st.pop() else b)

    def op_repeat(self):
        p, n = self.st.pop(), int(self.st.pop())
        try:
            for _ in range(n):
                self.appel(p)
        except Sortie:
            pass

    def op_pour(self):
        p, fin, pas, i = self.st.pop(), self.st.pop(), self.st.pop(), self.st.pop()
        try:
            while (i <= fin) if pas > 0 else (i >= fin):
                self.st.append(i)
                self.appel(p)
                i += pas
        except Sortie:
            pass

    def op_forall(self):
        p, o = self.st.pop(), self.st.pop()
        try:
            if isinstance(o, dict):
                for k, v in list(o.items()):
                    self.st += [Nom(k) if isinstance(k, str) else k, v]
                    self.appel(p)
            else:
                for v in (list(o.b) if type(o) is Chaine else list(o)):
                    self.st.append(v)
                    self.appel(p)
        except Sortie:
            pass

    def op_loop(self):
        p = self.st.pop()
        try:
            for _ in range(2000000):
                self.appel(p)
        except Sortie:
            pass

    def op_exit(self): raise Sortie
    def op_stop(self): raise Arret
    def op_quit(self): raise Fin

    def op_stopped(self):
        p = self.st.pop()
        try:
            self.faire(p)
            self.st.append(False)
        except (Arret, KeyError, IndexError, TypeError, ValueError):
            self.st.append(True)

    def op_cvx(self):
        o = self.st[-1]
        if type(o) is Nom:
            self.st[-1] = str(o)
        elif type(o) is list:
            self.st[-1] = Proc(o)

    def op_cvlit(self):
        if type(self.st[-1]) is str:
            self.st[-1] = Nom(self.st[-1])

    def op_cvn(self): self.st[-1] = Nom(self.st[-1].b.decode("latin1"))
    def op_cvi(self): self.st[-1] = int(float(self.st[-1].b) if type(self.st[-1]) is Chaine else self.st[-1])
    def op_cvr(self): self.st[-1] = float(self.st[-1].b if type(self.st[-1]) is Chaine else self.st[-1])

    def op_cvs(self):
        self.st.pop()
        v = self.st[-1]
        self.st[-1] = Chaine((v if isinstance(v, str) else ("true" if v else "false") if type(v) is bool else str(v)).encode("latin1"))

    def op_cvrs(self):
        self.st.pop()
        base, v, t = int(self.st.pop()), int(self.st.pop()), ""
        while v or not t:
            v, u = divmod(v, base)
            t = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[u] + t
        self.st.append(Chaine(t.encode()))

    def op_type(self):
        v = self.st[-1]
        self.st[-1] = Nom({bool: "booleantype", int: "integertype", float: "realtype", Nom: "nametype", str: "nametype", Chaine: "stringtype", dict: "dicttype", list: "arraytype",
                           Proc: "arraytype", Police: "dicttype"}.get(type(v), "operatortype" if type(v) is MethodType else "nulltype" if v is NUL else "marktype"))

    def op_xcheck(self): self.st[-1] = type(self.st[-1]) in (Proc, str, MethodType)
    def op_rcheck(self): self.st[-1] = True
    def op_wcheck(self): self.st[-1] = True

    # ------------------------------------------------------------ calcul
    def op_add(self): v = self.st.pop(); self.st[-1] += v
    def op_sub(self): v = self.st.pop(); self.st[-1] -= v
    def op_mul(self): v = self.st.pop(); self.st[-1] *= v
    def op_div(self): v = self.st.pop(); self.st[-1] /= v
    def op_idiv(self): v = self.st.pop(); self.st[-1] = int(self.st[-1] / v)
    def op_mod(self): v = self.st.pop(); self.st[-1] = int(math.fmod(self.st[-1], v))
    def op_neg(self): self.st[-1] = -self.st[-1]
    def op_abs(self): self.st[-1] = abs(self.st[-1])
    def op_sqrt(self): self.st[-1] = math.sqrt(self.st[-1])
    def op_sin(self): self.st[-1] = math.sin(math.radians(self.st[-1]))
    def op_cos(self): self.st[-1] = math.cos(math.radians(self.st[-1]))
    def op_atan(self): b = self.st.pop(); self.st[-1] = math.degrees(math.atan2(self.st[-1], b)) % 360
    def op_exp(self): b = self.st.pop(); self.st[-1] = float(self.st[-1]) ** b
    def op_ln(self): self.st[-1] = math.log(self.st[-1])
    def op_log(self): self.st[-1] = math.log10(self.st[-1])
    def op_round(self): self.st[-1] = math.floor(self.st[-1] + 0.5)
    def op_floor(self): self.st[-1] = math.floor(self.st[-1])
    def op_ceiling(self): self.st[-1] = math.ceil(self.st[-1])
    def op_truncate(self): self.st[-1] = math.trunc(self.st[-1])
    def op_max(self): b = self.st.pop(); self.st[-1] = max(self.st[-1], b)
    def op_min(self): b = self.st.pop(); self.st[-1] = min(self.st[-1], b)
    def op_rand(self): self.st.append(7)
    def op_srand(self): self.st.pop()

    @staticmethod
    def _v(o): return bytes(o.b) if type(o) is Chaine else str(o) if isinstance(o, str) else o

    def op_eq(self):
        b, a = self._v(self.st.pop()), self._v(self.st.pop())
        self.st.append(a is b if isinstance(a, (list, dict)) else a == b)

    def op_ne(self): self.op_eq(); self.st[-1] = not self.st[-1]
    def op_gt(self): b = self._v(self.st.pop()); self.st[-1] = self._v(self.st[-1]) > b
    def op_ge(self): b = self._v(self.st.pop()); self.st[-1] = self._v(self.st[-1]) >= b
    def op_lt(self): b = self._v(self.st.pop()); self.st[-1] = self._v(self.st[-1]) < b
    def op_le(self): b = self._v(self.st.pop()); self.st[-1] = self._v(self.st[-1]) <= b
    def op_et(self): b = self.st.pop(); self.st[-1] = self.st[-1] & b
    def op_ou(self): b = self.st.pop(); self.st[-1] = self.st[-1] | b
    def op_xor(self): b = self.st.pop(); self.st[-1] = self.st[-1] ^ b
    def op_non(self): self.st[-1] = not self.st[-1] if type(self.st[-1]) is bool else ~self.st[-1]
    def op_bitshift(self): b = self.st.pop(); self.st[-1] = self.st[-1] << b if b >= 0 else self.st[-1] >> -b

    # ------------------------------------------------------------ tableaux et chaînes
    def op_array(self): self.st[-1] = [NUL] * int(self.st[-1])
    def op_string(self): self.st[-1] = Chaine(bytes(int(self.st[-1])))
    def op_matrix(self): self.st.append(list(IDENT))

    def op_length(self):
        o = self.st[-1]
        self.st[-1] = len(o.b) if type(o) is Chaine else len(o)

    def op_get(self):
        k = self.st.pop()
        o = self.st[-1]
        self.st[-1] = o[self._cle(k)] if isinstance(o, dict) else o.b[int(k)] if type(o) is Chaine else o[int(k)]

    def op_put(self):
        v, k, o = self.st.pop(), self.st.pop(), self.st.pop()
        if isinstance(o, dict):
            o[self._cle(k)] = v
        elif type(o) is Chaine:
            o.b[int(k)] = int(v) & 255
        else:
            k = int(k)
            if k >= len(o):
                o.extend([NUL] * (k + 1 - len(o)))
            o[k] = v

    def op_getinterval(self):
        n, i = int(self.st.pop()), int(self.st.pop())
        o = self.st[-1]
        self.st[-1] = Chaine(o.b[i:i + n]) if type(o) is Chaine else type(o)(o[i:i + n])

    def op_putinterval(self):
        s, i, o = self.st.pop(), int(self.st.pop()), self.st.pop()
        if type(o) is Chaine:
            o.b[i:i + len(s.b)] = s.b
        else:
            o[i:i + len(s)] = s

    def op_aload(self): a = self.st.pop(); self.st += [*a, a]

    def op_astore(self):
        a = self.st.pop()
        n = len(a)
        if n:
            a[:] = self.st[-n:]
            del self.st[-n:]
        self.st.append(a)

    def op_packedarray(self):
        n = int(self.st.pop())
        a = self.st[-n:] if n else []
        if n:
            del self.st[-n:]
        self.st.append(a)

    def op_search(self):
        q, s = self.st.pop(), self.st.pop()
        i = s.b.find(q.b)
        self.st += [s, False] if i < 0 else [Chaine(s.b[i + len(q.b):]), q, Chaine(s.b[:i]), True]

    def op_anchorsearch(self):
        q, s = self.st.pop(), self.st.pop()
        self.st += [Chaine(s.b[len(q.b):]), q, True] if s.b.startswith(q.b) else [s, False]

    def op_token(self): self.st.append(False)

    # ------------------------------------------------------------ divers système
    def op_save(self):
        self.op_gsave()
        self.st.append(("save", [(d, dict(d)) for d in self.ds[1:]], self.ds[:], len(self.pile_g)))

    def op_restore(self):
        s = self.st.pop()
        if isinstance(s, tuple) and s[0] == "save":
            for d, copie in s[1]:
                d.clear()
                d.update(copie)
            self.ds[:] = s[2]
            while len(self.pile_g) >= s[3] and self.pile_g:
                self.op_grestore()

    def op_currentfile(self): self.st.append(Nom("%fichier"))
    def op_closefile(self): self.st.pop()
    def op_vmstatus(self): self.st += [0, 0, 10 ** 8]
    def op_usertime(self): self.st.append(0)
    def op_realtime(self): self.st.append(0)
    def op_currentglobal(self): self.st.append(False)
    def op_gcheck(self): self.st[-1] = False
    def op_currentscreen(self): self.st += [60, 45, Proc()]
    def op_currentflat(self): self.st.append(1)
    def op_findresource(self): self.st.pop(); self.st[-1] = {}
    def op_defineresource(self): self.st.pop(); v = self.st.pop(); self.st[-1] = v
    def op_resourcestatus(self): self.st.pop(); self.st[-1] = False
    def op_currentpagedevice(self): self.st.append({})
    def op_setpagedevice(self): self.st.pop()
    def op_internaldict(self): self.st[-1] = {}
    def op_run(self): self.st.pop()

    def op_readhexstring(self):
        c = self.st.pop()
        self.st.pop()
        src, i, v = self.src, self.pos, bytearray()
        besoin = len(c.b) * 2
        bloc = re.sub(rb"[^0-9A-Fa-f]", b"", src[i:i + besoin * 2 + 400])[:besoin]
        n = 0
        while n < len(bloc):
            if src[i] in b"0123456789abcdefABCDEF":
                n += 1
            i += 1
        v = bytes.fromhex(bloc[:len(bloc) // 2 * 2].decode())
        self.pos = self.saut = i
        c.b[:len(v)] = v
        self.st += [Chaine(v), len(v) == len(c.b)]

    def op_filter(self):
        nom = self.st.pop()
        p = self.st.pop() if isinstance(self.st[-1], dict) else {}
        o = self.st.pop()
        if nom == "ASCII85Decode":
            def a85():
                f = self.src.find(b"~>", self.pos)
                b = re.sub(rb"\s", b"", self.src[self.pos:f])
                self.pos = self.saut = f + 2
                return base64.a85decode(b)
            self.st.append(Flux(a85))
        elif nom == "CCITTFaxDecode":
            self.st.append(Flux(lambda: fax(o.lire(), int(p["Columns"]), int(p["Rows"]))))
        else:
            raise KeyError("filtre " + str(nom))

    def op_readstring(self):
        c = self.st.pop()
        o = self.st.pop()
        if type(o) is Flux:
            v = o.lire(len(c.b))
            self.st += [Chaine(v), len(v) == len(c.b)]
            return
        i = self.pos + 1
        v = self.src[i:i + len(c.b)]
        self.pos = self.saut = i + len(v)
        c.b[:len(v)] = v
        self.st += [Chaine(v), len(v) == len(c.b)]

    def op_readline(self):
        c = self.st.pop()
        self.st.pop()
        i = self.pos
        if self.src[i:i + 1] in b"\r\n":
            i += 1
        m = re.compile(rb"\r\n|\r|\n").search(self.src, i)
        f = m.start() if m else len(self.src)
        self.pos = self.saut = m.end() if m else f
        self.st += [Chaine(self.src[i:f]), bool(m)]

    def op_pdfmark(self):
        genre = self.st.pop()
        i = self._mark()
        v = self.st[i + 1:]
        del self.st[i:]
        if genre == "DOCINFO":
            for k in range(0, len(v) - 1, 2):
                if type(v[k + 1]) is Chaine:
                    b = bytes(v[k + 1].b)
                    self.infos[str(v[k])] = (b[2:].decode("utf-16-be", "replace") if b[:2] == b"\xfe\xff" else b.decode("latin1")).strip()

    # ------------------------------------------------------------ matrices
    def op_translate(self):
        m = self.st.pop()
        if isinstance(m, list):
            y, x = self.st.pop(), self.st.pop()
            m[:] = (1, 0, 0, 1, x, y)
            self.st.append(m)
            return
        x, c = self.st.pop(), self.g.ctm
        self.g.ctm = (c[0], c[1], c[2], c[3], x * c[0] + m * c[2] + c[4], x * c[1] + m * c[3] + c[5])

    def op_scale(self):
        m = self.st.pop()
        if isinstance(m, list):
            y, x = self.st.pop(), self.st.pop()
            m[:] = (x, 0, 0, y, 0, 0)
            self.st.append(m)
            return
        x, c = self.st.pop(), self.g.ctm
        self.g.ctm = (c[0] * x, c[1] * x, c[2] * m, c[3] * m, c[4], c[5])

    def op_rotate(self):
        a = self.st.pop()
        r = a if isinstance(a, list) else None
        if r is not None:
            a = self.st.pop()
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if r is not None:
            r[:] = (c, s, -s, c, 0, 0)
            self.st.append(r)
        else:
            self.g.ctm = mul((c, s, -s, c, 0, 0), self.g.ctm)

    def op_concat(self): self.g.ctm = mul(self.st.pop(), self.g.ctm)
    def op_currentmatrix(self): self.st[-1][:] = self.g.ctm
    def op_setmatrix(self): self.g.ctm = tuple(self.st.pop())
    def op_defaultmatrix(self): self.st[-1][:] = IDENT
    def op_identmatrix(self): self.st[-1][:] = IDENT
    def op_initmatrix(self): self.g.ctm = IDENT
    def op_invertmatrix(self): r, a = self.st.pop(), self.st.pop(); r[:] = inverse(a); self.st.append(r)
    def op_concatmatrix(self): r, b, a = self.st.pop(), self.st.pop(), self.st.pop(); r[:] = mul(a, b); self.st.append(r)

    def _tr(self, inv, delta):
        m = self.st.pop()
        if not isinstance(m, list):
            self.st.append(m)
            m = self.g.ctm
        if inv:
            m = inverse(m)
        y, x = self.st.pop(), self.st.pop()
        e, f = (0, 0) if delta else (m[4], m[5])
        self.st += [x * m[0] + y * m[2] + e, x * m[1] + y * m[3] + f]

    def op_transform(self): self._tr(False, False)
    def op_dtransform(self): self._tr(False, True)
    def op_itransform(self): self._tr(True, False)
    def op_idtransform(self): self._tr(True, True)

    # ------------------------------------------------------------ état graphique
    def op_gsave(self):
        self.pile_g.append(self.g)
        self.g = self.g.copie()
        self.out.append("q")
        self.q += 1

    def op_grestore(self):
        if self.pile_g:
            self.g = self.pile_g.pop()
            if self.q:
                self.out.append("Q")
                self.q -= 1

    def op_grestoreall(self):
        while self.pile_g:
            self.op_grestore()

    def op_initgraphics(self):
        self.g.ctm, self.g.lw, self.g.cap, self.g.join, self.g.dash, self.g.col, self.g.chemin, self.g.cp = IDENT, 1.0, 0, 0, ((), 0), (0.0,), [], None

    def op_currentstrokeadjust(self): self.st.append(False)
    def op_setlinewidth(self): self.g.lw = self.st.pop()
    def op_currentlinewidth(self): self.st.append(self.g.lw)
    def op_setlinecap(self): self.g.cap = int(self.st.pop())
    def op_setlinejoin(self): self.g.join = int(self.st.pop())
    def op_setmiterlimit(self): self.g.mitre = self.st.pop()
    def op_setdash(self): o = self.st.pop(); self.g.dash = (tuple(self.st.pop()), o)
    def op_setgray(self): self.g.col = (float(self.st.pop()),)
    def op_currentgray(self): self.st.append(self.g.col[0])

    def op_setrgbcolor(self):
        self.g.col = tuple(float(x) for x in self.st[-3:])
        del self.st[-3:]

    def op_currentrgbcolor(self): self.st += list(self.g.col * 3 if len(self.g.col) == 1 else self.g.col[:3])

    def op_setcmykcolor(self):
        self.g.col = tuple(float(x) for x in self.st[-4:])
        del self.st[-4:]

    def op_sethsbcolor(self):
        import colorsys
        self.g.col = colorsys.hsv_to_rgb(*self.st[-3:])
        del self.st[-3:]

    def op_setcolorspace(self): self.cs = self.st.pop()

    def op_setcolor(self):
        n = {"DeviceRGB": 3, "DeviceCMYK": 4}.get(str(self.cs[0]) if isinstance(self.cs, list) else str(self.cs), 1)
        self.g.col = tuple(float(x) for x in self.st[-n:])
        del self.st[-n:]

    cs = "DeviceGray"

    # ------------------------------------------------------------ tracés (coordonnées de page dès la construction)
    def _pt(self, x, y):
        c = self.g.ctm
        return x * c[0] + y * c[2] + c[4], x * c[1] + y * c[3] + c[5]

    def _d(self, x, y):
        c, p = self.g.ctm, self.g.cp
        return p[0] + x * c[0] + y * c[2], p[1] + x * c[1] + y * c[3]

    def op_newpath(self): self.g.chemin, self.g.cp = [], None

    def _m(self, p):
        g = self.g
        if g.chemin and g.chemin[-1][0] == "m":
            g.chemin[-1] = ("m", p)
        else:
            g.chemin.append(("m", p))
        g.cp = g.deb = p

    def op_moveto(self): y = self.st.pop(); self._m(self._pt(self.st.pop(), y))
    def op_rmoveto(self): y = self.st.pop(); self._m(self._d(self.st.pop(), y))
    def _l(self, p): self.g.chemin.append(("l", p)); self.g.cp = p
    def op_lineto(self): y = self.st.pop(); self._l(self._pt(self.st.pop(), y))
    def op_rlineto(self): y = self.st.pop(); self._l(self._d(self.st.pop(), y))

    def _c(self, f):
        v = self.st[-6:]
        del self.st[-6:]
        p = (f(v[0], v[1]), f(v[2], v[3]), f(v[4], v[5]))
        self.g.chemin.append(("c",) + p)
        self.g.cp = p[2]

    def op_curveto(self): self._c(self._pt)
    def op_rcurveto(self): self._c(self._d)

    def op_closepath(self):
        if self.g.chemin:
            self.g.chemin.append(("h",))
            self.g.cp = self.g.deb

    def op_currentpoint(self):
        if self.g.cp is None:
            raise ValueError("pas de point courant")
        i, (x, y) = inverse(self.g.ctm), self.g.cp
        self.st += [x * i[0] + y * i[2] + i[4], x * i[1] + y * i[3] + i[5]]

    def _arc(self, sens):
        a2, a1, r, y, x = (self.st.pop() for _ in range(5))
        if sens > 0:
            while a2 < a1:
                a2 += 360
        else:
            while a2 > a1:
                a2 -= 360
        n = max(1, math.ceil(abs(a2 - a1) / 90 - 1e-9))
        t = math.radians((a2 - a1) / n)
        k = 4 / 3 * math.tan(t / 4)
        a = math.radians(a1)
        p = self._pt(x + r * math.cos(a), y + r * math.sin(a))
        (self._m if self.g.cp is None else self._l)(p)
        for _ in range(n):
            c0, s0, c1, s1 = math.cos(a), math.sin(a), math.cos(a + t), math.sin(a + t)
            q = [self._pt(x + r * u, y + r * v) for u, v in ((c0 - k * s0, s0 + k * c0), (c1 + k * s1, s1 - k * c1), (c1, s1))]
            self.g.chemin.append(("c", *q))
            self.g.cp = q[2]
            a += t

    def op_arc(self): self._arc(1)
    def op_arcn(self): self._arc(-1)
    def op_flattenpath(self): pass
    def op_strokepath(self): pass
    def op_reversepath(self): pass

    def op_clippath(self):
        w, h = self.taille
        self.g.chemin = [("m", (0, 0)), ("l", (w, 0)), ("l", (w, h)), ("l", (0, h)), ("h",)]
        self.g.cp = self.g.deb = (0, 0)

    def op_pathbbox(self):
        i = inverse(self.g.ctm)
        P = [q for s in self.g.chemin for q in s[1:]]
        P = [(x * i[0] + y * i[2] + i[4], x * i[1] + y * i[3] + i[5]) for x, y in P]
        self.st += [min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)]

    def _echelle(self):
        c = self.g.ctm
        return math.sqrt(abs(c[0] * c[3] - c[1] * c[2])) or max(abs(c[0]), abs(c[1]), abs(c[2]), abs(c[3]))

    def _etat(self):
        """N'écrit dans le PDF que ce qui a changé depuis le dernier tracé (le gsave PDF rend l'état comme le nôtre)."""
        g, k = self.g, self._echelle()
        e = (f3(g.lw * k), g.cap, g.join, (tuple(f3(x * k) for x in g.dash[0]), f3(g.dash[1] * k)) if sum(g.dash[0]) * k > 0.05 else ((), "0"), g.col)
        a = g.ecrit or ("1", 0, 0, ((), "0"), (0.0,))
        if e != a:
            o = self.out
            if e[0] != a[0]:
                o.append(e[0] + " w")
            if e[1] != a[1]:
                o.append(f"{e[1]} J")
            if e[2] != a[2]:
                o.append(f"{e[2]} j")
            if e[3] != a[3]:
                o.append(f"[{' '.join(e[3][0])}] {e[3][1]} d")
            if e[4] != a[4]:
                c = " ".join(f3(x) for x in e[4])
                o.append(c + (" g " + c + " G" if len(e[4]) == 1 else " rg " + c + " RG" if len(e[4]) == 3 else " k " + c + " K"))
            g.ecrit = e

    def _trace(self, ch, op):
        L = []
        for s in ch:
            t = s[0]
            if t == "h":
                L.append("h")
            else:
                L.append(" ".join(f3(v) for p in s[1:] for v in p) + " " + t)
        self.out.append(" ".join(L) + " " + op)

    def op_stroke(self):
        g = self.g
        if len(g.chemin) > 1:
            self._etat()
            self._trace(g.chemin, "S")
            self.ops.append(("p", g.chemin, "S", g.lw * self._echelle(), g.col))
        self.op_newpath()

    def _remplir(self, op):
        g = self.g
        if len(g.chemin) > 1:
            self._etat()
            self._trace(g.chemin, op)
            self.ops.append(("p", g.chemin, op, 0, g.col))
        self.op_newpath()

    def op_fill(self): self._remplir("f")
    def op_eofill(self): self._remplir("f*")

    def op_clip(self):
        if self.g.chemin:
            self._trace(self.g.chemin, "W n")

    def op_eoclip(self):
        if self.g.chemin:
            self._trace(self.g.chemin, "W* n")

    def _rect(self):
        a = self.st.pop()
        if isinstance(a, list):
            v = a
        else:
            v = [*self.st[-3:], a]
            del self.st[-3:]
        ch = []
        for i in range(0, len(v), 4):
            x, y, w, h = v[i:i + 4]
            ch += [("m", self._pt(x, y)), ("l", self._pt(x + w, y)), ("l", self._pt(x + w, y + h)), ("l", self._pt(x, y + h)), ("h",)]
        return ch

    def op_rectfill(self):
        ch = self._rect()
        self._etat()
        self._trace(ch, "f")
        self.ops.append(("p", ch, "f", 0, self.g.col))

    def op_rectstroke(self):
        ch = self._rect()
        self._etat()
        self._trace(ch, "S")
        self.ops.append(("p", ch, "S", self.g.lw * self._echelle(), self.g.col))

    def op_rectclip(self):
        self._trace(self._rect(), "W n")
        self.op_newpath()

    def op_showpage(self):
        while self.q:                          # la page se ferme proprement, l'état PostScript continue
            self.out.append("Q")
            self.q -= 1
        if self._utile():
            self.pages.append({"flux": self.out, "ops": self.ops})
        self.pile_g.clear()
        p = self.g.police
        self._init_gs()
        self.g.police = p
        self._page()

    def op_copypage(self): self.op_showpage()

    # ------------------------------------------------------------ polices et texte
    def op_findfont(self):
        n = self.st.pop()
        k = self._cle(n)
        d = self.fontdir.get(k)
        if d is None and self.tex and k in self.polices:
            enc = [Nom(".notdef")] * 256
            for c, g in re.findall(rb"dup\s+(\d+)\s*/(\S+)\s+put", self.polices[k][1]):
                enc[int(c)] = Nom(g.decode("latin1"))
            self.st.append({"FontName": Nom(k), "FontMatrix": [0.001, 0, 0, 0.001, 0, 0], "FontType": 1, "Encoding": enc, "FID": NUL})
            return
        self.st.append(Police(k, IDENT, d))

    def op_definefont(self):
        d = self.st.pop()
        k = self.st.pop()
        k = id(k) if isinstance(k, dict) else self._cle(k)
        if isinstance(d, dict):
            d["FID"] = NUL
            self.fontdir[k] = d
        self.st.append(d if isinstance(d, dict) else Police(k, IDENT))

    def _police(self, f):
        return Police(str(f.get("FontName", "T3")), IDENT, f) if isinstance(f, dict) else f

    def op_scalefont(self):
        s = self.st.pop()
        f = self._police(self.st.pop())
        self.st.append(Police(f.nom, mul(f.m, (s, 0, 0, s, 0, 0)), f.d))

    def op_makefont(self):
        m = self.st.pop()
        f = self._police(self.st.pop())
        self.st.append(Police(f.nom, mul(f.m, m), f.d))

    def op_setfont(self): self.g.police = self._police(self.st.pop())

    def op_selectfont(self):
        s = self.st.pop()
        self.op_findfont()
        self.st.append(s)
        (self.op_makefont if isinstance(s, list) else self.op_scalefont)()
        self.op_setfont()

    def op_currentfont(self): self.st.append(self.g.police)

    def _glyphe(self, nom):
        """Pose un glyphe nommé au point courant."""
        g = self.g
        p = g.police
        if g.cp is None or nom == ".notdef" or p is None:
            return
        if nom == "space":
            self.ops.append(("s", g.cp[0], g.cp[1]))
            return
        m = mul(p.m, (*g.ctm[:4], 0, 0))
        res = self.usages.setdefault(p.nom, {})
        code = res.setdefault(nom, len(res) + 1)
        self._etat()
        self.out.append((p.nom, code, f"{f3(m[0])} {f3(m[1])} {f3(m[2])} {f3(m[3])} {f3(g.cp[0])} {f3(g.cp[1])} Tm"))
        self.ops.append(("g", nom, p.nom, m[:4], g.cp[0], g.cp[1], g.col))

    def op_glyphshow(self):
        self._glyphe(str(self.st.pop()))

    def _largeur(self, p, nom):
        """Chasse d'un glyphe en cadratins ; hors dvips (Metrics), aucun fichier du fonds n'en dépend : moyenne."""
        m = p.d.get("Metrics", {}).get(nom) if p.d else None
        return m * 0.001 if isinstance(m, (int, float)) else 0.5

    def _afficher(self, s, ax=0, ay=0, car=None, cx=0, cy=0):
        g = self.g
        p = g.police
        if p.d is not None and p.d.get("FontType") == 3:
            for c in s:
                self._type3(p, c)
                if ax or ay:
                    self._m(self._d(ax, ay))
                if car == c:
                    self._m(self._d(cx, cy))
            return
        enc = p.d.get("Encoding") if p.d else None
        for c in s:
            nom = str(enc[c]) if enc else STD.get(c, ".notdef")
            self._glyphe(nom)
            w = self._largeur(p, nom)
            dx, dy = w * p.m[0], w * p.m[1]
            self._m(self._d(dx + ax + (cx if car == c else 0), dy + ay + (cy if car == c else 0)))

    def op_show(self): self._afficher(bytes(self.st.pop().b))

    def op_ashow(self):
        s = self.st.pop()
        ay, ax = self.st.pop(), self.st.pop()
        self._afficher(bytes(s.b), ax, ay)

    def op_widthshow(self):
        s, c, cy, cx = (self.st.pop() for _ in range(4))
        self._afficher(bytes(s.b), 0, 0, c, cx, cy)

    def op_awidthshow(self):
        s, ay, ax, c, cy, cx = (self.st.pop() for _ in range(6))
        self._afficher(bytes(s.b), ax, ay, c, cx, cy)

    def op_stringwidth(self):
        s, p = self.st.pop(), self.g.police
        self.st += [sum(self._largeur(p, STD.get(c, "")) for c in s.b) * (p.m[0] if p else 1), 0]

    # Type 3 (bitmaps de dvips) : chaque caractère est un programme ; ses pixels deviennent une image-masque réutilisée
    def _type3(self, p, c):
        g = self.g
        if g.cp is None:
            return
        x, y = g.cp
        vu = self.t3.get((id(p.d), c))
        if vu:                                 # déjà dessiné : même image, posée ailleurs
            w, k, m = vu
            t = mul(mul(tuple(p.d.get("FontMatrix", IDENT)), p.m), (*g.ctm[:4], x, y))
            self._etat()
            self._poser(k, mul(m, t))
            self._m((x + w[0] * t[0] + w[1] * t[2], y + w[0] * t[1] + w[1] * t[3]))
            return
        self.derniere = None
        self.op_gsave()
        self.g.ctm = mul(mul(tuple(p.d.get("FontMatrix", IDENT)), p.m), (*g.ctm[:4], x, y))
        self.g.chemin, self.g.cp = [], None
        ctm = self.g.ctm
        self.largeur3 = (0, 0)
        try:
            if "BuildGlyph" in p.d and "Encoding" in p.d:
                self.st += [p.d, p.d["Encoding"][c]]
                self.faire(p.d["BuildGlyph"])
            else:
                self.st += [p.d, c]
                self.faire(p.d["BuildChar"])
        finally:
            w = self.largeur3
            self.op_grestore()
        if self.derniere:
            self.t3[(id(p.d), c)] = (w, *self.derniere)
        self._m((x + w[0] * ctm[0] + w[1] * ctm[2], y + w[0] * ctm[1] + w[1] * ctm[3]))

    largeur3 = (0, 0)

    def op_setcachedevice(self):
        v = self.st[-6:]
        del self.st[-6:]
        self.largeur3 = (v[0], v[1])

    def op_setcharwidth(self): y = self.st.pop(); self.largeur3 = (self.st.pop(), y)

    def _image(self, masque):
        s = self.st
        if isinstance(s[-1], dict):
            d = s.pop()
            w, h, m, src, bpc = d["Width"], d["Height"], d["ImageMatrix"], d["DataSource"], d.get("BitsPerComponent", 1)
            pol = d.get("Decode", [0, 1])[0] == 1 if masque else False
        else:
            src, m = s.pop(), s.pop()
            pol = s.pop()
            h, w = s.pop(), s.pop()
            bpc = 1 if masque else pol
        w, h = int(w), int(h)
        n = (w * (1 if masque else int(bpc)) + 7) // 8 * h
        b = bytearray()
        while len(b) < n:
            if type(src) is Chaine:
                m0 = bytes(src.b)
            elif type(src) is Flux:
                m0 = src.lire(n)
            else:
                self.faire(src)
                m0 = bytes(s.pop().b)
            if not m0:
                break
            b += m0
        if w <= 0 or h <= 0 or not n:
            return
        b = bytes(b[:n]).ljust(n, b"\0")
        cle = (w, h, bytes(b), bool(pol), masque, int(bpc))
        k = self.images.setdefault(cle, len(self.images))
        self._etat()
        # l'espace image (0..w, 0..h) → utilisateur → page ; le PDF attend le carré unité, ligne 0 en haut
        u = mul((w, 0, 0, -h, 0, h), inverse(tuple(m)))
        t = mul(u, self.g.ctm)
        self.derniere = (k, u)
        self._poser(k, t)

    def _poser(self, k, t):
        self.out.append(f"q {' '.join(f3(v) for v in t)} cm /I{k} Do Q")
        self.ops.append(("i", k, t))

    def op_imagemask(self): self._image(True)
    def op_image(self): self._image(False)

    # ------------------------------------------------------------ écriture du PDF
    def pdf(self, chemin):
        objs = [None, None]                    # 1 = catalogue, 2 = pages

        def ajouter(o):
            objs.append(o)
            return len(objs)

        def flux(b, extra=""):
            z = zlib.compress(b, 9)
            return ajouter(f"<<{extra}/Length {len(z)}/Filter/FlateDecode>>\nstream\n".encode() + z + b"\nendstream")

        polices, ref = {}, {}
        for nom, gl in self.usages.items():    # 255 glyphes au plus par police PDF simple
            p = self.polices.get(nom)
            genre = p[0] if p else None
            sain = re.sub(r"[^A-Za-z0-9+-]", "", nom) or "F"
            noms = list(gl)
            desc = f"/Type/FontDescriptor/FontName/{sain}/Flags 4/FontBBox[-1000 -1000 3000 3000]/ItalicAngle 0/Ascent 1000/Descent -300/CapHeight 700/StemV 80"
            if genre == "T42":
                fic = flux(p[1], f"/Length1 {len(p[1])}")
                d = ajouter(f"<<{desc}/FontFile2 {fic} 0 R>>".encode())
                c = ajouter(f"<</Type/Font/Subtype/CIDFontType2/BaseFont/{sain}/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/FontDescriptor {d} 0 R/DW 500/CIDToGIDMap/Identity>>".encode())
                polices[nom] = [ajouter(f"<</Type/Font/Subtype/Type0/BaseFont/{sain}/Encoding/Identity-H/DescendantFonts[{c} 0 R]>>".encode())]
                continue
            if genre == "CFF":
                fic = flux(p[1], "/Subtype/Type1C")
                d = ajouter(f"<<{desc}/FontFile3 {fic} 0 R>>".encode())
            elif genre == "T1":
                fic = flux(p[1] + p[2] + b"0" * 512 + b"\ncleartomark\n", f"/Length1 {len(p[1])}/Length2 {len(p[2])}/Length3 525")
                d = ajouter(f"<<{desc}/FontFile {fic} 0 R>>".encode())
            else:
                d = None
            polices[nom] = []
            for i in range(0, len(noms), 255):
                lot = noms[i:i + 255]
                diff = "1 " + "".join("/" + re.sub(r"[^\x21-\x7e]|[#/()<>\[\]{}%]", lambda m: "#%02x" % (ord(m[0]) & 255), n) for n in lot)
                base = sain if d else ("Times-Bold" if "old" in nom else "Times-Italic" if "tal" in nom or "bl" in nom.lower() else "Helvetica" if "elv" in nom or "ans" in nom else "Times-Roman")
                polices[nom].append(ajouter((f"<</Type/Font/Subtype/Type1/BaseFont/{base}/Encoding<</Type/Encoding/Differences[{diff}]>>" + (
                    f"/FirstChar 1/LastChar {len(lot)}/Widths[{'500 ' * len(lot)}]/FontDescriptor {d} 0 R" if d else "") + ">>").encode("latin1")))
        images = {}
        for (w, h, b, pol, masque, bpc), k in (self.images or {}).items():
            images[k] = flux(b, f"/Type/XObject/Subtype/Image/Width {w}/Height {h}" + (f"/ImageMask true/BitsPerComponent 1/Decode[{'1 0' if pol else '0 1'}]" if masque
                                                                                        else f"/BitsPerComponent {bpc}/ColorSpace/DeviceGray"))
        rp = "".join(f"/F{i}_{j} {r} 0 R" for i, nom in enumerate(polices) for j, r in enumerate(polices[nom]))
        ri = "".join(f"/I{k} {r} 0 R" for k, r in images.items())
        res = ajouter(f"<</Font<<{rp}>>/XObject<<{ri}>>>>".encode())
        num = {nom: i for i, nom in enumerate(polices)}
        kids = []
        for pg in self.pages:
            c = flux(self._flux(pg["flux"], num).encode("latin1"))
            kids.append(ajouter(f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {self.taille[0]:.2f} {self.taille[1]:.2f}]/Resources {res} 0 R/Contents {c} 0 R>>".encode()))
        objs[0] = b"<</Type/Catalog/Pages 2 0 R>>"
        objs[1] = f"<</Type/Pages/Count {len(kids)}/Kids[{' '.join(f'{k} 0 R' for k in kids)}]>>".encode()
        out, pos = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n"), []
        for i, o in enumerate(objs, 1):
            pos.append(len(out))
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        x = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % p for p in pos)
        out += b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
        if chemin is None:
            return bytes(out)
        with open(chemin, "wb") as f:
            f.write(out)

    def _flux(self, lignes, num):
        L, texte, courant = [], False, None
        for l in lignes:
            if type(l) is tuple:
                nom, code, tm = l
                if not texte:
                    L.append("BT")
                    texte, courant = True, None
                t42 = self.polices.get(nom, ("",))[0] == "T42"
                j, c = (0, 0) if t42 else divmod(code - 1, 255)
                if courant != (nom, j):
                    L.append(f"/F{num[nom]}_{j} 1 Tf")
                    courant = (nom, j)
                if t42:
                    c = self.polices[nom][2].get(self.inverse_[nom][code], 0)
                    L.append(f"{tm} <{c:04x}> Tj")
                else:
                    L.append(f"{tm} <{c + 1:02x}> Tj")
            else:
                if texte:
                    L.append("ET")
                    texte = False
                L.append(l)
        if texte:
            L.append("ET")
        return "\n".join(L)

    @property
    def inverse_(self):
        if self._inv is None:
            self._inv = {n: {c: g for g, c in d.items()} for n, d in self.usages.items()}
        return self._inv


if __name__ == "__main__":                     # auto-test : un petit programme, ses tracés et son texte
    t = Interprete(b"%!PS\n/carre { dup 0 rlineto 0 exch rlineto } bind def 100 200 moveto 30 carre stroke gsave 2 2 scale 10 10 5 0 360 arc fill grestore "
                   b"/Helvetica 12 selectfont 50 60 moveto /A glyphshow (x) show 1 1 3 { pop } for 0 1 2 { 7 exch 3 1 roll pop pop } for showpage")
    t.executer()
    assert not t.erreurs and not t.st and len(t.pages) == 1, (t.erreurs, t.st)
    assert [o[1] for o in t.pages[0]["ops"] if o[0] == "g"] == ["A", "x"] and t.usages == {"Helvetica": {"A": 1, "x": 2}}
    assert mul(inverse((2, 0, 0, 3, 5, 7)), (2, 0, 0, 3, 5, 7)) == IDENT and echappe(rb"a\(b\101\n") == b"a(bA\n"
    print("postscript.py : auto-test réussi")
