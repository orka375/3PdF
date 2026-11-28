# 3 PdF – Lagekarte

Die HTML-Datei kann als lokaler Prototyp geöffnet werden. Dort werden die Daten im Browserspeicher abgelegt. Im Serverbetrieb laden und speichern Lagekarte, Personenverwaltung, Statusmeldungen, Fahrzeuge, Ausbildungsstände, gemeinsame Konfiguration und Feature Requests ihre Daten über Django in PostgreSQL. ToDos und Synchromatrix bleiben browserlokal.

## Server vorbereiten

1. Python-Umgebung erstellen und `pip install -r requirements.txt` ausführen.
2. Eine PostgreSQL-Datenbank und einen eigenen Datenbankbenutzer auf dem App-Server einrichten. Setze `PDF3_SECRET_KEY`, `PDF3_HOSTS`, `PDF3_DB_NAME`, `PDF3_DB_USER` und `PDF3_DB_PASSWORD`. Standardmässig verbindet sich Django über `127.0.0.1`. Für lokale HTTP-Entwicklung muss `PDF3_DEBUG=1` gesetzt sein. Im Betrieb HTTPS verwenden.
3. Migrationen ausführen und ein Administratorkonto anlegen:

   ```console
   python -m django migrate --settings=kartenserver.settings
   python -m django createsuperuser --settings=kartenserver.settings
   python -m django runserver --settings=kartenserver.settings
   ```

   `runserver` ist der Entwicklungsserver. Für den Betrieb die Django-Anwendung über `kartenserver.wsgi:application` mit einem Produktionsserver und HTTPS bereitstellen. Admin-Assets mit `python -m django collectstatic --settings=kartenserver.settings` sammeln und `staticfiles/` unter `/static/` ausliefern.

4. Unter `/admin/` die Gruppen **Kp Kdt**, **Kdo Z**, **Ambos**, **Bivio** und **Canale** anlegen. Für den Kdo Z ein eigenes Konto mit der Gruppe **Kdo Z** anlegen. Jedes Zugkonto erhält genau seine Zuggruppe. Das Konto des Kompaniekommandanten erhält die Gruppe **Kp Kdt**. Ein reines Administratorkonto erhält die Kontoverwaltung über den Django-Admin. Die Anwendung liegt unter `/`.

Die öffentliche swisstopo-Karte und die Leaflet-Bibliothek werden im Browser geladen. Die eigenen Kartenobjekte kommen vom 3-PdF-Server. Die Browseransicht im Serverbetrieb verwendet die serverseitig ermittelte Rolle.

## Lokale PostgreSQL-Entwicklung auf diesem PC

