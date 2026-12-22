/* Pentafil — modules ; signatures : le Métier, le fil chanté, le grand lampas */
(function () {
"use strict";
var D = document, H = D.documentElement, S = window.SITE;
if (!S || H.hasAttribute("data-lecteur")) return;
var MOD = window.MODULES || {}, CAP = window.CAPACITES || {}, FAM = window.FAMILLES || [], STR = window.STRATES || [], IC = S.icones, REM = window.REMARQUABLES || [], PAGE = H.getAttribute("data-page") || "";
var E = window.EFFETS = window.EFFETS || {}, esc = S.esc, reduit = S.reduit, dist2 = S.dist2, charger = S.script, spectreDe = S.spectre, bandesA = S.bandesA;
function $(id) { return D.getElementById(id); }
function cede() { return window.scheduler && scheduler.yield ? scheduler.yield() : new Promise(function (r) { setTimeout(r, 0); }); }
function mmss(t) { t = Math.max(0, Math.floor(t || 0)); var h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60), s = ("0" + t % 60).slice(-2); return h ? h + ":" + ("0" + m).slice(-2) + ":" + s : m + ":" + s; }
function remarquable() { return IC[REM[Math.floor(Math.random() * REM.length)]] || IC[0]; }

/* État partagé avec le moteur de lumière */
var etat = E.etat = { son: null, plaque: null, joue: null, bandes: new Float32Array(16), niveau: 0, veille: 0, clic: null };
etat.courant = function () { return etat.joue || (etat.veille ? etat.plaque : null) || etat.son || etat.plaque; };
etat.couleurs = function () {
  var s = etat.courant(), cs = getComputedStyle(H), g = ["--g1", "--g2", "--g3"].map(function (n) { return cs.getPropertyValue(n).trim() || "#808080"; });
  if (s && (S.lire("cameleon") === "1" || etat.joue)) return [s.c1, s.c2, s.c3 || s.c1];
  return s ? [g[0], g[1], s.c1] : g; // la palette garde la main ; la partition regardée teinte une couleur sur trois
};
var dernierC = "";
function majCouleurs() { var c = etat.couleurs(), k = c.join(); if (k !== dernierC) { dernierC = k; c.forEach(function (v, j) { H.style.setProperty("--c" + (j + 1), v); }); } }
D.addEventListener("ambiance", majCouleurs);

var spectre = E.spectre = { audio: null, son: null, sp: null, bandes: [], trame: -1, images: 0 }, bouclage = 0;
function suivre(audio, s) {
  spectre.audio = audio; spectre.son = s; spectre.sp = null; etat.joue = s; majCouleurs();
  spectreDe(s, function (sp) { if (spectre.son === s) spectre.sp = sp; });
  if (!bouclage) bouclage = requestAnimationFrame(boucleSpectre);
}
/* Platine dans une autre fenêtre : on recalcule ici ses bandes à partir de {morceau, temps, instant} */
var distant = null;
function lireDistant() {
  var v = null; try { v = JSON.parse(S.lire("piste") || "null"); } catch (e) { v = null; }
  var s = v && S.lire("lecture") === "1" ? S.son(v.sp) : null;
  if (!s || v.n !== s.nom) { distant = null; return; } // le lecteur d'un autre site
  distant = { s: s, t: +v.t || 0, at: +v.at || Date.now(), sp: distant && distant.s === s ? distant.sp : null };
  spectreDe(s, function (sp) { if (distant && distant.s === s) distant.sp = sp; });
  if (!bouclage) bouclage = requestAnimationFrame(boucleSpectre);
}
addEventListener("storage", function (e) { if (e.key === "piste" || e.key === "lecture") lireDistant(); });
E.distant = function () { return distant && { id: distant.s.id, pret: !!distant.sp }; };
function boucleSpectre() {
  bouclage = 0;
  var a = spectre.audio, s = spectre.son, sp = null, t = 0;
  if (a && !a.paused && !a.ended) { sp = spectre.sp; t = a.currentTime; }
  else if (distant) { s = distant.s; sp = distant.sp; t = distant.t + (Date.now() - distant.at) / 1000; }
  else {
    etat.niveau = 0; etat.bandes.fill(0); H.style.setProperty("--niveau", 0);
    if (etat.joue) { etat.joue = null; majCouleurs(); }
    return;
  }
  if (etat.joue !== s) { etat.joue = s; majCouleurs(); }
  if (sp) {
    spectre.trame = bandesA(sp, t, etat.bandes);
    var niv = 0, g = 0, ai = 0; for (var j = 0; j < 16; j++) { niv += etat.bandes[j]; if (j < 5) g += etat.bandes[j]; if (j > 10) ai += etat.bandes[j]; }
    etat.niveau = niv / 16; spectre.bandes = Array.prototype.slice.call(etat.bandes);
    H.style.setProperty("--niveau", etat.niveau.toFixed(3)); H.style.setProperty("--grave", (g / 5).toFixed(3)); H.style.setProperty("--aigu", (ai / 5).toFixed(3));
    var dq = D.querySelector(".piste.joue .disque canvas"); if (dq && spectre.images % 3 === 0) S.rosaceSon(dq, s, etat.bandes);
    spectre.images++;
  }
  bouclage = requestAnimationFrame(boucleSpectre);
}
function arreterTout(sauf) { D.querySelectorAll("audio, video").forEach(function (a) { if (a !== sauf && !a.paused) a.pause(); }); }

/* Ondes réelles (SVG, partie jouée découpée par --prog) */
function onde(el) {
  if (el._ok) return; el._ok = 1;
  var p = el.getAttribute("data-pics") || "", v = [];
  for (var i = 0; i < p.length; i++) v.push(parseInt(p.charAt(i), 36) / 35);
  var n = v.length || 1, d = "";
  v.forEach(function (x, k) { var h = Math.max(5, x * 94); d += "M" + (k + 0.2).toFixed(1) + " " + (50 - h / 2).toFixed(1) + "h.6v" + h.toFixed(1) + "h-.6z"; });
  el.innerHTML = "<svg viewBox=\"0 0 " + n + " 100\" preserveAspectRatio=\"none\" aria-hidden=\"true\"><path fill=\"currentColor\" d=\"" + d + "\"/>" +
    "<path class=\"joue-part\" fill=\"currentColor\" d=\"" + d + "\" style=\"clip-path:inset(0 calc(100% - var(--prog, 0) * 100%) 0 0)\"/></svg>";
}

/* Carte d'une partition (mêmes balises que generer.py) */
function mini(a, t, c) { return "<button type=\"button\" class=\"" + (c || "mini") + "\" " + a + ">" + t + "</button>"; }
function fils(i) { return "--c1:" + i.c1 + ";--c2:" + i.c2 + ";--c3:" + i.c3; }
function carteIcone(i, k) {
  var u = esc(S.lien(i));
  return "<article class=\"icone\" id=\"" + i.id + "\" data-i=\"" + i.k + "\" style=\"" + fils(i) + ";--i:" + ((k || 0) % 10) + "\">" +
    "<a class=\"icone-fig encre\" href=\"" + u + "\" aria-label=\"Ouvrir n° " + i.num + " : " + esc(i.nom) + ", " + esc(i.partie) + " ·\xa0" + esc(S.compositeur(i)) + "\"><img src=\"" + esc(S.src(i)) + "\" alt=\"\" width=\"440\" height=\"622\" loading=\"lazy\" decoding=\"async\"></a>" +
    "<h3 class=\"icone-nom\"><a href=\"" + u + "\">" + esc(i.nom) + "</a></h3>" +
    "<p class=\"icone-meta\"><span>" + esc(i.partie || "Ensemble") + "</span> ·\xa0<span>" + esc(S.compositeur(i)) + "</span> ·\xa0<span>" + i.pages + " p.</span></p></article>";
}
E.carteIcone = carteIcone;

/* Description tirée des mesures */
var GAMME = ["do", "do♯", "ré", "mi♭", "mi", "fa", "fa♯", "sol", "sol♯", "la", "si♭", "si"];
var TONS = { "0": "do majeur ou la mineur", "1": "sol majeur ou mi mineur", "2": "ré majeur ou si mineur", "3": "la majeur ou fa♯ mineur", "4": "mi majeur ou do♯ mineur", "5": "si majeur ou sol♯ mineur", "6": "fa♯ majeur ou ré♯ mineur", "7": "do♯ majeur ou la♯ mineur",
  "-1": "fa majeur ou ré mineur", "-2": "si♭ majeur ou sol mineur", "-3": "mi♭ majeur ou do mineur", "-4": "la♭ majeur ou fa mineur", "-5": "ré♭ majeur ou si♭ mineur", "-6": "sol♭ majeur ou mi♭ mineur", "-7": "do♭ majeur ou la♭ mineur" };
function note(m) { return GAMME[m % 12] + "\xa0" + (Math.floor(m / 12) - 2); } // octaves françaises : la 3 = 440 Hz
console.assert(note(69) === "la\xa03" && note(60) === "do\xa03", "effets.js : note");
function pluriel(n, mot) { return n.toLocaleString("fr-FR") + "\xa0" + mot + (n > 1 ? "s" : ""); }
function decrire(i) {
  var c = S.compositeur(i), p = i.partie, a = i.armure, h = i.nom;
  if (p) h += /^Conducteur/.test(p) ? ", " + p.toLowerCase() + " (toutes les parties réunies)" : ", partie " + (/^[aeiouyéèê]/i.test(p) ? "d’" : "de ") + p.charAt(0).toLowerCase() + p.slice(1);
  h += c === "Anonyme" || /non indiqué/.test(c) ? ". Auteur non nommé" : ". Musique : " + c;
  h += ". " + pluriel(i.pages, "page") + (i.notes ? ", " + pluriel(i.notes, "note") + " lues dans le dessin, " + (i.bas === i.haut ? "toutes sur " + note(i.bas) : "de " + note(i.bas) + " à " + note(i.haut)) : ", notes non lisibles par le site") + ". ";
  if (i.notes) h += (a ? "Armure : " + Math.abs(a) + (a > 0 ? " dièse" : " bémol") + (Math.abs(a) > 1 ? "s" : "") : "Rien à la clef") + " (" + TONS[a] + ", hauteurs écrites)" + (i.mesure ? ", mesure à " + i.mesure : "") + ". ";
  return h + "Gravure : " + (i.moteur || "logiciel non déclaré") + ". Le programme pose " + pluriel(i.gestes, "geste") + ".";
}
E.decrire = decrire;

/* Toile : rejoue les tracés d'une trame (partitions.py : 0 glyphe, 1 segment, 2 tracé, 3 image ; 1/16 pt, y vers le bas) */
var TR = {}, ordreTR = [], TAILLE = [5, 6, 4, 8];
window.TRAME = function (id, t) { TR[id] = t; };
function trame(i, cb) {
  if (TR[i.ref]) return cb(TR[i.ref]);
  charger(S.R + "_site/trames/" + i.ref + ".js", function () { ordreTR.push(i.ref); while (ordreTR.length > 4) delete TR[ordreTR.shift()]; cb(TR[i.ref] || null); });
}
function Toile(cv) {
  var ctx = cv.getContext("2d"), T = null, G = [], IM = [], v = null, o = [], P = [], tr = [], ech = 1, me = { fait: 0, total: 0, page: 0, encre: "#fff6dc", fil: "#d4af37", pos: [0, 0] };
  function glyphe(k) { return G[k] || (G[k] = new Path2D(T.g[k])); }
  function image(k) {
    if (IM[k]) return IM[k];
    var t = T.i[k], c = D.createElement("canvas"), w = c.width = Math.max(1, t[0]), h = c.height = Math.max(1, t[1]), x = c.getContext("2d"), d = x.createImageData(w, h), s = t[3] ? atob(t[3]) : "", l = (w + 7) >> 3, e = S.hexRgb(me.encre);
    for (var y = 0; y < h; y++) for (var z = 0; z < w; z++) if (s && ((s.charCodeAt(y * l + (z >> 3)) >> (7 - (z & 7))) & 1) === t[2]) { var q = (y * w + z) * 4; d.data[q] = e[0]; d.data[q + 1] = e[1]; d.data[q + 2] = e[2]; d.data[q + 3] = 255; }
    x.putImageData(d, 0, 0); return (IM[k] = c);
  }
  me.charger = function (t, n) {
    if (t !== T) { T = t; G = []; IM = []; }
    var p = T.p[n]; v = p[0] ? p[0].split(" ").map(Number) : []; tr = p[1]; P = []; o = [];
    for (var k = 0; k < v.length; k += TAILLE[v[k]]) o.push(k);
    me.page = n; me.total = o.length; me.effacer();
  };
  me.effacer = function () { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height); me.fait = 0; ech = T ? cv.width / T.w : 1; };
  me.recolorer = function (encre, fil) { me.encre = encre; me.fil = fil; IM = []; };
  me.echelle = function () { return ech; };
  function tracer(k) {
    var a = o[k], e = ech / 16, m;
    switch (v[a]) {
      case 0: m = T.m[v[a + 2]]; me.pos = [v[a + 3] / 16, v[a + 4] / 16]; ctx.setTransform(ech * m[0] / 1000, -ech * m[1] / 1000, ech * m[2] / 1000, -ech * m[3] / 1000, me.pos[0] * ech, me.pos[1] * ech); ctx.fillStyle = me.encre; ctx.fill(glyphe(v[a + 1])); return;
      case 1: me.pos = [v[a + 3] / 16, v[a + 4] / 16]; ctx.setTransform(e, 0, 0, e, 0, 0); ctx.lineWidth = Math.max(v[a + 5], 0.75 / e); ctx.lineCap = "butt"; ctx.strokeStyle = Math.abs(v[a + 3] - v[a + 1]) > 1600 ? me.fil : me.encre; // une portée : fil de la famille
        ctx.beginPath(); ctx.moveTo(v[a + 1], v[a + 2]); ctx.lineTo(v[a + 3], v[a + 4]); ctx.stroke(); return;
      case 2: m = tr[v[a + 1]]; ctx.setTransform(e, 0, 0, e, 0, 0); var c = P[v[a + 1]] || (P[v[a + 1]] = new Path2D(m)), q = /^M(-?\d+) (-?\d+)/.exec(m); if (q) me.pos = [q[1] / 16, q[2] / 16];
        ctx.fillStyle = ctx.strokeStyle = me.encre; if (v[a + 3] !== 1) ctx.fill(c); if (v[a + 3]) { ctx.lineWidth = Math.max(v[a + 2], 0.6 / e); ctx.lineJoin = "round"; ctx.stroke(c); } return;
      case 3: var i = image(v[a + 1]), b = v.slice(a + 2, a + 8); ctx.setTransform(e * b[0] / i.width, -e * b[1] / i.width, -e * b[2] / i.height, e * b[3] / i.height, e * (b[4] + b[2]), e * (b[5] - b[3])); ctx.drawImage(i, 0, 0); me.pos = [b[4] / 16, b[5] / 16];
    }
  }
  me.aller = function (n) { n = Math.max(0, Math.min(me.total, Math.round(n))); if (n < me.fait) me.effacer(); while (me.fait < n) tracer(me.fait++); };
  return me;
}
E.Toile = Toile;

