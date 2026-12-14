/*
 * PaperTree – Eintrag in der Paperless-Seitenleiste.
 * Adds a "Folders" item to the paperless-ngx sidebar that links to PaperTree.
 *
 * Paperless itself is not modified: the reverse proxy injects this script
 * into the paperless HTML (see deploy/nginx-paperless-sidebar.conf).
 * Any failure is silent, so paperless keeps working without the entry.
 */
(function () {
  'use strict';

  var ID = 'papertree-sidebar-link';
  var skript = document.currentScript;
  var basis = skript ? new URL(skript.src).pathname.replace(/\/[^/]*$/, '') : '/papertree';
  var beschriftung = 'Folders';
  var SPRACHEN = ['de', 'en', 'fr', 'it', 'es', 'ja'];

  var SYMBOL =
    '<svg class="me-2" xmlns="http://www.w3.org/2000/svg" width="1em" height="1em" ' +
    'fill="currentColor" viewBox="0 0 16 16" aria-hidden="true">' +
    '<path d="M1 3.5A1.5 1.5 0 0 1 2.5 2h2.764c.958 0 1.76.56 2.311 1.184C7.985 3.648 ' +
    '8.48 4 9 4h4.5A1.5 1.5 0 0 1 15 5.5v.64c.57.265.94.876.856 1.546l-.64 5.124A2.5 ' +
    '2.5 0 0 1 12.733 15H3.266a2.5 2.5 0 0 1-2.481-2.19l-.64-5.124A1.5 1.5 0 0 1 1 ' +
    '6.14zM2 6h12v-.5a.5.5 0 0 0-.5-.5H9c-.964 0-1.71-.629-2.174-1.154C6.374 3.334 ' +
    '5.82 3 5.264 3H2.5a.5.5 0 0 0-.5.5zm-.367 1a.5.5 0 0 0-.496.562l.64 5.124A1.5 ' +
    '1.5 0 0 0 3.266 14h9.468a1.5 1.5 0 0 0 1.489-1.314l.64-5.124A.5.5 0 0 0 14.367 7z"/>' +
    '</svg>';

  function einfuegen() {
    if (document.getElementById(ID)) return;
    var liste = document.querySelector('#sidebarMenu ul.nav.flex-column');
    if (!liste) return;
    var li = document.createElement('li');
    li.id = ID;
    li.className = 'nav-item app-link';
    var a = document.createElement('a');
    a.className = 'nav-link';
    a.href = basis + '/';
    a.title = beschriftung;
    a.innerHTML = SYMBOL;
    var span = document.createElement('span');
    span.className = 'nav-link-label';
    span.textContent = beschriftung;
    a.appendChild(span);
    li.appendChild(a);
    liste.appendChild(li);
  }

  function beschriftungSetzen(text) {
    if (!text) return;
    beschriftung = text;
    var el = document.getElementById(ID);
    if (el) {
      el.querySelector('.nav-link-label').textContent = text;
      el.querySelector('a').title = text;
    }
  }

  function spracheLaden() {
    return fetch('/api/ui_settings/', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { return {}; })
      .then(function (d) {
        var roh = (d && d.settings && d.settings.language) || navigator.language || 'en';
        var code = String(roh).slice(0, 2).toLowerCase();
        return SPRACHEN.indexOf(code) >= 0 ? code : 'en';
      })
      .then(function (code) {
        return fetch(basis + '/sprachen/' + code + '.json', { credentials: 'same-origin' });
      })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .then(function (katalog) { beschriftungSetzen(katalog['seite.ordner']); })
      .catch(function () { /* keep fallback label */ });
  }

  function start() {
    try {
      einfuegen();
      // Angular re-renders the sidebar (navigation, settings changes): keep the entry.
      new MutationObserver(einfuegen).observe(document.body, { childList: true, subtree: true });
      spracheLaden();
    } catch (e) { /* never break paperless */ }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
