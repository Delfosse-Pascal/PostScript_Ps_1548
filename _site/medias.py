# -*- coding: utf-8 -*-
"""Mesures des médias (sans jamais les modifier) : sondes ffprobe, ondes, spectres, empreintes.

    python _site/medias.py sondes      → cache/sondes.json   (durée, canaux, étiquettes ID3)
    python _site/medias.py analyses    → cache/analyses.json + cache/spectres/<id>.b64

Cache par taille + date de modification : un média inchangé n'est jamais recalculé.
"""
import base64, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(RACINE, '_site')
CACHE = os.path.join(SITE, 'cache')
EXT_AUDIO = {'.mp3', '.ogg', '.wav', '.flac', '.m4a', '.mp4'}   # .mp4 : la piste son des clips (spectre de l'éclipse sonore)

SR = 22050            # fréquence de décodage
TRAMES = 20           # trames de spectre par seconde
NB_BANDES = 16
FFT = 2048
BORNES = np.geomspace(40, 11000, NB_BANDES + 1)


def outil(nom):
    p = shutil.which(nom)
    if p:
        return p
    for d in (r'C:\Program Files\Video Thumbnails Maker\FFmpeg\x64', r'C:\ffmpeg\bin', r'C:\Program Files\ffmpeg\bin'):
        c = os.path.join(d, nom + '.exe')
        if os.path.isfile(c):
            return c
    raise SystemExit(f'{nom} introuvable')


FFPROBE, FFMPEG = outil('ffprobe'), outil('ffmpeg')
SANS_FENETRE = 0x08000000 if os.name == 'nt' else 0


def lister():
    """Médias audio du tiroir (chemins relatifs, séparateur /), hors _site et fichiers cachés."""
    res = []
    for d, sous, fichiers in os.walk(RACINE):
        sous[:] = sorted(s for s in sous if not s.startswith(('.', '_')) and s != 'node_modules' and not s.endswith('_files'))
        for f in sorted(fichiers):
            if not f.startswith('.') and os.path.splitext(f)[1].lower() in EXT_AUDIO:
                res.append(os.path.relpath(os.path.join(d, f), RACINE).replace('\\', '/'))
    return res


def ident(rel):
    """Slug ASCII du nom de fichier (accents retirés) : « Ça m'apprendra.mp3 » → ca-m-apprendra."""
    import unicodedata
    nom = unicodedata.normalize('NFKD', os.path.splitext(os.path.basename(rel))[0])
    nom = ''.join(c for c in nom if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '-', nom.lower()).strip('-') + ('-video' if rel.lower().endswith('.mp4') else '')


def cle(rel):
    st = os.stat(os.path.join(RACINE, rel))
    return f'{st.st_size}:{int(st.st_mtime)}'


def lire_json(nom, defaut):
    p = os.path.join(CACHE, nom)
    if os.path.isfile(p):
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    return defaut


def ecrire_json(nom, donnees):
    os.makedirs(CACHE, exist_ok=True)
    tmp = os.path.join(CACHE, nom + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, os.path.join(CACHE, nom))


# ---------------------------------------------------------------- sondes
def sonde(rel):
    out = subprocess.run([FFPROBE, '-v', 'error', '-show_entries',
                          'format=duration,bit_rate:format_tags:stream=sample_rate,channels,codec_type',
                          '-of', 'json', os.path.join(RACINE, rel)],
                         capture_output=True, creationflags=SANS_FENETRE)
    j = json.loads(out.stdout.decode('utf-8', 'replace') or '{}')
    fmt = j.get('format', {})
    tags = {k.lower(): v.strip() for k, v in (fmt.get('tags') or {}).items() if isinstance(v, str) and v.strip()}
    flux = [s for s in j.get('streams', []) if s.get('codec_type') == 'audio']
    return {
        'duree': round(float(fmt.get('duration') or 0), 3),
        'debit': int(fmt.get('bit_rate') or 0),
        'canaux': int(flux[0].get('channels', 0)) if flux else 0,
        'freq': int(flux[0].get('sample_rate', 0)) if flux else 0,
        'tags': {k: v for k, v in tags.items() if k in ('title', 'comment', 'artist', 'album', 'genre', 'date', 'description')},
        'poids': os.path.getsize(os.path.join(RACINE, rel)),
    }


def sondes():
    fichiers = lister()
    cache = lire_json('sondes.json', {})
    a_faire = [r for r in fichiers if cache.get(r, {}).get('cle') != cle(r)]
    print(f'Sondes : {len(fichiers)} médias, {len(a_faire)} à sonder', flush=True)
    with ThreadPoolExecutor(24) as ex:
        for i, (r, s) in enumerate(zip(a_faire, ex.map(sonde, a_faire)), 1):
            s['cle'] = cle(r)
            s['id'] = ident(r)
            cache[r] = s
            if i % 250 == 0:
                print(f'  {i}/{len(a_faire)}', flush=True)
    cache = {r: cache[r] for r in fichiers}
    ecrire_json('sondes.json', cache)
    ids = [v['id'] for v in cache.values()]
    assert len(ids) == len(set(ids)), 'identifiants en double'
    print('Sondes : terminé', flush=True)