/* Module signature « Le Métier » : la partition se retisse geste après geste, dans l'ordre exact de son programme PostScript.
   Un seul composant pour la page pages/metier.html et pour la visionneuse. */
function Metier(boite, dansDialogue) {
  boite.innerHTML = "<div class=\"mt-boite\"><div class=\"mt-scene\"><div class=\"mt-toile\"><canvas class=\"mt-cv\" role=\"img\"></canvas><canvas class=\"mt-lueurs\" aria-hidden=\"true\"></canvas><div class=\"mt-secours encre\"><img alt=\"\"></div><i class=\"mt-navette\" aria-hidden=\"true\"></i></div>" +
    "<div class=\"mt-barre\"><button type=\"button\" class=\"bouton bouton-plein mt-tisser\">▶ Tisser</button><input type=\"range\" class=\"mt-curseur\" min=\"0\" max=\"1000\" value=\"0\" aria-label=\"Avancement du tissage de la page\"><span class=\"mt-compte\"></span></div>" +
    "<div class=\"mt-barre\"><span class=\"mt-pages\">" + mini("data-page=\"-1\" aria-label=\"Page précédente\"", "◂") + "<b></b>" + mini("data-page=\"1\" aria-label=\"Page suivante\"", "▸") + "</span>" +
    "<label class=\"champ\">Vitesse <select class=\"mt-vitesse\"><option value=\"0.4\">lente</option><option value=\"1\" selected>normale</option><option value=\"3\">rapide</option><option value=\"12\">très rapide</option></select></label>" + mini("", "♪ Chanter l’incipit", "bouton mt-chanter") + "</div><p class=\"mt-etat\" role=\"status\"></p></div>" +
    "<div class=\"mt-infos\"><p class=\"sur-titre mt-sur\"></p><h2 id=\"mt-titre\" class=\"mt-titre\"></h2><p class=\"mt-grave\"></p><ul class=\"puces\"></ul><p class=\"mt-desc\"></p><div class=\"actions mt-actions\"></div>" +
    "<details class=\"mt-parties\"><summary></summary><ul></ul></details><div class=\"mt-cousins\"><h3>Voisines d’empreinte</h3><ul></ul></div>" +
    "<div class=\"mt-nav\">" + mini("data-nav=\"-1\"", "← Précédente") + mini("data-nav=\"1\"", "Suivante →") + "</div></div></div>";
  function q(s) { return boite.querySelector(s); }
  var toile = q(".mt-toile"), cv = q(".mt-cv"), lu = q(".mt-lueurs"), lctx = lu.getContext("2d"), nav = q(".mt-navette"), cur = q(".mt-curseur"), btn = q(".mt-tisser"), etatTxt = q(".mt-etat"), t = Toile(cv);
  var M = { i: null, page: 0, joue: false, pret: false, toile: t, gestes: 0 }, TT = null, raf = 0, prec = 0, reste = 0;
  function dim() { var r = Math.min(devicePixelRatio || 1, 2), w = Math.max(200, toile.clientWidth), h = w * (TT ? TT.h / TT.w : 1.414); toile.style.aspectRatio = TT ? TT.w + " / " + TT.h : "1 / 1.414"; [cv, lu].forEach(function (c) { c.width = Math.round(w * r); c.height = Math.round(h * r); }); }
  function teinter() { t.recolorer(S.soie(M.i.c2), S.soie(M.i.c1)); }
  function maj() {
    M.gestes = t.fait; cur.value = t.total ? Math.round(t.fait / t.total * 1000) : 0; cur.setAttribute("aria-valuetext", Math.round(cur.value / 10) + " %");
    q(".mt-compte").textContent = t.fait.toLocaleString("fr-FR") + " / " + pluriel(t.total, "geste");
    btn.textContent = M.joue ? "❚❚ Suspendre" : t.total && t.fait >= t.total ? "↻ Retisser" : "▶ Tisser";
    var e = toile.clientWidth / (TT ? TT.w : 1); nav.style.transform = "translate(" + (t.pos[0] * e).toFixed(1) + "px," + (t.pos[1] * e).toFixed(1) + "px)"; nav.classList.toggle("active", M.joue);
  }
  function boucle(now) {
    raf = 0; if (!M.joue || !boite.isConnected) return;
    var dt = Math.min(0.1, (now - (prec || now)) / 1000); prec = now; reste += t.total / 9 * +q(".mt-vitesse").value * dt; // une page en 9 s à vitesse normale
    var n = Math.floor(reste); reste -= n; t.aller(t.fait + n); if (t.fait >= t.total) M.joue = false; maj();
    if (M.joue) raf = requestAnimationFrame(boucle);
  }
  M.jouer = function () { if (!M.pret) return; if (t.fait >= t.total) t.effacer(); M.joue = true; prec = 0; reste = 0; maj(); if (!raf) raf = requestAnimationFrame(boucle); };
  M.suspendre = function () { M.joue = false; maj(); };
  M.finir = function () { M.joue = false; t.aller(t.total); maj(); };
  function poserPage(n, complet) {
    n = Math.max(0, Math.min(TT.p.length - 1, n)); M.page = n; lctx.clearRect(0, 0, lu.width, lu.height); t.charger(TT, n);
    q(".mt-pages b").textContent = "page " + (n + 1) + " / " + TT.p.length; boite.querySelectorAll("[data-page]").forEach(function (b) { b.disabled = b.getAttribute("data-page") < 0 ? n === 0 : n === TT.p.length - 1; });
    cv.setAttribute("aria-label", M.i.nom + ", " + (M.i.partie || "partition") + ", page " + (n + 1) + " sur " + TT.p.length);
    if (complet || reduit()) M.finir(); else M.jouer();
  }
  M.poserPage = poserPage;
  M.lueurs = function (notes, h) { // les notes chantées s'allument sur la page (points PostScript, origine en bas)
    var e = lu.width / TT.w; lctx.clearRect(0, 0, lu.width, lu.height); lctx.globalCompositeOperation = "source-over";
    notes.forEach(function (n) { var x = n[0] * e, y = (h - n[1]) * e, r = 13 * e, g = lctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, S.soie(M.i.c3)); g.addColorStop(0.35, S.soie(M.i.c3) + "b0"); g.addColorStop(1, S.soie(M.i.c3) + "00"); lctx.globalAlpha = n[2]; lctx.fillStyle = g; lctx.beginPath(); lctx.arc(x, y, r, 0, 6.2832); lctx.fill(); });
    lctx.globalAlpha = 1;
  };
  M.montrer = function (i) {
    incipit.taire(); M.joue = false; M.pret = false; M.i = i; TT = null; boite.setAttribute("style", fils(i));
    var c = S.compositeur(i), sec = q(".mt-secours"), im = sec.querySelector("img"); sec.hidden = false; im.src = S.chemin(i.grand); cv.setAttribute("aria-label", i.nom);
    q(".mt-sur").textContent = "n° " + i.num + " ·\xa0" + S.famille(i) + " ·\xa0" + S.strate(i); q(".mt-titre").textContent = i.nom;
    q(".mt-grave").textContent = [i.grave ? "Titre gravé : " + i.grave : "", "fichier " + i.brut].filter(Boolean).join(" ·\xa0");
    var pu = [i.partie, c, i.opus, pluriel(i.pages, "page"), i.notes ? S.armureCourte(i.armure) : "", i.mesure].filter(Boolean);
    q(".puces").innerHTML = pu.map(function (x) { return "<li><button type=\"button\" class=\"puce\" data-copier=\"" + esc(x) + "\" aria-label=\"Copier " + esc(x) + "\">" + esc(x) + "</button></li>"; }).join("");
    q(".mt-desc").textContent = decrire(i);
    q(".mt-actions").innerHTML = "<a class=\"mini\" href=\"" + esc(S.chemin(i.pdf)) + "\" target=\"_blank\" rel=\"noopener\">▤ PDF</a>" + i.formats.map(function (f) { return "<a class=\"mini\" href=\"" + esc(S.chemin(f[0])) + "\" download>⇩ Original .ps" + (f[1] === "PostScript" ? "" : " " + f[1]) + "</a>"; }).join("") +
      mini("data-theme-oeuvre", "◐ En faire mon thème") + (dansDialogue ? "<a class=\"mini mt-page\" href=\"" + esc(S.lien(i)) + "\">≣ Page du métier</a>" : "") + "<a class=\"mini\" href=\"" + esc(S.R + "pages/" + STR[i.st][2] + "#" + i.id) + "\">▥ Voir dans le " + esc(S.strate(i).toLowerCase()) + "</a>";
    var base = function (x) { return x.nom.replace(/, mvt\s\d+$/, ""); }, meme = IC.filter(function (x) { return x !== i && x.comp === i.comp && base(x) === base(i); }), d = q(".mt-parties"); d.hidden = !meme.length; d.open = false;
    d.querySelector("summary").textContent = "Autres partitions de la même œuvre (" + meme.length + ")"; d.querySelector("ul").innerHTML = meme.map(function (x) { return "<li>" + mini("data-i=\"" + x.k + "\"", esc((x.partie || "Ensemble") + (/mvt/.test(x.nom) ? x.nom.slice(base(x).length) : "") + " ·\xa0" + x.brut)) + "</li>"; }).join("");
    q(".mt-cousins ul").innerHTML = i.cousins.map(function (k) { var x = IC[k]; return "<li><button type=\"button\" class=\"cousin\" data-i=\"" + k + "\" style=\"" + fils(x) + "\"><span class=\"encre\"><img src=\"" + esc(S.src(x)) + "\" alt=\"\" width=\"44\" height=\"62\"></span><span>" + esc(x.nom) + "<br><small>" + esc((x.partie ? x.partie + " ·\xa0" : "") + S.compositeur(x)) + "</small></span></button></li>"; }).join("");
    var ch = q(".mt-chanter"); ch.disabled = !i.chant; ch.textContent = i.chant ? "♪ Chanter l’incipit" : "♪ Notes non lisibles";
    q(".mt-pages b").textContent = "page 1 / " + i.pages; etatTxt.textContent = i.poids > 2500 ? "Trame de " + (i.poids / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " Mo : quelques secondes de montage…" : "Montage de la trame…";
    toile.classList.remove("cadree"); etat.son = i; majCouleurs();
    trame(i, function (tr) {
      if (M.i !== i) return;
      if (!tr) { etatTxt.textContent = "Trame introuvable : seule l’image de la première page est affichée."; return; }
      TT = tr; M.pret = true; dim(); teinter(); poserPage(0, false); sec.hidden = true; etatTxt.textContent = "";
    });
  };
  boite.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b || !M.i) return;
    if (b === btn) { if (M.joue) M.suspendre(); else M.jouer(); }
    else if (b.hasAttribute("data-page") && TT) { incipit.taire(); poserPage(M.page + +b.getAttribute("data-page")); }
    else if (b.hasAttribute("data-nav")) M.voisin(+b.getAttribute("data-nav"));
    else if (b.hasAttribute("data-i")) E.visionneuse.ouvrir(+b.getAttribute("data-i"));
    else if (b.classList.contains("mt-chanter")) { if (incipit.joue) incipit.taire(); else incipit.chanter(M); }
    else if (b.hasAttribute("data-theme-oeuvre")) { var th = S.themeProche(M.i.c1), r = b.getBoundingClientRect(); S.ecrire("cameleon", "0"); S.changerAmbiance(th, S.ambianceActive()[1], r.left + r.width / 2, r.top + r.height / 2); S.toast("Thème adopté : " + window.AMBIANCES.l[th].n, M.i.c1); }
  });
  cur.addEventListener("input", function () { if (!TT) return; M.joue = false; t.aller(cur.value / 1000 * t.total); maj(); });
  M.voisin = function (s) { E.visionneuse.ouvrir((M.i.k + s + IC.length) % IC.length); };
  M.touche = function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey || (e.target.closest && e.target.closest("input, select, textarea, [role=slider]"))) return;
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); M.voisin(e.key === "ArrowRight" ? 1 : -1); }
    else if (e.key === " " && !(e.target.closest && e.target.closest("button, a, summary, canvas"))) { e.preventDefault(); btn.click(); }
    else if (/^c$/i.test(e.key) && M.i && M.i.chant) q(".mt-chanter").click();
  };
  function redessiner() { if (!TT) return; var n = t.fait; dim(); teinter(); t.effacer(); t.aller(n); maj(); }
  var tempo = 0; addEventListener("resize", function () { clearTimeout(tempo); tempo = setTimeout(redessiner, 200); });
  D.addEventListener("ambiance", function () { if (boite.offsetParent !== null || !dansDialogue) redessiner(); });
  return M;
}

