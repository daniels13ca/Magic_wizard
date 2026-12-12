// Pruebas del motor (motor.js) con colecciones sintéticas. Correr con: node --test tests/
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const AL = require("../motor.js");
const {crearDatos, ESCENARIOS} = require("./colecciones.js");

const BASE = {tierras: 36, ramp: 10, robo: 10, remocion: 8, wipe: 3, bracket: 3, modo: "popular"};
const datosDe = nombre => { const d = crearDatos(ESCENARIOS[nombre]); AL.parejas(d); return d; };
const cartasDe = res => [...res.deck, ...res.tierras];
const total = (cmd, res) => AL.ks(cmd).length + cartasDe(res).length + res.basicas.reduce((a, b) => a + b.q, 0);
const sumaLista = txt => txt.split("\n").map(l => /^(\d+)x?\s/.exec(l)).filter(Boolean).reduce((a, m) => a + +m[1], 0);

// Reglas que todo deck armado debe cumplir, en cualquier colección, modo y bracket.
function verificarDeck(d, cmd, res, o, etiqueta) {
  const ks = AL.ks(cmd);
  assert.equal(total(cmd, res), 100, `${etiqueta}: el deck debe tener 100 cartas`);
  const vistas = new Set();
  for (const c of cartasDe(res)) {
    assert.ok(!vistas.has(c.k), `${etiqueta}: ${c.n} repetida (Commander es singleton)`);
    vistas.add(c.k);
    assert.ok(AL.ciSub(c.ci, cmd.ci), `${etiqueta}: ${c.n} (${c.ci}) fuera de la identidad ${cmd.ci}`);
    assert.ok(!ks.includes(c.k), `${etiqueta}: el comandante no va en las 99`);
    assert.ok(d.coleccion[c.k] && d.coleccion[c.k].q > 0, `${etiqueta}: ${c.n} no está en la colección`);
    assert.ok(c.leg, `${etiqueta}: ${c.n} no es legal`);
    if (o.excluidas) assert.ok(!o.excluidas.has(c.k), `${etiqueta}: ${c.n} estaba excluida`);
    if (!c.fija) {
      if (o.bracket <= 2) assert.ok(!c.gc, `${etiqueta}: Game Changer en bracket 1-2`);
      const motivo = AL.restringida(c, o.bracket);
      assert.equal(motivo, null, `${etiqueta}: ${c.n} no se permite en bracket ${o.bracket} (${motivo})`);
    }
  }
  if (o.bracket === 3) assert.ok(res.gc <= 3, `${etiqueta}: más de 3 Game Changers en bracket 3`);
  if (o.bracket <= 2) {
    const c2 = res.combosDeck.filter(cb => cb.inf && cb.c.length === 2 && !cb.c.every(k => ks.includes(k) || (d.coleccion[k] && o.fijas && o.fijas.has(k))));
    assert.equal(c2.length, 0, `${etiqueta}: combo infinito de 2 cartas en bracket 1-2`);
  }
  for (const b of res.basicas) assert.ok(b.q > 0, `${etiqueta}: básica con cantidad 0`);
}

for (const nombre of Object.keys(ESCENARIOS)) {
  test(`${nombre}: todos los decks son válidos en ambos modos y en cada bracket`, () => {
    const d = datosDe(nombre);
    for (const cmd of d.comandantes) for (const modo of ["popular", "propio"]) for (const bracket of [2, 3, 4]) {
      const o = {...BASE, modo, bracket};
      verificarDeck(d, cmd, AL.construir(d, cmd, o), o, `${nombre}/${cmd.n}/${modo}/B${bracket}`);
    }
  });
}

test("las cuotas de roles se cumplen cuando el pool alcanza", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes.find(c => c.ci.length >= 2);
  const res = AL.construir(d, cmd, BASE);
  for (const rol of ["ramp", "robo", "remocion"]) {
    const disponibles = res.pool.filter(c => c.r.includes(rol)).length;
    assert.ok(res.cuenta[rol] >= Math.min(BASE[rol], disponibles), `${rol}: ${res.cuenta[rol]} de ${BASE[rol]} con ${disponibles} disponibles`);
  }
  const corto = res.cortos.map(x => x.rol);
  for (const rol of corto) assert.ok(res.cuenta[rol] < BASE[rol]);
});

