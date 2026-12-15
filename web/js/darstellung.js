// Wie Tags und Korrespondenten aussehen sollen (F7).
//
// Anders als der Ordnerbaum gilt das für alle: ein Administrator pflegt es,
// jeder sieht dasselbe. Hier steht nur der Zwischenspeicher – geladen wird
// einmal beim Start, geändert wird über die Einstellungen.
import { api } from './api.js';

export const darstellung = {
  // Tag-ID (als Text) -> Symbolname
  tags: {},
  // Korrespondent-ID (als Text) -> { logo: url }
  korrespondenten: {},
  // Themenfarbe von PaperTree ('#rrggbb'); leer heisst: die eingebaute.
  themaFarbe: '',
  geladen: false,
};

/** Setzt die Akzentfarbe der Oberfläche; leer stellt die eingebaute her. */
export function akzentSetzen(farbe) {
  const wurzel = document.documentElement;
  if (!/^#[0-9a-fA-F]{6}$/.test(farbe || '')) {
    for (const name of ['--akzent', '--akzent-leicht', '--auf-akzent', '--akzent-schrift']) {
      wurzel.style.removeProperty(name);
    }
    // Ohne eigene Farbe bleibt der Kopf weiss, wie im Original.
    delete wurzel.dataset.akzent;
    return;
  }
  const r = parseInt(farbe.slice(1, 3), 16);
  const g = parseInt(farbe.slice(3, 5), 16);
  const b = parseInt(farbe.slice(5, 7), 16);
  // Auf hellen Farben dunkle Schrift, sonst weisse.
  const hell = 0.299 * r + 0.587 * g + 0.114 * b > 160;
  wurzel.style.setProperty('--akzent', farbe);
  wurzel.style.setProperty('--akzent-leicht', `color-mix(in srgb, ${farbe} 22%, var(--flaeche))`);
  wurzel.style.setProperty('--auf-akzent', hell ? '#1c2430' : '#ffffff');
  // Eine helle Farbe ist als Schrift auf hellem Grund kaum lesbar: Links
  // bekommen dann eine abgedunkelte Fassung derselben Farbe.
  wurzel.style.setProperty('--akzent-schrift',
    hell ? `color-mix(in srgb, ${farbe} 45%, #1c2430)` : farbe);
  // Mit eigener Farbe trägt der Kopf sie, wie in Paperless die Leiste oben.
  wurzel.dataset.akzent = 'eigen';
}

export async function darstellungLaden(neu = false) {
  if (darstellung.geladen && !neu) return darstellung;
  try {
    const daten = await api.darstellung();
    darstellung.tags = daten.tags || {};
    darstellung.korrespondenten = daten.korrespondenten || {};
    darstellung.themaFarbe = daten.thema_farbe || '';
    darstellung.geladen = true;
  } catch (_) {
    // Ohne diese Angaben sieht die Liste schlichter aus, funktioniert aber.
    darstellung.geladen = true;
  }
  return darstellung;
}

/** Symbolname eines Tags, oder '' wenn keiner gesetzt ist. */
export function tagSymbol(tagId) {
  return darstellung.tags[String(tagId)] || '';
}

/** Logo-Adresse eines Korrespondenten, oder '' wenn keines hinterlegt ist. */
export function korrespondentLogo(korrespondentId) {
  const eintrag = darstellung.korrespondenten[String(korrespondentId)];
  return (eintrag && eintrag.logo) || '';
}

/** Nach einer Änderung in den Einstellungen: Zwischenspeicher nachführen,
 *  ohne alles neu zu holen. */
export function tagSymbolMerken(tagId, symbol) {
  if (symbol) darstellung.tags[String(tagId)] = symbol;
  else delete darstellung.tags[String(tagId)];
}

export function logoMerken(korrespondentId, url) {
  if (url) darstellung.korrespondenten[String(korrespondentId)] = { logo: url };
  else delete darstellung.korrespondenten[String(korrespondentId)];
}
