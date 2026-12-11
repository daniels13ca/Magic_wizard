"""Datos simulados para probar sin red.
Uso (desde la raíz del repo):
  mkdir -p /tmp/prueba && cd /tmp/prueba
  python3 RUTA_REPO/tests/fixtures_simulados.py RUTA_REPO/data/Coleccion.csv
  python3 RUTA_REPO/mtg_pipeline.py --coleccion RUTA_REPO/data/Coleccion.csv --sin-red
"""
# Genera un oracle-cards.json y respuestas EDHREC simuladas con el formato real
import csv, json, hashlib, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from mtg_pipeline import slug_edhrec, es_token_moxfield
REAL = {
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
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
names = sorted({r["Name"] for r in rows if not es_token_moxfield(r["Edition"].lower())})
cards = []
for n in names:
    h = int(hashlib.md5(n.encode()).hexdigest(), 16); rnd = random.Random(h)
    if n in REAL:
        t, mc, cmc, ci, txt, pm = REAL[n]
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
         "oracle_text": txt, "color_identity": list(ci), "keywords": [],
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
