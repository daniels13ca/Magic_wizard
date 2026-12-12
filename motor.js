// Magic Wizard: motor del constructor de Commander.
// Lógica pura, sin DOM: puntajes, temas, construcción del deck, brackets, combos y exportación.
// Se usa desde constructor.html (navegador) y desde las pruebas en Node (tests/test_motor.js).
{
// ===== Lógica pura (sin DOM): puntajes y construcción del deck =====
const AL = {
  ciSub: (a, b) => [...a].every(c => b.includes(c)),
  TEMAS: ["+1/+1 counter","token","artifact","equipment","aura","enchantment","sacrifice","graveyard","flying","treasure","clue","food","instant or sorcery","noncreature spell","attacks","lifelink","draw","discard","mill","landfall","proliferate","energy","flash","haste","tap","untap","copy","exile","dragon","elf","dwarf","hero","villain","ninja","mutant"],
  temas(t){ t=(t||"").toLowerCase(); return AL.TEMAS.filter(x=>t.includes(x)); },
  DEF: [
    ["tokens","Tokens",/create[^.]*\btokens?\b|tokens? you control|populate/],
    ["contadores","Contadores +1/+1",/\+1\/\+1 counter|proliferate/],
    ["artefactos","Artefactos",/\bartifacts?\b/,/Artifact/],
    ["equipos","Equipos",/\bequip|equipment|equipped/,/Equipment/],
    ["encantamientos","Encantamientos",/\bauras?\b|enchanted|enchantments?\b/,/Enchantment/],
    ["hechizos","Instantáneos y conjuros",/instant or sorcery|noncreature spell|whenever you cast|magecraft|prowess|copy (target|that) spell/,/Instant|Sorcery/],
    ["sacrificio","Sacrificio",/sacrifice (a|an|another)|\bdies\b/],
    ["cementerio","Cementerio",/graveyard|\bmill|flashback|unearth|\bescape\b/],
    ["vida","Ganar vida",/gains? [^.]{0,12}life|lifelink|whenever you gain life/],
    ["ataque","Ataque",/whenever [^.]* attacks|combat damage to a player|double strike|additional combat|\bhaste\b/],
    ["volar","Voladores",/\bflying\b/],
    ["tierras","Tierras",/landfall|whenever a land|additional land|land cards?/],
    ["robo","Robar cartas",/whenever you draw|draw your second|cards in (your )?hand/],
    ["tesoros","Tesoros",/treasure/],
    ["pistas","Pistas",/\bclues?\b|investigate/],
    ["comida","Comida",/\bfood\b/],
    ["grandes","Criaturas grandes",/power \d or greater|greatest power|total power|\btrample\b/],
    ["legendarios","Legendarios",/\blegendary\b|historic/],
    ["etb","Entradas al campo",/when [^.]* enters|whenever [^.]* enters|exile [^.]* then return/]
  ],
  PLURAL: {Elf:"Elves",Dwarf:"Dwarves",Wolf:"Wolves",Mouse:"Mice",Fungus:"Fungi"},
  GENERICOS: new Set(["Human","Soldier","Warrior","Wizard","Scout","Citizen","Advisor","Peasant"]),
  limpio: t => (t||"").replace(/\([^)]*\)/g,""),
  sinNombre(c){ // quita el nombre propio de la carta para que "Human Torch" no cuente como tribu Human
    let t = AL.limpio(c.txt);
    const caras = (c.n||"").split(" // ");
    for (const f of caras) for (const x of [f, f.split(",")[0]]) if (x.length > 2) t = t.split(x).join("CARDNAME");
    return t;
  },
  ks: cmd => cmd.ks || [cmd.k],
  cmdCard(data, cmd){
    if (!cmd.ks) return data.coleccion[cmd.k] || {};
    const [a,b] = cmd.ks.map(k=>data.coleccion[k]||{});
    return {txt:(a.txt||"")+"\n"+(b.txt||""), _txt:(a._txt||"")+"\n"+(b._txt||""), sub:[...(a.sub||[]),...(b.sub||[])]};
  },
  parejas(data){ // Partner, Partner with, Friends forever, Background, Doctor
    if (data._parejas) return; data._parejas = true;
    const col = data.coleccion, cmds = data.comandantes, out = [];
    const pw = c => (col[c.k]||{}).pw || "";
    const unir = (a, b) => {
      const ci = "WUBRG".split("").filter(x=>(a.ci+b.ci).includes(x)).join("");
      const m = new Map();
      for (const r of [...(a.recs||[]), ...(b.recs||[])]) { const v = m.get(r[0]); if (!v || r[2] > v[2]) m.set(r[0], r); }
      out.push({k:a.k+"+"+b.k, n:a.n+" + "+b.n, ks:[a.k,b.k], ns:[a.n,b.n], ci, edhrec: !!(a.edhrec||b.edhrec),
                decks: Math.max(a.decks||0, b.decks||0), recs:[...m.values()], pareja:true});
    };
    for (let i=0;i<cmds.length;i++) for (let j=i+1;j<cmds.length;j++) {
      const a=cmds[i], b=cmds[j], pa=pw(a), pb=pw(b);
      if (!pa || !pb) continue;
      if ((pa==="partner"&&pb==="partner") || (pa==="friends"&&pb==="friends") || (pa.startsWith("grp:")&&pa===pb)
        || pa==="with:"+b.k || pb==="with:"+a.k || (pa==="companion"&&pb==="doctor") || (pa==="doctor"&&pb==="companion")) unir(a,b);
    }
    const fondos = Object.entries(col).filter(([k,c])=>c.pw==="background" && c.total>0 && c.leg).map(([k,c])=>({k, n:c.n, ci:c.ci, recs:[], edhrec:false, decks:0}));
    for (const a of cmds) if (pw(a)==="bg") for (const f of fondos) unir(a, f);
    data.comandantes = cmds.concat(out);
  },
  prep(data){
    if (data._prep) return;
    const tipos = new Set();
    const grupos = new Map();
    for (const [k,c] of Object.entries(data.coleccion)) {
      c._txt = AL.sinNombre(c);
      const low = c._txt.toLowerCase();
      c._t = new Set(AL.DEF.filter(d => d[2].test(low) || (d[3] && d[3].test(c.t||""))).map(d=>d[0]));
      if (/Creature/.test(c.t||"")) for (const s of c.sub||[]) tipos.add(s);
      AL.banderas(c);
      const m = AL.mascara(c.ci);
      if (!grupos.has(m)) grupos.set(m, []);
      grupos.get(m).push([k, c]);
    }
    data._tipos = tipos; data._prep = true; data._grupos = grupos; data._cand = new Map(); data._ths = new Map();
    data.combos = data.combos || [];
    const c2 = new Map();
    for (const cb of data.combos) {
      cb.inf = (cb.prod||[]).some(x=>/infinite/i.test(x));
      if (cb.inf && cb.c.length === 2 && !(cb.falta||[]).length) {
        const [a,b] = cb.c;
        if (!c2.has(a)) c2.set(a, []); if (!c2.has(b)) c2.set(b, []);
        c2.get(a).push({otra:b, cb}); c2.get(b).push({otra:a, cb});
      }
    }
    data._c2 = c2;
  },
  _re: {},
  reTribu: t => AL._re[t] || (AL._re[t] = new RegExp("\\b"+t+"s?\\b")),
  calza: (c, th) => th.tribu ? ((c.sub||[]).includes(th.tribu) || AL.reTribu(th.tribu).test(c._txt||"") || (AL.PLURAL[th.tribu] && (c._txt||"").includes(AL.PLURAL[th.tribu]))) : !!(c._t && c._t.has(th.id)),
  // Identidad de color como máscara de bits (W=1, U=2, B=4, R=8, G=16), para filtrar rápido.
  mascara: ci => { let m = 0; for (const x of ci||"") { const i = "WUBRG".indexOf(x); if (i >= 0) m |= 1 << i; } return m; },
  // Cartas de la colección dentro de una identidad de color, agrupadas una sola vez por máscara.
  candidatos(data, ci){
    AL.prep(data);
    const M = AL.mascara(ci);
    if (data._cand.has(M)) return data._cand.get(M);
    const out = [];
    for (const [m, xs] of data._grupos) if ((m & ~M) === 0) for (const x of xs) out.push(x);
    data._cand.set(M, out);
    return out;
  },
  // Datos que no dependen del comandante, calculados una vez por carta.
  banderas(c){
    if (c._b) return c;
    const t = AL.limpio(c.txt).toLowerCase();
    c._mld = AL.MLD.test(t); c._et = /extra turn/.test(t); c._tm = AL.temas(c.txt); c._b = true;
    return c;
  },
  temasCmd(data, cmd){
    AL.prep(data);
    if (data._ths.has(cmd.k)) return data._ths.get(cmd.k);
    const c = AL.cmdCard(data, cmd), txt = c._txt || "", low = txt.toLowerCase(), ks = AL.ks(cmd);
    const ths = AL.DEF.filter(d=>d[2].test(low)).map(d=>({id:d[0], t:d[1], w:2}));
    const vistos = new Set();
    for (const s of c.sub||[]) { if (vistos.has(s)) continue; vistos.add(s);
      const nombrado = AL.reTribu(s).test(txt) || (AL.PLURAL[s] && txt.includes(AL.PLURAL[s]));
      ths.push({id:"tribu:"+s, t:s, tribu:s, w: nombrado ? 3 : AL.GENERICOS.has(s) ? 0.5 : 1}); }
    for (const s of data._tipos) { if (vistos.has(s)) continue;
      if (AL.reTribu(s).test(txt) || (AL.PLURAL[s] && txt.includes(AL.PLURAL[s]))) { vistos.add(s); ths.push({id:"tribu:"+s, t:s, tribu:s, w:3}); } }
    for (const th of ths) th.n = 0;
    for (const [k,x] of AL.candidatos(data, cmd.ci)) {
      if (x.q<=0 || !x.leg || x.basica || ks.includes(k) || (x.r||[]).includes("tierra")) continue;
      for (const th of ths) if (AL.calza(x, th)) th.n++;
    }
    const out = ths.filter(th=>th.n>0).sort((a,b)=>b.w*Math.min(b.n,20)-a.w*Math.min(a.n,20));
    data._ths.set(cmd.k, out);
    return out;
  },
  puntajePropio(card, ths){
    let p = 0, hits = 0;
    ths.forEach((th,i) => { if (AL.calza(card, th)) { hits++; p += th.w * (i<4 ? 7 : 3) * (th.n<3 ? 0.5 : 1); } });
    if (hits >= 2) p += 4;
    if (!hits && !card.r.length) p -= 6;
    return p;
  },
  MLD: /destroy all (nonbasic )?lands|(each player|each opponent|target player|target opponent) sacrifices [^.]*\blands\b|lands (your opponents control |that player controls )?(don'?t|doesn'?t) untap|exile all lands|return all lands/,
  restringida(c, b){
    if (!c._b) AL.banderas(c);
    if (b <= 3 && c._mld) return "destrucción masiva de tierras";
    if (b <= 2 && c._et) return "turnos extra";
    return null;
  },
  bracketDeck(res){
    const cs = [...res.deck, ...res.tierras];
    const gc = cs.filter(c=>c.gc), mld = cs.filter(c=>AL.restringida(c,3)==="destrucción masiva de tierras"),
          et = cs.filter(c=>/extra turn/.test(AL.limpio(c.txt).toLowerCase()));
    const m = [];
    if (gc.length) m.push(`${gc.length} Game Changer${gc.length>1?"s":""}`);
    if (mld.length) m.push("destrucción masiva de tierras");
    if (et.length) m.push(`${et.length} carta${et.length>1?"s":""} de turnos extra`);
    const c2 = (res.combosDeck||[]).filter(cb=>cb.inf && cb.c.length===2);
    if (c2.length) m.push(`${c2.length} combo${c2.length>1?"s":""} infinito${c2.length>1?"s":""} de 2 cartas`);
    const b = (gc.length>3 || mld.length || et.length>1) ? 4 : (gc.length || et.length || c2.length) ? 3 : 2;
    return { b, motivos: m, nombres: [...gc, ...mld, ...et].map(c=>c.n).concat(c2.map(cb=>cb.nc.join(" + "))) };
  },
  recMap(cmd){ const m=new Map(); for(const [k,s,i,c] of cmd.recs||[]) m.set(k,{s,i,c}); return m; },
  puntaje(card, cmd, ctx){
    const r = ctx.recs.get(card.k);
    let p;
    if (ctx.modo === "propio") p = AL.puntajePropio(card, ctx.ths);
    else if (r) p = 20 + Math.max(r.s,0)*120 + r.i*60;
    else {
      p = 0;
      for (const s of card.sub||[]) if (ctx.subs.has(s)) p += 8;
      const tt = card._tm || AL.temas(card.txt);
      for (const x of tt) if (ctx.temas.has(x)) p += 5;
      if (ctx.sinEdhrec) p += 4;
    }
    if (card.r.includes("ramp") && card.cmc <= 2) p += 6;
    if (card.r.length && !card.r.includes("tierra")) p += 3;
    if (card.cmc >= 6) p -= (card.cmc - 5) * 5;
    return p;
  },
  ctx(data, cmd, modo){
    AL.prep(data);
    const c = AL.cmdCard(data, cmd);
    const propio = modo === "propio";
    return { modo, recs: propio ? new Map() : AL.recMap(cmd), ths: propio ? AL.temasCmd(data, cmd) : [],
             subs: new Set(c.sub||[]), temas: new Set(AL.temas(c.txt)), sinEdhrec: !cmd.edhrec };
  },
  rankingPropio(data){
    AL.prep(data);
    return data.comandantes.map(cmd => {
      const ths = AL.temasCmd(data, cmd);
      const rol = {ramp:0, robo:0, remocion:0}; let pool = 0;
      for (const [, c] of AL.candidatos(data, cmd.ci)) {
        if (c.q<=0 || !c.leg || c.basica || c.r.includes("tierra")) continue;
        pool++; for (const r of c.r) if (r in rol) rol[r]++;
      }
      const encaje = ths.slice(0,3).reduce((a,th)=>a + th.w*Math.min(th.n,20), 0)
        + Math.min(rol.ramp,10) + Math.min(rol.robo,10) + Math.min(rol.remocion,8) + Math.min(pool,80)*0.1
        + ths.slice(0,3).reduce((a,th)=>a + th.w*Math.sqrt(th.n), 0) * 0.5;
      return { cmd, temas: ths.slice(0,3), encaje, pool, rol };
    }).sort((a,b)=>b.encaje-a.encaje);
  },
  ranking(data){
    AL.prep(data);
    const col = data.coleccion;
    return data.comandantes.map(cmd => {
      const recs = (cmd.recs||[]).slice().sort((a,b)=>b[2]-a[2]);
      const top = recs.slice(0, 80);
      let tengo = 0, encaje = 0;
      for (const [k,s,i] of recs) { const c = col[k]; if (c && c.q>0 && !c.basica) { encaje += Math.max(s,0)*2 + i; } }
      for (const [k] of top) { const c = col[k]; if (c && c.q>0 && !c.basica) tengo++; }
      let pool = 0; for (const [, c] of AL.candidatos(data, cmd.ci)) if (c.q>0 && c.leg && !c.basica) pool++;
      return { cmd, tengo, total: top.length, encaje: cmd.edhrec ? encaje : pool*0.05, pool };
    }).sort((a,b)=>b.encaje-a.encaje);
  },
  construir(data, cmd, o){
    AL.prep(data);
    const ctx = AL.ctx(data, cmd, o.modo);
    const ex = o.excluidas || new Set(), fij = o.fijas || new Set(), resv = o.reservadas || new Map(), ks = AL.ks(cmd);
    const pool = [], fueraBracket = [], fijasFuera = [];
    let reservadasN = 0;
    for (const [k,c] of AL.candidatos(data, cmd.ci)) {
      if (c.q<=0 || !c.leg || c.basica || ks.includes(k) || ex.has(k)) continue;
      if (c.q - (resv.get(k)||0) <= 0) { reservadasN++; if (fij.has(k)) fijasFuera.push({n:c.n, motivo:"está en otro deck guardado"}); continue; }
      const motivo = AL.restringida(c, o.bracket);
      if (motivo && !fij.has(k)) { fueraBracket.push({n:c.n, motivo}); continue; }
      const x = {...c, k, fija: fij.has(k)}; x.p = AL.puntaje(x, cmd, ctx); pool.push(x);
    }
    const enPoolK = new Set(pool.map(c=>c.k));
    for (const k of fij) {
      if (enPoolK.has(k)) continue; const c = data.coleccion[k];
      if (!c) { fijasFuera.push({n:k, motivo:"ya no está en tu colección"}); continue; }
      if (fijasFuera.some(x=>x.n===c.n)) continue;
      fijasFuera.push({n:c.n, motivo: c.q<=0 ? "ya no está en tu colección" : ks.includes(k) ? "es el comandante" : ex.has(k) ? "está excluida" : !AL.ciSub(c.ci, cmd.ci) ? "no es de los colores del comandante" : "no es legal en Commander"});
    }
    pool.sort((a,b)=>b.p-a.p);
    const tierrasPool = pool.filter(c=>c.r.includes("tierra"));
    const hechizos = pool.filter(c=>!c.r.includes("tierra"));
    const deck = [], usado = new Set(), cuenta = {ramp:0,robo:0,remocion:0,wipe:0};
    let gc = 0;
    const gcMax = o.bracket <= 2 ? 0 : o.bracket === 3 ? 3 : 99;
    const tam = 100 - ks.length, objetivoNoTierras = tam - o.tierras;
    const meter = c => { deck.push(c); usado.add(c.k); if (c.gc) gc++; for (const r of c.r) if (r in cuenta) cuenta[r]++; };
    for (const k of ks) usado.add(k); // los comandantes cuentan para completar combos
    const sinCombo2 = o.bracket <= 2;
    const completa = c => (data._c2.get(c.k)||[]).find(x=>usado.has(x.otra));
    const bloqueadas = new Set();
    const ok = c => { if (usado.has(c.k) || (c.gc && gc >= gcMax)) return false;
      if (sinCombo2 && !c.fija) { const x = completa(c); if (x) { if (!bloqueadas.has(c.k)) { bloqueadas.add(c.k);
        fueraBracket.push({n:c.n, motivo:`completaría un combo infinito de 2 cartas con ${(data.coleccion[x.otra]||{}).n||x.otra}`}); } return false; } }
      return true; };
    for (const c of hechizos) if (c.fija && deck.length < objetivoNoTierras) meter(c); // las fijas entran primero
    for (const [rol, meta] of [["wipe",o.wipe],["remocion",o.remocion],["ramp",o.ramp],["robo",o.robo]]) {
      for (const c of hechizos) {
        if (cuenta[rol] >= meta || deck.length >= objetivoNoTierras) break;
        if (c.r.includes(rol) && ok(c)) meter(c);
      }
    }
    const caros = () => deck.filter(c=>c.cmc>=6).length;
    for (const c of hechizos) {
      if (deck.length >= objetivoNoTierras) break;
      if (!ok(c)) continue;
      if (c.r.includes("wipe") && cuenta.wipe >= o.wipe + 1) continue;
      if (c.cmc >= 6 && caros() >= 6) continue;
      meter(c);
    }
    // tierras no básicas que producen colores del comandante
    const ci = cmd.ci || "";
    const tierras = [];
    for (const c of tierrasPool) if (c.fija) { tierras.push(c); usado.add(c.k); if (c.gc) gc++; }
    for (const c of tierrasPool) {
      if (tierras.length >= o.tierras) break;
      if (usado.has(c.k)) continue;
      if (sinCombo2 && completa(c)) continue;
      const pm = (c.pm||[]).filter(x=>x!=="C");
      const util = ctx.recs.has(c.k) || ctx.ths.some(th=>AL.calza(c,th)) || (ci.length>1 && pm.filter(x=>ci.includes(x)).length>=2) || /any color|commander's color identity/i.test(c.txt||"");
      const fueraDeColor = pm.length && !pm.some(x=>ci.includes(x));
      if (!util || fueraDeColor) continue;
      if (c.gc && gc >= gcMax) continue;
      tierras.push(c); usado.add(c.k); if (c.gc) gc++;
    }
    // básicas repartidas según los símbolos de maná
    const faltan = tam - deck.length - tierras.length;
    const pips = {}; for (const x of ci) pips[x]=0;
    for (const c of deck) for (const m of (c.mc||"").matchAll(/\{([WUBRG])(?:\/[WUBRGP])?\}/g)) if (m[1] in pips) pips[m[1]]++;
    const tot = Object.values(pips).reduce((a,b)=>a+b,0);
    const BAS = {W:"Plains",U:"Island",B:"Swamp",R:"Mountain",G:"Forest"};
    const basicas = [];
    if (faltan > 0) {
      if (!ci.length) basicas.push({n:"Wastes",q:faltan,color:"C"});
      else {
        let asignadas = 0; const cols = [...ci];
        cols.forEach((x,i)=>{ const n = i===cols.length-1 ? faltan-asignadas : Math.round(faltan*(tot? pips[x]/tot : 1/cols.length)); asignadas += n; if(n>0) basicas.push({n:BAS[x],q:n,color:x}); });
      }
      for (const b of basicas) { const c = data.coleccion[b.n.toLowerCase()];
        b.tengo = o.basIlim ? b.q : Math.max(0, (c ? c.q : 0) - (resv.get(b.n.toLowerCase())||0)); b.ilim = !!o.basIlim; }
    }
    // recomendadas que no tienes
    const faltantes = [];
    for (const [k,s,i] of cmd.recs||[]) {
      const c = data.coleccion[k]; if (c && c.q>0) continue;
      const e = data.extra[k] || c; if (!e || !e.leg || !AL.ciSub(e.ci, ci)) continue;
      faltantes.push({...e, k, s, i});
    }
    faltantes.sort((a,b)=>(Math.max(b.s,0)*2+b.i)-(Math.max(a.s,0)*2+a.i));
    if (gcMax < 99) for (const c of pool) if (c.gc && !usado.has(c.k)) fueraBracket.push({n:c.n, motivo:"Game Changer"});
    const enDeck = new Set([...ks, ...deck.map(c=>c.k), ...tierras.map(c=>c.k)]);
    const combosDeck = data.combos.filter(cb => !(cb.falta||[]).length && cb.c.every(k=>enDeck.has(k)));
    // cuotas que no se cumplieron: por qué y qué comprar
    const cortos = [];
    for (const rol of ["ramp","robo","remocion","wipe"]) {
      const meta = o[rol]; if (cuenta[rol] >= meta) continue;
      const enPool = hechizos.filter(c=>c.r.includes(rol)).length;
      const sug = [];
      for (const [k,s,i] of cmd.recs||[]) {
        const c = data.coleccion[k]; if (c && c.q>0) continue;
        const e = data.extra[k] || c;
        if (!e || !e.leg || !(e.r||[]).includes(rol) || !AL.ciSub(e.ci, ci)) continue;
        if (AL.restringida(e, o.bracket) || (e.gc && gcMax === 0)) continue;
        sug.push({...e, k, s, i});
      }
      sug.sort((a,b)=>(Math.max(b.s,0)*2+b.i)-(Math.max(a.s,0)*2+a.i));
      cortos.push({rol, meta, tiene: cuenta[rol], enPool, sug: sug.slice(0,6)});
    }
    for (const k of ks) usado.delete(k);
    return { deck, tierras, basicas, cuenta, gc, gcMax, fueraBracket, cortos, ths: ctx.ths, pool, usado, fijasFuera, reservadasN, combosDeck, enDeck, faltantes: ctx.modo === "propio" ? [] : faltantes.slice(0,60), poolHechizos: hechizos.length };
  },
  combos(data, cmd, res){ // en el deck, armables con tu colección y a una carta
    AL.prep(data);
    const col = data.coleccion, ks = AL.ks(cmd);
    const libre = k => ks.includes(k) || (col[k] && col[k].q > 0);
    const enColor = cb => AL.ciSub(cb.ci||"", cmd.ci);
    const pop = (a,b) => (b.pop||0) - (a.pop||0);
    const enDeck = [], armables = [], aUna = [];
    for (const cb of data.combos) {
      if (!enColor(cb)) continue;
      if (!(cb.falta||[]).length && cb.c.every(k=>res.enDeck.has(k))) enDeck.push(cb);
      else if (!(cb.falta||[]).length && cb.c.every(libre)) armables.push(cb);
      else if ((cb.falta||[]).length === 1) aUna.push(cb);
    }
    return { enDeck: enDeck.sort(pop), armables: armables.sort(pop), aUna: aUna.sort(pop) };
  },
  contarCombos(data, cmd){
    AL.prep(data);
    const col = data.coleccion, ks = AL.ks(cmd);
    return data.combos.filter(cb => !(cb.falta||[]).length && AL.ciSub(cb.ci||"", cmd.ci) && cb.c.every(k=>ks.includes(k) || (col[k] && col[k].q>0))).length;
  },
  reemplazos(res, k, n=3){ // alternativas de tu colección con el mismo rol y curva parecida
    const c = [...res.deck, ...res.tierras].find(x=>x.k===k); if (!c) return [];
    const ROL = ["ramp","robo","remocion","wipe"];
    const tierra = c.r.includes("tierra"), rs = c.r.filter(r=>ROL.includes(r)), cria = /Creature/.test(c.t||"");
    return res.pool.filter(x => !res.usado.has(x.k) && x.r.includes("tierra") === tierra &&
        (tierra || (rs.length ? rs.some(r=>x.r.includes(r)) : /Creature/.test(x.t||"") === cria)))
      .map(x=>({...x, d: x.p - 4*Math.abs((x.cmc||0)-(c.cmc||0))})).sort((a,b)=>b.d-a.d).slice(0,n);
  },
  FORMATOS: {moxfield:"Moxfield", archidekt:"Archidekt", arena:"Arena / MTGO", texto:"Texto por categorías"},
  exportar(fmt, cmdNs, items){ // items: [{n, q, g}] sin comandantes
    const C = cmdNs, I = items;
    if (fmt === "archidekt") return [...C.map(n=>`1x ${n} [Commander{top}]`), ...I.map(x=>`${x.q}x ${x.n} [${x.g}]`)].join("\n");
    if (fmt === "arena") return ["Commander", ...C.map(n=>`1 ${n}`), "", "Deck", ...I.map(x=>`${x.q} ${x.n}`)].join("\n");
    if (fmt === "texto") {
      const L = [`// Comandante${C.length>1?"s":""}`, ...C.map(n=>`1 ${n}`)], gs = [...new Set(I.map(x=>x.g))];
      for (const g of gs) { const xs = I.filter(x=>x.g===g); L.push("", `// ${g} (${xs.reduce((a,x)=>a+x.q,0)})`, ...xs.map(x=>`${x.q} ${x.n}`)); }
      return L.join("\n");
    }
    return [...C.map(n=>`1 ${n}`), ...I.map(x=>`${x.q} ${x.n}`)].join("\n");
  },
  GRUPOS: [["Ramp",c=>c.r.includes("ramp")],["Robo",c=>c.r.includes("robo")],["Remoción",c=>c.r.includes("remocion")],["Wipes",c=>c.r.includes("wipe")],["Criaturas",c=>/creature/i.test(c.t||"")],["Otros",()=>true]],
  grupoDe(c){ if ((c.r||[]).includes("tierra") || c.basica) return "Tierras"; return AL.GRUPOS.find(([,f])=>f({r:[], ...c}))[0]; },
  itemsDe(res){
    return [...res.deck.map(c=>({n:c.n, q:1, g:AL.grupoDe(c)})).sort((a,b)=>AL.GRUPOS.findIndex(x=>x[0]===a.g)-AL.GRUPOS.findIndex(x=>x[0]===b.g)),
            ...res.tierras.map(c=>({n:c.n, q:1, g:"Tierras"})), ...res.basicas.map(b=>({n:b.n, q:b.q, g:"Tierras"}))];
  },
  texto(cmd, res){
    const L = (cmd.ns || [cmd.n]).map(n=>"1 "+n);
    for (const c of [...res.deck, ...res.tierras]) L.push("1 "+c.n);
    for (const b of res.basicas) L.push(b.q+" "+b.n);
    return L.join("\n");
  },
  tieneEspeciales(data, cmd){
    for (const [k, c] of AL.candidatos(data, cmd.ci)) {
      if (c.q <= 0 || !c.leg) continue;
      if (c.gc || AL.restringida(c, 2) || data._c2.has(k)) return true;
    }
    return false;
  },
  // Ranking completo: puntaje, bracket máximo, básicas faltantes y combos por comandante.
  rankingBase(data, modo){
    const R = modo === "propio" ? AL.rankingPropio(data) : AL.ranking(data);
    for (const r of R) { r.nc = AL.contarCombos(data, r.cmd); r.fb = null; r.bmax = null; }
    return R;
  },
  // Etiquetas que exigen armar el deck: básicas faltantes y bracket máximo.
  enriquecer(data, r, o){
    const res = AL.construir(data, r.cmd, o);
    r.fb = res.basicas.filter(b=>b.tengo<b.q).map(b=>({n:b.n, falta:b.q-b.tengo, q:b.q, tengo:b.tengo}));
    // Sin cartas que suban el bracket en sus colores, el máximo es 2 sin armar otro deck.
    r.bmax = !AL.tieneEspeciales(data, r.cmd) ? {b:2, motivos:[], nombres:[]}
      : AL.bracketDeck(o.bracket >= 4 ? res : AL.construir(data, r.cmd, {...o, bracket:4}));
    return r;
  },
  rankingCompleto(data, modo, optsDe){
    const R = AL.rankingBase(data, modo);
    for (const r of R) AL.enriquecer(data, r, optsDe(r.cmd));
    return R;
  }
};
globalThis.AL = AL;
if (typeof module !== "undefined" && module.exports) module.exports = AL;
}
