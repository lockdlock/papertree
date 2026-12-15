# -*- coding: utf-8 -*-
"""Prüfungen für den gemeinsamen Baum und seine Rechte. Ohne Paperless."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import rechte  # noqa: E402
from app.tree import Baum, Knoten  # noqa: E402

ADMIN = {"id": 1, "admin": True, "gruppen": []}
QS = {"id": 2, "admin": False, "gruppen": [10]}       # Gruppe Qualität
EINKAUF = {"id": 3, "admin": False, "gruppen": [20]}  # Gruppe Einkauf


def baum(*knoten):
    return Baum(list(knoten))


def lesen(art, kennung, stufe="lesen"):
    return {"art": art, "id": kennung, "stufe": stufe}


class Pruefen(unittest.TestCase):
    def test_none_bleibt_erben(self):
        self.assertIsNone(rechte.pruefen(None))

    def test_bereinigt_und_nimmt_die_hoechste_stufe(self):
        ergebnis = rechte.pruefen([
            lesen("gruppe", 10),
            lesen("gruppe", 10, "verwalten"),
            {"art": "fremd", "id": 1, "stufe": "lesen"},
            {"art": "gruppe", "id": "x", "stufe": "lesen"},
            {"art": "benutzer", "id": 5, "stufe": "allmacht"},
        ])
        self.assertEqual(ergebnis, [lesen("gruppe", 10, "verwalten")])

    def test_keine_liste(self):
        with self.assertRaises(ValueError):
            rechte.pruefen("alle")


class Vererbung(unittest.TestCase):
    def setUp(self):
        # 1 Qualität (nur Gruppe 10 liest)
        #   2 Kalibrierung (erbt)
        #   3 Einkaufsbelege (Gruppe 20 bearbeitet)
        # 4 Allgemein (keine Rechte: jeder liest)
        self.b = baum(
            Knoten(id=1, name="Qualität", rechte=[lesen("gruppe", 10)]),
            Knoten(id=2, name="Kalibrierung", eltern_id=1),
            Knoten(id=3, name="Einkaufsbelege", eltern_id=1,
                   rechte=[lesen("gruppe", 20, "bearbeiten")]),
            Knoten(id=4, name="Allgemein"),
        )

    def test_vorgabe_ist_lesen_fuer_alle(self):
        self.assertEqual(rechte.Zugriff(self.b, EINKAUF).stufe(4), rechte.LESEN)

    def test_kind_erbt_vom_elternordner(self):
        self.assertEqual(rechte.Zugriff(self.b, QS).stufe(2), rechte.LESEN)
        self.assertEqual(rechte.Zugriff(self.b, EINKAUF).stufe(2), rechte.KEINE)

    def test_eigene_rechte_ersetzen_die_geerbten(self):
        self.assertEqual(rechte.Zugriff(self.b, QS).stufe(3), rechte.KEINE)
        self.assertEqual(rechte.Zugriff(self.b, EINKAUF).stufe(3), rechte.BEARBEITEN)

    def test_admin_darf_alles(self):
        zugriff = rechte.Zugriff(self.b, ADMIN)
        self.assertEqual(zugriff.stufe(3), rechte.VERWALTEN)
        self.assertTrue(zugriff.darf_anlegen(None))

    def test_quelle(self):
        zugriff = rechte.Zugriff(self.b, QS)
        self.assertEqual(zugriff.quelle(2).id, 1)
        self.assertIsNone(zugriff.quelle(4))


class Sichtbarkeit(unittest.TestCase):
    def setUp(self):
        self.b = baum(
            Knoten(id=1, name="Qualität", rechte=[lesen("gruppe", 10)]),
            Knoten(id=2, name="Kalibrierung", eltern_id=1),
            Knoten(id=3, name="Einkaufsbelege", eltern_id=1,
                   rechte=[lesen("gruppe", 20)]),
            Knoten(id=5, name="Lieferanten", eltern_id=3),
        )

    def test_ohne_leserecht_unsichtbar(self):
        sicht = rechte.Zugriff(self.b, {"id": 9, "gruppen": []}).sicht()
        self.assertEqual(sicht, {})

    def test_freigegebener_unterordner_macht_den_weg_sichtbar(self):
        sicht = rechte.Zugriff(self.b, EINKAUF).sicht()
        self.assertEqual(sicht, {1: "durchgang", 3: "voll", 5: "voll"})

    def test_vorfahren_verborgen(self):
        zugriff = rechte.Zugriff(self.b, EINKAUF)
        self.assertFalse(zugriff.vorfahren_sichtbar(3))
        self.assertTrue(zugriff.vorfahren_sichtbar(1))
        zugriff_qs = rechte.Zugriff(self.b, QS)
        self.assertTrue(zugriff_qs.vorfahren_sichtbar(2))


class Handlungen(unittest.TestCase):
    def setUp(self):
        self.b = baum(
            Knoten(id=1, name="Qualität", rechte=[lesen("gruppe", 10, "verwalten")]),
            Knoten(id=2, name="Kalibrierung", eltern_id=1),
            Knoten(id=3, name="Gesperrt", eltern_id=1, rechte=[lesen("gruppe", 10)]),
            Knoten(id=4, name="Archiv", rechte=[lesen("gruppe", 10, "bearbeiten")]),
        )
        self.qs = rechte.Zugriff(self.b, QS)

    def test_bearbeiten_und_anlegen(self):
        self.assertTrue(self.qs.darf_aendern(2))
        self.assertTrue(self.qs.darf_anlegen(4))
        self.assertFalse(self.qs.darf_aendern(3))
        self.assertFalse(self.qs.darf_anlegen(None))

    def test_loeschen_braucht_den_ganzen_teilbaum(self):
        self.assertTrue(self.qs.darf_loeschen(2))
        self.assertFalse(self.qs.darf_loeschen(1))  # 3 ist nur lesbar

    def test_verschieben_braucht_verwalten_und_ziel(self):
        self.assertTrue(self.qs.darf_verschieben(2, 4))
        self.assertFalse(self.qs.darf_verschieben(2, None))
        self.assertFalse(self.qs.darf_verschieben(4, 1))


class Schnittstelle(unittest.TestCase):
    """Der gemeinsame Baum über die HTTP-Schnittstelle, Paperless vorgetäuscht."""

    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.TemporaryDirectory()
        from app.config import einstellungen
        einstellungen.DATENBANK = os.path.join(cls.ordner.name, "t.sqlite3")
        from fastapi.testclient import TestClient
        from app import main

        personen = {"admin": ADMIN, "qs": QS, "einkauf": EINKAUF}

        async def vorgetaeuscht(anfrage):
            return personen[anfrage.headers.get("x-wer", "admin")]

        cls._echt = main._benutzer
        main._benutzer = vorgetaeuscht
        cls.main = main
        cls.c = TestClient(main.app).__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.c.__exit__(None, None, None)
        cls.main._benutzer = cls._echt
        cls.ordner.cleanup()

    def als(self, wer):
        return {"x-wer": wer, "cookie": "s=1"}

    def ids(self, wer):
        antwort = self.c.get("/api/baum", headers=self.als(wer)).json()
        return {e["id"]: e for e in antwort["ordner"] if e["geteilt"]}

    def test_ablauf(self):
        c = self.c
        # Nur ein Admin legt oben im gemeinsamen Baum an.
        r = c.post("/api/baum", json={"name": "X", "geteilt": True}, headers=self.als("qs"))
        self.assertEqual(r.status_code, 403)
        qualitaet = c.post(
            "/api/baum",
            json={"name": "Qualität", "geteilt": True,
                  "rechte": [lesen("gruppe", 10, "bearbeiten")]},
            headers=self.als("admin"),
        ).json()["id"]
        kal = c.post("/api/baum", json={"name": "Kalibrierung", "eltern_id": qualitaet},
                     headers=self.als("qs")).json()["id"]
        einkauf = c.post(
            "/api/baum",
            json={"name": "Einkauf", "eltern_id": qualitaet,
                  "rechte": [lesen("gruppe", 20)]},
            headers=self.als("admin"),
        ).json()["id"]

        # Einkauf sieht nur seinen Ordner und den Weg dorthin.
        sicht = self.ids("einkauf")
        self.assertTrue(sicht[qualitaet]["durchgang"])
        self.assertNotIn("filter", sicht[qualitaet])
        self.assertNotIn(kal, sicht)
        self.assertEqual(sicht[einkauf]["stufe"], "lesen")
        # Der Durchgang zeigt keine Dokumente.
        r = c.get(f"/api/baum/{qualitaet}/anzahl", headers=self.als("einkauf"))
        self.assertEqual(r.status_code, 404)

        # Rechte ändern darf nur, wer verwalten darf.
        r = c.patch(f"/api/baum/{kal}", json={"rechte": []}, headers=self.als("qs"))
        self.assertEqual(r.status_code, 403)
        r = c.patch(f"/api/baum/{kal}", json={"name": "Kalibrierung 2"}, headers=self.als("qs"))
        self.assertEqual(r.status_code, 200)
        # Lesen reicht nicht zum Ändern.
        r = c.patch(f"/api/baum/{einkauf}", json={"name": "Y"}, headers=self.als("einkauf"))
        self.assertEqual(r.status_code, 403)
        # Löschen braucht verwalten.
        r = c.delete(f"/api/baum/{kal}", headers=self.als("qs"))
        self.assertEqual(r.status_code, 403)

        # Der eigene Baum bleibt eigen und mischt sich nicht ein.
        eigen = c.post("/api/baum", json={"name": "Mein Ordner"}, headers=self.als("qs")).json()["id"]
        r = c.patch(f"/api/baum/{eigen}", json={"name": "Z"}, headers=self.als("einkauf"))
        self.assertEqual(r.status_code, 404)
        r = c.patch(f"/api/baum/{eigen}", json={"eltern_id": qualitaet}, headers=self.als("qs"))
        self.assertEqual(r.status_code, 400)

        # Admin darf löschen; der Teilbaum geht mit.
        r = c.delete(f"/api/baum/{qualitaet}", headers=self.als("admin"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.ids("admin"), {})

    def test_themenfarbe_nur_admin(self):
        c = self.c
        r = c.put("/api/einstellungen/thema", json={"farbe": "#17541F"}, headers=self.als("qs"))
        self.assertEqual(r.status_code, 403)
        r = c.put("/api/einstellungen/thema", json={"farbe": "rot"}, headers=self.als("admin"))
        self.assertEqual(r.status_code, 400)
        r = c.put("/api/einstellungen/thema", json={"farbe": "#17541F"}, headers=self.als("admin"))
        self.assertEqual(r.json()["farbe"], "#17541f")
        self.assertEqual(c.get("/api/darstellung", headers=self.als("qs")).json()["thema_farbe"], "#17541f")
        c.put("/api/einstellungen/thema", json={"farbe": ""}, headers=self.als("admin"))
        self.assertEqual(c.get("/api/darstellung", headers=self.als("qs")).json()["thema_farbe"], "")


if __name__ == "__main__":
    unittest.main()
