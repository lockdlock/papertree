# -*- coding: utf-8 -*-
"""Farbe und Hell/Dunkel aus den Paperless-Einstellungen."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.sprache import thema_aus_einstellungen  # noqa: E402


class Thema(unittest.TestCase):
    def test_vorgabe_wie_paperless(self):
        self.assertEqual(thema_aus_einstellungen(None), {"farbe": "", "dunkel": "system"})

    def test_verschachtelt(self):
        werte = {"theme": {"color": "#17541f"},
                 "dark_mode": {"use_system": False, "enabled": True}}
        self.assertEqual(thema_aus_einstellungen(werte), {"farbe": "#17541f", "dunkel": "an"})

    def test_flach(self):
        werte = {"general-settings:dark-mode:use-system": False,
                 "general-settings:dark-mode:enabled": False}
        self.assertEqual(thema_aus_einstellungen(werte)["dunkel"], "aus")

    def test_ungueltige_farbe_wird_verworfen(self):
        werte = {"theme": {"color": "red;background:url(x)"}}
        self.assertEqual(thema_aus_einstellungen(werte)["farbe"], "")


if __name__ == "__main__":
    unittest.main()