# ---------------------------------------------------------------- analyses
def decoder(rel):
    out = subprocess.run([FFMPEG, '-v', 'error', '-i', os.path.join(RACINE, rel), '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, creationflags=SANS_FENETRE)
    return np.frombuffer(out.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def ondes(x, n):
    """RMS de n fenêtres, normalisé 0–1 (pics de l'onde)."""
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    k = len(x) // n
    r = np.sqrt(np.mean(x[:k * n].reshape(n, k) ** 2, axis=1))
    m = r.max()
    return [round(float(v), 2) for v in (r / m if m > 0 else r)]


def analyse(rel):
    x = decoder(rel)
    duree = len(x) / SR
    if len(x) < FFT:
        x = np.pad(x, (0, FFT - len(x)))
    pas = SR // TRAMES
    n = 1 + (len(x) - FFT) // pas
    fen = np.hanning(FFT).astype(np.float32)
    freqs = np.fft.rfftfreq(FFT, 1 / SR)
    groupes = [(freqs >= BORNES[b]) & (freqs < BORNES[b + 1]) for b in range(NB_BANDES)]
    bandes = np.empty((n, NB_BANDES), np.float32)
    centroide = np.empty(n, np.float32)
    largeur = np.empty(n, np.float32)
    platitude = np.empty(n, np.float32)
    for d in range(0, n, 2048):                      # par blocs : mémoire bornée
        bloc = x[np.arange(FFT)[None, :] + pas * np.arange(d, min(d + 2048, n))[:, None]] * fen
        p = np.abs(np.fft.rfft(bloc, axis=1)) ** 2 + 1e-12
        for b, g in enumerate(groupes):
            bandes[d:d + len(bloc), b] = p[:, g].sum(axis=1)
        s = p.sum(axis=1)
        c = (p * freqs).sum(axis=1) / s
        centroide[d:d + len(bloc)] = c
        largeur[d:d + len(bloc)] = np.sqrt((p * (freqs - c[:, None]) ** 2).sum(axis=1) / s)
        platitude[d:d + len(bloc)] = np.exp(np.mean(np.log(p), axis=1)) / np.mean(p, axis=1)
    db = 10 * np.log10(bandes)
    bas, haut = np.percentile(db, 5), np.percentile(db, 99)
    spectre = np.clip((db - bas) / max(haut - bas, 1e-6) * 255, 0, 255).astype(np.uint8)
    # enveloppe et empreinte
    env = np.sqrt(np.mean(x[:n * pas].reshape(n, pas) ** 2, axis=1)) if n * pas <= len(x) else np.array([0.0])
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    crete = float(np.max(np.abs(x)) + 1e-9)
    poids = env / (env.sum() + 1e-9)                 # moyennes pondérées par l'énergie (le silence ne compte pas)
    attaque = float(np.argmax(env >= 0.9 * env.max()) / TRAMES) if env.max() > 0 else 0.0
    zc = float(np.mean(np.abs(np.diff(np.signbit(x).astype(np.int8)))) * SR / 2)
    moy_bandes = (bandes * poids[:, None]).sum(axis=0)
    moy_bandes = moy_bandes / (moy_bandes.sum() + 1e-12)
    actif = float(np.mean(env > 0.1 * env.max())) if env.max() > 0 else 0.0
    emp = {
        'duree': round(duree, 3),
        'rms_db': round(20 * np.log10(rms), 2),
        'crete_db': round(20 * np.log10(crete), 2),
        'facteur_crete': round(20 * np.log10(crete / rms), 2),
        'centroide': round(float((centroide * poids).sum()), 1),
        'largeur': round(float((largeur * poids).sum()), 1),
        'platitude': round(float((platitude * poids).sum()), 4),
        'attaque': round(attaque, 3),
        'passages_zero': round(zc, 1),
        'activite': round(actif, 3),
        'bandes': [round(float(v), 4) for v in moy_bandes],
    }
    pics = ondes(x[:int(duree * SR)] if duree > 0 else x, 300 if duree >= 60 else 160)
    return emp, pics, base64.b64encode(spectre.tobytes()).decode('ascii'), n


def analyses():
    sondes_ = lire_json('sondes.json', None)
    assert sondes_, 'lancer d’abord : medias.py sondes'
    cache = lire_json('analyses.json', {})
    os.makedirs(os.path.join(CACHE, 'spectres'), exist_ok=True)
    a_faire = [r for r, s in sondes_.items() if cache.get(r, {}).get('cle') != s['cle']
               or not os.path.isfile(os.path.join(CACHE, 'spectres', s['id'] + '.b64'))]
    print(f'Analyses : {len(sondes_)} médias, {len(a_faire)} à analyser', flush=True)
    t0 = time.time()

    def un(r):
        try:
            emp, pics, sp, n = analyse(r)
        except Exception as e:          # un média illisible ne bloque pas les autres
            return r, None, repr(e)
        with open(os.path.join(CACHE, 'spectres', sondes_[r]['id'] + '.b64'), 'w', encoding='ascii') as f:
            f.write(sp)
        return r, {'cle': sondes_[r]['cle'], 'empreinte': emp, 'pics': pics, 'trames': n}, None

    erreurs = []
    with ThreadPoolExecutor(6) as ex:
        for i, (r, res, err) in enumerate(ex.map(un, a_faire), 1):
            if res:
                cache[r] = res
            else:
                erreurs.append((r, err))
            if i % 200 == 0:
                print(f'  {i}/{len(a_faire)} ({time.time() - t0:.0f} s)', flush=True)
                ecrire_json('analyses.json', cache)
    cache = {r: cache[r] for r in sondes_ if r in cache}
    ecrire_json('analyses.json', cache)
    print(f'Analyses : terminé en {time.time() - t0:.0f} s, {len(erreurs)} erreur(s)', flush=True)
    for r, e in erreurs:
        print('  ERREUR', r, e)


if __name__ == '__main__':
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
    {'sondes': sondes, 'analyses': analyses}[sys.argv[1] if len(sys.argv) > 1 else 'sondes']()
