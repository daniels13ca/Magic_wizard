#!/usr/bin/env python3
"""
Pipeline de Commander: colección de Moxfield + Scryfall + EDHREC -> datos_mtg.json

Uso básico:
    python mtg_pipeline.py --coleccion Coleccion.csv

Opciones útiles:
    --excluir deck1.txt deck2.txt   Listas (texto plano de Moxfield) de decks que no quieres desarmar
    --salida datos_mtg.json         Archivo de salida (lo arrastras al artifact)
    --max-comandantes 80            Límite de comandantes a consultar en EDHREC
    --sin-red                       No descarga nada, usa solo la caché
    --scryfall-archivo X.json       Usa un oracle-cards.json que ya tengas descargado

Solo usa la librería estándar de Python 3.9+.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

UA = "mtg-commander-pipeline/1.0 (uso personal)"
SCRYFALL_BULK = "https://api.scryfall.com/bulk-data/oracle-cards"
EDHREC_URL = "https://json.edhrec.com/pages/commanders/{slug}.json"
LAYOUTS_IGNORADOS = {"token", "double_faced_token", "emblem", "art_series",
                     "vanguard", "scheme", "planar", "augment", "host"}
BASICAS = {"plains", "island", "swamp", "mountain", "forest", "wastes",
           "snow-covered plains", "snow-covered island", "snow-covered swamp",
           "snow-covered mountain", "snow-covered forest"}
ORDEN_COLORES = "WUBRG"


# ---------------------------------------------------------------- utilidades
def log(msg):
    print(msg, flush=True)


def http_json(url, reintentos=3):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for intento in range(reintentos):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):  # EDHREC responde 403 cuando la página no existe
                return None
            if e.code == 429:
                time.sleep(5 * (intento + 1))
                continue
            if intento == reintentos - 1:
                raise
        except urllib.error.URLError:
            if intento == reintentos - 1:
                raise
        time.sleep(2 * (intento + 1))
    return None


def descargar(url, destino):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(destino + ".tmp", "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        leido = 0
        while True:
            bloque = r.read(1 << 20)
            if not bloque:
                break
            f.write(bloque)
            leido += len(bloque)
            if total:
                print(f"\r  {leido / total:5.0%} de {total / 1e6:.0f} MB", end="", flush=True)
    print()
    os.replace(destino + ".tmp", destino)


def clave(nombre):
    """Clave de búsqueda: minúsculas, sin tildes, solo la cara frontal."""
    nombre = nombre.split(" // ")[0]
    nombre = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", nombre.strip().lower())


def slug_edhrec(nombre):
    s = unicodedata.normalize("NFKD", nombre.split(" // ")[0]).encode("ascii", "ignore").decode()
    s = s.lower().replace("'", "").replace("’", "").replace(".", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def ci_str(colores):
    return "".join(c for c in ORDEN_COLORES if c in (colores or []))


# ---------------------------------------------------------------- Scryfall
def _buscar_uri(obj):
    """Busca la URL de descarga en la respuesta, venga como venga."""
    if isinstance(obj, dict):
        # cualquier campo *download_uri*, prefiriendo JSON y luego JSONL
        claves = sorted((k for k in obj if "download_ur" in k and isinstance(obj[k], str)),
                        key=lambda k: (k != "download_uri", "jsonl" in k))
        if claves:
            return obj[claves[0]]
        for k in ("data", "bulk_data", "files"):
            if isinstance(obj.get(k), list):
                return _buscar_uri(obj[k])
    if isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict) and item.get("type") in ("oracle_cards", "oracle-cards"):
                return _buscar_uri(item)
    return None


def url_bulk_scryfall():
    respuestas = []
    for url in (SCRYFALL_BULK, "https://api.scryfall.com/bulk-data"):
        try:
            meta = http_json(url)
        except Exception as e:  # noqa: BLE001
            respuestas.append(f"{url} -> error {e}")
            continue
        uri = _buscar_uri(meta)
        if uri:
            return uri
        respuestas.append(f"{url} -> {json.dumps(meta)[:500] if meta is not None else '404'}")
    sys.exit(
        "No se encontró la URL de descarga de Scryfall. Respuestas recibidas:\n  "
        + "\n  ".join(respuestas)
        + "\nAlternativa: descarga 'Oracle Cards' en https://scryfall.com/docs/api/bulk-data "
        "y corre el script con --scryfall-archivo RUTA_DEL_ARCHIVO.json"
    )


def cargar_scryfall(cache_dir, archivo=None, sin_red=False):
    if archivo:
        ruta = archivo
    else:
        ruta = os.path.join(cache_dir, "oracle-cards.json")
        viejo = not os.path.exists(ruta) or (time.time() - os.path.getmtime(ruta)) > 7 * 86400
        if viejo and not sin_red:
            log("Descargando datos de Scryfall (oracle-cards, una vez por semana)...")
            descargar(url_bulk_scryfall(), ruta)
        elif not os.path.exists(ruta):
            sys.exit("No hay oracle-cards.json en caché y se pidió --sin-red.")
    log(f"Leyendo {ruta}...")
    with open(ruta, "rb") as f:
        crudo = f.read()
    if crudo[:2] == b"\x1f\x8b":  # viene comprimido
        import gzip
        crudo = gzip.decompress(crudo)
    texto = crudo.decode("utf-8")
    try:
        cartas = json.loads(texto)
    except json.JSONDecodeError:  # JSONL: una carta por línea
        cartas = [json.loads(l) for l in texto.splitlines() if l.strip()]
    if isinstance(cartas, dict):
        cartas = cartas.get("data") or []
    indice = {}
    for c in cartas:
        if c.get("layout") in LAYOUTS_IGNORADOS:
            continue
        for k in {clave(c["name"]), c["name"].lower()}:
            # preferir la versión que sí es legal en Commander
            if k not in indice or (indice[k].get("legalities", {}).get("commander") != "legal"
                                   and c.get("legalities", {}).get("commander") == "legal"):
                indice[k] = c
    log(f"  {len(indice):,} nombres indexados")
    return indice


def texto_oracle(c):
    if c.get("card_faces"):
        return "\n".join(f.get("oracle_text", "") for f in c["card_faces"])
    return c.get("oracle_text", "")


def tipo_frontal(c):
    if c.get("card_faces"):
        return c["card_faces"][0].get("type_line", c.get("type_line", ""))
    return c.get("type_line", "")


# ---------------------------------------------------------------- roles
R_RAMP = [
    r"\badd \{", r"add (one|two|three) mana", r"adds? .{0,20}mana of any",
    r"search your library for (a|up to \w+) (basic )?(land|forest|plains|island|swamp|mountain)",
    r"put (a|up to \w+) (basic )?land cards? .{0,40}onto the battlefield",
    r"create (a|an|one|two|three|x) .{0,20}treasure",
    r"you may play an additional land",
]
R_DRAW = [
    r"\bdraws? (a|an|one|two|three|four|five|x|that many|cards equal) ?(additional )?cards?",
    r"\bdraw (a|two|three|four|x) cards?", r"\binvestigate\b",
    r"look at the top .{0,40}put .{0,30}into your hand",
    r"exile the top .{0,40}you may (play|cast)",
]
R_REMOVAL = [
    r"destroy target", r"exile target (creature|permanent|artifact|enchantment|nonland|planeswalker|attacking|tapped)",
    r"deals? (\d+|x|that much) damage to (any target|target creature|target planeswalker|target attacking)",
    r"return target (creature|nonland permanent|permanent) .{0,30}to its owner'?s hand",
    r"counter target (spell|creature|noncreature|activated|ability)",
    r"\bfights? (target|another|up to)", r"target creature (an opponent controls )?gets -\d",
    r"(each opponent|target player|target opponent) sacrifices",
    r"put target .{0,30}on (the )?(top|bottom) of (its owner'?s|their) library",
]
R_WIPE = [
    r"destroy all", r"exile all (creatures|nonland|permanents|artifacts|enchantments)",
    r"deals? (\d+|x) damage to each (creature|other creature|opponent and each creature)",
    r"all (other )?creatures get -", r"each player sacrifices", r"return all (nonland|creatures)",
]
R_PROTEC = [
    r"(hexproof|indestructible|protection from|shroud)\b.{0,40}(until end of turn|you control|equipped|enchanted)",
    r"gains? (hexproof|indestructible|shroud)",
]
_C = {k: [re.compile(p) for p in v] for k, v in
      {"ramp": R_RAMP, "robo": R_DRAW, "remocion": R_REMOVAL, "wipe": R_WIPE, "proteccion": R_PROTEC}.items()}


# ---------------------------------------------------------------- Scryfall Tagger
# Etiquetas curadas por la comunidad en tagger.scryfall.com. Se prueban varios nombres por rol
# y se unen los resultados; si un nombre no existe, Scryfall responde 404 y se ignora.
TAGGER = {
    "ramp": ["ramp"],
    "robo": ["draw", "card-draw"],
    "remocion": ["removal", "spot-removal"],
    "wipe": ["sweeper", "board-wipe", "boardwipe", "mass-removal"],
}
TAGS = {}           # rol -> set(claves) cuando la descarga funcionó
DIAS_CARTA_NUEVA = 120


def bajar_tag(tag, cache_dir, sin_red):
    ruta = os.path.join(cache_dir, "tagger", tag + ".json")
    if os.path.exists(ruta) and (sin_red or time.time() - os.path.getmtime(ruta) < 7 * 86400):
        with open(ruta, encoding="utf-8") as f:
            return set(json.load(f))
    if sin_red:
        return None
    url = "https://api.scryfall.com/cards/search?" + urllib.parse.urlencode(
        {"q": f"otag:{tag} game:paper", "unique": "cards"})
    nombres = set()
    while url:
        data = http_json(url)
        time.sleep(0.12)  # Scryfall pide máximo 10 consultas por segundo
        if not data or data.get("object") == "error":
            break
        nombres.update(clave(c["name"]) for c in data.get("data", []))
        url = data.get("next_page") if data.get("has_more") else None
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(sorted(nombres), f)
    return nombres


def cargar_tagger(cache_dir, sin_red):
    log("Leyendo roles de Scryfall Tagger...")
    for rol, tags in TAGGER.items():
        total = set()
        for tag in tags:
            try:
                r = bajar_tag(tag, cache_dir, sin_red)
            except Exception as e:  # noqa: BLE001
                log(f"  aviso: no se pudo bajar otag:{tag} ({e})")
                r = None
            if r:
                total |= r
        if total:
            TAGS[rol] = total
        log(f"  {rol:<9} {len(total):>6,} cartas" + ("" if total else "  (sin datos, se usa detección por texto)"))


def es_nueva(c):
    try:
        f = datetime.strptime(c.get("released_at", ""), "%Y-%m-%d")
    except ValueError:
        return False
    return (datetime.now() - f).days <= DIAS_CARTA_NUEVA


def roles_texto(c):
    txt = texto_oracle(c).lower()
    # quitar el recordatorio entre paréntesis para no confundir
    txt = re.sub(r"\([^)]*\)", "", txt)
    return [rol for rol, pats in _C.items() if any(p.search(txt) for p in pats)]


def roles(c):
    """Devuelve (roles, fuente). Tagger manda; el texto cubre cartas recién salidas y roles sin datos."""
    tl = c.get("type_line", "").lower()
    if "land" in tipo_frontal(c).lower():
        return ["tierra"], "tipo"
    por_texto = roles_texto(c)
    k = clave(c["name"])
    if not TAGS or (es_nueva(c) and not any(k in s for s in TAGS.values())):
        r, fuente = por_texto, "texto"
    else:
        r = [rol for rol in TAGGER if (k in TAGS[rol] if rol in TAGS else rol in por_texto)]
        r += [x for x in por_texto if x not in TAGGER]  # protección sigue por texto
        fuente = "tagger"
    if "wipe" in r and "remocion" in r:
        r.remove("remocion")
    # criaturas con "add {" que son ramp real (dorks) sí cuentan; auras/equipos raros no importan
    if "ramp" in r and "creature" in tl and c.get("cmc", 9) > 4 and fuente == "texto":
        r.remove("ramp")
    return r, fuente


def pareja(c):
    """Tipo de emparejamiento de comandantes: Partner, Background, Friends forever, Doctor."""
    kws = [k.lower() for k in c.get("keywords", [])]
    txt = re.sub(r"\([^)]*\)", "", texto_oracle(c))
    tf = tipo_frontal(c)
    if "Background" in tf and "Enchantment" in tf:
        return "background"
    if "choose a background" in kws or re.search(r"choose a background", txt, re.I):
        return "bg"
    if "friends forever" in kws:
        return "friends"
    if "doctor's companion" in kws or "Doctor's companion" in txt:
        return "companion"
    if "Time Lord Doctor" in tf:
        return "doctor"
    m = re.search(r"Partner with ([^\n(]+)", txt)
    if m:
        return "with:" + clave(m.group(1).strip())
    m = re.search(r"Partner\s*[—-]\s*([^\n(]+)", txt)
    if m:
        return "grp:" + m.group(1).strip().lower()
    if "partner" in kws:
        return "partner"
    return None


def resumen_carta(c, qty=0):
    tl = c.get("type_line", "")
    sub = []
    if "—" in tipo_frontal(c):
        sub = [s for s in tipo_frontal(c).split("—", 1)[1].split() if s]
    precio = (c.get("prices") or {}).get("usd") or (c.get("prices") or {}).get("usd_foil")
    rs, fuente = roles(c)
    return {
        "n": c["name"],
        "q": qty,
        "ci": ci_str(c.get("color_identity")),
        "t": tl,
        "sub": sub,
        "cmc": c.get("cmc", 0),
        "mc": c.get("mana_cost") or (c.get("card_faces") or [{}])[0].get("mana_cost", ""),
        "txt": texto_oracle(c)[:700],
        "kw": c.get("keywords", []),
        "r": rs,
        "rf": fuente,
        "pw": pareja(c),
        "gc": bool(c.get("game_changer")),
        "leg": (c.get("legalities") or {}).get("commander") == "legal",
        "pm": c.get("produced_mana", []),
        "usd": float(precio) if precio else None,
        "basica": clave(c["name"]) in BASICAS,
    }


def puede_ser_comandante(c):
    tf = tipo_frontal(c)
    if (c.get("legalities") or {}).get("commander") != "legal":
        return False
    if "Legendary" in tf and "Creature" in tf:
        return True
    return "can be your commander" in texto_oracle(c).lower()


# ---------------------------------------------------------------- colección
def es_token_moxfield(edicion):
    # tokens y art series de Moxfield: tblc, thob, tmsh, amsh, fmsc...
    return bool(re.fullmatch(r"[taf][a-z0-9]{3}", edicion or ""))


def leer_coleccion(ruta):
    filas = {}
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            nombre = (row.get("Name") or "").strip()
            if not nombre or es_token_moxfield(row.get("Edition", "").strip().lower()):
                continue
            if (row.get("Proxy") or "").strip().lower() == "true":
                pass  # los proxies cuentan, ajusta aquí si no los quieres
            try:
                n = int(row.get("Count") or 1)
            except ValueError:
                n = 1
            filas[nombre] = filas.get(nombre, 0) + n
    return filas


def leer_decklist(ruta):
    """Texto plano de Moxfield: '1 Sol Ring (BLC) 129'. Ignora encabezados."""
    usados = {}
    with open(ruta, encoding="utf-8-sig") as f:
        for linea in f:
            linea = linea.strip()
            m = re.match(r"^(\d+)x?\s+(.+?)(\s+\([A-Za-z0-9]+\).*)?(\s+\*F\*)?$", linea)
            if not m:
                continue
            usados[m.group(2).strip()] = usados.get(m.group(2).strip(), 0) + int(m.group(1))
    return usados


# ---------------------------------------------------------------- EDHREC
def edhrec_comandante(nombre, cache_dir, sin_red):
    slug = slug_edhrec(nombre)
    ruta = os.path.join(cache_dir, "edhrec", slug + ".json")
    if os.path.exists(ruta) and (sin_red or time.time() - os.path.getmtime(ruta) < 14 * 86400):
        with open(ruta, encoding="utf-8") as f:
            data = json.load(f)
    elif sin_red:
        return None
    else:
        data = http_json(EDHREC_URL.format(slug=slug))
        if data and data.get("redirect"):
            nuevo = data["redirect"].rstrip("/").split("/")[-1]
            data = http_json(EDHREC_URL.format(slug=nuevo))
        time.sleep(0.6)  # ser amable con EDHREC
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f)
    if not data:
        return None
    jd = (data.get("container") or {}).get("json_dict") or data
    listas = jd.get("cardlists") or []
    recs = {}
    for lista in listas:
        cat = lista.get("header", "")
        for cv in lista.get("cardviews", []):
            n = cv.get("name")
            if not n:
                continue
            pot = cv.get("potential_decks") or 0
            num = cv.get("num_decks") or cv.get("inclusion") or 0
            inc = (num / pot) if pot else 0
            if n not in recs or inc > recs[n]["inc"]:
                recs[n] = {"n": n, "syn": round(cv.get("synergy") or 0, 3),
                           "inc": round(min(inc, 1), 3), "cat": cat}
    num_decks = (data.get("num_decks_avg") or (jd.get("card") or {}).get("num_decks")
                 or data.get("num_decks") or 0)
    return {"slug": slug, "decks": num_decks, "recs": list(recs.values())}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Colección Moxfield + Scryfall + EDHREC para el constructor de Commander")
    ap.add_argument("--coleccion", required=True)
    ap.add_argument("--excluir", nargs="*", default=[], help="Decklists en texto plano cuyas cartas no están disponibles")
    ap.add_argument("--salida", default="datos_mtg.json")
    ap.add_argument("--cache", default="cache_mtg")
    ap.add_argument("--max-comandantes", type=int, default=250)
    ap.add_argument("--sin-red", action="store_true")
    ap.add_argument("--scryfall-archivo")
    ap.add_argument("--sin-tagger", action="store_true", help="Detectar roles solo por texto")
    a = ap.parse_args()

    os.makedirs(a.cache, exist_ok=True)
    indice = cargar_scryfall(a.cache, a.scryfall_archivo, a.sin_red)
    if not a.sin_tagger:
        cargar_tagger(a.cache, a.sin_red)

    log(f"Leyendo colección {a.coleccion}...")
    filas = leer_coleccion(a.coleccion)
    usados = {}
    for ruta in a.excluir:
        for n, q in leer_decklist(ruta).items():
            usados[clave(n)] = usados.get(clave(n), 0) + q
    if a.excluir:
        log(f"  {sum(usados.values())} cartas reservadas en {len(a.excluir)} decks")

    coleccion, no_encontradas = {}, []
    for nombre, qty in filas.items():
        c = indice.get(clave(nombre)) or indice.get(nombre.lower())
        if not c:
            no_encontradas.append(nombre)
            continue
        k = clave(c["name"])
        libre = qty
        if k in usados and k not in BASICAS:
            quitar = min(usados[k], qty)
            usados[k] -= quitar
            libre -= quitar
        if k in coleccion:
            coleccion[k]["q"] += libre
            coleccion[k]["total"] += qty
        else:
            r = resumen_carta(c, libre)
            r["total"] = qty
            coleccion[k] = r
    log(f"  {len(coleccion)} cartas distintas reconocidas, {len(no_encontradas)} sin reconocer")

    candidatos = [k for k, r in coleccion.items()
                  if r["total"] > 0 and puede_ser_comandante(indice.get(k) or indice[r["n"].lower()])]
    log(f"  {len(candidatos)} posibles comandantes en tu colección")
    candidatos = candidatos[: a.max_comandantes]

    comandantes, extra = [], {}
    for i, k in enumerate(candidatos, 1):
        nombre = coleccion[k]["n"]
        print(f"\rEDHREC {i}/{len(candidatos)}: {nombre[:50]:<50}", end="", flush=True)
        try:
            ed = edhrec_comandante(nombre, a.cache, a.sin_red)
        except Exception as e:  # noqa: BLE001
            ed = None
            print(f"\n  aviso: no se pudo leer EDHREC para {nombre}: {e}")
        cmd = {"k": k, "n": nombre, "ci": coleccion[k]["ci"], "edhrec": bool(ed),
               "decks": ed["decks"] if ed else 0, "recs": []}
        if ed:
            for rec in ed["recs"]:
                rk = clave(rec["n"])
                cmd["recs"].append([rk, rec["syn"], rec["inc"], rec["cat"]])
                if rk not in coleccion and rk not in extra and rk in indice:
                    extra[rk] = resumen_carta(indice[rk])
                    extra[rk].pop("txt", None)
        comandantes.append(cmd)
    print()

    # resumen rápido en consola
    def puntaje(cmd):
        return sum(max(s, 0) + i for rk, s, i, _ in cmd["recs"] if coleccion.get(rk, {}).get("q", 0) > 0)
    top = sorted(comandantes, key=puntaje, reverse=True)[:10]
    log("\nComandantes que mejor aprovechan tu colección (vista previa):")
    for c in top:
        tengo = sum(1 for rk, *_ in c["recs"] if coleccion.get(rk, {}).get("q", 0) > 0)
        log(f"  {c['n']:<45} {c['ci'] or 'C':<5} {tengo:>3}/{len(c['recs'])} recomendadas en tu colección")

    salida = {
        "version": 2,
        "roles_fuente": "tagger" if TAGS else "texto",
        "generado": datetime.now().isoformat(timespec="minutes"),
        "fuente": os.path.basename(a.coleccion),
        "coleccion": coleccion,
        "extra": extra,
        "comandantes": comandantes,
        "no_encontradas": no_encontradas,
    }
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
    log(f"\nListo: {a.salida} ({os.path.getsize(a.salida) / 1e6:.1f} MB). Arrástralo al artifact.")
    if no_encontradas:
        log("Sin reconocer: " + ", ".join(no_encontradas[:15]) + (" ..." if len(no_encontradas) > 15 else ""))


if __name__ == "__main__":
    main()
