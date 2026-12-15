# -*- coding: utf-8 -*-
"""Rechte im gemeinsamen Baum.

Drei Stufen, jede schliesst die kleineren ein:

    lesen        den Ordner sehen und seine Dokumente öffnen
    bearbeiten   Ordner ändern, Unterordner anlegen und sortieren
    verwalten    Ordner löschen und verschieben, Rechte vergeben

Vererbung: Ein Ordner ohne eigene Rechte (rechte=None) übernimmt die des
nächsten übergeordneten Ordners, der welche trägt. Eigene Rechte ersetzen die
geerbten, sie ergänzen sie nicht – so bleibt vorhersehbar, wer was darf.
Steht im ganzen Pfad nichts, darf jeder lesen.

Administratoren (Superuser in Paperless) dürfen immer alles, damit ein
Fehler in den Rechten niemanden aussperrt.

Sichtbarkeit: Ein Ordner mit Leserecht ist "voll" sichtbar. Ein Ordner ohne
Leserecht, unter dem ein sichtbarer Ordner liegt, erscheint als "durchgang":
nur sein Name, damit der Weg zum freigegebenen Ordner erkennbar bleibt –
keine Dokumente, keine Filter, keine anderen Unterordner.

Die Rechte an den Dokumenten selbst prüft weiterhin Paperless. Diese Rechte
steuern nur, wer welchen Ordner sieht und ändern darf.

Dieses Modul kennt weder Datenbank noch HTTP und ist darum für sich prüfbar.
"""
from __future__ import annotations

STUFEN = ("", "lesen", "bearbeiten", "verwalten")
KEINE, LESEN, BEARBEITEN, VERWALTEN = range(4)
ARTEN = ("gruppe", "benutzer")


def rang(name) -> int:
    return STUFEN.index(name) if name in STUFEN else KEINE


def pruefen(roh) -> list | None:
    """Bereinigt eine Rechteliste von aussen. None bleibt None (= erben)."""
    if roh is None:
        return None
    if not isinstance(roh, list):
        raise ValueError("Rechte müssen eine Liste sein")
    beste: dict = {}
    for eintrag in roh:
        if not isinstance(eintrag, dict):
            continue
        art = eintrag.get("art")
        stufe = eintrag.get("stufe")
        try:
            kennung = int(eintrag.get("id"))
        except (TypeError, ValueError):
            continue
        if art not in ARTEN or rang(stufe) == KEINE or kennung <= 0:
            continue
        schluessel = (art, kennung)
        if rang(stufe) > rang(beste.get(schluessel, "")):
            beste[schluessel] = stufe
    return [
        {"art": art, "id": kennung, "stufe": stufe}
        for (art, kennung), stufe in sorted(beste.items())
    ]


class Zugriff:
    """Was ein Benutzer im gemeinsamen Baum darf."""

    def __init__(self, baum, person: dict) -> None:
        self.baum = baum
        self.admin = bool(person.get("admin"))
        self.benutzer = person.get("id")
        self.gruppen = set(person.get("gruppen") or [])
        self._stufen: dict = {}
        self._sicht: dict | None = None

    # --- Stufe -------------------------------------------------------------
    def quelle(self, knoten_id):
        """Der Ordner, dessen Rechte gelten – None heisst: die Vorgabe."""
        aktuell = self.baum.nach_id.get(knoten_id)
        gesehen: set = set()
        while aktuell is not None and aktuell.id not in gesehen:
            gesehen.add(aktuell.id)
            if aktuell.rechte is not None:
                return aktuell
            aktuell = self.baum.nach_id.get(aktuell.eltern_id) if aktuell.eltern_id else None
        return None

    def _aus_liste(self, liste: list) -> int:
        beste = KEINE
        for e in liste:
            trifft = (e["art"] == "benutzer" and e["id"] == self.benutzer) or (
                e["art"] == "gruppe" and e["id"] in self.gruppen
            )
            if trifft:
                beste = max(beste, rang(e["stufe"]))
        return beste

    def stufe(self, knoten_id) -> int:
        if self.admin:
            return VERWALTEN
        if knoten_id not in self.baum.nach_id:
            return KEINE
        if knoten_id not in self._stufen:
            quelle = self.quelle(knoten_id)
            self._stufen[knoten_id] = LESEN if quelle is None else self._aus_liste(quelle.rechte)
        return self._stufen[knoten_id]

    # --- Sichtbarkeit ------------------------------------------------------
    def sicht(self) -> dict:
        """Kennung -> "voll" oder "durchgang"; unsichtbare fehlen."""
        if self._sicht is not None:
            return self._sicht
        ergebnis: dict = {}

        def gehe(knoten_id) -> bool:
            """True, wenn in diesem Teilbaum etwas sichtbar ist."""
            unten = False
            for kind in self.baum.kinder(knoten_id):
                unten = gehe(kind.id) or unten
            if knoten_id is None:
                return unten
            if self.stufe(knoten_id) >= LESEN:
                ergebnis[knoten_id] = "voll"
                return True
            if unten:
                ergebnis[knoten_id] = "durchgang"
                return True
            return False

        gehe(None)
        self._sicht = ergebnis
        return ergebnis

    def sieht(self, knoten_id) -> bool:
        return self.sicht().get(knoten_id) == "voll"

    def vorfahren_sichtbar(self, knoten_id) -> bool:
        """Sieht der Benutzer alle übergeordneten Ordner voll?

        Wenn nicht, bleibt verborgen, was von dort geerbt wird.
        """
        knoten = self.baum.nach_id.get(knoten_id)
        aktuell = self.baum.nach_id.get(knoten.eltern_id) if knoten and knoten.eltern_id else None
        gesehen: set = set()
        while aktuell is not None and aktuell.id not in gesehen:
            gesehen.add(aktuell.id)
            if not self.sieht(aktuell.id):
                return False
            aktuell = self.baum.nach_id.get(aktuell.eltern_id) if aktuell.eltern_id else None
        return True

    # --- Handlungen --------------------------------------------------------
    def darf_anlegen(self, eltern_id) -> bool:
        """Unterordner anlegen und die Unterordner sortieren."""
        if eltern_id is None:
            return self.admin
        return self.stufe(eltern_id) >= BEARBEITEN

    def darf_aendern(self, knoten_id) -> bool:
        return self.stufe(knoten_id) >= BEARBEITEN

    def darf_rechte(self, knoten_id) -> bool:
        return self.stufe(knoten_id) >= VERWALTEN

    def darf_verschieben(self, knoten_id, ziel_id) -> bool:
        return self.stufe(knoten_id) >= VERWALTEN and self.darf_anlegen(ziel_id)

    def darf_loeschen(self, knoten_id) -> bool:
        """Nur, wer den ganzen Teilbaum verwalten darf – er geht mit."""
        if self.stufe(knoten_id) < VERWALTEN:
            return False
        return all(self.darf_loeschen(k.id) for k in self.baum.kinder(knoten_id))
