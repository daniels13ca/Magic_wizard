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
            TOKENS.add(clave(c["name"]))
            TOKENS.add(c["name"].lower())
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
# Verificado contra Scryfall en dic 2026: card-draw no existe, spot-removal está dentro de removal,
# y sweeper, board-wipe, boardwipe y mass-removal son la misma etiqueta (943 cartas).
TAGGER = {
    "ramp": ["ramp"],
    "robo": ["draw"],
    "remocion": ["removal"],
    "wipe": ["board-wipe"],
}
TAGS = {}           # rol -> set(claves) cuando la descarga funcionó
TOKENS = set()      # nombres de tokens, emblemas y art series según Scryfall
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
            if r is not None:
                log(f"    otag:{tag:<14} {len(r):>6,} cartas" + ("" if r else "  (la etiqueta no existe o no tiene cartas)"))
        if total:
            TAGS[rol] = total
        log(f"  {rol:<9} {len(total):>6,} cartas en total" + ("" if total else "  (sin datos, se usa detección por texto)"))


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


# Columnas reconocidas, en minúsculas. El primer nombre que aparezca gana.
COLS_CANTIDAD = ["count", "quantity", "qty", "amount", "cantidad", "copies"]
COLS_NOMBRE = ["name", "card name", "card_name", "card", "nombre", "simple name", "product name"]
COLS_ID = ["scryfall id", "scryfall_id", "scryfallid"]
COLS_SET = ["set code", "edition code", "set_code", "setcode", "edition", "set"]
COLS_NUM = ["collector number", "card number", "collector_number", "card_number", "number", "no."]
# Identificadores de impresión por nombre (Scryfall ID o set + número), para resolver nombres en otro idioma
IDS = {}
SECCIONES = {"commander", "commanders", "deck", "main", "mainboard", "sideboard", "maybeboard",
             "companion", "considering", "tokens", "lands", "creatures", "spells"}


def formato_csv(cols):
    c = set(cols)
    if "manabox id" in c:
        return "ManaBox"
    if "folder name" in c and "card name" in c:
        return "Dragon Shield"
    if "simple name" in c or "product name" in c:
        return "TCGplayer"
    if "tradelist count" in c and "edition code" in c:
        return "Deckbox"
    if "tradelist count" in c:
        return "Moxfield"
    if "quantity" in c and ("edition code" in c or "scryfall id" in c):
        return "Archidekt"
    return "CSV genérico"


def limpiar_nombre(n):
    n = re.sub(r"\s*\*[A-Z]+\*\s*$", "", n.strip())          # *F*, *E*
    n = re.sub(r"\s*\[[^\]]*\]\s*$", "", n)                 # [categoría]
    n = re.sub(r"\s*\^[^^]*\^\s*$", "", n)                   # ^etiqueta^
    n = re.sub(r"\s*\([A-Za-z0-9]{2,6}\)(\s+[\w★-]+)?\s*$", "", n)  # (SET) 123
    return n.strip()


def leer_texto(ruta):
    """Listas de texto: '1 Sol Ring', '1x Sol Ring (CMR) 123 *F*', 'Sol Ring', MTGA, Archidekt..."""
    cartas = {}
    with open(ruta, encoding="utf-8-sig") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith(("//", "#")):
                continue
            base = linea.rstrip(":").strip().lower()
            if base in SECCIONES or (linea.endswith(":") and not re.match(r"^\d", linea)):
                continue
            m = re.match(r"^(\d+)\s*[xX]?\s+(.+)$", linea)
            n, nombre = (int(m.group(1)), m.group(2)) if m else (1, linea)
            sn = re.search(r"\(([A-Za-z0-9]{2,6})\)\s+([\w★-]+)", nombre)
            nombre = limpiar_nombre(nombre)
            if sn and nombre and nombre not in IDS:
                IDS[nombre] = {"set": sn.group(1).lower(), "collector_number": sn.group(2)}
            if nombre:
                cartas[nombre] = cartas.get(nombre, 0) + n
    return cartas


