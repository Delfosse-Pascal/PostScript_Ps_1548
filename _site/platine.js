/* Platine : anneau de 120 barres, rosace spectrale ; publie « lecture » et « piste » pour la rosace sonore de l'accueil. */
(function () {
"use strict";
var D = document, H = D.documentElement, m = D.getElementById("audio"), P = window.PLAYLIST || [];
if (!m) return;
var anneau = D.getElementById("onde-anneau"), prog = D.querySelector(".platine-progres"), disque = D.querySelector(".platine-disque");
var N = 120, barres = [], pics = [], spectre = null, raf = 0, k = 0;
function ecrire(c, v) { try { localStorage.setItem(c, v); } catch (e) { /* bloqué */ } }
function courant() { var s = m.getAttribute("src") || ""; for (var i = 0; i < P.length; i++) if (s === P[i].s) return i; return 0; }
function chargerSpectre(p) { spectre = null; var s = SITE.son(p.sp); SITE.spectre(s, function (sp) { if (s === SITE.son((P[courant()] || {}).sp)) spectre = sp; }); }
function bandes(t) { var b = new Array(16).fill(0); if (spectre) SITE.bandesA(spectre, t, b); return b; }
function dessiner() {
  var p = P[courant()] || {}, h = "", cv = D.getElementById("platine-figure"), s = p.sp && window.SITE && SITE.son(p.sp);
  if (cv && s) SITE.rosaceSon(cv, s); // la rosace spectrale du morceau, comme sur son disque
  pics = p.pics || [];
  for (var i = 0; i < N; i++) h += "<rect x=\"-1.6\" y=\"-150\" width=\"3.2\" height=\"8\" rx=\"1.6\" transform=\"rotate(" + (i / N * 360).toFixed(2) + ")\"/>";
  anneau.innerHTML = h; barres = [].slice.call(anneau.querySelectorAll("rect"));
  if (p.g) { H.style.setProperty("--c1", p.g[0]); H.style.setProperty("--c2", p.g[1]); }
  if (p.sp != null) chargerSpectre(p);
  peindre();
}
function peindre() { // hauteur = onde réelle (repos) ou spectre interpolé entre les 16 bandes (lecture)
  var f = m.duration ? m.currentTime / m.duration : 0, b = m.paused ? null : bandes(m.currentTime), niv = 0;
  for (var i = 0; i < barres.length; i++) {
    var v;
    if (b) { var x = (i < N / 2 ? i : N - i) / (N / 2) * 15, j = Math.floor(x), u = x - j; v = b[j] * (1 - u) + b[Math.min(15, j + 1)] * u; niv += v; }
    else v = pics.length ? pics[Math.floor(i / N * pics.length)] : 0.2;
    barres[i].setAttribute("height", (6 + v * 36).toFixed(1));
    barres[i].classList.toggle("joue", i < f * N);
  }
  prog.style.strokeDasharray = (f * 1000).toFixed(1) + " 1000";
  H.style.setProperty("--niveau", b ? (niv / N).toFixed(3) : 0);
  var p = P[courant()], cv = D.getElementById("platine-figure"), s = p && window.SITE && SITE.son(p.sp);
  if (b && s && cv && k % 3 === 0) SITE.rosaceSon(cv, s, b); // la rosace respire sur le spectre réel
  k++;
}
function boucle() { peindre(); raf = m.paused ? 0 : requestAnimationFrame(boucle); }
m.addEventListener("pics", dessiner);
function publier() { var p = P[courant()]; if (p && p.sp) ecrire("piste", JSON.stringify({ sp: p.sp, n: SITE.son(p.sp).nom, t: +m.currentTime.toFixed(2), at: Date.now() })); }
var dernierePub = 0;
m.addEventListener("timeupdate", function () { if (!raf) peindre(); if (!m.paused && Math.abs(Date.now() - dernierePub) > 5000) { dernierePub = Date.now(); publier(); ecrire("lecture", "1"); } });
m.addEventListener("seeked", publier);
m.addEventListener("play", function () { publier(); ecrire("lecture", "1"); H.classList.add("lecture-en-cours"); if (!raf) raf = requestAnimationFrame(boucle); });
["pause", "ended"].forEach(function (e) { m.addEventListener(e, function () { ecrire("lecture", "0"); H.classList.remove("lecture-en-cours"); }); });
addEventListener("pagehide", function () { ecrire("lecture", "0"); });
if (m.getAttribute("data-pics")) dessiner();
window.PLATINE = { barres: function () { return barres.length; }, jouees: function () { return D.querySelectorAll("#onde-anneau rect.joue").length; },
  spectre: function () { return !!spectre; }, bandes: function () { return bandes(m.currentTime); }, images: function () { return k; } };
})();
