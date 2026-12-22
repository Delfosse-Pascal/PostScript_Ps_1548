/* Lecteur musique (#audio) en fenêtre indépendante. Playlist écrite en dur : window.PLAYLIST (pics de l’onde, couleurs, spectre). Touches multimédia par Media Session. */
(function () {
"use strict";
var D = document;
var P = window.PLAYLIST || [];
var m = D.getElementById("audio") || D.getElementById("video");
function $(id) { return D.getElementById(id); }
function lire(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function ecrire(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* bloqué */ } }
function mmss(s) { if (!isFinite(s)) return "0:00"; s = Math.round(s); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); }

/* Tirage aléatoire pondéré par la durée, jamais deux fois de suite le même. */
function tirage(liste, actuel, alea) {
  alea = alea || Math.random;
  if (liste.length < 2) return 0;
  var total = 0, i;
  for (i = 0; i < liste.length; i++) if (i !== actuel) total += Math.max(liste[i].o, 1);
  var r = alea() * total;
  for (i = 0; i < liste.length; i++) {
    if (i === actuel) continue;
    r -= Math.max(liste[i].o, 1);
    if (r < 0) return i;
  }
  return actuel === liste.length - 1 ? liste.length - 2 : liste.length - 1;
}

/* Auto-test : répartition des tirages ≈ proportionnelle aux durées, sans répétition immédiate. */
function autoTestAleatoire(n) {
  n = n || 30000;
  var liste = [{ o: 60 }, { o: 120 }, { o: 180 }, { o: 240 }], compte = [0, 0, 0, 0], cur = 0, repet = 0, i;
  for (i = 0; i < n; i++) { var s = tirage(liste, cur); if (s === cur) repet++; compte[s]++; cur = s; }
  // Fréquence attendue (chaîne de Markov) : π_i ∝ w_i·(W − w_i)
  var W = 600, att = liste.map(function (x) { return x.o * (W - x.o); }), sa = att.reduce(function (a, b) { return a + b; });
  var ecartMax = 0;
  for (i = 0; i < 4; i++) ecartMax = Math.max(ecartMax, Math.abs(compte[i] / n - att[i] / sa));
  var ok = repet === 0 && ecartMax < 0.02 && compte[3] > compte[0];
  return { ok: ok, repetitions: repet, ecartMax: +ecartMax.toFixed(4), compte: compte };
}
window.autoTestAleatoire = autoTestAleatoire;
window.tirageLecteur = tirage;

if (!m) return;
var liste = $("liste"), vide = $("vide");
var i = 0, aleatoire = false, repetition = false;

var vol = parseFloat(lire("volume"));
m.volume = isFinite(vol) && vol >= 0 && vol <= 1 ? vol : 1; // 100 % par défaut
m.muted = false;
// rails au thème : la partie remplie suit la valeur (--pct)
function pct(el) { el.style.setProperty("--pct", (el.value - el.min) / (el.max - el.min) * 100 + "%"); }
document.addEventListener("input", function (e) { if (e.target.type === "range") pct(e.target); });
$("volume").value = m.volume; pct($("volume"));
$("volume-val").textContent = Math.round(m.volume * 100) + " %";
$("volume").addEventListener("input", function () {
  m.volume = parseFloat(this.value); ecrire("volume", String(m.volume));
  $("volume-val").textContent = Math.round(m.volume * 100) + " %";
});

if (!P.length) {
  vide.hidden = false;
  D.querySelectorAll(".commandes button, #progression, #volume").forEach(function (b) { b.disabled = true; });
  return;
}

P.forEach(function (p, k) {
  var li = D.createElement("li"), b = D.createElement("button");
  b.type = "button"; b.textContent = (k + 1) + ". " + p.t + " — " + p.z;
  b.addEventListener("click", function () { charger(k, true); });
  li.appendChild(b); liste.appendChild(li);
});

function charger(k, jouer) {
  i = k;
  m.src = P[k].s;
  if (m.tagName === "VIDEO") m.poster = P[k].p || "";
  $("titre-piste").textContent = (k + 1) + ". " + P[k].t;
  $("temps-total").textContent = P[k].z;
  // Onde sonore réelle (calculée à la génération) : effets.js la redessine sur l'événement « pics »
  if (P[k].pics) { m.setAttribute("data-pics", P[k].pics.join(",")); m.dispatchEvent(new Event("pics")); }
  liste.querySelectorAll("button").forEach(function (b, j) { if (j === k) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); });
  if ("mediaSession" in navigator && window.MediaMetadata) { try { navigator.mediaSession.metadata = new MediaMetadata({ title: P[k].t, artist: "Pentafil", album: "Salle d’écoute" }); } catch (e) { /* rien */ } }
  if (jouer) { var pr = m.play(); if (pr && pr.catch) pr.catch(function () {}); }
}
if ("mediaSession" in navigator) {
  [["play", function () { m.play(); }], ["pause", function () { m.pause(); }], ["nexttrack", function () { suivant(false); }], ["previoustrack", function () { precedent(); }]]
    .forEach(function (a) { try { navigator.mediaSession.setActionHandler(a[0], a[1]); } catch (e) { /* action non prise en charge */ } });
}
function suivant(auto) {
  if (aleatoire) return charger(tirage(P, i), true);
  if (i < P.length - 1) return charger(i + 1, true);
  if (repetition) return charger(0, true);
  if (!auto) return charger(0, false);
  m.pause(); // fin de liste : arrêt
}
function precedent() {
  if (m.currentTime > 3) { m.currentTime = 0; return; }
  charger(i > 0 ? i - 1 : P.length - 1, !m.paused);
}

$("btn-lecture").addEventListener("click", function () {
  if (m.paused) { var pr = m.play(); if (pr && pr.catch) pr.catch(function () {}); } else m.pause();
});
$("btn-suiv").addEventListener("click", function () { suivant(false); });
$("btn-prec").addEventListener("click", precedent);
$("btn-alea").addEventListener("click", function () { aleatoire = !aleatoire; this.setAttribute("aria-pressed", String(aleatoire)); });
$("btn-repet").addEventListener("click", function () { repetition = !repetition; this.setAttribute("aria-pressed", String(repetition)); });

var boite = D.querySelector(".lecteur");
m.addEventListener("play", function () { if (boite) boite.classList.add("tourne"); $("btn-lecture").textContent = "⏸"; $("btn-lecture").setAttribute("aria-label", "Pause"); });
m.addEventListener("pause", function () { if (boite) boite.classList.remove("tourne"); $("btn-lecture").textContent = "▶"; $("btn-lecture").setAttribute("aria-label", "Lecture"); });
m.addEventListener("ended", function () { suivant(true); }); // enchaînement automatique
m.addEventListener("loadedmetadata", function () { $("temps-total").textContent = mmss(m.duration); });
var glisse = false;
m.addEventListener("timeupdate", function () {
  $("temps-ecoule").textContent = mmss(m.currentTime);
  if (!glisse && m.duration) { $("progression").value = Math.round(m.currentTime / m.duration * 1000); pct($("progression")); }
});
$("progression").addEventListener("input", function () {
  glisse = true;
  if (m.duration) $("temps-ecoule").textContent = mmss(this.value / 1000 * m.duration);
});
$("progression").addEventListener("change", function () {
  if (m.duration) m.currentTime = this.value / 1000 * m.duration;
  glisse = false;
});

charger(0, false); // aucun démarrage automatique
var t = autoTestAleatoire(20000);
if (!t.ok) console.warn("Auto-test aléatoire en échec", t);
})();
