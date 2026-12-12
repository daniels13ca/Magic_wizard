"""Pruebas de mtg_pipeline.py. Correr con: python3 -m unittest discover -s tests -v

No usan la red: las llamadas a Scryfall y Commander Spellbook se simulan.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
import mtg_pipeline as m  # noqa: E402


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        m.IDS.clear()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def archivo(self, nombre, texto):
        ruta = os.path.join(self.dir, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)
        return ruta


class Formatos(ConCarpeta):
    CASOS = {
        "moxfield.csv": ("Count,Tradelist Count,Name,Edition,Condition,Language,Foil,Tags,Last Modified,Collector Number,Alter,Proxy,Purchase Price\n"
                         "2,0,Sol Ring,cmr,NM,English,,,,472,False,False,\n1,0,Beast,tblc,NM,English,,,,1,False,False,\n",
                         "Moxfield", {"Sol Ring": 2}),
        "manabox.csv": ("Name,Set code,Set name,Collector number,Foil,Rarity,Quantity,ManaBox ID,Scryfall ID,Purchase price,Misprint,Altered,Condition,Language,Purchase price currency\n"
                        "Sol Ring,CMR,Commander Legends,472,normal,uncommon,3,1,abc,1,false,false,near_mint,en,USD\n",
                        "ManaBox", {"Sol Ring": 3}),
        "archidekt.csv": ("Quantity,Name,Finish,Condition,Date Added,Language,Purchase Price,Tags,Edition Name,Edition Code,Multiverse Id,Scryfall ID,MTGO ID,Collector Number\n"
                          '1,"Kodama of the East Tree",Normal,NM,2026-01-01,English,1,,Set,cmr,1,x,1,1\n',
                          "Archidekt", {"Kodama of the East Tree": 1}),
        "deckbox.csv": ("Count,Tradelist Count,Name,Edition,Edition Code,Card Number,Condition,Language,Foil\n4,0,Harmonize,Planar Chaos,PLC,1,Near Mint,English,\n",
                        "Deckbox", {"Harmonize": 4}),
        "dragon.csv": ("Folder Name,Quantity,Trade Quantity,Card Name,Set Code,Set Name,Card Number,Condition,Printing,Language\nBinder,2,0,Beast Within,C21,C21,1,NM,Normal,English\n",
                       "Dragon Shield", {"Beast Within": 2}),
        "tcg.csv": ("Quantity,Name,Simple Name,Set,Card Number,Set Code,Printing,Condition,Language\n1,Chaos Warp (Showcase),Chaos Warp,Commander,1,CMD,Normal,NM,English\n",
                    "TCGplayer", {"Chaos Warp": 1}),
        "generico.csv": ("Cantidad;Nombre\n4;Forest\n1;Command Tower\n", "CSV genérico", {"Forest": 4, "Command Tower": 1}),
        "lista.txt": ("// comentario\nCommander\n1 Ghalta, Primal Hunger\n\nDeck\n1x Sol Ring (CMR) 472 *F*\n2 Llanowar Elves [Ramp]\nRampant Growth\nSideboard:\n",
                      "texto", {"Ghalta, Primal Hunger": 1, "Sol Ring": 1, "Llanowar Elves": 2, "Rampant Growth": 1}),
    }

    def test_detecta_cada_formato(self):
        for nombre, (texto, formato, esperado) in self.CASOS.items():
            with self.subTest(nombre):
                cartas, f = m.leer_coleccion(self.archivo(nombre, texto))
                self.assertEqual(f, formato)
                self.assertEqual(cartas, esperado)

    def test_identificadores_de_impresion(self):
        m.leer_coleccion(self.archivo("mb.csv",
            "Name,Set code,Collector number,Quantity,Scryfall ID\nAnillo Solar,CMR,472,1,11111111-2222-3333-4444-555555555555\nCultivar,M21,177,1,\n"))
        m.leer_coleccion(self.archivo("l.txt", "1 Armonizar (PLC) 120\n"))
        self.assertEqual(m.IDS["Anillo Solar"], {"id": "11111111-2222-3333-4444-555555555555"})
        self.assertEqual(m.IDS["Cultivar"], {"set": "m21", "collector_number": "177"})
        self.assertEqual(m.IDS["Armonizar"], {"set": "plc", "collector_number": "120"})


class Utilidades(unittest.TestCase):
    def test_limpiar_nombre(self):
        for crudo, limpio in [("Sol Ring (CMR) 472 *F*", "Sol Ring"), ("Llanowar Elves [Ramp]", "Llanowar Elves"),
                              ("Lightning Bolt ^Burn^", "Lightning Bolt"), ("Fire // Ice", "Fire // Ice")]:
            self.assertEqual(m.limpiar_nombre(crudo), limpio)

    def test_slug_edhrec(self):
        for nombre, slug in [("H.E.R.B.I.E., Lovable Robot", "herbie-lovable-robot"), ("U.S.Agent, John Walker", "usagent-john-walker"),
                             ("Don & Raph, Hard Science", "don-raph-hard-science"), ("Óin the Brave", "oin-the-brave"),
                             ("Beorn, Reluctant Host // Till and Tend", "beorn-reluctant-host")]:
            self.assertEqual(m.slug_edhrec(nombre), slug)

    def test_carta_de_arte(self):
        self.assertTrue(m.es_carta_de_arte("Storm, Windrider // Storm, Windrider"))
        self.assertFalse(m.es_carta_de_arte("Fire // Ice"))

    def test_parejas(self):
        c = lambda **k: {"name": "X", "type_line": "Legendary Creature — Human", "keywords": [], "oracle_text": "", **k}
        self.assertEqual(m.pareja(c(keywords=["Partner"], oracle_text="Partner")), "partner")
        self.assertEqual(m.pareja(c(keywords=["Partner with"], oracle_text="Partner with Pir, Imaginative Rascal")), "with:pir, imaginative rascal")
        self.assertEqual(m.pareja(c(keywords=["Choose a background"])), "bg")
        self.assertEqual(m.pareja(c(type_line="Legendary Enchantment — Background")), "background")
        self.assertEqual(m.pareja(c(keywords=["Friends forever"])), "friends")
        self.assertIsNone(m.pareja(c()))


class Roles(unittest.TestCase):
    def tearDown(self):
        m.TAGS.clear()

    def carta(self, nombre, texto, tipo="Sorcery", fecha="2020-01-01"):
        return {"name": nombre, "oracle_text": texto, "type_line": tipo, "cmc": 2, "released_at": fecha}

    def test_por_texto_sin_tagger(self):
        self.assertEqual(m.roles(self.carta("A", "Draw two cards."))[0], ["robo"])
        self.assertEqual(m.roles(self.carta("B", "Destroy all creatures."))[0], ["wipe"])
        self.assertEqual(m.roles(self.carta("C", "", "Land"))[0], ["tierra"])

    def test_tagger_manda(self):
        m.TAGS.update({"ramp": {"a"}, "robo": {"b"}, "remocion": set(), "wipe": {"c"}})
        r, fuente = m.roles(self.carta("A", "Draw two cards."))  # Tagger dice ramp, no robo
        self.assertEqual((r, fuente), (["ramp"], "tagger"))
        self.assertEqual(m.roles(self.carta("C", "Destroy target creature. Destroy all creatures."))[0], ["wipe"])

    def test_carta_nueva_sin_etiquetas_usa_texto(self):
        from datetime import datetime
        m.TAGS.update({"ramp": {"a"}, "robo": {"b"}, "remocion": {"x"}, "wipe": {"c"}})
        hoy = datetime.now().strftime("%Y-%m-%d")
        r, fuente = m.roles(self.carta("Nueva", "Draw three cards.", fecha=hoy))
        self.assertEqual((r, fuente), (["robo"], "texto"))


class Combos(ConCarpeta):
    DB = [("A", ["Carta 0001", "Carta 0002"]), ("B", ["Carta 0010", "Carta 0700"]), ("C", ["Carta 0020", "Carta 0021", "Carta 0800"]),
          ("D", ["Carta 0030", "Carta 0700", "Carta 1200"]), ("F", ["Carta 0050", "No La Tengo"])]

    def servidor(self, url, cuerpo, reintentos=3, texto=False):
        main = [c["card"] for c in cuerpo["main"]]
        if len(main) > 600:
            raise RuntimeError('HTTP 400 Bad Request: {"main":["Ensure this field has no more than 600 elements."]}')
        s, inc, alm = set(main), [], []
        for i, piezas in self.DB:
            falta = [x for x in piezas if x not in s]
            v = {"id": i, "uses": [{"card": {"name": x}} for x in piezas], "produces": [{"feature": {"name": "Infinite mana"}}], "identity": "G"}
            if not falta:
                inc.append(v)
            elif len(falta) == 1:
                alm.append(v)
        return {"next": None, "results": {"included": inc, "almostIncluded": alm}}

    def test_colecciones_grandes_en_bloques(self):
        original = m.http_post_json
        m.http_post_json = self.servidor
        try:
            r = m.combos_coleccion([f"Carta {i:04d}" for i in range(1300)], self.dir, False)
        finally:
            m.http_post_json = original
        self.assertEqual(sorted(c["id"] for c in r), ["A", "B", "C", "D", "F"])
        self.assertTrue(all(c["prod"] == ["Infinite mana"] and c["ci"] == "G" for c in r))
        # la segunda vez sale de la caché, sin red
        self.assertEqual(m.combos_coleccion([f"Carta {i:04d}" for i in range(1300)], self.dir, True), r)

    def test_respaldo_en_texto(self):
        llamadas = []
        def solo_texto(url, cuerpo, reintentos=3, texto=False):
            llamadas.append(texto)
            if not texto:
                raise RuntimeError("HTTP 400 Bad Request: formato")
            return {"next": None, "results": {"included": []}}
        original = m.http_post_json
        m.http_post_json = solo_texto
        try:
            self.assertEqual(m.combos_coleccion(["Sol Ring"], self.dir, False), [])
        finally:
            m.http_post_json = original
        self.assertEqual(llamadas, [False, True])


class OtrosIdiomas(ConCarpeta):
    def test_resolver_por_impresion(self):
        def scryfall(url, cuerpo, reintentos=3, texto=False):
            self.assertTrue(url.endswith("/cards/collection"))
            self.assertLessEqual(len(cuerpo["identifiers"]), 75)
            out = []
            for i in cuerpo["identifiers"]:
                if i.get("id") == "id-1":
                    out.append({"id": "id-1", "name": "Sol Ring", "set": "cmr", "collector_number": "472"})
                if i.get("set") == "m21":
                    out.append({"id": "z", "name": "Cultivate", "set": "m21", "collector_number": "177"})
            return {"data": out}
        original = m.http_post_json
        m.http_post_json = scryfall
        try:
            pend = {"Anillo Solar": {"id": "id-1"}, "Cultivar": {"set": "m21", "collector_number": "177"}, "Nada": {"set": "zzz", "collector_number": "1"}}
            pend.update({f"Relleno {i}": {"set": "zzz", "collector_number": str(i)} for i in range(100)})  # obliga a 2 lotes
            r = m.resolver_por_impresion(pend, self.dir, False)
        finally:
            m.http_post_json = original
        self.assertEqual(r, {"Anillo Solar": "Sol Ring", "Cultivar": "Cultivate"})
        self.assertEqual(m.resolver_por_impresion({"Cultivar": {"set": "m21", "collector_number": "177"}}, self.dir, True), {"Cultivar": "Cultivate"})


class DePuntaAPunta(ConCarpeta):
    """Corre el script completo sin red, con la caché simulada de tests/fixtures_simulados.py."""

    def test_pipeline_completo(self):
        subprocess.run([sys.executable, os.path.join(AQUI, "fixtures_simulados.py")], cwd=self.dir, check=True, capture_output=True)
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "mtg_pipeline.py"), "--coleccion", "coleccion_prueba.csv", "--sin-red"],
                           cwd=self.dir, check=True, capture_output=True, text=True)
        self.assertIn("formato Moxfield", p.stdout)
        with open(os.path.join(self.dir, "datos_mtg.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(d["version"], 3)
        self.assertEqual(d["roles_fuente"], "tagger")
        self.assertEqual(d["no_encontradas"], [])
        self.assertNotIn("beast", d["coleccion"])  # token de Moxfield
        self.assertGreater(len(d["comandantes"]), 5)
        self.assertTrue(any(not c["falta"] for c in d["combos"]))
        self.assertTrue(any(c["falta"] for c in d["combos"]))
        for c in d["coleccion"].values():
            self.assertTrue({"n", "q", "ci", "t", "r", "rf", "pw", "leg"} <= set(c))
        self.assertEqual(d["coleccion"]["tymna the weaver"]["pw"], "partner")


if __name__ == "__main__":
    unittest.main()