Unter `.local/` ist eine lokale PostgreSQL-Installation aus dem [EDB-Binärarchiv](https://www.enterprisedb.com/download-postgresql-binaries) eingerichtet; die SHA-256-Prüfsumme wurde mit der veröffentlichten Prüfsumme verglichen. PostgreSQL bindet ausschliesslich an `127.0.0.1:55432` und verwendet Passwortanmeldung mit SCRAM. Die Anwendung nutzt einen eigenen Datenbankbenutzer ohne Superuser-Rechte.

```console
python scripts/local_dev.py setup
python scripts/local_dev.py serve
```

`setup` startet die Datenbank, führt ausstehende Migrationen aus und legt beim ersten Aufruf die lokalen Konten `dev-ambos`, `dev-bivio`, `dev-kdo`, `dev-kp` und `dev-admin` an. Die Anwendung ist unter `http://127.0.0.1:8000/` erreichbar. Zufällig erzeugte Passwörter stehen ausschliesslich in `.local/zugangsdaten.txt`; Datenbankkonfiguration und Geheimnisse in `.local/dev.json`. Diese Dateien sowie Datenbank und Binärdateien sind von Git ausgeschlossen. Die Serverkonfiguration bleibt davon unabhängig; optional ist jetzt auch `PDF3_DB_PORT` konfigurierbar.

Der lokale Helfer verwendet installierte Python-Abhängigkeiten oder den vorhandenen Ordner `.test-deps`. Auf einem neuen PC zuerst die Projektabhängigkeiten installieren und die Windows-Binärdateien unter `.local/runtime/pgsql/` bereitstellen. Dies ist eine lokale Entwicklungsumgebung. Für den dauerhaften Betrieb eine gesicherte Serverinstallation mit Backup verwenden.

```console
python scripts/local_dev.py test
python scripts/smoke_local.py
python scripts/local_dev.py stop
```

`test` verwendet eine separate PostgreSQL-Testdatenbank und prüft auch tatsächlich gleichzeitige Schreibzugriffe. `smoke_local.py` benötigt die laufende Anwendung und prüft echte HTTP-Anmeldungen mit getrennten Sitzungen, Personen, Zugtrennung, Kp-Lesezugriff, Statusmeldungen und Versionskonflikte. Dabei erstellte Testdaten werden anschliessend entfernt. Den App-Prozess im zugehörigen Terminal mit Strg+C beenden; `stop` beendet PostgreSQL.

## Statusmeldungen im Backend

`GET /api/status/` liefert die sichtbaren Meldungen nach Zug und Abschnitt. Zugkonten sehen und bearbeiten nur ihren eigenen Zug; Kp Kdt liest alle Züge. Reine Administrationskonten erhalten keinen Zugriff. `POST /api/status/` schreibt jeweils einen Abschnitt, beispielsweise:

```json
{"chapter":"stand","version":0,"values":{"location":"Standort","total":"Grün","task":"Aktueller Auftrag"}}
```

Beim erstmaligen Speichern wird `version: 0` verwendet, anschliessend die zuletzt geladene Versionsnummer des Abschnitts. Unter anderem sind Stand/Auftrag, MBG, Kontaktwege, Bemerkungen, Bestände und Funknetze angebunden. Änderungen an verschiedenen Abschnitten können unabhängig erfolgen. Änderungen am selben Abschnitt werden durch PostgreSQL-Zeilensperren und Versionsprüfung geschützt; veraltete Änderungen ergeben HTTP `409`. Zeitstempel und Bearbeiter werden serverseitig gesetzt. Unveränderte Funknetze behalten ihren eigenen Änderungszeitpunkt. MBG erlaubt nur die Werte 1–4 oder ein leeres Feld.

Im Serverbetrieb lädt die Oberfläche Statusmeldungen bei der Anmeldung vom Server und speichert sie nicht im Browserspeicher. Bei Fehlern bleiben die Eingaben erhalten. Änderungen anderer Konten sind nach Neuladen sichtbar. Die lokale HTML-Vorschau funktioniert weiterhin ohne Backend. Vorhandene Browsermeldungen werden nicht automatisch übernommen.

## Funktionen aus Plan 4–6 und 8

- **Zugstatus:** Aktueller Auftrag und Standort, MBG 1–4, Einteilung sowie getrennte Personenstatus für Realität und U. Vordefinierte und eigene Status erscheinen mit der durch Kp Kdt festgelegten Farbe. Personen lassen sich nach Zug (Kp), Status, Einteilung und Suchtext filtern. Unter Bemerkungen wird die Motivation als Hoch, Mittel oder Tief erfasst; Verbindungen werden in der vorhandenen Funknetzliste ergänzt.
- **Material und Fahrzeuge:** Alle Bestandstabellen lassen sich um eigene Positionen erweitern. Unter der jeweiligen Tabelle den Namen eingeben und «Bestände speichern» wählen, danach die Bestände der neuen Position erfassen. Verfügbarkeit wird aus Bestand minus Ausfällen bzw. Verbrauch berechnet. Fahrzeuge können ergänzt und als ZFhr-Fz markiert werden; Fahrzeugtyp, Status, Besatzung und Prozentwerte sind bearbeitbar. Schlüsselgüter bilden einen eigenen Abschnitt der Materialliste.
- **Kp-Übersicht:** Personen und Fahrzeuge aller Züge, summierte Personen-, Material- und Schlüsselsystembestände einschliesslich zusätzlicher Positionen sowie eine Typenübersicht der erfassten Fahrzeuge. Summen zeigen erfasste Werte; fehlende Meldungen sind keine bestätigten Nullbestände. Die gelbe Aktualitätswarnung folgt der Kp-Einstellung und wird bei geöffneter Statusansicht jede Minute geprüft.
- **Ausbildungskontrolle:** Häkchen für «Absolviert» setzen oder entfernen; die zusätzliche Auswahl behält «Nachholen» bei. Nach Person, Suchtext und als Kp nach Zug filtern. CSV exportiert die sichtbaren Personen und Inhalte als Liste mit UTF-8-BOM und Semikolon; Excel exportiert dieselbe Auswahl als echte `.xlsx`-Matrix mit Filter und fixierter Kopfzeile. Beide Exporte funktionieren ohne externe Bibliotheken auch offline. Eine bestimmte externe Excel-Vorlage wurde nicht vorgegeben; exportiert wird die Ausbildungsmatrix der Applikation.
- **Feature Requests:** Stimmenzahl anzeigen, dafür stimmen und Stimme zurückziehen. Im Serverbetrieb zählt jede Anmeldung einmal je Vorschlag, auch wenn mehrere Konten demselben Zug angehören. In der lokalen Vorschau zählt jede Vorschaurolle einmal. Statusänderungen bleiben der Administration vorbehalten.

Vor dem Serverstart die neuen Migrationen bis `0005_feature_configuration` ausführen. Gemeinsame Einstellungen und Ausbildungsinhalte werden über `GET/POST /api/configuration/` mit Versionsprüfung gespeichert; nur Kp Kdt darf schreiben. Personen verwenden zusätzlich das Feld `exerciseLocation`. Fahrzeuglisten und Ausbildungsstände liegen in `/api/status/` unter den Abschnitten `fleet` und `trainingResults`; nur der eigene Zug ist bearbeitbar. `GET/POST /api/requests/` verwaltet Vorschläge und Stimmen. CSRF-Schutz gilt für alle Schreibanfragen. Änderungen anderer Konten erscheinen nach Neuladen.

Vorhandene lokale Fahrzeug- und Ausbildungsdaten werden im Serverbetrieb nicht automatisch importiert. Die lokale HTML-Vorschau behält ihren Browserspeicher.

Prüfung: `node --test tests/frontend-people.test.cjs tests/frontend-planning.test.cjs tests/frontend-features.test.cjs`, `python -m django test kartenserver --settings=kartenserver.test_settings` und für PostgreSQL einschliesslich Parallelzugriffen `python scripts/local_dev.py test`.

## Backend-Struktur und Personenverwaltung

Der erste Ausbauschritt ist umgesetzt:

- `kartenserver/urls.py`: URL-Zuordnung.
- `kartenserver/views.py`: HTTP-Anfragen, Anmeldung und API-Antworten.
- `kartenserver/permissions.py`: gemeinsame Rollenauflösung sowie Lese- und Schreibbereiche für Personen und Karten.
- `kartenserver/validation.py`: Validierung der Personen- und Karteneingaben.
- `kartenserver/services.py`: atomare Listenänderungen und Kartenimporte.
- `kartenserver/models.py`: Kartenobjekte und Personen; Migration `0002_person` ergänzt die Personentabelle.

Bei bestehenden Installationen vor dem Start erneut `python -m django migrate --settings=kartenserver.settings` ausführen. Die Migration übernimmt keine Browser- oder Beispieldaten.

### Rechte und Speicherung

Zugkonten einschliesslich **Kdo Z** lesen und bearbeiten nur ihre eigenen Personen. **Kp Kdt** liest alle Personen, hat aber keine Schreibrechte auf die Zuglisten. Reine Administrationskonten verwalten Konten und erhalten keinen Zugriff auf die Personen-API. Die bisherigen Kartenrechte bleiben bestehen.

Im Serverbetrieb wird die Personenliste bei der Anmeldung vom Server geladen. Einzeländerungen in der Statusübersicht und Listenänderungen unter Konfiguration einschliesslich CSV-Import werden erst nach erfolgreicher Serverantwort übernommen. Personen werden dabei nicht mehr im Browserspeicher gespeichert. Bei einem Ladefehler werden keine lokalen Beispieldaten als Ersatz angezeigt. Zum Abrufen von Änderungen anderer Geräte die Seite neu laden; automatische Aktualisierung folgt in einem späteren Ausbauschritt.

Personen haben eine UUID, einen Zug, Grad, Name, Funktion, Standort, Kommentar, Erstellungs- und Änderungszeit, zugeordnete Bearbeiterkonten und eine Versionsnummer. Ein Name ist Pflicht. Gleiche Namen sind zulässig; CSV-Zuordnungen anhand eines mehrdeutigen Namens werden im Frontend abgelehnt.

### Personen-API

`GET /api/people/` liefert die für das Konto sichtbaren Personen. `POST /api/people/` verarbeitet eine Liste ausdrücklicher Änderungen und Löschungen, beispielsweise:

```json
{
  "changes": [{
    "id": "391fcae0-a3f0-481e-8f89-f26c56a2848d",
    "version": 1,
    "name": "M. Muster",
    "rank": "Wm",
    "role": "Gruppenführer",
    "location": "Bei Truppe",
    "comment": ""
  }],
  "deletes": []
}
```

Neue Personen verwenden eine neue UUID ohne `version`. Änderungen bestehender Personen enthalten alle Textfelder und die zuletzt geladene `version`; ausgelassene optionale Textfelder werden geleert. Löschungen enthalten `id` und `version` in `deletes`. Der Zug neuer Personen wird aus dem angemeldeten Konto ermittelt. Nicht erwähnte Personen bleiben erhalten. Pro Anfrage sind höchstens 500 Änderungen und Löschungen zusammen zulässig.

Die gesamte Änderungsliste wird in einer Transaktion verarbeitet. PostgreSQL-Zeilensperren und Versionsprüfung verhindern unbemerkte Überschreibungen. Veraltete Änderungen oder Löschungen ergeben HTTP `409`; ungültige Eingaben `400`, fehlende Rechte `403` und zu grosse Anfragen `413`. Schreibanfragen benötigen das Django-CSRF-Token. Erfolgreiche Antworten enthalten die aktuelle sichtbare Personenliste mit neuen Versionsnummern. Bei Fehlern bleiben Formulareingaben erhalten; bei einem Versionskonflikt vor erneutem Bearbeiten die Seite neu laden.

### Automatisierte Prüfung

Nach Installation der Abhängigkeiten:

```console
python -m django test kartenserver --settings=kartenserver.test_settings
python -m django makemigrations --check --dry-run --settings=kartenserver.test_settings
node --test tests/frontend-people.test.cjs
```

Die isolierten Backend-Tests verwenden SQLite im Arbeitsspeicher. Sie prüfen Rollen, Zugtrennung, Validierung, CSRF, atomare Änderungen, Versionskonflikte und die bestehende Karten-API. PostgreSQL-Zeilensperren werden ausschliesslich mit `python scripts/local_dev.py test` geprüft; die Parallelzugriffstests werden unter SQLite übersprungen. Frontend-Tests einschliesslich Statusmeldungen mit `node --test tests/*.test.cjs` ausführen. Die lokale PostgreSQL-Prüfung und die HTTP-Prüfung mit echten Konten wurden durchgeführt. Ein visueller Browsertest und die Abnahme auf dem späteren Zielserver bleiben separat erforderlich.

## Funktionen aus Plan 1–3

- **Konfiguration:** Kp Kdt hinterlegt Personenstatus mit Farben, die Aktivierung und Dauer der Aktualitätswarnung sowie die Uhrzeiten für KpRap, Abend und AV. Die voreingestellten Zeiten sind 08:00, 18:00 und 20:00. Die Warnanzeige ist mit Planpunkt 5 umgesetzt.
- **Personen:** Einteilung ist als Freitext verfügbar (z. B. Patr 12, Patr 34, ZTrupp), auch im CSV-Import und in der Personen-API. Die Personen-Konfiguration blendet Stao und Kommentar aus und behält bestehende Werte beim Speichern bei. Für das neue Feld im Serverbetrieb `python -m django migrate --settings=kartenserver.settings` ausführen.
- **ToDo-Liste:** Zuweisung an alle Z, Filter nach Zuweisung, Status, Priorität, Ersteller und Zeitvorlage, Erstelleranzeige und Bearbeitung vorhandener Aufgaben. Erledigte Aufgaben werden grau dargestellt. Aufgaben mit Datum und Zeit erscheinen automatisch als 30-Minuten-Blöcke in der Synchromatrix; geändert werden sie in der ToDo-Liste. Änderungen und Erledigung werden direkt übernommen. «Alle Z» erzeugt je einen sichtbaren Block pro Zug.
- **Synchromatrix:** Alle Führungslinien sind für Zfhr sichtbar. Bearbeitung, zusätzliche Linien, Umbenennung und Verschieben in den Bereich Führung sind auf Kp Kdt beschränkt. Verantwortlichkeiten können auch frei eingegeben werden.

ToDos und Synchromatrix werden im Serverbetrieb in PostgreSQL gespeichert und serverseitig auf Berechtigungen geprüft. Änderungen anderer Sitzungen werden nach Neuladen sichtbar. Persönliche Ansichtspräferenzen bleiben lokal. Gemeinsame Kp-Einstellungen und die Personen-Einteilung werden ebenfalls in Django gespeichert.

## Synchromatrix und To-do im Backend

Migration `0006_planning` ergänzt Aufgaben, Matrixeinträge, Linienkonfiguration und Anhänge. Die lokale Installation ist migriert. Auf einem anderen Server die Migrationen vor dem Start mit `python -m django migrate --settings=kartenserver.settings` ausführen.

`GET /api/planning/` liefert `todos`, `entries` und `layouts`. `POST /api/planning/` schreibt genau einen Eintrag, beispielsweise:

```json
{"kind":"todo","id":"7198ee52-1c0a-432e-a6a9-cf0382cf3670","version":0,"values":{"title":"Rapport vorbereiten","priority":"A","assignee":"Alle Z","date":"2026-11-28","time":"08:00","timePreset":"KpRap","done":false}}
```

`kind` ist `todo`, `entry` oder `layout`. Bei neuen Datensätzen gilt Version 0; Änderungen verwenden die zuletzt geladene Version. Mit `action: "delete"`, ID und aktueller Version lassen sich Aufgaben und Matrixeinträge löschen. Linien verwenden stattdessen `unit`, `category`, `lanes`, `names` und eine eigene Version pro Zug und Kategorie. Ersteller und Änderungszeit werden vom Server bestimmt. Veraltete Änderungen ergeben HTTP 409. Bei Fehlern bleiben bestehende Daten und Formulareingaben erhalten.

- **To-do:** Gemeinsame Liste für alle Zugkonten und Kp Kdt. Kp Kdt bearbeitet alle Aufgaben. Zugkonten bearbeiten Aufgaben ihres Erstellerzugs sowie Aufgaben, die ihrem Zug oder «Alle Z» zugewiesen sind. Zuständigkeiten, Termine, Status und Zeitvorlagen sind gespeichert. Terminierte Aufgaben erzeugen weiterhin abgeleitete 30-Minuten-Blöcke in der Synchromatrix; es werden keine doppelten Matrixdatensätze angelegt. «Alle Z» zeigt je einen Block pro Zug.
- **Synchromatrix:** Eigene Zugblöcke, gemeinsame Zeitblöcke und Führung werden nach den bisherigen Ansichtsregeln freigegeben. Kp Kdt sieht alle Matrixeinträge. Führung ist für alle Züge sichtbar und ausschliesslich durch Kp Kdt bearbeitbar. Andere Zugblöcke werden vom zugehörigen Zug bearbeitet; Kp Kdt bearbeitet ihre eigenen Zugblöcke und gemeinsame Blöcke. Missionen sind für ihren Erstellerzug, ihren Zielzug und Kp Kdt sichtbar; Ersteller und Zielzug dürfen sie bearbeiten. Kp Kdt bearbeitet Missionen, die sie erstellt hat oder die ihr zugewiesen sind. Diese Rollen beziehen sich auf Zug-/Kp-Konten, nicht auf einzelne Personen.
- **Bearbeitung:** Missions- und Blockformulare, Kopieren/Einfügen, Verschieben, Änderung der Dauer sowie zusätzliche Linien und Liniennamen verwenden dieselbe API mit Versionsprüfung. Fremde Zuglinien sind für Zugkonten schreibgeschützt; Führungslinien bearbeitet nur Kp Kdt.
- **Anhänge:** Im Serverbetrieb werden Dateien zusammen mit der Mission atomar in PostgreSQL gespeichert. Maximal 10 Dateien pro Mission, je 10 MB und maximal 25 MB neue Dateien pro Anfrage. Downloads unter `/api/planning/attachments/<uuid>/` benötigen eine Anmeldung und Leserechte auf eine zugehörige Mission. Kopierte Missionen können dieselben Anhänge referenzieren; die letzte entfernte Referenz löscht die Datei. Datenbankbackups enthalten damit auch Missionsanhänge.

Die lokale HTML-Vorschau speichert weiterhin im Browser einschliesslich IndexedDB für Dateien. Vorhandene Browser- und Beispieldaten werden im Serverbetrieb nicht automatisch importiert. Beim ersten Laden des neuen Serverbetriebs wird eine vorhandene Browserplanung im lokalen Schlüssel `3pdf-oberflaechenentwurf-v2-planning-backup` gesichert, bevor die gemeinsamen Daten geladen werden. Sie wird nicht automatisch hochgeladen. Neue Serverdaten werden ausschliesslich aus der API geladen und nicht als lokaler Fachbestand gespeichert.

Prüfen:

```console
python scripts/local_dev.py test
python scripts/smoke_planning.py
node --test tests/*.test.cjs
```

Die HTTP-Prüfung benötigt die laufende lokale App und prüft echte getrennte Sitzungen, gemeinsame Aufgaben, Missionsanhänge, Zugrechte und Versionskonflikte. Ihre Testdatensätze werden anschliessend entfernt. Die PostgreSQL-Tests prüfen zudem tatsächlich parallele Aufgabenänderungen, Blockverschiebungen und das gleichzeitige Anlegen derselben Linienkonfiguration. Im Browser wurden Aufgabe und Mission gespeichert und nach Neuladen erneut angezeigt; eine Aufgabe für «Alle Z» erschien als vier Matrixblöcke.

Prüfen: `node --test tests/frontend-people.test.cjs tests/frontend-planning.test.cjs` und `python -m django test kartenserver --settings=kartenserver.test_settings`. Django-Systemprüfung: `python -m django check --settings=kartenserver.test_settings`.

## KADAS-Layer importieren

In KADAS die gewünschten Layer als KML oder KMZ exportieren. In der Lagekarte **KADAS-Layer importieren** öffnen und die Datei auswählen. Jeder Import erscheint unter **Sichtbare Layer** als eigener, ein- und ausblendbarer Layer mit Schreibschutz. Wer den Import sehen darf, richtet sich nach der Zug- oder Kp-Rolle des importierenden Kontos.

Der Import übernimmt Namen, Punkte, Linien und Flächen ohne Innenringe. Raster, Bilder, KML-Formateinstellungen und MSS/MilX-Signaturen werden nicht übernommen. Pro Import sind maximal 500 Kartenobjekte zulässig.

Die Bezeichnung von Karteneinträgen ist freiwillig. Beschriftet werden nur Einträge mit einem Namen.

## Swisstopo-Layer per URL hinzufügen

In der Lagekarte **Swisstopo-Layer per URL** öffnen und beispielsweise [https://s.geo.admin.ch/vfw5gv6nuls3](https://s.geo.admin.ch/vfw5gv6nuls3) einfügen. Unterstützt werden Swisstopo-Kurzlinks, vollständige Links von [map.geo.admin.ch mit Layer-Parameter](https://docs.geo.admin.ch/map-viewer/url-parameters.html#layer-parameters), öffentliche Zeichnungen von `public.geo.admin.ch`, WMS-Links mit `LAYERS` und WMTS-Kachel-URLs in EPSG:3857.

Kurzlinks werden im Serverbetrieb über `GET /api/map/swisstopo/?url=…` aufgelöst. Enthaltene öffentliche KML-Zeichnungen erscheinen als eigene schreibgeschützte Layer. Punkte, Linien, Flächen, Beschriftungen und Grundfarben werden übernommen; externe Symbole, Bilder und NetworkLinks werden nicht nachgeladen. Pro Zeichnung gelten maximal 5 MB und 500 Kartenobjekte. Verwaltungstoken aus Zeichnungslinks werden nicht benötigt und nicht gespeichert. Sichtbarkeit, Transparenz und Jahr der Kartenlayer bleiben erhalten; nach dem Einfügen wird auf sichtbare Zeichnungen gezoomt.

Die Layer erscheinen unter **Sichtbare Layer**. Ihre Referenzen und Sichtbarkeit bleiben im aktuellen Browser gespeichert; Zeichnungen werden beim erneuten Öffnen wieder von Swisstopo geladen. Für Kurzlinks die Serveransicht verwenden: Die lokale HTML-Vorschau versucht die dokumentierte JSON-Auflösung, kann aber durch die CORS-Vorgaben des Kurzlink-Diensts blockiert werden. In diesem Fall zeigt sie den Hinweis, stattdessen die vollständige Kartenadresse zu verwenden. Die [offizielle Kurzlink-API](https://github.com/geoadmin/service-shortlink#url-recuperation-get) beschreibt die JSON- und Weiterleitungsvarianten.

**BLUE und RED** stehen allen Zugkonten und Kp Kdt als gemeinsame, ein- und ausblendbare Leselayer zur Verfügung. Sie enthalten die Einträge aus `myBlue` bzw. `myRED` aller Züge. Zugkonten bearbeiten weiterhin ausschliesslich ihre eigenen Zeichenlayer; eigene Einträge werden nicht doppelt gezeichnet, wenn der eigene und der Sammellayer eingeschaltet sind. Personen, Statusmeldungen und KADAS-Importe behalten ihre bisherigen Zugrechte.

Der angegebene Kurzlink wurde live geprüft: Er enthält einen sichtbaren KML-Layer «Zeichnung» mit einem roten Punkt sowie ausgeblendete offizielle Kartenlayer. Zusätzliche Tests: `node --test tests/frontend-map.test.cjs` und `python -m django test kartenserver.test_swisstopo --settings=kartenserver.test_settings`.

## Übergabe für die nächste KI-Session

### Starten

- **HTML-Vorschau:** `3PdF-Grundgeruest.html` direkt im Browser öffnen. Oben können **Kdo Z**, **Ambos**, **Bivio**, **Canale** und **Kp-Kommandant** ausgewählt werden. Die Eingaben der Vorschau liegen im Browserspeicher. Leaflet und die swisstopo-Kacheln benötigen Internetzugriff.
- **Django:** Die Schritte unter [Server vorbereiten](#server-vorbereiten) ausführen. Das Repository-Verzeichnis ist das Arbeitsverzeichnis für die Django-Befehle. Den Entwicklungsserver per `python -m django runserver --settings=kartenserver.settings` starten und `http://127.0.0.1:8000/` öffnen. Direkt danach die Rollen mit getrennten Konten für **Kdo Z** und **Kp Kdt** prüfen.

### Stand

- `3PdF-Grundgeruest.html` enthält die gesamte Oberfläche. Die Statusübersicht zeigt alle gewählten Abschnitte auf einer Seite. Dort werden Meldungen und Funknetze pro Zug erfasst. Funknetze und Fahrzeuge haben jeweils einen eigenen Änderungszeitpunkt.
- In der lokalen Vorschau gibt es vier Beispielfahrzeuge pro Zug. Im Serverbetrieb werden eigene Fahrzeuge erfasst. Zusätzliche Fahrzeuge und ZFhr-Fz sind möglich. Tank, Munition und Material sind Prozentwerte mit einstellbarer roter Warnschwelle. Für die Besatzung werden Personen aus dem jeweiligen Zug ausgewählt.
- Auf der Lagekarte öffnet **+ Signatur** eine durchsuchbare Galerie mit Fixpunkt, Abschnittsgrenze, eigener Aufklärungsformation und freien Formen. Die Auswahl bestimmt, wie viele Stützpunkte zu setzen sind und welche Angaben erfasst werden. Der gemeinsame Signaturkatalog steht als JSON im HTML und wird auch von der Django-API gelesen. Bestehende Signatur-IDs bleiben gültig. Zeichenlayer und sichtbare Layer sind getrennt. **RED** und **BLUE** zeigen allen Zugkonten und Kp Kdt die Objekte aus den zugehörigen Zuglayern.
- `kartenserver/permissions.py` enthält die gemeinsame Rollenauflösung. Unter `/api/session/`, `/api/map/`, `/api/people/` und `/api/status/` liegen Sitzung, Lagekarte, Personen und Statusmeldungen. Der Kp Kdt kann **General** bearbeiten. Zugkonten einschliesslich **Kdo Z** bearbeiten ihre eigenen Layer, Personen und Statusmeldungen. Im Serverbetrieb speichert Django diese Daten in PostgreSQL; weitere Bereiche werden schrittweise angebunden.

### Geprüft und pendent

- Mit JavaScript-Funktionstests wurden unter anderem Zugrechte, Status- und Fahrzeugdaten, Zeitstempel sowie die Layer- und Signaturauswahl geprüft. Die Django-Karten-API wurde mit einer temporären SQLite-Testdatenbank geprüft, einschliesslich getrennten Sitzungsrollen und Schreibrechten.
- Der End-to-End-Test mit einem laufenden PostgreSQL-Server und echten Konten steht aus. Dafür nach den Migrationen mit **Kdo Z** und **Kp Kdt** anmelden, ein Testobjekt mit Signatur zeichnen, neu laden und die Anzeige im Kp-Sammellayer prüfen.
- Der visuelle Browsertest der aktuellen Lagekarte und der mobilen Statusübersicht steht aus. Besonders prüfen, wie sich dauerhafte Beschriftungen bei verschiedenen Zoomstufen und nahe beieinanderliegenden Objekten verhalten.
- Personen und Statusmeldungen wurden mit getrennten HTTP-Sitzungen auf lokalem PostgreSQL geprüft: Kp-Lesezugriff, Zugtrennung und Konflikthinweise funktionieren. Tatsächlich parallele Anfragen für Personen und Statusmeldungen werden zudem in der PostgreSQL-Testsuite geprüft.
- Planpunkte 4–6 und 8 sind mit JavaScript-Funktionstests und der PostgreSQL-Testsuite geprüft: zusätzliche Tabellenpositionen, berechnete Verfügbarkeit, Kp-Summen, Aktualitätswarnung, Status Realität/U, Ausbildungsstände, gemeinsame Konfiguration und Stimmen pro Benutzer. Der Excel-Export wurde unabhängig als ZIP mit gültigem OOXML und erwarteten Zellen eingelesen. Der visuelle Test dieser neuen Ansichten bleibt offen.