/* Module signature « Le fil chanté » : les notes lues dans le dessin sont jouées par des oscillateurs (aucun son enregistré) ;
   elles s'allument sur la page et font vibrer, en direct, les cinq fils du moteur de lumière. */
var incipit = E.incipit = { joue: null, notes: 0, allumees: 0 }, ac = null, choeur = [], ir = 0;
incipit.taire = function () {
  if (!incipit.joue) return; var M = incipit.joue; incipit.joue = null; cancelAnimationFrame(ir);
  choeur.forEach(function (o) { try { o.stop(); } catch (e) { /* déjà arrêté */ } }); choeur = []; etat.bandes.fill(0); etat.niveau = 0; etat.joue = null; H.style.setProperty("--niveau", 0); majCouleurs(); M.lueurs([], 1);
  var b = D.querySelector(".mt-chanter[aria-pressed=\"true\"]"); if (b) { b.setAttribute("aria-pressed", "false"); b.textContent = "♪ Chanter l’incipit"; }
};
incipit.chanter = function (M) {
  var i = M.i; if (!i || !i.chant || !M.pret) return;
  if (!ac) ac = new (window.AudioContext || window.webkitAudioContext)(); // premier geste : le son est permis
  ac.resume(); arreterTout();
  if (window.INCIPITS) go(); else charger(S.R + "_site/incipits.js", go);
  function go() {
    var c = window.INCIPITS && window.INCIPITS[i.ref]; if (!c) { S.toast("Incipit introuvable"); return; }
    if (M.page !== c[0]) M.poserPage(c[0], true); else M.finir();
    var N = [], s = 60 / c[2] / 48, n = c[3], t0 = ac.currentTime + 0.12, gm = ac.createGain(), cp = ac.createDynamicsCompressor(), vol = parseFloat(S.lire("volume"));
    gm.gain.value = 0.32 * (vol >= 0 && vol <= 1 ? vol : 1); gm.connect(cp); cp.connect(ac.destination);
    for (var k = 0; k < n.length; k += 5) N.push({ t: n[k] * s, d: Math.max(0.09, n[k + 1] * s), m: n[k + 2], x: n[k + 3], y: n[k + 4] });
    N.forEach(function (o) { // voix douce : triangle + octave discrète
      [["triangle", 1, 0.5], ["sine", 2, 0.12]].forEach(function (v) {
        var os = ac.createOscillator(), g = ac.createGain(), a = t0 + o.t, z = a + o.d * 0.95 + 0.12; os.type = v[0]; os.frequency.value = 440 * Math.pow(2, (o.m - 69) / 12) * v[1];
        g.gain.setValueAtTime(0, a); g.gain.linearRampToValueAtTime(v[2], a + 0.014); g.gain.exponentialRampToValueAtTime(v[2] * 0.35, a + Math.max(0.05, o.d * 0.6)); g.gain.exponentialRampToValueAtTime(0.0006, z); os.connect(g); g.connect(gm); os.start(a); os.stop(z + 0.02); choeur.push(os);
      });
    });
    var fin = Math.max.apply(null, N.map(function (o) { return o.t + o.d; })) + 0.25, b = D.querySelector(".mt-chanter"); incipit.joue = M; incipit.notes = N.length; incipit.allumees = 0; incipit.fin = fin; etat.joue = i; majCouleurs();
    if (b) { b.setAttribute("aria-pressed", "true"); b.textContent = "■ Faire taire"; }
    (function pas() {
      if (incipit.joue !== M) return;
      var t = ac.currentTime - t0, vus = [], niv = 0; etat.bandes.fill(0);
      N.forEach(function (o) { if (t < o.t || t > o.t + o.d + 0.18) return; var f = Math.max(0, 1 - (t - o.t) / (o.d + 0.18)), j = Math.max(0, Math.min(15, Math.round((o.m - 40) / 48 * 15))); vus.push([o.x, o.y, 0.25 + 0.75 * f]); if (!o.vu) { o.vu = 1; incipit.allumees++; } for (var e = -1; e < 2; e++) if (j + e >= 0 && j + e < 16) etat.bandes[j + e] = Math.max(etat.bandes[j + e], f * (e ? 0.55 : 1)); });
      for (var k = 0; k < 16; k++) niv += etat.bandes[k]; etat.niveau = Math.min(1, niv / 7); H.style.setProperty("--niveau", etat.niveau.toFixed(3)); M.lueurs(vus, c[1]);
      if (t > fin) incipit.taire(); else ir = requestAnimationFrame(pas);
    })();
  }
};