test("las cartas fijas entran y las excluidas no", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes[0];
  const r0 = AL.construir(d, cmd, BASE);
  const fuera = r0.pool.find(c => !r0.usado.has(c.k) && !c.r.includes("tierra"));
  const dentro = r0.deck[0];
  const o = {...BASE, fijas: new Set([fuera.k]), excluidas: new Set([dentro.k])};
  const r1 = AL.construir(d, cmd, o);
  assert.ok(r1.deck.some(c => c.k === fuera.k), "la fija debe entrar");
  assert.ok(!r1.deck.some(c => c.k === dentro.k), "la excluida no debe entrar");
  verificarDeck(d, cmd, r1, o, "fijas");
});

test("una carta fija fuera de los colores del comandante se reporta", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes.find(c => c.ci.length === 1);
  const otra = Object.entries(d.coleccion).find(([, c]) => c.ci && !AL.ciSub(c.ci, cmd.ci))[0];
  const res = AL.construir(d, cmd, {...BASE, fijas: new Set([otra])});
  assert.ok(res.fijasFuera.some(x => /colores/.test(x.motivo)));
  assert.ok(!res.deck.some(c => c.k === otra));
});

test("las cartas reservadas por otros decks no se usan", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes[0];
  const r0 = AL.construir(d, cmd, BASE);
  const resv = new Map(r0.deck.slice(0, 15).map(c => [c.k, d.coleccion[c.k].q]));
  const r1 = AL.construir(d, cmd, {...BASE, reservadas: resv});
  assert.ok(!r1.deck.some(c => resv.has(c.k)));
  assert.equal(r1.reservadasN >= 15, true);
  assert.equal(total(cmd, r1), 100);
});

test("las básicas reservadas se descuentan y las ilimitadas no generan faltantes", () => {
  const d = datosDe("monoVerde");
  const cmd = d.comandantes[0];
  const r1 = AL.construir(d, cmd, {...BASE, reservadas: new Map([["forest", 40]])});
  assert.ok(r1.basicas.every(b => b.tengo === 0));
  const r2 = AL.construir(d, cmd, {...BASE, reservadas: new Map([["forest", 40]]), basIlim: true});
  assert.ok(r2.basicas.every(b => b.tengo >= b.q && b.ilim));
});

test("sin básicas registradas: con básicas ilimitadas no faltan, sin la opción sí", () => {
  const d = datosDe("sinBasicas");
  const cmd = d.comandantes[0];
  assert.ok(AL.construir(d, cmd, BASE).basicas.some(b => b.tengo < b.q));
  assert.ok(AL.construir(d, cmd, {...BASE, basIlim: true}).basicas.every(b => b.tengo >= b.q));
});

test("con pocas cartas el deck se completa con básicas", () => {
  const d = datosDe("pocasCartas");
  const cmd = d.comandantes[0];
  const res = AL.construir(d, cmd, BASE);
  assert.ok(res.deck.length < 63);
  assert.equal(total(cmd, res), 100);
});

test("parejas: Partner con Partner y Background con quien lo elige", () => {
  const d = datosDe("cincoColores");
  const pares = d.comandantes.filter(c => c.pareja);
  assert.ok(pares.some(p => p.ns.includes("Socio A") && p.ns.includes("Socio B")));
  assert.ok(pares.some(p => p.ns.includes("Aventurero") && p.ns.includes("Trasfondo Noble")));
  assert.ok(!pares.some(p => p.ns.includes("Socio A") && p.ns.includes("Aventurero")), "Partner no se empareja con Background");
  for (const p of pares) {
    const [a, b] = p.ks.map(k => d.coleccion[k].ci);
    assert.equal(p.ci, "WUBRG".split("").filter(c => (a + b).includes(c)).join(""));
    const res = AL.construir(d, p, BASE);
    verificarDeck(d, p, res, BASE, p.n);
    const txt = AL.exportar("moxfield", p.ns, AL.itemsDe(res));
    assert.ok(p.ns.every(n => txt.includes(`1 ${n}`)));
  }
});

