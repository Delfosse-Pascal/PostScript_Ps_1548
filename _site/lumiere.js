/* Pentafil — WebGL2 « cinq fils d'or sur velours ». Hors du cadre du métier : ≤ 16 % au-dessus du fond. Repli : aurore CSS. */
(function () {
"use strict";
var D = document, H = D.documentElement, E = window.EFFETS = window.EFFETS || {}, MOD = window.MODULES || {}, cv = D.getElementById("lumiere");
var REDUIT = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches), api = E.lumiere = { mode: "aurore", echelle: 1, ips: 0, couleurs: [], images: 0, fige: false, figer: function () {}, reprendre: function () {} };
function aurore(raison) { H.classList.add("lumiere-aurore"); api.mode = "aurore"; api.raison = raison; }
if (!cv || !MOD.lumiere) { aurore("module absent"); return; }
if (window.matchMedia && (matchMedia("(prefers-contrast: more)").matches || matchMedia("(forced-colors: active)").matches)) { aurore("contraste renforcé"); return; }
if (window.CAPACITES && window.CAPACITES.webgl2 === false) { aurore("WebGL2 absent"); return; }

var VS = "#version 300 es\nin vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
var FS = [
  "#version 300 es",
  "precision highp float;",
  "uniform vec2 res;uniform float temps,defil,niveau,veille,intens,dpr;uniform vec2 ptr;uniform vec3 clic;",
  "uniform vec3 fond,c1,c2,c3;uniform vec4 zone;uniform float bandes[16];",
  "out vec4 o;",
  "float h1(vec2 q){return fract(sin(dot(q,vec2(12.9898,78.233)))*43758.5453);}",
  "float bruit(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1.,0.)),f.x),mix(h1(i+vec2(0.,1.)),h1(i+1.),f.x),f.y);}",
  "float fbm(vec2 p){float v=0.,a=.5;for(int k=0;k<4;k++){v+=a*bruit(p);p=p*2.03+1.7;a*=.5;}return v;}",
  // poussière d'or qui monte de l'étoffe (style flamme) : un grain par case
  "float poudre(vec2 px,float t,float s){vec2 q=px/s*9.;q.y+=t*.6;vec2 c=floor(q),f=fract(q)-.5;float r=h1(c);",
  "  f.x+=sin(t*1.1+r*40.)*.25;float d=length(f);return step(.87,r)*smoothstep(.07,0.,d)*(.5+.5*sin(t*2.2+r*60.));}",
  "void main(){",
  "  vec2 px=vec2(gl_FragCoord.x,res.y-gl_FragCoord.y);float t=temps,s=min(res.x,res.y),hb=px.y/res.y,u=px.x/res.x;",
  "  bool z=zone.z>0.;vec2 zc=zone.xy+zone.zw*.5,dz=abs(px-zc)-zone.zw*.5;bool dedans=z&&max(dz.x,dz.y)<0.;",
  // les cinq fils : la portée elle-même ; chacun vibre sur trois des seize bandes, le clic les pince
  "  float Y=z?zc.y+defil*0.:res.y*.62,pas=z?zone.w*.085:s*.036,f=0.;",
  "  for(int k=0;k<5;k++){float n=float(k)-2.;int b=k*3;float amp=(bandes[b]+bandes[b+1]+bandes[b+2])/3.;",
  "    float y=Y+n*pas+sin(u*3.14159*(3.+float(k)))*sin(t*(9.+float(k)*2.3))*amp*pas*.9+sin(u*6.+t*.35+n)*pas*.14;",
  "    if(clic.z<1.){float d=abs(px.x-clic.x)/res.x,r=1.-clic.z;y+=r*r*pas*.9*sin(d*42.-clic.z*26.)*exp(-d*5.)*smoothstep(clic.z*1.6+.03,clic.z*1.6,d);}",
  "    float d=abs(px.y-y);f=max(f,(smoothstep(1.9*dpr,.3*dpr,d)+.32*exp(-d/(5.*dpr)))*(.8+.2*sin(px.x/(2.4*dpr)+n*2.)));}",
  "  float nav=exp(-pow((px.x-(fract(t*.07)*1.4-.2)*res.x)/(s*.12),2.));f*=.6+.6*nav+niveau;", // la navette de lumière court le long des fils
  // velours : plis larges, lustre qui suit le pointeur, trame serrée
  "  float pli=fbm(vec2(px.x/s*2.6+fbm(px/s*1.4)*.9,px.y/s*.6+t*.012));",
  "  float lustre=ptr.x>0.?exp(-length(px-ptr)/(s*.32)):0.;",
  "  vec3 o1=mix(c2,vec3(1.,.95,.82),.28);",
  "  vec3 col;",
  "  if(dedans){float l=dot(c1,vec3(.2126,.7152,.0722));vec3 v=c1*min(1.35,.075/max(l,.004));", // velours toujours sombre, quel que soit le thème
  "    vec2 m=px/(3.*dpr);float tr=.86+.14*sin(m.x*3.14159)*sin(m.y*3.14159+floor(m.x)*3.14159);",
  "    vec2 e=(px-zc)/zone.zw;float vig=1.-dot(e,e)*1.5;",
  "    col=mix(vec3(.043,.027,.063),v*(1.1+lustre*.9),smoothstep(.2,.85,pli)*.85+.12)*tr*vig+o1*f*(.5+.3*niveau);",
  "    col+=o1*poudre(px,t,s)*.8;",
  "  }else{", // ailleurs : voile ≤ intens au-dessus du fond
  "    float fl=fbm(vec2(px.x/s*2.4,hb*2.2-t*.3));float flamme=clamp((fl-(1.-hb)*1.5+.15+niveau*.35)*2.2,0.,1.)*hb;",
  "    float p=poudre(px,t,s),a=0.;if(clic.z<1.){float rc=length((px-clic.xy)*vec2(.35,1.)),R=clic.z*300.*dpr;a=(1.-clic.z)*exp(-pow((rc-R)/(12.*dpr),2.));}",
  "    float I=clamp(p+flamme*.75+f*.95+a+smoothstep(.45,.8,pli)*.45+lustre*.25,0.,1.);",
  "    vec3 lueur=mix(mix(c1,c3,hb*.6),o1,clamp(f+p+a+flamme*.5,0.,1.));",
  "    col=mix(fond,lueur,intens*(1.+veille*2.5)*I);",
  "  }",
  "  o=vec4(col,1.);}"
].join("\n");

var gl = null;
try { gl = cv.getContext("webgl2", { alpha: false, antialias: false, depth: false, powerPreference: "low-power", preserveDrawingBuffer: false }); } catch (e) { gl = null; }
if (!gl) { aurore("contexte WebGL2 refusé"); return; }
var prog, U = {}, buf;
function compiler() {
  function sh(t, s) { var x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; }
  prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog);
  buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  var l = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 2, gl.FLOAT, false, 0, 0);
  "res temps defil niveau veille intens dpr ptr clic fond c1 c2 c3 zone bandes".split(" ").forEach(function (n) { U[n] = gl.getUniformLocation(prog, n); });
}
try { compiler(); } catch (e) { console.warn("lumiere.js : shader refusé", e.message); aurore("shader refusé"); return; }
api.mode = "webgl2"; H.classList.remove("lumiere-aurore");
var dbg = gl.getExtension("WEBGL_debug_renderer_info"); api.rendu = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : "";