/* Visionneuse : le métier dans une fenêtre ; sur pages/metier.html, le métier de la page */
var vision = E.visionneuse = { ouvert: false, icone: null, metier: null }, vs = null, MP = null;
vision.ouvrir = function (k, depuis) {
  var i = S.icone(k); if (!i || i.musique) return;
  vision.icone = i.id;
  if (MP) { MP.montrer(i); history.replaceState(null, "", "#" + i.ref); $("metier-num").value = i.num; var r = $("metier").getBoundingClientRect(); if (r.top < 0 || r.top > innerHeight * 0.6) $("metier").scrollIntoView({ behavior: reduit() ? "instant" : "smooth" }); return; }
  if (!vs) {
    vs = S.dialogue("visionneuse", "mt-titre", S.FERMER + "<div class=\"vs-place\"></div>"); vision.metier = Metier(vs.querySelector(".vs-place"), true);
    vs.addEventListener("keydown", vision.metier.touche);
    vs.addEventListener("ferme", function () { vision.ouvert = false; vision.metier.suspendre(); incipit.taire(); etat.son = null; majCouleurs(); });
  }
  S.ouvrirDlg(vs, vision.ouvert ? vs._origine : depuis || D.activeElement); vision.ouvert = true; vs.scrollTop = 0; vision.metier.montrer(i);
};
D.addEventListener("click", function (e) { // en capture : avant la navigation par inondation
  if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || !e.target.closest) return;
  var a = e.target.closest("a[href*=\"metier.html#\"], canvas.rang-toile[data-i]"); if (!a || a.classList.contains("mt-page")) return;
  var i = a.tagName === "CANVAS" ? IC[+a.getAttribute("data-i")] : S.icone(decodeURIComponent(a.getAttribute("href").split("#")[1])); if (!i) return;
  e.preventDefault(); vision.ouvrir(i.k, a.tagName === "CANVAS" ? $("lampas-lien") : a);
}, true);
function pageMetier() {
  var z = $("metier"); if (!z || !MOD.metier) return;
  MP = E.metier = vision.metier = Metier(z, false);
  function duHash() { var h = decodeURIComponent(location.hash.slice(1)); return S.icone(h) || IC[REM[0]] || IC[0]; }
  function poser(i) { MP.montrer(i); vision.icone = i.id; $("metier-num").value = i.num; }
  poser(duHash()); addEventListener("hashchange", function () { poser(duHash()); });
  D.addEventListener("keydown", function (e) { if (!D.querySelector("dialog[open]")) MP.touche(e); });
  $("metier-choix").addEventListener("submit", function (e) { e.preventDefault(); var n = +$("metier-num").value; if (IC[n - 1]) vision.ouvrir(n - 1); else S.toast("Il y a " + IC.length + " partitions : choisissez un numéro de 1 à " + IC.length); });
  $("metier-chercher").addEventListener("click", function () { S.ouvrirConsole(this); });
}