test("combos: el infinito de 2 cartas no entra en bracket 2 y sí cuenta para el bracket máximo", () => {
  const d = datosDe("monoVerde");
  const cmd = d.comandantes.find(c => c.ci === "G");
  const c2 = d.combos.find(x => x.id === "c2");
  // las dos piezas como las más recomendadas, para que ambas quieran entrar
  cmd.recs = cmd.recs.filter(r => !c2.c.includes(r[0])).concat(c2.c.map(k => [k, 0.9, 1, "High Synergy Cards"]));
  cmd.edhrec = true;
  const r4libre = AL.construir(d, cmd, {...BASE, bracket: 4});
  assert.ok(c2.c.every(k => r4libre.enDeck.has(k)), "sin restricciones entran las dos piezas");
  const r2 = AL.construir(d, cmd, {...BASE, bracket: 2});
  assert.ok(!c2.c.every(k => r2.enDeck.has(k)));
  assert.ok(r2.fueraBracket.some(x => /combo infinito/.test(x.motivo)));
  // forzado con fijas: entra y el bracket máximo lo detecta
  const r4 = AL.construir(d, cmd, {...BASE, bracket: 4, fijas: new Set(c2.c)});
  assert.ok(c2.c.every(k => r4.enDeck.has(k)));
  assert.ok(AL.bracketDeck(r4).b >= 3);
  const cs = AL.combos(d, cmd, r4);
  assert.ok(cs.enDeck.some(x => x.id === "c2"));
  assert.ok(cs.aUna.some(x => x.id === "c1"));
});

test("bracket máximo: destrucción masiva de tierras sube a 4", () => {
  const d = datosDe("monoVerde");
  const cmd = d.comandantes.find(c => c.ci === "G");
  const mld = Object.keys(d.coleccion).find(k => /Destroy all lands/.test(d.coleccion[k].txt));
  const res = AL.construir(d, cmd, {...BASE, bracket: 4, fijas: new Set([mld])});
  assert.equal(AL.bracketDeck(res).b, 4);
});

test("exportar: los cuatro formatos suman 100 cartas y marcan al comandante", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes[0];
  const res = AL.construir(d, cmd, BASE);
  for (const f of Object.keys(AL.FORMATOS)) {
    const txt = AL.exportar(f, [cmd.n], AL.itemsDe(res));
    assert.equal(sumaLista(txt), 100, `formato ${f}`);
    assert.ok(txt.includes(cmd.n), `formato ${f}`);
  }
  assert.ok(AL.exportar("archidekt", [cmd.n], AL.itemsDe(res)).includes(`1x ${cmd.n} [Commander{top}]`));
  assert.ok(AL.exportar("arena", [cmd.n], AL.itemsDe(res)).startsWith("Commander\n"));
});

test("reemplazos: mismo rol, no repetidos y fuera del deck", () => {
  const d = datosDe("cincoColores");
  const cmd = d.comandantes[0];
  const res = AL.construir(d, cmd, {...BASE, ramp: 4, robo: 4});
  for (const c of res.deck.filter(c => c.r.includes("remocion")).slice(0, 5)) {
    for (const a of AL.reemplazos(res, c.k)) {
      assert.ok(a.r.includes("remocion"));
      assert.ok(!res.usado.has(a.k));
    }
  }
});

test("ranking completo: incluye todos los comandantes, ordenados por encaje", () => {
  const d = datosDe("cincoColores");
  for (const modo of ["popular", "propio"]) {
    const R = AL.rankingCompleto(d, modo, () => ({...BASE, modo}));
    assert.equal(R.length, d.comandantes.length);
    for (let i = 1; i < R.length; i++) assert.ok(R[i - 1].encaje >= R[i].encaje);
    for (const r of R) assert.ok([2, 3, 4].includes(r.bmax.b) && Array.isArray(r.fb) && Number.isInteger(r.nc));
  }
});

test("temas: el comandante no se cuenta como su propia tribu", () => {
  const d = crearDatos({colores: "R", cartas: 60, comandantes: 0});
  d.coleccion["human torch"] = {n: "Human Torch", q: 1, total: 1, ci: "R", t: "Legendary Creature — Elemental", sub: ["Elemental"], cmc: 4, mc: "{3}{R}",
    txt: "Whenever Human Torch attacks, it deals 2 damage to any target.", kw: [], r: [], gc: false, leg: true, pm: [], basica: false};
  d.comandantes = [{k: "human torch", n: "Human Torch", ci: "R", edhrec: false, decks: 0, recs: []}];
  const ths = AL.temasCmd(d, d.comandantes[0]);
  assert.ok(!ths.some(t => t.t === "Human"));
});

test("rendimiento: ranking completo de 3.000 cartas y 300 comandantes en pocos segundos", () => {
  const d = crearDatos({colores: "WUBRG", cartas: 3000, basicas: 40, comandantes: 300, parejas: true, semilla: 3});
  AL.parejas(d);
  for (const modo of ["popular", "propio"]) {
    const t = Date.now();
    AL.rankingCompleto(d, modo, () => ({...BASE, modo}));
    const s = (Date.now() - t) / 1000;
    assert.ok(s < 10, `${modo}: ${s}s`);
  }
});
