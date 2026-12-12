// Colecciones sintéticas para probar el motor sin depender de una colección real.
// Generan el mismo formato que datos_mtg.json (version 3): coleccion, extra, comandantes y combos.
"use strict";

const COLORES = "WUBRG";
const BASICA = {W: "Plains", U: "Island", B: "Swamp", R: "Mountain", G: "Forest"};
const TRIBUS = ["Elf", "Soldier", "Wizard", "Zombie", "Goblin", "Dragon", "Hero", "Human"];

// Generador pseudoaleatorio con semilla, para que cada escenario sea siempre igual.
function azar(semilla) {
  let s = semilla >>> 0 || 1;
  const r = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
  r.entero = (a, b) => a + Math.floor(r() * (b - a + 1));
  r.uno = xs => xs[Math.floor(r() * xs.length)];
  r.algunos = (xs, n) => { const c = xs.slice(); const out = []; while (c.length && out.length < n) out.push(c.splice(Math.floor(r() * c.length), 1)[0]); return out; };
  return r;
}

const ordenCi = ci => COLORES.split("").filter(c => ci.includes(c)).join("");
const costo = (cmc, ci) => { const pips = ci.split("").slice(0, Math.max(1, Math.min(cmc, 2))); const gen = Math.max(0, cmc - pips.length); return (gen ? `{${gen}}` : "") + pips.map(c => `{${c}}`).join(""); };

// Plantillas de cartas: rol, texto en inglés (como Oracle) y tipo.
const PLANTILLAS = [
  {r: ["ramp"], t: "Creature — Elf Druid", sub: ["Elf", "Druid"], txt: c => `{T}: Add {${c || "C"}}.`, cmc: [1, 2]},
  {r: ["ramp"], t: "Sorcery", txt: () => "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.", cmc: [2, 3]},
  {r: ["ramp"], t: "Artifact", txt: () => "{T}: Add one mana of any color.", cmc: [2, 3], incoloro: true},
  {r: ["robo"], t: "Sorcery", txt: () => "Draw three cards.", cmc: [3, 5]},
  {r: ["robo"], t: "Instant", txt: () => "Draw two cards.", cmc: [2, 4]},
  {r: ["remocion"], t: "Instant", txt: () => "Destroy target creature.", cmc: [1, 4]},
  {r: ["remocion"], t: "Instant", txt: () => "Exile target nonland permanent.", cmc: [2, 4]},
  {r: ["wipe"], t: "Sorcery", txt: () => "Destroy all creatures.", cmc: [4, 6]},
  {r: [], t: "Creature — Human Soldier", sub: ["Human", "Soldier"], txt: () => "When this creature enters, create a 1/1 white Soldier creature token.", cmc: [2, 5]},
  {r: [], t: "Creature — Zombie", sub: ["Zombie"], txt: () => "Whenever another creature you control dies, each opponent loses 1 life.", cmc: [2, 4]},
  {r: [], t: "Creature — Goblin Warrior", sub: ["Goblin", "Warrior"], txt: () => "Haste. Whenever this creature attacks, put a +1/+1 counter on it.", cmc: [1, 3]},
  {r: [], t: "Creature — Human Wizard", sub: ["Human", "Wizard"], txt: () => "Whenever you cast an instant or sorcery spell, scry 1.", cmc: [2, 4]},
  {r: [], t: "Creature — Dragon", sub: ["Dragon"], txt: () => "Flying. Trample.", cmc: [5, 8]},
  {r: [], t: "Enchantment", txt: () => "Creatures you control get +1/+1.", cmc: [2, 4]},
  {r: [], t: "Artifact — Equipment", txt: () => "Equipped creature gets +2/+0. Equip {2}", cmc: [1, 3], incoloro: true},
  {r: [], t: "Creature — Elf Warrior", sub: ["Elf", "Warrior"], txt: () => "Other Elves you control get +1/+1.", cmc: [2, 3]},
];
// Cartas raras que los brackets restringen.
const ESPECIALES = [
  {n: "Armagedón de Prueba", t: "Sorcery", txt: "Destroy all lands.", cmc: 4, r: ["wipe"]},
  {n: "Tiempo Extra de Prueba", t: "Sorcery", txt: "Take an extra turn after this one.", cmc: 5, r: []},
];