def leer_coleccion(ruta):
    """Lee un CSV de cualquier exportador conocido o una lista de texto. Devuelve ({nombre: cantidad}, formato)."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        muestra = f.read(8192)
    primera = muestra.splitlines()[0] if muestra else ""
    try:
        dialecto = csv.Sniffer().sniff(muestra, delimiters=",;\t")
    except csv.Error:
        dialecto = None
    cols = [c.strip().lower() for c in next(csv.reader([primera], dialecto))] if dialecto and primera else []
    # TCGplayer pone la variante en "Name" (Chaos Warp (Showcase)); "Simple Name" trae el nombre limpio
    col_nombre = "simple name" if "simple name" in cols else next((c for c in COLS_NOMBRE if c in cols), None)
    if not col_nombre:
        return leer_texto(ruta), "texto"
    col_cant = next((c for c in COLS_CANTIDAD if c in cols), None)
    col_id = next((c for c in COLS_ID if c in cols), None)
    col_set = next((c for c in COLS_SET if c in cols), None)
    col_num = next((c for c in COLS_NUM if c in cols), None)
    formato = formato_csv(cols)
    filas = {}
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        lector = csv.reader(f, dialecto)
        encabezado = [c.strip().lower() for c in next(lector)]
        for valores in lector:
            row = dict(zip(encabezado, valores))
            nombre = limpiar_nombre(row.get(col_nombre) or "")
            if not nombre:
                continue
            if formato == "Moxfield" and es_token_moxfield((row.get("edition") or "").strip().lower()):
                continue
            try:
                n = int(float(row.get(col_cant) or 1)) if col_cant else 1
            except ValueError:
                n = 1
            if n > 0:
                filas[nombre] = filas.get(nombre, 0) + n
                if nombre not in IDS:
                    sid, cod, num = [(row.get(c) or "").strip() if c else "" for c in (col_id, col_set, col_num)]
                    if re.fullmatch(r"[0-9a-f-]{36}", sid.lower()):
                        IDS[nombre] = {"id": sid.lower()}
                    elif re.fullmatch(r"[A-Za-z0-9]{2,6}", cod) and num:
                        IDS[nombre] = {"set": cod.lower(), "collector_number": num}
    return filas, formato


def _clave_id(ident):
    return ident.get("id") or f'{ident["set"]}/{str(ident["collector_number"]).lower()}'


def resolver_por_impresion(pendientes, cache_dir, sin_red):
    """Nombres que no están en inglés: se buscan en Scryfall por ID o por set y número.
    Usa /cards/collection (75 por consulta). Devuelve {nombre original: nombre en inglés}."""
    ruta = os.path.join(cache_dir, "nombres_por_impresion.json")
    cache = {}
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            cache = json.load(f)
    out, faltan = {}, []
    for n, ident in pendientes.items():
        if _clave_id(ident) in cache:
            out[n] = cache[_clave_id(ident)]
        else:
            faltan.append((n, ident))
    if faltan and not sin_red:
        log(f"Buscando en Scryfall {len(faltan)} cartas por su impresión (nombres en otro idioma)...")
        for i in range(0, len(faltan), 75):
            lote = faltan[i:i + 75]
            try:
                data = http_post_json("https://api.scryfall.com/cards/collection", {"identifiers": [x for _, x in lote]})
            except RuntimeError as e:
                log(f"  aviso: Scryfall no resolvió un lote ({e})")
                continue
            time.sleep(0.12)
            por_id, por_sn = {}, {}
            for c in (data or {}).get("data", []):
                por_id[c.get("id")] = c["name"]
                por_sn[f'{c.get("set", "").lower()}/{str(c.get("collector_number", "")).lower()}'] = c["name"]
            for n, ident in lote:
                en = por_id.get(ident.get("id")) if ident.get("id") else por_sn.get(_clave_id(ident))
                if en:
                    out[n] = cache[_clave_id(ident)] = en
        os.makedirs(cache_dir, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(cache, f)
    return out


def leer_decklist(ruta):
    """Decks que no quieres desarmar, en texto o CSV de cualquier formato reconocido."""
    return leer_coleccion(ruta)[0]


def es_carta_de_arte(nombre):
    partes = nombre.split(" // ")
    return len(partes) == 2 and clave(partes[0]) == clave(partes[1])


# ---------------------------------------------------------------- Commander Spellbook
SPELLBOOK = "https://backend.commanderspellbook.com/find-my-combos"
SPELLBOOK_MAX = 590   # la API acepta hasta 600 cartas en "main"; se deja margen
LISTAS_COMBOS = ["included", "almostIncluded", "almostIncludedByAddingColors"]


def http_post_json(url, cuerpo, reintentos=3, texto=False):
    datos = (cuerpo if texto else json.dumps(cuerpo)).encode("utf-8")
    req = urllib.request.Request(url, data=datos, method="POST", headers={
        "User-Agent": UA, "Accept": "application/json",
        "Content-Type": "text/plain; charset=utf-8" if texto else "application/json"})
    for intento in range(reintentos):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (intento + 1))
                continue
            if intento == reintentos - 1 or e.code < 500:
                detalle = ""
                try:
                    detalle = e.read().decode("utf-8", "replace")[:400]
                except Exception:  # noqa: BLE001
                    pass
                raise RuntimeError(f"HTTP {e.code} {e.reason}: {detalle or 'sin detalle'}") from None
        except urllib.error.URLError:
            if intento == reintentos - 1:
                raise
        time.sleep(2 * (intento + 1))
    return None


def resumir_combo(v):
    usa = [((u.get("card") or {}).get("name")) for u in v.get("uses") or []]
    usa = [n for n in usa if n]
    req = [((t.get("template") or {}).get("name")) for t in v.get("requires") or []]
    prod = [((f.get("feature") or {}).get("name")) for f in v.get("produces") or []]
    return {"id": str(v.get("id", "")), "nc": usa, "c": [clave(n) for n in usa],
            "req": [x for x in req if x], "prod": [x for x in prod if x][:6],
            "ci": ci_str(list(v.get("identity") or "")), "bt": v.get("bracketTag") or "",
            "pop": v.get("popularity") or 0, "mana": v.get("manaNeeded") or ""}


def _combos_bloque(nombres):
    """Una consulta paginada a find-my-combos con hasta SPELLBOOK_MAX cartas."""
    # Dos formas que acepta la API: JSON con "main" y "commanders", o una lista de texto.
    intentos = [("JSON", {"main": [{"card": n, "quantity": 1} for n in nombres], "commanders": []}, False),
                ("texto", "\n".join(f"1 {n}" for n in nombres), True)]
    errores = []
    for forma, cuerpo, es_texto in intentos:
        try:
            data = http_post_json(SPELLBOOK + "?limit=100", cuerpo, texto=es_texto)
            break
        except RuntimeError as e:
            errores.append(f"{forma}: {e}")
    else:
        raise RuntimeError(" | ".join(errores))
    if errores:
        log(f"  la consulta en JSON falló, funcionó como {forma}")
    salida, url = [], SPELLBOOK + "?limit=100"
    while url:
        if data is None:
            data = http_post_json(url, cuerpo, texto=es_texto)
        if not data:
            break
        res = data.get("results") or {}
        for lista in LISTAS_COMBOS:
            salida.extend(resumir_combo(v) for v in res.get(lista) or [])
        url, data = data.get("next"), None
        time.sleep(0.3)
    return salida


def combos_coleccion(nombres, cache_dir, sin_red):
    """Combos de Commander Spellbook completos o a una carta en la colección (endpoint find-my-combos)."""
    import hashlib
    firma = hashlib.sha1("\n".join(sorted(nombres)).encode("utf-8")).hexdigest()
    ruta = os.path.join(cache_dir, "spellbook.json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            cache = json.load(f)
        if cache.get("firma") == firma and (sin_red or time.time() - os.path.getmtime(ruta) < 7 * 86400):
            return cache["combos"]
    if sin_red:
        return None
    # Colecciones de más de 600 cartas van en bloques. Un combo partido entre bloques aparece en
    # "almostIncluded" de cada bloque; como "falta" se recalcula contra la colección completa,
    # queda marcado como completo. Con dos repartos distintos, perder un combo exige que ambos lo partan mal.
    n = -(-len(nombres) // SPELLBOOK_MAX)
    bloques = [nombres[i:i + SPELLBOOK_MAX] for i in range(0, len(nombres), SPELLBOOK_MAX)]
    if n > 1:  # segunda pasada con otro reparto: rescata combos que la primera dejó partidos
        bloques += [nombres[i::n] for i in range(n)]
    log(f"Buscando combos en Commander Spellbook para {len(nombres)} cartas"
        + (f" en {len(bloques)} consultas (la API acepta hasta 600 cartas por consulta)..." if n > 1 else "..."))
    vistos, combos = set(), []
    for bloque in bloques:
        for r in _combos_bloque(bloque):
            if r["id"] not in vistos and r["c"]:
                vistos.add(r["id"])
                combos.append(r)
    os.makedirs(cache_dir, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"firma": firma, "combos": combos}, f)
    return combos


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
    ap.add_argument("--coleccion", required=True, nargs="+",
                    help="Uno o varios archivos: CSV de Moxfield, Archidekt, ManaBox, Deckbox, TCGplayer, Dragon Shield o lista de texto")
    ap.add_argument("--excluir", nargs="*", default=[], help="Decklists en texto plano cuyas cartas no están disponibles")
    ap.add_argument("--salida", default="datos_mtg.json")
    ap.add_argument("--cache", default="cache_mtg")
    ap.add_argument("--max-comandantes", type=int, default=250)
    ap.add_argument("--sin-red", action="store_true")
    ap.add_argument("--scryfall-archivo")
    ap.add_argument("--sin-tagger", action="store_true", help="Detectar roles solo por texto")
    ap.add_argument("--sin-combos", action="store_true", help="No consultar Commander Spellbook")
    a = ap.parse_args()

    os.makedirs(a.cache, exist_ok=True)
    indice = cargar_scryfall(a.cache, a.scryfall_archivo, a.sin_red)
    if not a.sin_tagger:
        cargar_tagger(a.cache, a.sin_red)

    filas = {}
    for ruta in a.coleccion:
        leidas, formato = leer_coleccion(ruta)
        log(f"Leyendo {os.path.basename(ruta)}: formato {formato}, {sum(leidas.values())} cartas")
        for n, q in leidas.items():
            filas[n] = filas.get(n, 0) + q
    usados, usados_nombres = {}, set()
    for ruta in a.excluir:
        for n, q in leer_decklist(ruta).items():
            usados[clave(n)] = usados.get(clave(n), 0) + q
            usados_nombres.add(n)
    if a.excluir:
        log(f"  {sum(usados.values())} cartas reservadas en {len(a.excluir)} decks")

    # nombres en otro idioma: se resuelven por la impresión (Scryfall ID o set + número)
    desconocidos = {n: IDS[n] for n in set(filas) | set(usados_nombres)
                    if n in IDS and not (indice.get(clave(n)) or indice.get(n.lower())) and clave(n) not in TOKENS}
    traducidos = resolver_por_impresion(desconocidos, a.cache, a.sin_red) if desconocidos else {}
    if traducidos:
        log(f"  {len(traducidos)} cartas con nombre en otro idioma resueltas por su impresión")
        for n, en in traducidos.items():
            if clave(n) in usados:
                usados[clave(en)] = usados.get(clave(en), 0) + usados.pop(clave(n))

    coleccion, no_encontradas, tokens = {}, [], 0
    for nombre, qty in filas.items():
        c = indice.get(clave(nombre)) or indice.get(nombre.lower())
        if not c and nombre in traducidos:
            c = indice.get(clave(traducidos[nombre]))
        if es_carta_de_arte(nombre) or (not c and (clave(nombre) in TOKENS or nombre.lower() in TOKENS)):
            tokens += qty
            continue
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
    log(f"  {len(coleccion)} cartas distintas reconocidas, {tokens} tokens o cartas de arte ignorados, {len(no_encontradas)} sin reconocer")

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

    combos = []
    if not a.sin_combos:
        try:
            por_color = sorted((c for c in coleccion.values() if c["total"] > 0), key=lambda c: (len(c["ci"]), c["ci"], c["n"]))
            r = combos_coleccion([c["n"] for c in por_color], a.cache, a.sin_red)
        except Exception as e:  # noqa: BLE001
            r = None
            log(f"  aviso: no se pudo consultar Commander Spellbook ({e})")
        for cb in r or []:
            cb["falta"] = [k for k in cb["c"] if coleccion.get(k, {}).get("total", 0) <= 0]
            if len(cb["falta"]) > 1:
                continue
            for k in cb["falta"]:
                if k not in extra and k in indice:
                    extra[k] = resumen_carta(indice[k])
                    extra[k].pop("txt", None)
            combos.append(cb)
        if r is not None:
            inf = sum(1 for cb in combos if not cb["falta"] and any("nfinite" in x for x in cb["prod"]))
            log(f"  {sum(1 for cb in combos if not cb['falta'])} combos completos en tu colección ({inf} infinitos), "
                f"{sum(1 for cb in combos if cb['falta'])} a una carta")

    salida = {
        "version": 3,
        "roles_fuente": "tagger" if TAGS else "texto",
        "generado": datetime.now().isoformat(timespec="minutes"),
        "fuente": ", ".join(os.path.basename(r) for r in a.coleccion),
        "coleccion": coleccion,
        "extra": extra,
        "comandantes": comandantes,
        "combos": combos,
        "no_encontradas": no_encontradas,
    }
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
    log(f"\nListo: {a.salida} ({os.path.getsize(a.salida) / 1e6:.1f} MB). Arrástralo al artifact.")
    if no_encontradas:
        log("Sin reconocer: " + ", ".join(no_encontradas[:15]) + (" ..." if len(no_encontradas) > 15 else ""))


if __name__ == "__main__":
    main()