/* Module signature « Le grand lampas » : l'étoffe de toute la collection. Chaque motif est la ligne mélodique du début de l'œuvre et son reflet. */
var lampas = E.lampas = { rangs: 0, motifs: 0, choisi: -1, defilement: false };
function construireLampas() {
  var z = $("lampas"); if (!z || !MOD.lampas) return;
  var toiles = [].slice.call(z.querySelectorAll(".rang-toile")), lk = $("lampas-lien"), ann = $("lampas-annonce"), rangs = z.querySelector(".rangs"), vise = D.createElement("span"), LE = 50;
  vise.className = "lampas-vise"; vise.setAttribute("aria-hidden", "true"); rangs.appendChild(vise);
  lampas.defilement = H.classList.contains("cap-defilement") && !!(window.CSS && CSS.supports("animation-timeline: view()"));
  function cols(cv) { return cv.clientWidth < 620 ? 25 : LE; }
  function tisser(cv) {
    var le = +cv.getAttribute("data-le"), lot = IC.slice(le * LE, le * LE + LE), n = cols(cv), li = Math.ceil(LE / n), r = Math.min(devicePixelRatio || 1, 2), W = cv.clientWidth, hc = 56, x = cv.getContext("2d");
    cv.style.height = hc * li + "px"; cv.width = Math.round(W * r); cv.height = Math.round(hc * li * r); x.setTransform(r, 0, 0, r, 0, 0); x.fillStyle = "#0b0710"; x.fillRect(0, 0, W, hc * li);
    lot.forEach(function (i, k) {
      var w = W / n, x0 = (k % n) * w, y0 = Math.floor(k / n) * hc, m = y0 + hc / 2, h = hc / 2 - 4, c = i.contour, j, p = [];
      x.fillStyle = i.c1; x.globalAlpha = 0.1 + 0.07 * (k % 2); x.fillRect(x0, y0, w, hc);
      for (j = 0; j < (c.length || 5); j++) p.push([x0 + 1.5 + (w - 3) * j / ((c.length || 5) - 1), (c ? 0.14 + 0.86 * parseInt(c.charAt(j), 36) / 35 : [0, 0.5, 0.9, 0.5, 0][j]) * h]);
      x.beginPath(); p.forEach(function (q, j) { x[j ? "lineTo" : "moveTo"](q[0], m - q[1]); }); p.slice().reverse().forEach(function (q) { x.lineTo(q[0], m + q[1]); }); x.closePath(); x.globalAlpha = 0.34; x.fill();
      x.globalAlpha = 1; x.strokeStyle = S.lumineux(i.c2); x.lineWidth = 1.3; x.stroke();
      if (i.chant === 0) { x.fillStyle = "#fff6dc"; x.fillRect(x0 + w / 2 - 1, m - 1, 2, 2); }
      lampas.motifs++;
    });
    x.globalAlpha = 0.2; x.fillStyle = "#0b0710"; for (var y = 0; y < hc * li; y += 3) x.fillRect(0, y, W, 1); // la trame
    x.globalAlpha = 1; lampas.rangs++;
  }
  function boite(k) { var cv = toiles[Math.floor(k / LE)], n = cols(cv), a = cv.getBoundingClientRect(), b = rangs.getBoundingClientRect(), j = k % LE; return { x: a.left - b.left + (j % n) * a.width / n, y: a.top - b.top + Math.floor(j / n) * 56, w: a.width / n, h: 56 }; }
  function choisir(k, dire) {
    k = Math.max(0, Math.min(IC.length - 1, k)); if (k === lampas.choisi && !dire) return; lampas.choisi = k; var i = IC[k], b = boite(k), t = "n° " + i.num + " ·\xa0" + i.nom + (i.partie ? " ·\xa0" + i.partie : "") + " ·\xa0" + S.compositeur(i);
    vise.style.cssText = "display:block;left:" + b.x.toFixed(1) + "px;top:" + b.y.toFixed(1) + "px;width:" + b.w.toFixed(1) + "px;height:56px"; lk.textContent = t; lk.href = S.lien(i); lk.setAttribute("data-i", k); if (dire) ann.textContent = t; if (etat.son !== i) { etat.son = i; majCouleurs(); }
  }
  lampas.choisir = choisir;
  function sous(e) { var cv = e.target, r = cv.getBoundingClientRect(), n = cols(cv), k = +cv.getAttribute("data-le") * LE + Math.floor((e.clientY - r.top) / 56) * n + Math.min(n - 1, Math.floor((e.clientX - r.left) / r.width * n)); return k < IC.length ? k : -1; }
  rangs.addEventListener("pointermove", function (e) { if (!e.target.classList.contains("rang-toile")) return; var k = sous(e); if (k < 0) { e.target.removeAttribute("data-i"); return; } e.target.setAttribute("data-i", k); choisir(k); });
  rangs.addEventListener("pointerdown", function (e) { if (e.target.classList.contains("rang-toile")) { var k = sous(e); if (k >= 0) { e.target.setAttribute("data-i", k); choisir(k); } } });
  lk.addEventListener("keydown", function (e) {
    var pas = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: LE, ArrowUp: -LE }[e.key]; if (!pas && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault(); choisir(e.key === "Home" ? 0 : e.key === "End" ? IC.length - 1 : Math.max(0, lampas.choisi) + pas, true);
  });
  var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { io.unobserve(e.target); tisser(e.target); } }); }, { rootMargin: "600px" });
  toiles.forEach(function (c) { if (c.clientWidth < 620) c.style.height = "112px"; io.observe(c); });
  var tempo = 0, large = innerWidth; addEventListener("resize", function () { if (innerWidth === large) return; large = innerWidth; clearTimeout(tempo); tempo = setTimeout(function () { toiles.forEach(tisser); vise.style.display = "none"; }, 250); });
}

/* Mur des partitions (accueil) */
var mur = E.mur = { resultats: 0, affiches: 0, etat: { fam: -1, comp: -1, q: "", tri: "num" } };
function construireMur() {
  var g = $("mur-grille"); if (!g || !MOD.mur) return;
  var filtres = D.querySelector(".mur-outils .filtres"), noeuds = {}, liste = [], LOT = 48, vue = LOT, params = new URLSearchParams(location.search), voulu = params.get("famille"), cp = params.get("compositeur");
  if (cp != null && /^\d+$/.test(cp) && $("mur-comp").querySelector("option[value=\"" + cp + "\"]")) { mur.etat.comp = +cp; $("mur-comp").value = cp; }
  FAM.forEach(function (f, k) { if (f[0] === voulu) mur.etat.fam = k; });
  filtres.innerHTML = [[-1, "Toutes", IC.length.toLocaleString("fr-FR")]].concat(FAM.map(function (f, k) { return [k, "<i class=\"fil-puce\" style=\"--p:" + f[2] + "\"></i>" + esc(f[1]), IC.filter(function (i) { return i.fam === k; }).length]; }))
    .map(function (f) { return mini("data-fam=\"" + f[0] + "\" aria-pressed=\"" + (mur.etat.fam === f[0]) + "\"", f[1] + " <small>" + f[2] + "</small>", "filtre"); }).join("");
  function noeud(i) { if (!noeuds[i.k]) { var t = D.createElement("template"); t.innerHTML = carteIcone(i, i.k); noeuds[i.k] = t.content.firstChild; } return noeuds[i.k]; }
  function calculer() {
    var e = mur.etat, q = S.sansAccent(e.q.trim()), num = /^(n°\s*)?\d+$/.test(q) ? q.replace(/\D/g, "") : null, mots = q.split(/\s+/);
    liste = IC.filter(function (i) {
      if (e.fam >= 0 && i.fam !== e.fam) return false;
      if (e.comp >= 0 && i.comp !== e.comp) return false;
      if (num && String(i.num) === num) return true;
      if (!q) return true;
      var t = i._t || (i._t = S.sansAccent([i.nom, i.partie, S.compositeur(i), i.opus, i.grave, i.brut.replace(/[_-]+/g, " ")].join(" ")));
      return mots.every(function (m) { return t.indexOf(m) >= 0; });
    });
    var nb = function (a, b) { return a.k - b.k; }, alpha = function (f) { return function (a, b) { return f(a).localeCompare(f(b), "fr") || a.k - b.k; }; }, haut = function (i) { return i.notes ? (i.bas + i.haut) / 2 : null; };
    liste.sort({
      num: nb, nom: alpha(function (i) { return i.nom; }), comp: alpha(S.compositeur), pages: function (a, b) { return b.pages - a.pages || nb(a, b); }, notes: function (a, b) { return b.notes - a.notes || nb(a, b); }, armure: function (a, b) { return a.armure - b.armure || nb(a, b); },
      grave: function (a, b) { return (haut(a) || 999) - (haut(b) || 999) || nb(a, b); }, aigu: function (a, b) { return (haut(b) || 0) - (haut(a) || 0) || nb(a, b); }
    }[e.tri]);
    if (num) liste.sort(function (a, b) { return (String(b.num) === num) - (String(a.num) === num); }); // le numéro demandé d'abord
    mur.resultats = liste.length;
  }
  function rendre(flip) {
    var avant = {};
    if (flip && !reduit()) [].forEach.call(g.children, function (c) { avant[c.getAttribute("data-i")] = c.getBoundingClientRect(); });
    var frag = D.createDocumentFragment(), aff = liste.slice(0, vue);
    aff.forEach(function (i) { frag.appendChild(noeud(i)); });
    g.textContent = ""; g.appendChild(frag);
    if (!aff.length) g.innerHTML = "<p class=\"mur-vide\">Aucune partition ne répond. Essayez une autre famille, un autre compositeur ou un mot plus court.</p>";
    mur.affiches = aff.length;
    D.querySelector(".mur-compte").textContent = pluriel(liste.length, "partition") + " ·\xa0" + pluriel(aff.length, "affichée");
    $("mur-plus").hidden = aff.length >= liste.length;
    if (flip && !reduit()) [].forEach.call(g.children, function (c, n) { // FLIP (seulement les 60 premières : au-delà, hors écran)
      if (n > 60) return;
      var a = avant[c.getAttribute("data-i")], b = c.getBoundingClientRect();
      if (a) c.animate([{ transform: "translate(" + (a.left - b.left) + "px," + (a.top - b.top) + "px)" }, { transform: "none" }], { duration: 420, easing: "cubic-bezier(.2,.8,.2,1)" });
      else c.animate([{ transform: "scale(.86)" }, { transform: "none" }], { duration: 320, easing: "ease-out" });
    });
  }
  function maj(flip) { vue = LOT; calculer(); rendre(flip); }
  mur.maj = maj;
  D.querySelector(".mur-outils").addEventListener("click", function (e) {
    var b = e.target.closest("[data-fam]"); if (!b) return;
    mur.etat.fam = +b.getAttribute("data-fam");
    b.parentNode.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    maj(true);
  });
  var tempo = 0;
  $("mur-recherche").addEventListener("input", function () { mur.etat.q = this.value; clearTimeout(tempo); tempo = setTimeout(function () { maj(true); }, 140); });
  $("mur-comp").addEventListener("change", function () { mur.etat.comp = +this.value; maj(true); });
  $("mur-tri").addEventListener("change", function () { mur.etat.tri = this.value; maj(true); });
  $("mur-plus").addEventListener("click", function () { vue += LOT; rendre(false); var c = g.children[vue - LOT]; if (c) { var l = c.querySelector(".icone-nom a"); if (l) l.focus(); } });
  maj(false);
  if (mur.etat.fam >= 0 || mur.etat.comp >= 0) setTimeout(function () { $("mur").scrollIntoView({ behavior: "instant" }); }, 50);
}

