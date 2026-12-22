/* Radar des capacités (§12.1) : classes cap-* sur <html> ; une capacité absente retire un effet, jamais une fonction. */
(function () {
"use strict";
var S = function (p) { try { return CSS.supports(p); } catch (e) { return false; } };
var gl2 = false;
try {
  var c = document.createElement("canvas"), g = c.getContext("webgl2");
  gl2 = !!g;
  var perte = g && g.getExtension("WEBGL_lose_context");
  if (perte) perte.loseContext();               // libère tout de suite le contexte de détection
} catch (e) { gl2 = false; }
var C = {
  vt: "startViewTransition" in document,
  vtDocuments: "onpagereveal" in window,
  defilement: S("animation-timeline: view()"),
  debut: "CSSStartingStyleRule" in window,
  popover: HTMLElement.prototype.hasOwnProperty("popover"),
  closedby: typeof HTMLDialogElement !== "undefined" && "closedBy" in HTMLDialogElement.prototype,
  ancrage: S("anchor-name: --a"),
  relatif: S("color: oklch(from red l c h)"),
  p3: !!(window.matchMedia && matchMedia("(color-gamut: p3)").matches),
  fratrie: S("z-index: sibling-index()"),
  equilibre: S("text-wrap: balance"),
  textbox: S("text-box: trim-both cap alphabetic"),
  interpolation: S("interpolate-size: allow-keywords"),
  scrollState: S("container-type: scroll-state"),
  coin: S("corner-shape: squircle"),
  forme: S("clip-path: shape(from 0 0, line to 1px 1px)"),
  selectPerso: S("appearance: base-select"),
  verreLiquide: S("backdrop-filter: url(#a)") && !!window.chrome,
  webgl2: gl2,
  webgpu: "gpu" in navigator,
  offscreen: typeof HTMLCanvasElement !== "undefined" && "transferControlToOffscreen" in HTMLCanvasElement.prototype,
  surlignage: typeof CSS !== "undefined" && "highlights" in CSS,
  segmenteur: typeof Intl !== "undefined" && "Segmenter" in Intl,
  dureeIntl: typeof Intl !== "undefined" && "DurationFormat" in Intl,
  cede: "scheduler" in window && "yield" in window.scheduler,
  visibiliteContenu: S("content-visibility: auto"),
  eveil: "wakeLock" in navigator,
  pipette: "EyeDropper" in window,
  clavier: !!(navigator.keyboard && navigator.keyboard.getLayoutMap),
  sessionMedia: "mediaSession" in navigator,
  voix: "speechSynthesis" in window,
  manette: "getGamepads" in navigator,
  orientation: "DeviceOrientationEvent" in window,
  vibration: "vibrate" in navigator,
  iaLocale: "Summarizer" in self || "Translator" in self
};
var h = document.documentElement;
try { if (localStorage.getItem("radar-coupe") === "oui") Object.keys(C).forEach(function (k) { C[k] = false; }); } catch (e) {}
Object.keys(C).forEach(function (k) { if (C[k]) h.classList.add("cap-" + k.replace(/[A-Z]/g, function (m) { return "-" + m.toLowerCase(); })); });
window.CAPACITES = C;
})();