function carta(base) {
  return {q: 1, total: 1, sub: [], kw: [], r: [], rf: "tagger", gc: false, leg: true, pm: [], usd: 1, basica: false, pw: null, mc: "", txt: "", ...base};
}

/**
 * Crea una colección sintética.
 * @param {object} o
 *  colores: colores presentes ("G", "UR", "WUBRG")
 *  cartas: cantidad de cartas distintas (sin básicas ni comandantes)
 *  basicas: copias de cada básica de esos colores (0 = sin básicas registradas)
 *  comandantes: cantidad de comandantes
 *  parejas, combos, especiales, gameChangers: incluir esos casos
 *  semilla: para que el resultado sea reproducible
 */
function crearDatos(o = {}) {
  const op = {colores: "WUBRG", cartas: 300, basicas: 30, comandantes: 8, parejas: false, combos: true, especiales: true, gameChangers: 4, semilla: 7, ...o};
  const r = azar(op.semilla);
  const cols = op.colores.split("");
  const coleccion = {}, extra = {};
  const agregar = (c, destino = coleccion) => { const k = c.n.toLowerCase(); destino[k] = c; return k; };

  // Cartas comunes, repartidas por color (y algunas incoloras o de dos colores)
  for (let i = 0; i < op.cartas; i++) {
    const p = PLANTILLAS[i % PLANTILLAS.length];
    let ci = p.incoloro ? "" : r.uno(cols);
    if (!p.incoloro && cols.length > 1 && r() < 0.15) ci = ordenCi(ci + r.uno(cols));
    const cmc = r.entero(p.cmc[0], p.cmc[1]);
    agregar(carta({n: `Carta ${i + 1} ${ci || "C"}`, ci, t: p.t, sub: p.sub || [], cmc, mc: costo(cmc, ci), txt: p.txt(ci[0]), r: p.r.slice(),
      q: r() < 0.1 ? 2 : 1, total: 0, usd: Math.round(r() * 2000) / 100}));
  }
  for (const c of Object.values(coleccion)) c.total = c.q;
  // Game Changers
  r.algunos(Object.keys(coleccion), op.gameChangers).forEach(k => { coleccion[k].gc = true; });
  // Especiales para los brackets
  if (op.especiales) for (const e of ESPECIALES) agregar(carta({...e, ci: cols[0], mc: costo(e.cmc, cols[0])}));
  // Tierras: duales de cada par de colores, una de todos los colores y una incolora
  for (let a = 0; a < cols.length; a++) for (let b = a + 1; b < cols.length; b++)
    agregar(carta({n: `Dual ${cols[a]}${cols[b]}`, ci: cols[a] + cols[b], t: "Land", r: ["tierra"], pm: [cols[a], cols[b]], txt: `{T}: Add {${cols[a]}} or {${cols[b]}}.`}));
  agregar(carta({n: "Torre de Mando", ci: "", t: "Land", r: ["tierra"], pm: cols.slice(), txt: "{T}: Add one mana of any color in your commander's color identity."}));
  // Básicas
  if (op.basicas > 0) for (const c of cols) agregar(carta({n: BASICA[c], ci: c, t: `Basic Land — ${BASICA[c]}`, r: ["tierra"], pm: [c], basica: true, q: op.basicas, total: op.basicas, txt: `({T}: Add {${c}}.)`}));

  // Comandantes con identidad de 1 a 3 colores dentro de la colección
  const comandantes = [];
  const claves = Object.keys(coleccion).filter(k => !coleccion[k].basica);
  for (let i = 0; i < op.comandantes; i++) {
    const ci = ordenCi(r.algunos(cols, Math.min(cols.length, r.entero(1, 3))).join(""));
    const tribu = r.uno(TRIBUS);
    const tema = r.uno(["create a 1/1 Soldier creature token", "put a +1/+1 counter on target creature", "draw a card", "each opponent loses 1 life"]);
    const k = agregar(carta({n: `Comandante ${i + 1} ${ci}`, ci, t: `Legendary Creature — ${tribu}`, sub: [tribu], cmc: 4, mc: costo(4, ci),
      txt: `Whenever another ${tribu} you control enters, ${tema}.`}));
    // EDHREC simulado: cartas propias en su identidad y algunas que no tiene
    const enCi = claves.filter(x => [...coleccion[x].ci].every(c => ci.includes(c)));
    const recs = r.algunos(enCi, Math.min(enCi.length, 60)).map(x => [x, Math.round((r() * 0.7 - 0.1) * 100) / 100, Math.round(r() * 100) / 100, "Top Cards"]);
    for (let j = 0; j < 8; j++) {
      const ek = agregar(carta({n: `Recomendada ${i + 1}-${j}`, ci: ci[0] || "", t: r.uno(["Instant", "Sorcery", "Creature — Elf"]), cmc: r.entero(1, 5), r: [r.uno(["ramp", "robo", "remocion", "wipe"])], q: 0, total: 0, usd: Math.round(r() * 3000) / 100}), extra);
      recs.push([ek, 0.4, 0.5, "High Synergy Cards"]);
    }
    comandantes.push({k, n: coleccion[k].n, ci, edhrec: i % 4 !== 3, decks: 1000 + i, recs: i % 4 !== 3 ? recs : []});
  }

  // Parejas: dos Partner y un Background
  if (op.parejas) {
    const ca = cols[0], cb = cols[cols.length - 1];
    for (const [n, ci, pw, t] of [["Socio A", ca, "partner", "Legendary Creature — Human"], ["Socio B", cb, "partner", "Legendary Creature — Elf"],
                                  ["Aventurero", ca, "bg", "Legendary Creature — Human"], ["Trasfondo Noble", cb, "background", "Legendary Enchantment — Background"]]) {
      const k = agregar(carta({n, ci, t, pw, cmc: 3, mc: costo(3, ci), txt: pw === "background" ? "Commander creatures you own have ward {1}." : "Draw a card."}));
      if (pw !== "background") comandantes.push({k, n, ci, edhrec: false, decks: 0, recs: []});
    }
  }

  // Combos: uno infinito de 2 cartas, uno de 3 y uno a una carta
  const combos = [];
  if (op.combos) {
    const mono = claves.filter(k => coleccion[k].ci === cols[0] && !coleccion[k].r.includes("tierra"));
    const [a, b, c, d] = mono;
    const extraK = agregar(carta({n: "Pieza Faltante", ci: cols[0], t: "Artifact", cmc: 3, q: 0, total: 0, usd: 7.5}), extra);
    const cb = (id, ks, prod) => ({id, nc: ks.map(k => (coleccion[k] || extra[k]).n), c: ks, req: [], prod, ci: cols[0], bt: "C", pop: 100, mana: "", falta: ks.filter(k => !coleccion[k])});
    if (a && b) combos.push(cb("c2", [a, b], ["Infinite mana"]));
    if (b && c && d) combos.push(cb("c3", [b, c, d], ["Infinite damage"]));
    if (c) combos.push(cb("c1", [c, extraK], ["Win the game"]));
  }

  return {version: 3, generado: "2026-01-01T00:00", fuente: "sintética", roles_fuente: "tagger", coleccion, extra, comandantes, combos, no_encontradas: []};
}

const ESCENARIOS = {
  monoVerde: {colores: "G", cartas: 150, basicas: 40, comandantes: 3},
  cincoColores: {colores: "WUBRG", cartas: 900, basicas: 30, comandantes: 20, parejas: true},
  sinBasicas: {colores: "UR", cartas: 300, basicas: 0, comandantes: 6},
  pocasCartas: {colores: "B", cartas: 25, basicas: 60, comandantes: 2, especiales: false},
  pocasBasicas: {colores: "WB", cartas: 250, basicas: 8, comandantes: 4},
};

module.exports = {crearDatos, ESCENARIOS, azar};