/* Carte des empreintes (ACP) */
var carte = E.carte = { etoiles: 0, vue: null, icones: 0 };
function construireCarte() {
  var cv = $("carte"); if (!cv || !MOD.carte) return;
  var ctx = cv.getContext("2d"), info = D.querySelector(".carte-info"), W = 0, Hh = 0, vue = { s: 1, x: 0, y: 0 }, survol = null, glisse = null, pointeurs = {}, raf = 0, imgs = {};
  carte.etoiles = IC.length; carte.vue = vue;
  var X = IC.map(function (i) { return (i.x - 500) / 500 * (innerWidth > 700 ? 1.7 : 1); }), Y = IC.map(function (i) { return (i.y - 500) / 500; });
  function cadrer() { // boîte des points, marge 8 %
    var a = Math.min.apply(0, X), b = Math.max.apply(0, X), c = Math.min.apply(0, Y), d = Math.max.apply(0, Y);
    vue.x = -(a + b) / 2; vue.y = -(c + d) / 2; carte.base = vue.s = Math.min(W / (b - a), Hh / (d - c)) * 0.84 / Math.min(W, Hh) / 0.46 || 0.95;
  }
  function disque(x, y, r, c) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.fill(); }
  function k0() { return Math.min(W, Hh) * 0.46 * vue.s; }
  function px(n) { return W / 2 + (X[n] + vue.x) * k0(); }
  function py(n) { return Hh / 2 - (Y[n] + vue.y) * k0(); }
  function taille() { var r = Math.min(devicePixelRatio || 1, 1.5); W = cv.clientWidth; Hh = cv.clientHeight; cv.width = W * r; cv.height = Hh * r; ctx.setTransform(r, 0, 0, r, 0, 0); demander(); }
  function demander() { if (!raf) raf = requestAnimationFrame(peindre); }
  function image(i) { var m = imgs[i.k]; if (!m) { m = imgs[i.k] = new Image(); m.onload = demander; m.src = S.src(i); } return m.complete && m.naturalWidth ? m : null; }
  function peindre() {
    raf = 0; ctx.fillStyle = "#0b0710"; ctx.fillRect(0, 0, W, Hh);
    var taille_ = Math.min(96, Math.max(24, k0() * 0.055)), visibles = [], n, x, y;
    for (n = 0; n < IC.length; n++) { x = px(n); y = py(n); if (x > -30 && y > -30 && x < W + 30 && y < Hh + 30) visibles.push(n); }
    var icones = visibles.length <= 160; carte.icones = 0;
    visibles.forEach(function (n) {
      var i = IC[n], x = px(n), y = py(n);
      if (icones) { var m = image(i); if (m) { var t = taille_ * 1.25, h = t * m.naturalHeight / m.naturalWidth; ctx.fillStyle = "#1d1230"; ctx.fillRect(x - t / 2, y - h / 2, t, h); ctx.globalCompositeOperation = "screen"; ctx.drawImage(m, x - t / 2, y - h / 2, t, h); ctx.globalCompositeOperation = "source-over"; ctx.strokeStyle = S.lumineux(i.c1); ctx.lineWidth = 1.5; ctx.strokeRect(x - t / 2, y - h / 2, t, h); carte.icones++; return; } } // de près : la page elle-même
      disque(x, y, 5.5, "#0b0710"); disque(x, y, 4.2, S.lumineux(i.c1)); // un nœud de fil
    });
    var hl = survol;
    if (hl) { var p = [px(hl.k), py(hl.k)]; ctx.strokeStyle = "#fff6dc"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(p[0], p[1], icones ? taille_ : 10, 0, 6.2832); ctx.stroke();
      ctx.globalAlpha = 0.7; hl.cousins.forEach(function (j) { ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(px(j), py(j)); ctx.stroke(); }); ctx.globalAlpha = 1; }
  }
  function proche(e) {
    var r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, best = null, bd = 12;
    for (var n = 0; n < IC.length; n++) { var d = Math.hypot(px(n) - x, py(n) - y); if (d < bd) { bd = d; best = IC[n]; } }
    return best;
  }
  cv.addEventListener("pointerdown", function (e) { pointeurs[e.pointerId] = [e.clientX, e.clientY]; glisse = { x: e.clientX, y: e.clientY, bouge: 0 }; cv.setPointerCapture(e.pointerId); cv.classList.add("glisse"); });
  cv.addEventListener("pointermove", function (e) {
    var ids = Object.keys(pointeurs);
    if (ids.length === 2 && pointeurs[e.pointerId]) { // pincement
      var a = pointeurs[ids[0]], b = pointeurs[ids[1]], d0 = Math.hypot(a[0] - b[0], a[1] - b[1]); pointeurs[e.pointerId] = [e.clientX, e.clientY];
      var d1 = Math.hypot(pointeurs[ids[0]][0] - pointeurs[ids[1]][0], pointeurs[ids[0]][1] - pointeurs[ids[1]][1]); if (d0) zoomer(d1 / d0); return;
    }
    if (glisse && pointeurs[e.pointerId]) {
      var k = k0(); vue.x += (e.clientX - glisse.x) / k; vue.y -= (e.clientY - glisse.y) / k;
      glisse.bouge += Math.abs(e.clientX - glisse.x) + Math.abs(e.clientY - glisse.y); glisse.x = e.clientX; glisse.y = e.clientY; pointeurs[e.pointerId] = [e.clientX, e.clientY]; demander(); return;
    }
    var s = proche(e); if (s !== survol) { survol = s; cv.setAttribute("data-i", s ? s.k : ""); info.textContent = s ? "n° " + s.num + " ·\xa0" + s.nom + (s.partie ? " ·\xa0" + s.partie : "") + " ·\xa0" + S.compositeur(s) + " ·\xa0" + S.famille(s) : ""; if (s) { etat.son = s; majCouleurs(); } demander(); }
  });
  var tape = false;
  function fin(e) { delete pointeurs[e.pointerId]; cv.classList.remove("glisse"); tape = !!(glisse && glisse.bouge < 6 && e.type === "pointerup"); glisse = null; }
  cv.addEventListener("pointerup", fin); cv.addEventListener("pointercancel", fin);
  cv.addEventListener("click", function (e) { if (!tape) return; tape = false; var s = proche(e); if (s) vision.ouvrir(s.k, cv); });
  cv.addEventListener("keydown", function (e) { if (e.key === "Enter" && survol) vision.ouvrir(survol.k, cv); });
  function zoomer(f) { vue.s = Math.max(carte.base * 0.6, Math.min(carte.base * 120, vue.s * f)); demander(); }
  cv.addEventListener("wheel", function (e) { e.preventDefault(); zoomer(e.deltaY < 0 ? 1.18 : 1 / 1.18); }, { passive: false });
  cv.addEventListener("keydown", function (e) {
    var pas = 0.1 / vue.s;
    if (e.key === "+" || e.key === "=") zoomer(1.25); else if (e.key === "-") zoomer(1 / 1.25);
    else if (/^Arrow/.test(e.key)) { e.preventDefault(); vue.x += e.key === "ArrowLeft" ? pas : e.key === "ArrowRight" ? -pas : 0; vue.y += e.key === "ArrowDown" ? pas : e.key === "ArrowUp" ? -pas : 0; demander(); }
  });
  $("carte-zoom-plus").addEventListener("click", function () { zoomer(1.5); });
  $("carte-zoom-moins").addEventListener("click", function () { zoomer(1 / 1.5); });
  $("carte-recentrer").addEventListener("click", function () { cadrer(); demander(); });
  addEventListener("resize", taille); taille(); cadrer(); demander();
  carte.ouvrir = function (k) { vision.ouvrir(k, cv); }; carte.peindre = peindre;
  carte.zoomer = function (f, x, y) { if (x != null) { vue.x = -x; vue.y = -y; } vue.s = carte.base * f; peindre(); };
  var boite = $("carte-liste-boite"), l = $("carte-liste");
  if (boite) boite.addEventListener("toggle", function () { // la même carte au clavier, construite à la demande par tranches
    if (!boite.open || l.childElementCount) return;
    (async function () {
      for (var f = 0; f < FAM.length; f++) {
        var ss = IC.filter(function (i) { return i.fam === f; }).sort(function (a, b) { return a.x - b.x; });
        var d = D.createElement("details");
        d.innerHTML = "<summary>" + esc(FAM[f][1]) + " (" + ss.length + ")</summary><ol>" + ss.map(function (i) { return "<li><a href=\"" + esc(S.lien(i)) + "\">n° " + i.num + " ·\xa0" + esc(i.nom + (i.partie ? " ·\xa0" + i.partie : "")) + "</a></li>"; }).join("") + "</ol>";
        l.appendChild(d); await cede();
      }
      carte.liste = true;
    })();
  });
}

