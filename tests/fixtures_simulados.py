"""Datos simulados para probar el script sin red: Scryfall, Tagger, EDHREC y Commander Spellbook.
Genera en la carpeta actual una caché falsa (cache_mtg/) y una colección de prueba (coleccion_prueba.csv).

Uso:
  mkdir -p /tmp/prueba && cd /tmp/prueba
  python3 RUTA_REPO/tests/fixtures_simulados.py            # colección sintética de unas 200 cartas
  python3 RUTA_REPO/tests/fixtures_simulados.py tu.csv     # o a partir de un CSV de Moxfield
  python3 RUTA_REPO/mtg_pipeline.py --coleccion coleccion_prueba.csv --sin-red
"""
# Genera un oracle-cards.json y respuestas EDHREC simuladas con el formato real
import csv, json, hashlib, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mtg_pipeline import slug_edhrec, es_token_moxfield
# Cartas extra que se agregan a la colección de prueba para cubrir parejas de comandantes
EXTRA_COLECCION = ["Tymna the Weaver", "Thrasios, Triton Hero", "Wilson, Refined Grizzly", "Raised by Giants"]
REAL = {
 "Tymna the Weaver": ("Legendary Creature — Human Cleric","{1}{W}{B}",3,"WB","Lifelink. At the beginning of your postcombat main phase, you may pay X life, where X is the number of opponents that were dealt combat damage this turn. If you do, draw X cards. Partner",[],["Lifelink","Partner"]),
 "Thrasios, Triton Hero": ("Legendary Creature — Merfolk Wizard","{G}{U}",2,"GU","{4}: Scry 1, then reveal the top card of your library. If it's a land card, put it onto the battlefield tapped. Otherwise, draw a card. Partner",[],["Partner"]),
 "Wilson, Refined Grizzly": ("Legendary Creature — Bear Warrior","{1}{G}",2,"G","Choose a Background. Reach, trample, ward {2}",[],["Choose a background","Reach","Trample","Ward"]),
 "Raised by Giants": ("Legendary Enchantment — Background","{5}{G}",6,"G","Commander creatures you own have base power and toughness 10/10 and are Giants in addition to their other types.",[],[]),
 "Sol Ring": ("Artifact","{1}",1,"","{T}: Add {C}{C}.",["C"]),
 "Arcane Signet": ("Artifact","{2}",2,"","{T}: Add one mana of any color in your commander's color identity.",[]),
 "Cultivate": ("Sorcery","{2}{G}",3,"G","Search your library for up to two basic land cards, reveal those cards, put one onto the battlefield tapped and the other into your hand, then shuffle.",[]),
 "Farseek": ("Sorcery","{1}{G}",2,"G","Search your library for a Plains, Island, Swamp, or Mountain card and put it onto the battlefield tapped, then shuffle.",[]),
 "Rampant Growth": ("Sorcery","{1}{G}",2,"G","Search your library for a basic land card, put that card onto the battlefield tapped, then shuffle.",[]),
 "Harmonize": ("Sorcery","{2}{G}{G}",4,"G","Draw three cards.",[]),
 "Beast Within": ("Instant","{2}{G}",3,"G","Destroy target permanent. Its controller creates a 3/3 green Beast creature token.",[]),
 "Chaos Warp": ("Instant","{2}{R}",3,"R","The owner of target permanent shuffles it into their library, then reveals the top card of their library.",[]),
 "Blasphemous Act": ("Sorcery","{8}{R}",9,"R","This spell costs {1} less to cast for each creature on the battlefield. Blasphemous Act deals 13 damage to each creature.",[]),
 "Swords to Plowshares": ("Instant","{W}",1,"W","Exile target creature. Its controller gains life equal to its power.",[]),
 "Path to Exile": ("Instant","{W}",1,"W","Exile target creature. Its controller may search their library for a basic land card.",[]),
 "Counterspell": ("Instant","{U}{U}",2,"U","Counter target spell.",[]),
 "Cleansing Nova": ("Sorcery","{3}{W}{W}",5,"W","Choose one — Destroy all creatures. Destroy all artifacts and enchantments.",[]),
 "Llanowar Elves": ("Creature — Elf Druid","{G}",1,"G","{T}: Add {G}.",["G"]),
 "Elvish Mystic": ("Creature — Elf Druid","{G}",1,"G","{T}: Add {G}.",["G"]),
 "Command Tower": ("Land","",0,"","{T}: Add one mana of any color in your commander's color identity.",[]),
 "Rootbound Crag": ("Land","",0,"RG","Rootbound Crag enters tapped unless you control a Mountain or a Forest. {T}: Add {R} or {G}.",["R","G"]),
 "Cinder Glade": ("Land — Mountain Forest","",0,"RG","({T}: Add {R} or {G}.)",["R","G"]),
 "Forest": ("Basic Land — Forest","",0,"G","({T}: Add {G}.)",["G"]),
 "Mountain": ("Basic Land — Mountain","",0,"R","({T}: Add {R}.)",["R"]),
 "Island": ("Basic Land — Island","",0,"U","({T}: Add {U}.)",["U"]),
 "Plains": ("Basic Land — Plains","",0,"W","({T}: Add {W}.)",["W"]),
 "Swamp": ("Basic Land — Swamp","",0,"B","({T}: Add {B}.)",["B"]),
 "Ghalta, Primal Hunger": ("Legendary Creature — Elder Dinosaur","{10}{G}{G}",12,"G","This spell costs {X} less to cast, where X is the total power of creatures you control. Trample",[]),
 "Galactus, Devourer of Worlds": ("Legendary Creature — Cosmic Being","{6}{G}{G}",8,"G","When Galactus enters, destroy all lands your opponents control.",[]),
 "Gilded Lotus": ("Artifact","{5}",5,"","{T}: Add three mana of any one color.",[]),
 "Greater Good": ("Enchantment","{2}{G}{G}",4,"G","Sacrifice a creature: Draw cards equal to the sacrificed creature's power, then discard three cards.",[]),
}
COLUMNAS = ["Count", "Tradelist Count", "Name", "Edition", "Condition", "Language", "Foil", "Tags", "Last Modified",
            "Collector Number", "Alter", "Proxy", "Purchase Price"]