function rgb(h) { h = String(h || "#000000").trim(); if (h.charAt(0) !== "#") { var m = h.match(/[\d.]+/g) || [0, 0, 0]; return [m[0] / 255, m[1] / 255, m[2] / 255]; } return [1, 3, 5].map(function (j) { return parseInt(h.substr(j, 2), 16) / 255; }); }
var c1 = [0.29, 0.09, 0.51], c2 = [0.83, 0.69, 0.22], c3 = [0.83, 0.69, 0.22], fond = [0.043, 0.027, 0.063], niv = 0, veil = 0, ptr = [-999, -999], ptrV = [-999, -999], clic = [-999, -999, 9];
var t0 = performance.now(), tFige = REDUIT ? 0 : null, raf = 0, dernier = 0, k = 0, visible = true, echelle = 1, W = 0, Hh = 0;
function lireFond() { fond = rgb(getComputedStyle(H).getPropertyValue("--fond")); }
function taille() {
  var dpr = Math.min(window.devicePixelRatio || 1, 1.5) * echelle;
  W = Math.max(1, Math.round(innerWidth * dpr)); Hh = Math.max(1, Math.round(innerHeight * dpr));
  if (cv.width !== W || cv.height !== Hh) { cv.width = W; cv.height = Hh; }
  api.echelle = echelle;
}
function palier() { var p = E.palier || 0; echelle = p >= 2 ? 0.5 : p === 1 ? 0.75 : 1; taille(); if (api.perdu) return; if (!raf && k) image(performance.now()); if (p >= 3) aurore("garde-fou P3"); else if (api.mode === "aurore" && api.raison === "garde-fou P3") { H.classList.remove("lumiere-aurore"); api.mode = "webgl2"; demarrer(); } }
D.addEventListener("palier", palier);
addEventListener("resize", function () { taille(); if (!raf) image(performance.now()); });
D.addEventListener("pointermove", function (e) { ptr = [e.clientX, e.clientY]; }, { passive: true });
D.addEventListener("pointerdown", function (e) { clic = [e.clientX, e.clientY, 0]; clic.t = performance.now(); }, { passive: true });
D.addEventListener("ambiance", function () { var fin = performance.now() + 700; (function f() { lireFond(); if (!raf && api.mode === "webgl2") image(performance.now()); if (performance.now() < fin) requestAnimationFrame(f); })(); }); // --fond glisse en 500 ms
function vers(a, b, v) { for (var i = 0; i < 3; i++) a[i] += (b[i] - a[i]) * v; }
function image(now) {
  var et = E.etat, t = tFige != null ? tFige : (now - t0) / 1000, dt = Math.min(0.1, (now - (dernier || now)) / 1000);
  if (et) {
    var cs = et.couleurs(), lisse = tFige != null || REDUIT || !k ? 1 : Math.min(1, dt * 6); // fondu des couleurs ≈ 500 ms ; 1re image : couleurs exactes
    vers(c1, rgb(cs[0]), lisse); vers(c2, rgb(cs[1]), lisse); vers(c3, rgb(cs[2] || cs[0]), lisse);
    niv += ((REDUIT ? 0 : et.niveau || 0) - niv) * 0.3; veil += ((et.veille || 0) - veil) * (tFige != null ? 1 : 0.05);
    if (et.clic && et.clic.t > (clic.t || 0)) { clic = [et.clic.x, et.clic.y, 0]; clic.t = et.clic.t; }
    api.couleurs = cs;
  }
  if (!REDUIT) vers(ptrV, ptr, 0.15);
  var z = D.getElementById("zone-plaque"), zr = [0, 0, 0, 0];
  if (z) { var r = z.getBoundingClientRect(); if (r.bottom > 0 && r.top < innerHeight) zr = [r.left, r.top, r.width, r.height]; }
  var sx = W / innerWidth, sy = Hh / innerHeight;
  gl.viewport(0, 0, W, Hh);
  gl.uniform2f(U.res, W, Hh); gl.uniform1f(U.temps, t); gl.uniform1f(U.dpr, sx);
  var hs = D.documentElement.scrollHeight - innerHeight; gl.uniform1f(U.defil, hs > 0 && !REDUIT ? scrollY / hs : 0);
  gl.uniform1f(U.niveau, niv); gl.uniform1f(U.veille, veil); gl.uniform1f(U.intens, 0.16);
  gl.uniform2f(U.ptr, ptrV[0] * sx, ptrV[1] * sy);
  var age = clic.t ? (now - clic.t) / 900 : 9; gl.uniform3f(U.clic, clic[0] * sx, clic[1] * sy, tFige != null ? 9 : age);
  gl.uniform3fv(U.fond, fond); gl.uniform3fv(U.c1, c1); gl.uniform3fv(U.c2, c2); gl.uniform3fv(U.c3, c3);
  gl.uniform4f(U.zone, zr[0] * sx, zr[1] * sy, zr[2] * sx, zr[3] * sy);
  gl.uniform1fv(U.bandes, et && et.niveau && !REDUIT ? et.bandes : new Float32Array(16));
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  api.images = ++k; dernier = now;
}
var mesures = [];
function boucle(now) {
  raf = 0;
  if (D.hidden || !visible || api.mode !== "webgl2") return;
  var veilleOn = E.etat && E.etat.veille;
  if (!veilleOn || now - dernier >= 32) { // 30 i/s en veille
    image(now);
    mesures.push(now); while (mesures.length && now - mesures[0] > 1000) mesures.shift(); api.ips = mesures.length;
  }
  raf = requestAnimationFrame(boucle);
}
function demarrer() { if (!raf && !api.fige && !REDUIT && api.mode === "webgl2") raf = requestAnimationFrame(boucle); }
D.addEventListener("visibilitychange", function () { if (!D.hidden) demarrer(); });
if ("IntersectionObserver" in window) new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (visible) demarrer(); }).observe(cv);
cv.addEventListener("webglcontextlost", function (e) { e.preventDefault(); if (raf) cancelAnimationFrame(raf); raf = 0; aurore("contexte perdu"); api.perdu = true; });
cv.addEventListener("webglcontextrestored", function () { try { compiler(); H.classList.remove("lumiere-aurore"); api.mode = "webgl2"; api.perdu = false; taille(); image(performance.now()); demarrer(); palier(); } catch (e) { aurore("restauration impossible"); } });

api.figer = function (t) { api.fige = true; tFige = t; if (raf) cancelAnimationFrame(raf); raf = 0; if (api.mode === "webgl2") image(performance.now()); };
api.reprendre = function () { api.fige = false; tFige = null; demarrer(); };
api.perdre = function () { var x = gl.getExtension("WEBGL_lose_context"); if (x) { x.loseContext(); api.retrouver = function () { x.restoreContext(); }; } };

lireFond(); palier(); taille();
image(performance.now()); // mouvement réduit : image figée, repeinte seulement au défilement (la zone suit sa section) et au changement de thème
if (REDUIT) { api.fige = true; setTimeout(function () { lireFond(); image(performance.now()); }, 300); addEventListener("scroll", function () { if (api.mode === "webgl2") image(performance.now()); }, { passive: true }); } else demarrer();
})();