/* Spectacle : dérive de voisin en voisin, 7 s chacun */
var spectacle = E.spectacle = { ouvert: false, vues: 0, ouvrir: ouvrirSpectacle };
var sp = null, spTimer = 0, spI = null, spPause = false, verrou = null;
function ouvrirSpectacle(depuis) {
  if (!MOD.spectacle) return;
  if (!sp) {
    sp = S.dialogue("spectacle", "sp-titre", "<div class=\"sp-scene\"><span class=\"encre sp-feuille\"><img alt=\"\"></span><span class=\"encre sp-feuille\"><img alt=\"\"></span><div class=\"sp-legende\"><h2 id=\"sp-titre\"></h2><p></p></div>" +
      "<div class=\"sp-commandes\">" + mini("data-sp=\"-1\" aria-label=\"Précédente\"", "←") + mini("data-sp=\"pause\" aria-pressed=\"false\"", "❚❚ Pause") + mini("data-sp=\"1\" aria-label=\"Suivante\"", "→") + mini("", "✕ Fermer", "mini dlg-fermer") + "</div></div>", "spectacle");
    sp.addEventListener("click", function (e) { var b = e.target.closest("[data-sp]"); if (!b) return; var v = b.getAttribute("data-sp"); if (v === "pause") { spPause = !spPause; b.setAttribute("aria-pressed", String(spPause)); b.textContent = spPause ? "▶ Reprendre" : "❚❚ Pause"; programmer(); } else suivante(+v); });
    sp.addEventListener("keydown", function (e) { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); suivante(e.key === "ArrowRight" ? 1 : -1); } else if (e.key === " " && !e.target.closest(".dlg-fermer")) { e.preventDefault(); sp.querySelector("[data-sp=pause]").click(); } });
    sp.addEventListener("ferme", function () { spectacle.ouvert = false; clearTimeout(spTimer); if (verrou) { verrou.release().catch(function () {}); verrou = null; } if (D.fullscreenElement) D.exitFullscreen().catch(function () {}); etat.plaque = null; majCouleurs(); });
    D.addEventListener("fullscreenchange", function () { var f = spectacle.pleinEcran = D.fullscreenElement === scene; if (f && !sp.open) D.exitFullscreen().then(sp._rendre, function () {}); else if (!f && sp.open && !(D.activeElement && D.activeElement.closest("dialog[open]:not(#spectacle)"))) sp.close(); }); // un seul Échap ferme tout
  }
  spectacle.ouvert = true; spI = null; S.ouvrirDlg(sp, depuis || D.activeElement);
  var scene = sp.querySelector(".sp-scene"); // la norme interdit le plein écran sur <dialog>
  try { if (scene.requestFullscreen && !reduit()) scene.requestFullscreen().catch(function () {}); } catch (e) { /* plein écran refusé : le dialogue occupe déjà l'écran */ }
  if (navigator.wakeLock) navigator.wakeLock.request("screen").then(function (v) { verrou = v; }, function () { /* refusé */ });
  suivante(1);
}
var spHist = [];
function suivante(sens) {
  var i;
  if (sens < 0 && spHist.length > 1) { spHist.pop(); i = spHist.pop(); }
  else if (spI && Math.random() < 0.75) { i = IC[spI.cousins[Math.floor(Math.random() * spI.cousins.length)]]; if (spHist.indexOf(i) >= 0) i = remarquable(); } // dérive par ressemblance
  else i = remarquable();
  spI = i; spHist.push(i); if (spHist.length > 50) spHist.shift();
  var cur = sp.querySelector(".sp-feuille.vue"), nxt = sp.querySelector(".sp-feuille:not(.vue)"), im = nxt.firstChild;
  im.src = S.chemin(i.grand); im.width = 1100; im.height = 1556; im.alt = i.nom; nxt.style.setProperty("--c1", i.c1); nxt.style.setProperty("--c2", i.c2);
  nxt.style.setProperty("--dx", (Math.random() * 30 - 15).toFixed(0) + "px"); nxt.style.setProperty("--dy", (Math.random() * 20 - 10).toFixed(0) + "px");
  nxt.classList.add("vue"); if (cur) cur.classList.remove("vue");
  sp.querySelector("#sp-titre").textContent = i.nom;
  sp.querySelector(".sp-legende p").textContent = "n° " + i.num + (i.partie ? " ·\xa0" + i.partie : "") + " ·\xa0" + S.compositeur(i) + " ·\xa0" + pluriel(i.pages, "page") + (i.notes ? " ·\xa0" + S.armureCourte(i.armure) : "");
  sp.style.setProperty("--c1", i.c1); sp.style.setProperty("--c2", i.c2);
  etat.plaque = i; etat.son = i; majCouleurs(); spectacle.vues++;
  programmer();
}
function programmer() { clearTimeout(spTimer); if (!spPause && spectacle.ouvert) spTimer = setTimeout(function () { suivante(1); }, 7000); }

/* Salle d'écoute */
function salleEcoute() {
  D.querySelectorAll(".piste canvas").forEach(function (cv) { var s = S.son(cv.closest("[data-son]").getAttribute("data-son")); if (s) S.rosaceSon(cv, s); });
  D.querySelectorAll(".onde[data-pics]").forEach(onde);
  D.querySelectorAll(".piste audio").forEach(function (a) {
    var p = a.closest(".piste"), s = S.son(a.getAttribute("data-son"));
    var b = p.querySelector(".piste-jouer"), tps = p.querySelector(".piste-temps"), nom = b ? b.getAttribute("aria-label").replace(/^Écouter /, "") : "";
    var lancer = function () { var pr = a.play(); if (pr && pr.catch) pr.catch(function () { S.toast("Lecture impossible : " + s.nom); }); };
    a.addEventListener("play", function () { arreterTout(a); p.classList.add("joue"); suivre(a, s); if (b) { b.firstChild.textContent = "❚❚"; b.setAttribute("aria-label", "Pause " + nom); } });
    ["pause", "ended"].forEach(function (ev) { a.addEventListener(ev, function () { p.classList.remove("joue"); S.rosaceSon(p.querySelector("canvas"), s); if (b) { b.firstChild.textContent = "▶"; b.setAttribute("aria-label", "Écouter " + nom); } }); });
    if (b) b.addEventListener("click", function () { if (a.paused) lancer(); else a.pause(); });
    var o = p.querySelector(".onde-cliquable"); o.setAttribute("data-son", s.id);
    function allerA(f) { // position en fraction du morceau ; la durée arrive avec les métadonnées
      var go = function () { a.currentTime = Math.max(0, Math.min(1, f)) * a.duration; lancer(); };
      if (a.duration) go(); else { a.preload = "metadata"; a.addEventListener("loadedmetadata", go, { once: true }); a.load(); }
    }
    o.addEventListener("click", function (e) { var r = o.getBoundingClientRect(); allerA((e.clientX - r.left) / r.width); });
    o.addEventListener("keydown", function (e) { if (!/^Arrow(Left|Right)$/.test(e.key)) return; e.preventDefault(); var d = a.duration || s.d; allerA((a.currentTime + (e.key === "ArrowRight" ? 5 : -5)) / d); });
    a.addEventListener("timeupdate", function () {
      if (!a.duration) return;
      o.style.setProperty("--prog", (a.currentTime / a.duration).toFixed(4)); o.setAttribute("aria-valuenow", Math.round(a.currentTime / a.duration * 100));
      if (tps) tps.textContent = mmss(a.currentTime) + " / " + mmss(a.duration);
    });
  });
}

/* Partition du jour (change chaque jour sans régénérer) */
function duJour() {
  var z = $("icone-du-jour"); if (!z || !MOD.du_jour) return;
  var j0 = new Date(new Date().getFullYear(), 0, 0), k = Math.floor((new Date() - j0) / 864e5) % REM.length, i = IC[REM[k]];
  z.innerHTML = carteIcone(i, 0).replace("id=\"" + i.id + "\"", "id=\"jour-" + i.id + "\"") + "<p class=\"intro\" id=\"jour-desc\">" + esc(decrire(i)) + "</p>";
  E.duJour = { id: i.id, indice: k };
}

/* Héros : dans le cadre du métier, une partition se retisse, puis une autre */
var plaqueE = E.plaque = { icone: null, changements: 0, gestes: 0 };
function blocHero() {
  var cv = $("hero-toile"); if (!cv || !MOD.metier) return;
  var etq = D.querySelector(".bloc-etiquette"), nav = D.querySelector(".cadre-navette"), t = Toile(cv), legers = REM.filter(function (k) { return IC[k].poids < 190; }), visible = true, prec = 0, reste = 0;
  t.recolorer("#fff6dc", "#d4af37"); E.plaque.toile = t;
  if ("IntersectionObserver" in window) new IntersectionObserver(function (es) { visible = es[0].isIntersecting; }).observe(cv);
  function suivant() {
    var i = IC[legers[Math.floor(Math.random() * legers.length)]];
    trame(i, function (tr) {
      if (!tr) return;
      t.charger(tr, 0); etat.plaque = i; plaqueE.icone = i.id; plaqueE.changements++; prec = 0; reste = 0;
      if (etq) etq.textContent = "n° " + i.num + " ·\xa0" + i.nom + (i.partie ? " ·\xa0" + i.partie : ""); majCouleurs();
      if (reduit()) { t.aller(t.total); plaqueE.gestes = t.fait; return; }
      nav.classList.add("active"); requestAnimationFrame(pas);
    });
  }
  function pas(now) { // 11 s par page, à l'arrêt hors de l'écran
    if (visible && !D.hidden) { reste += t.total / 11 * Math.min(0.1, (now - (prec || now)) / 1000); var n = Math.floor(reste); reste -= n; t.aller(t.fait + n); plaqueE.gestes = t.fait; var e = cv.clientWidth / cv.width * t.echelle(); nav.style.transform = "translate(" + (t.pos[0] * e).toFixed(1) + "px," + (t.pos[1] * e).toFixed(1) + "px)"; }
    prec = now;
    if (t.fait < t.total) requestAnimationFrame(pas); else { nav.classList.remove("active"); setTimeout(suivant, 3500); }
  }
  (window.requestIdleCallback || setTimeout)(suivant, { timeout: 1500 });
}

/* Caméléon : les couleurs du clip au centre de l'écran */
function cameleon() {
  var t = 0;
  function centre() {
    t = 0; var best = null, bd = 1e9, cy = innerHeight / 2;
    D.querySelectorAll("main .icone[data-i], main .piste[data-son]").forEach(function (e) { var r = e.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) return; var d = Math.abs(r.top + r.height / 2 - cy); if (d < bd) { bd = d; best = e; } });
    var hero = $("zone-plaque"), rh = hero && hero.getBoundingClientRect();
    if (PAGE === "metier" || vision.ouvert || etat.joue) return majCouleurs();
    etat.son = rh && rh.bottom > cy * 0.6 ? null : best ? (best.hasAttribute("data-i") ? IC[+best.getAttribute("data-i")] : S.son(best.getAttribute("data-son"))) : null;
    majCouleurs();
  }
  addEventListener("scroll", function () { if (!t) t = setTimeout(centre, 250); }, { passive: true });
  centre();
}