if len(sys.argv) > 1:
    rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
else:  # colección sintética: las cartas reales de REAL más cartas genéricas con comandantes
    base = {c: "" for c in COLUMNAS}
    genericas = [f"Carta Prueba {i}" for i in range(1, 151)] + [f"Heroina Prueba {i}, la Valiente" for i in range(1, 9)]
    rows = [{**base, "Count": "30" if n in ("Forest", "Mountain", "Island", "Plains", "Swamp") else "1", "Name": n, "Edition": "tst"}
            for n in [*[n for n in REAL if n not in EXTRA_COLECCION], *genericas]]
    rows.append({**base, "Count": "2", "Name": "Beast", "Edition": "tblc"})  # token de Moxfield
names = sorted({r["Name"] for r in rows if not es_token_moxfield(r["Edition"].lower())} | set(EXTRA_COLECCION))
# CSV de prueba con las cartas extra
with open("coleccion_prueba.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for n in EXTRA_COLECCION: w.writerow({**rows[0], "Name": n, "Edition": "cmr", "Count": "1"})
cards = []
for n in names:
    h = int(hashlib.md5(n.encode()).hexdigest(), 16); rnd = random.Random(h)
    kws = []
    if n in REAL:
        t, mc, cmc, ci, txt, pm, *resto = REAL[n]
        kws = resto[0] if resto else []
    else:
        ci = "".join(c for c in "WUBRG" if rnd.random() < 0.28) or rnd.choice("WUBRG")
        cmc = rnd.randint(1, 6)
        if ", " in n:
            t = "Legendary Creature — Hero"
        else:
            t = rnd.choice(["Creature — Human Soldier", "Instant", "Sorcery", "Artifact", "Enchantment", "Creature — Elf"])
        mc = "{%d}" % cmc
        txt = rnd.choice(["Draw two cards.", "Destroy target creature.", "Flying", "Create a 1/1 Hero token.",
                          "Whenever you cast a spell, put a +1/+1 counter on target creature.", "Trample"])
        pm = []
    c = {"name": n, "layout": "normal", "type_line": t, "mana_cost": mc, "cmc": cmc,
         "oracle_text": txt, "color_identity": list(ci), "keywords": kws,
         "released_at": "2026-12-01" if n.startswith("A.I.M.") else "2020-01-01",
         "legalities": {"commander": "legal"}, "produced_mana": pm,
         "prices": {"usd": "%.2f" % rnd.uniform(0.1, 6)}, "game_changer": n in ("Gilded Lotus",)}
    if " // " in n:
        a, b = n.split(" // ")
        c["layout"] = "modal_dfc"
        c["card_faces"] = [{"name": a, "type_line": t, "oracle_text": txt, "mana_cost": mc},
                           {"name": b, "type_line": "Sorcery", "oracle_text": "Draw a card.", "mana_cost": "{1}"}]
        c.pop("oracle_text")
    cards.append(c)
# cartas no poseídas que EDHREC recomendaría
for extra in ["Craterhoof Behemoth", "Eldrazi Monument", "Kodama's Reach", "Heroic Intervention"]:
    cards.append({"name": extra, "layout": "normal", "type_line": "Sorcery", "mana_cost": "{3}{G}", "cmc": 4,
                  "oracle_text": "Draw a card.", "color_identity": ["G"], "keywords": [],
                  "legalities": {"commander": "legal"}, "prices": {"usd": "12.50"}})
cards.append({"name": "Beast", "layout": "token", "type_line": "Token Creature — Beast", "color_identity": ["G"]})
os.makedirs("cache_mtg/edhrec", exist_ok=True)
json.dump(cards, open("cache_mtg/oracle-cards.json", "w"))
# Tagger simulado: algunas cartas reales en cada etiqueta, el resto queda sin rol
os.makedirs("cache_mtg/tagger", exist_ok=True)
tags = {"ramp": ["sol ring", "arcane signet", "cultivate", "farseek", "rampant growth", "llanowar elves", "elvish mystic", "gilded lotus"],
        "draw": ["harmonize", "greater good"], "card-draw": [],
        "removal": ["beast within", "chaos warp", "swords to plowshares", "path to exile", "counterspell"],
        "board-wipe": ["blasphemous act", "cleansing nova"]}
for t, ns in tags.items(): json.dump(ns, open(f"cache_mtg/tagger/{t}.json", "w"))
# Commander Spellbook simulado: misma firma que calcula el script (nombres de la colección ordenados)
import hashlib
firma = hashlib.sha1("\n".join(sorted(names)).encode("utf-8")).hexdigest()
def combo(i, cartas, prod, ci, req=()):
    return {"id": f"{i}-{i+1}", "nc": cartas, "c": [c.lower() for c in cartas], "req": list(req), "prod": prod,
            "ci": ci, "bt": "C", "pop": 1000 - i, "mana": ""}
json.dump({"firma": firma, "combos": [
    combo(1, ["Llanowar Elves", "Elvish Mystic"], ["Infinite green mana"], "G"),           # 2 cartas, infinito
    combo(2, ["Sol Ring", "Gilded Lotus", "Greater Good"], ["Infinite colorless mana", "Draw cards"], "G"),
    combo(3, ["Cultivate", "Craterhoof Behemoth"], ["Win the game"], "G"),               # a una carta
    combo(4, ["Swords to Plowshares", "Counterspell"], ["Infinite lifegain"], "WU"),
]}, open("cache_mtg/spellbook.json", "w"))
# EDHREC simulado para 3 comandantes, formato container.json_dict.cardlists
pool = [c["name"] for c in cards if c.get("layout") != "token"]
for cmd in ["Ghalta, Primal Hunger", "Galactus, Devourer of Worlds", "Hulk, Gamma Goliath"]:
    rnd = random.Random(cmd)
    picks = rnd.sample(pool, 120) + ["Craterhoof Behemoth", "Kodama's Reach", "Sol Ring", "Cultivate"]
    lists = [{"header": "High Synergy Cards", "tag": "highsynergycards", "cardviews": []},
             {"header": "Top Cards", "tag": "topcards", "cardviews": []}]
    for i, p in enumerate(picks):
        pot = 4000
        lists[i % 2]["cardviews"].append({"name": p, "sanitized": slug_edhrec(p), "synergy": round(rnd.uniform(-0.1, 0.6), 2),
                                          "num_decks": rnd.randint(100, 3800), "potential_decks": pot})
    json.dump({"container": {"json_dict": {"cardlists": lists, "card": {"name": cmd, "num_decks": 4000}}}, "num_decks_avg": 4000},
              open(f"cache_mtg/edhrec/{slug_edhrec(cmd)}.json", "w"))
print(len(cards), "cartas simuladas")