/* Révélations, compteurs, barre de lecture (repli), décodage */
function revelations() {
  var cibles = D.querySelectorAll(".revele"), vu = function (c) { c.classList.add("vu"); };
  if (!CAP.defilement || !H.classList.contains("cap-defilement")) {
    if (!("IntersectionObserver" in window) || reduit()) cibles.forEach(vu);
    else {
      H.classList.add("js-revele");
      var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { vu(e.target); io.unobserve(e.target); } }); }, { threshold: 0.08 });
      cibles.forEach(function (c) { io.observe(c); });
    }
    var barre = $("barre-lecture"), raf = 0;
    if (barre && !(window.CSS && CSS.supports("animation-timeline: scroll()"))) addEventListener("scroll", function () { if (!raf) raf = requestAnimationFrame(function () { raf = 0; var h = D.documentElement.scrollHeight - innerHeight; barre.style.setProperty("--p", h > 0 ? (scrollY / h).toFixed(4) : 0); }); }, { passive: true });
  } else cibles.forEach(vu);
  var cpt = D.querySelectorAll("[data-compte]");
  if (!reduit() && "IntersectionObserver" in window) {
    var io2 = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return; io2.unobserve(e.target);
        var el = e.target, fin = +el.getAttribute("data-compte"), t0 = performance.now();
        (function pas(t) { var u = Math.min(1, (t - t0) / 1100), v = Math.round(fin * (1 - Math.pow(1 - u, 3))); el.textContent = v.toLocaleString("fr-FR"); if (u < 1) requestAnimationFrame(pas); })(t0);
      });
    });
    cpt.forEach(function (c) { io2.observe(c); });
  } else cpt.forEach(function (c) { c.textContent = (+c.getAttribute("data-compte")).toLocaleString("fr-FR"); });
  var lettres = D.querySelectorAll(".titre-cinetique .l").length;
  E.decodage = { fini: reduit(), duree: lettres * 45 + 900 };
  setTimeout(function () { E.decodage.fini = true; }, reduit() ? 0 : lettres * 45 + 950);
}

/* Allumage « ourdissage » : cinq fils se tendent, une fois par session */
E.allumage = { joue: false, vu: false };
function allumage() {
  if (PAGE !== "accueil" || !MOD.allumage || reduit()) return;
  var deja = null; try { deja = sessionStorage.getItem("allumage"); sessionStorage.setItem("allumage", "1"); } catch (e) { deja = "1"; }
  if (deja) return;
  var nb = IC.length;
  var a = D.createElement("div"); a.id = "allumage"; a.setAttribute("aria-hidden", "true"); a.innerHTML = "<div class=\"al-fils\"><i></i><i></i><i></i><i></i><i></i></div><p>OURDISSAGE ·\xa0<span>0</span> / " + nb + " PARTITIONS</p>";
  D.body.appendChild(a); E.allumage.joue = true; E.allumage.vu = true;
  var spn = a.querySelector("span"), t0 = performance.now();
  function fin() { if (!a.isConnected) return; a.remove(); E.allumage.joue = false; D.removeEventListener("keydown", fin); D.removeEventListener("pointerdown", fin); }
  (function pas(t) { var u = Math.min(1, (t - t0) / 850); spn.textContent = Math.round(nb * u); if (u < 1 && a.isConnected) requestAnimationFrame(pas); })(t0);
  setTimeout(fin, 1300); D.addEventListener("keydown", fin); D.addEventListener("pointerdown", fin);
  E.allumage.finir = fin;
}

/* Veille « au métier » (75 s sans action) : des feuilles montent sur le velours */
var veille = E.veille = { active: false };
function initVeille() {
  if (PAGE !== "accueil" || !MOD.veille) return; // sans veille.lancer, la commande « veille » ramène à l'accueil
  var minut = 0, tour = 0, bulles = null, avant = null, i0 = 0;
  function armer() { clearTimeout(minut); if (!reduit()) minut = setTimeout(function () { if (!D.hidden && !D.querySelector("dialog[open]") && !(D.activeElement && D.activeElement.matches("input, textarea, select"))) lancer(); else armer(); }, 75000); }
  function lancer() {
    if (veille.active || reduit()) return;
    veille.active = true; etat.veille = 1; avant = { y: scrollY, amb: S.ambianceActive() }; H.classList.add("veille");
    bulles = D.createElement("div"); bulles.id = "veille-bulles"; bulles.setAttribute("aria-hidden", "true");
    for (var n = 0; n < 18; n++) { var i = remarquable(); bulles.innerHTML += "<span class=\"encre\" style=\"" + fils(i) + ";--x:" + (Math.random() * 94).toFixed(1) + "vw;--t:" + (14 + Math.random() * 16).toFixed(1) + "s;--d:-" + (Math.random() * 20).toFixed(1) + "s;--z:" + (0.5 + Math.random()).toFixed(2) + "\"><img src=\"" + esc(S.src(i)) + "\" alt=\"\"></span>"; }
    D.body.appendChild(bulles);
    var A = window.AMBIANCES;
    function pas() {
      var i = remarquable(); etat.plaque = i; majCouleurs();
      if (A && A.ordre.length) window.appliquerAmbiance(A.ordre[i0++ % A.ordre.length], avant.amb[1]);
      D.dispatchEvent(new CustomEvent("ambiance"));
    }
    pas(); tour = setInterval(pas, 7000);
    setTimeout(function () { ["mousemove", "keydown", "pointerdown", "touchstart", "wheel"].forEach(function (ev) { D.addEventListener(ev, arreter, { once: true, capture: true }); }); }, 300);
  }
  // le geste du réveil n'agit pas sur la page cachée (une souris bouge avant le clic)
  var reveil = -1e9, appui = 0;
  addEventListener("pointerdown", function (x) { appui = x.timeStamp; }, true);
  ["mousedown", "click", "auxclick"].forEach(function (n) { addEventListener(n, function (x) { if (x.detail && appui - reveil < 400) { x.preventDefault(); x.stopImmediatePropagation(); } }, true); });
  function arreter(e) {
    if (!veille.active) return;
    if (e && (e.key === "Enter" || e.key === " ")) {
      var stop = function (x) { if (x === e || x.repeat) { x.preventDefault(); x.stopPropagation(); } }; stop(e); // touche tenue : ses répétitions aussi
      addEventListener("keydown", stop, true); addEventListener("keyup", function () { removeEventListener("keydown", stop, true); }, { once: true, capture: true });
    }
    else if (e) reveil = e.timeStamp;
    veille.active = false; etat.veille = 0; clearInterval(tour); H.classList.remove("veille"); if (bulles) bulles.remove();
    window.appliquerAmbiance(avant.amb[0], avant.amb[1]); D.dispatchEvent(new CustomEvent("ambiance"));
    scrollTo({ top: avant.y, behavior: "instant" }); armer();
  }
  veille.lancer = lancer; veille.arreter = arreter;
  addEventListener("storage", function (e) { if (veille.active && /^(ambiance|mode|cameleon)$/.test(e.key)) avant.amb = S.ambianceActive(); }); // changé dans une autre fenêtre
  ["mousemove", "keydown", "pointerdown", "scroll", "touchstart"].forEach(function (ev) { addEventListener(ev, function () { if (!veille.active) armer(); }, { passive: true }); });
  armer();
}

/* Garde-fou de fluidité (paliers P0 → P3, hystérésis) */
var gardeFou = { palier: 0, ips: 60, simule: null, actif: S.lire("garde-fou") !== "non" };
E.simuler = function (ips) { gardeFou.simule = ips; };
Object.defineProperty(E, "palier", { get: function () { return gardeFou.palier; } });
E.gardeFou = gardeFou;
function poserPalier(p) {
  gardeFou.palier = p;
  H.classList.toggle("palier-1", p === 1); H.classList.toggle("palier-2", p >= 2); H.classList.toggle("effets-reduits", p >= 3);
  D.dispatchEvent(new CustomEvent("palier", { detail: p }));
}
function surveiller() {
  if (!gardeFou.actif) return;
  if ((navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) || (navigator.deviceMemory && navigator.deviceMemory <= 4)) poserPalier(2);
  var images = [], haut = 0, bas = 0;
  (function boucle(t) {
    if (!D.hidden) {
      images.push(t); while (images.length && t - images[0] > 2000) images.shift();
      var ips = gardeFou.simule != null ? gardeFou.simule : images.length > 10 ? (images.length - 1) / ((t - images[0]) / 1000) : 60;
      gardeFou.ips = ips;
      if (images.length > 20 || gardeFou.simule != null) {
        if (ips < 50) { haut = 0; if (!bas) bas = t; if (t - bas > 2000 && gardeFou.palier < 3) { poserPalier(gardeFou.palier + 1); images = []; bas = t; } } // 2 s sous 50 i/s
        else if (ips > 58) { bas = 0; if (!haut) haut = t; if (t - haut > 6000 && gardeFou.palier > 0) { poserPalier(gardeFou.palier - 1); haut = 0; } }
        else haut = bas = 0;
      }
    }
    requestAnimationFrame(boucle);
  })(performance.now());
}

function init() {
  revelations(); allumage(); surveiller();
  blocHero(); duJour(); construireMur(); construireCarte(); construireLampas(); pageMetier(); salleEcoute(); initVeille(); cameleon(); lireDistant();

}
if (D.readyState === "loading") D.addEventListener("DOMContentLoaded", init); else init();
})();
