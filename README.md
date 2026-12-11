# 3 PdF – Lagekarte

Die HTML-Datei kann als lokaler Prototyp geöffnet werden. Dort werden die Daten im Browserspeicher abgelegt. Im Serverbetrieb laden und speichern Lagekarte, Personenverwaltung, Statusmeldungen, Fahrzeuge, Ausbildungsstände, gemeinsame Konfiguration und Feature Requests ihre Daten über Django in PostgreSQL. ToDos und Synchromatrix bleiben browserlokal.

## Zeitansichten der Synchromatrix

Die Auswahl **Zeitansicht** bietet **24 h** (ein ganzer gewählter Tag), **05:00–23:00**, **Heute & morgen** (beim Auswählen die nächsten zwei Kalendertage ab heute in Schweizer Ortszeit) sowie **Freier Zoom**. Im freien Zoom ist die Skalierung von **5–250 %** möglich; beim seitlichen Scrollen wird das Raster wie bisher erweitert. Die festen Zeitfenster behalten ihre Länge. Die Buttons **← 1 Tag / 1 Tag →** und die Pfeiltasten links/rechts verschieben die Ansicht um einen Kalendertag. In Eingabefeldern und offenen Dialogen behalten die Pfeiltasten ihre normale Funktion.

Die 05:00–23:00-Ansicht zeigt nur den überlappenden Teil von Blöcken ausserhalb dieses Fensters. Uhrzeit, Dauer und gespeicherte Daten werden durch die Ansichtsänderung nicht verändert. Neue Blöcke, Verschieben, Grössenänderungen und die rote aktuelle Zeitlinie verwenden dieselbe gewählte Skala.

## Rapporte

Unter **Rapporte** erscheinen die zugänglichen Rapporte nach gewähltem Rapportdatum, neueste zuerst. Berechtigte Rollen erstellen einen Rapport mit Titel, Datum und einer aktiven Vorlage. Die Grundeinstellung erlaubt Kp Kdt das Erstellen von **KpRap** und **D Rap**.

Unter **Administration → Rapportvorlagen** werden Vorlagen erstellt, dupliziert und angepasst: Name, Aktivierung, Teilnehmer, Erstellerrollen, Sichtbarkeit, Abschnittsfolge und Tagesabstände. Abschnitte und Themen lassen sich ergänzen, umbenennen, verschieben und entfernen. **+ PALF-Themen** ergänzt Personelles, Ausbildung, Logistik und Führung. Je Abschnitt werden die Teilnehmer gewählt; je Thema die Rollen, die dort sprechen und eigene Stichpunkte erfassen dürfen. Bei der Sichtbarkeit «Eigene Beiträge» kann ein Thema zusätzlich für alle Abschnittsteilnehmer freigegeben werden. Nur die Administration speichert Vorlagenänderungen; Versionsprüfungen schützen vor dem Überschreiben paralleler Änderungen.

Neue Rapporte übernehmen eine feste Kopie der gewählten Vorlage einschliesslich Struktur und Rechten. Spätere Vorlagenänderungen betreffen nur neu erstellte Rapporte. Bereits bestehende Rapporte werden bei Migration 0009 mit ihrer bisherigen KpRap- beziehungsweise D-Rap-Struktur versehen. Normale Ansicht und Präsentation verwenden beide die im Rapport gespeicherte Struktur.

Der KpRap enthält Rückblick, Ausblick D+2, D+1 und Varia. Im Rückblick hat Kp Kdt einen allgemeinen Beitrag; jeder Zug einschliesslich Kdo Z erfasst Personelles, Ausbildung, Logistik und Führung. Für D+2 erhalten Kp Kdt und Kdo Z PALF, die anderen Züge eine allgemeine Liste. D+1 und Varia enthalten je eine Liste pro Rolle. Jeder Stichpunkt ist eine eigene Tabellenzeile; eigene Punkte lassen sich ergänzen und bearbeiten. Kp Kdt sieht alle Beiträge. Züge sehen ihre eigenen Beiträge und den Rückblick von Kp Kdt.

Der **D Rap** ist ausschliesslich für **Kp Kdt und Kdo Z** zugänglich. Er enthält in dieser Reihenfolge **Personelles, Material, Munition, Fz, Food, Finanzen, KP, D+3 und D+2**. Die ersten sieben Themen haben je eine Stichpunktliste pro Teilnehmer; D+3 und D+2 sind jeweils nach Personelles, Ausbildung, Logistik und Führung gegliedert. Beide Teilnehmer sehen sämtliche D-Rap-Beiträge und bearbeiten ihre eigenen Punkte. D Rap verwendet dieselben Tabellen, die Datumsübersicht und den dunklen Präsentationsmodus. Auch daraus erstellte ToDos sind nur für diese beiden Rollen sichtbar und können nur ihnen zugewiesen werden.

**ToDo erstellen** übernimmt einen gespeicherten Stichpunkt als Aufgabe mit Priorität B und der Beitragsrolle als Zuweisung in die bestehende Kp-To-do-Liste. Der Punkt verweist anschliessend über **ToDo öffnen** auf die Aufgabe. Wiederholte oder gleichzeitige Aufrufe erzeugen dieselbe Aufgabe. Spätere Änderungen am Rapporttext verändern die bereits erstellte Aufgabe nicht. Ohne Datum und Zeit erscheint sie erst nach einer entsprechenden Ergänzung in der Synchromatrix.

**Präsentationsmodus starten** öffnet den Rapport mit dunklem Hintergrund und reduzierter Navigation. Pro Schritt erscheinen alle Punkte eines Zugs zum jeweiligen Thema; auch leere Beiträge bleiben sichtbar. Die Reihenfolge entspricht den Abschnitten Rückblick, D+2, D+1 und Varia und innerhalb von PALF jeweils dem Thema, dann Kdo Z, Ambos, Bivio und Canale. Oben zeigen Abschnittsübersicht, Thema, Zug und Beitragszähler die aktuelle Position. Mit Zurück/Weiter oder den Pfeiltasten blättern; Escape beendet die Präsentation. Eigene Punkte lassen sich auch hier ergänzen und bearbeiten. Noch nicht gespeicherte Eingaben bleiben beim Blättern innerhalb der Sitzung erhalten.

Im Präsentationsmodus öffnen **ToDo erstellen** und **ToDo öffnen** ein Popup. Dort lassen sich Aufgabentext, Priorität, Zuweisung sowie Datum und Zeit festlegen beziehungsweise ein vorhandenes ToDo gemäss den bestehenden Aufgabenrechten bearbeiten. Nach dem Speichern bleibt derselbe Beitrag sichtbar. Die üblichen Rollenrechte für Rapportbeiträge gelten weiterhin.

Im Serverbetrieb liegen Rapporte und Stichpunkte in PostgreSQL. Vor dem Start die Migrationen bis **0009** mit `python -m django migrate --settings=kartenserver.settings` anwenden. `GET /api/rapports/` liefert die Datumsübersicht; `GET /api/rapports/?id=<UUID>` den Rapport mit den sichtbaren Punkten. POST unterstützt `create`, `add_point`, `update_point` und `create_todo`. `GET/POST /api/rapport-templates/` lädt beziehungsweise speichert die versionierte Vorlagenkonfiguration. Jeder Punkt hat eine eigene Versionsnummer; konkurrierende Änderungen ergeben HTTP 409. Für die lokale HTML-Vorschau und Gast werden eigene Browserdaten verwendet.

Prüfung: `node --test tests/*.test.cjs`, `python -m django test kartenserver --settings=kartenserver.test_settings` und `python scripts/local_dev.py test` (PostgreSQL einschliesslich paralleler ToDo-Erstellung).

## Gemeinsame Dateiablage

**Dateien an Rapportpunkten:** Über **+ Dateien** bzw. **Dateien (Anzahl)** lassen sich bei eigenen, gespeicherten Rapportpunkten Dateien hochladen; Leser können vorhandene Anhänge herunterladen. Dies funktioniert auch im Präsentationsmodus. Es gelten dieselben 50 MB pro Datei und die unveränderbare Speicherung wie im Share. Der Upload zeigt ausdrücklich: **Die Dateien sind für alle Benutzer im gemeinsamen Share zugänglich, auch bei eingeschränkten Rapporten oder Stichpunkten.** Die Sichtbarkeit der Rapporttexte und die übrigen Rapportrechte bleiben bestehen.

Beim ersten Upload entsteht automatisch **Rapporte → Datum – Titel [Rapportkennung] → Abschnitt → Benutzer → Thema → Beitrag [Punktkennung]**. Die Kennungen halten die Zuordnung eindeutig und stabil; spätere Textänderungen am Punkt verändern den Dateiordner nicht. Der Punkttext wird nicht in den Share-Ordnernamen übernommen. Der Upload wird immer serverseitig dem richtigen Punktordner zugeordnet; ein vom Browser mitgesendeter anderer Zielordner wird ignoriert.

In der **Rapportübersicht** öffnet **Dateien (Anzahl)** pro Rapport eine Liste sämtlicher über seine Punkte hochgeladenen Dateien mit Abschnitt, Benutzer, Thema, Download und **Im Share öffnen**. **Rapportordner im Share** führt zur gemeinsamen Ablage dieses Rapports. **Dateien aktualisieren** lädt den aktuellen Bestand; nach dem Löschen durch die Administration verschwinden die Verknüpfung und der Eintrag in der Übersicht. In einem geöffneten Rapport führt **Dateien dieses Rapports** zu derselben Übersicht.

Migration **0011** ergänzt die Verknüpfungen. Ein Multipart-Upload an `/api/files/` mit `rapportPoint=<UUID>` benötigt Beitragsrechte am eigenen Punkt und legt Datei, Zuordnung sowie die gegebenenfalls neuen Ordner gemeinsam an. Dateiinhalte werden bei einem Datenbankfehler entfernt. `GET /api/rapports/?id=<UUID>&files=1` liefert die Dateiübersicht für zugängliche Rapporte ohne die Texte fremder Stichpunkte. Rapporte enthalten `fileCount` und `filesFolderId`; sichtbare Punkte enthalten `files`. Nach Installation migrieren und den Backend-Server neu starten.

Unter **Dateien** sehen alle angemeldeten 3-PdF-Konten einschliesslich Administration dieselbe Ablage. Jeder kann Ordner und Unterordner erstellen, Dateien hochladen und herunterladen. Der Ordnerpfad führt zurück zu übergeordneten Ordnern; die Suche filtert die Namen im aktuellen Ordner. **Aktualisieren**, das erneute Öffnen der Ablage oder Neuladen zeigt Änderungen anderer Benutzer.

Mehrere Dateien lassen sich auswählen oder in das Upload-Feld ziehen. Jede Datei wird einzeln hochgeladen, maximal **50 MB pro Datei**. Bei einem Teilfehler bleiben bereits gespeicherte Dateien bestehen; noch nicht hochgeladene Dateien bleiben für einen erneuten Versuch ausgewählt. Gleiche Dateinamen erzeugen separate Einträge und überschreiben keine vorhandene Datei. Dateien und Ordner können weder bearbeitet, umbenannt noch verschoben werden. Die Administration kann Dateien und **leere** Ordner nach Bestätigung endgültig löschen.

Migration **0010** ergänzt `SharedFolder` und `SharedFile`. `GET /api/files/?folder=<UUID>` liefert die aktuelle Ordnerebene und ihren Pfad; ohne `folder` die Hauptablage. `POST /api/files/` akzeptiert `multipart/form-data` mit `file` und optional `folder` für einen Upload. JSON-Aktionen sind `create_folder` (mit `name` und optional `folder`), `delete_file` und `delete_folder` (mit `id`, nur Administration). Alle Schreibzugriffe benötigen CSRF. `GET /api/files/<UUID>/download/` prüft die Anmeldung und liefert einen Download mit dem ursprünglichen Dateinamen.

Dateiinhalte liegen geschützt unter `.local/shared-files/`, die Metadaten und die Ordnerstruktur in PostgreSQL. Mit **`PDF3_SHARE_ROOT`** kann ein anderer privater, beschreibbarer Speicherort eingestellt werden. Diesen Ordner niemals über eine öffentliche Media-/Static-Route bereitstellen. Downloads laufen ausschliesslich über den angemeldeten Django-Endpunkt. Im Produktions-Webserver ein Anfragegrössenlimit von beispielsweise **51 MiB** setzen (50 MiB Datei plus Multipart-Overhead); der Upload-Handler begrenzt die tatsächlichen Dateidaten zusätzlich auf 50 MiB. **Datenbank und Dateiordner gemeinsam sichern und wiederherstellen.** Nach Backend-Änderungen den Entwicklungsserver neu starten.

Gast und lokale HTML-Vorschau verwenden dieselbe Oberfläche mit einer separaten Ablage im Browserspeicher (Dateiinhalte in IndexedDB); Rollenwechsel teilen dort dieselben lokalen Inhalte. Diese Vorschau greift nicht auf echte Serverdateien zu.

Prüfung: `node --test tests/*.test.cjs`, `python -m django test kartenserver --settings=kartenserver.test_settings` und `python scripts/local_dev.py test` für PostgreSQL.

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

**Start per Doppelklick:** `3PdF-Start.exe` im Projektordner starten. Die EXE startet PostgreSQL und Django und öffnet die Symbolanmeldung im Standardbrowser. Das Startfenster zeigt das Serverprotokoll und bietet Schaltflächen für DEV und Gast. Beim Schliessen beendet es den selbst gestarteten Django-Prozess. Ein bereits laufender Server wird weiterverwendet und beim Schliessen nicht beendet. PostgreSQL bleibt im Hintergrund verfügbar; zum Beenden `python scripts/local_dev.py stop` verwenden.

Beim lokalen Serverstart werden ausstehende Django-Migrationen automatisch angewendet. Falls eine Migration fehlschlägt, startet der HTTP-Server nicht; die Fehlermeldung steht im Startprotokoll. Nach Änderungen am Launcher-Quelltext die EXE mit `powershell -ExecutionPolicy Bypass -File scripts/build_launcher.ps1` neu erstellen.

Die EXE verwendet die vorhandene Python-Umgebung und die Dateien dieses Projektordners. Sie muss deshalb neben `3PdF-Grundgeruest.html` liegen. Auf diesem PC sind die Voraussetzungen bereits eingerichtet. Die EXE lässt sich mit `powershell -ExecutionPolicy Bypass -File scripts/build_launcher.ps1` aus dem mitgelieferten C#-Quelltext neu erstellen.

- **DEV:** `http://127.0.0.1:8000/dev/` zeigt echte Daten aus der lokalen Datenbank. Oben können alle aktiven Benutzer mit einer zugewiesenen Rolle direkt und ohne Passwort gewechselt werden. Die bisherigen Rollenrechte gelten weiterhin.
- **Gast:** `http://127.0.0.1:8000/gast/` bietet dieselben Funktionsbereiche und Rollen mit Fantasiedaten. Änderungen und Missionsanhänge bleiben separat im Browser gespeichert.

Der lokale Helfer aktiviert den passwortlosen DEV-Wechsel über `PDF3_DEV_VIEWS=1` zusammen mit `PDF3_DEBUG=1`. Die DEV-Endpunkte akzeptieren ausschliesslich lokale Verbindungen. Die normale Serverkonfiguration verwendet weiterhin die Anmeldung. Die Gastansicht benötigt keine Anmeldung.

### Symbolanmeldung

### Zugriff aus WLAN und LAN

`python scripts/local_dev.py serve` und die Start-EXE verwenden den Server auf **0.0.0.0:8000**. Erlaubte Hostnamen und IPv4-Adressen werden aus der lokalen Netzwerkkonfiguration und optional `.local/dev.json` → `lan_hosts` übernommen. Die Netzwerkadressen werden beim Start im Protokoll ausgegeben. Aktuell lautet die WLAN-Adresse **http://192.168.1.156:8000/**; auf der Ethernet-Schnittstelle ist **http://192.168.250.200:8000/** hinterlegt. Bei einer durch DHCP geänderten Adresse die neue Adresse verwenden und den Server neu starten.

Einmalig mit Administratorrechten `scripts/enable_lan.ps1` ausführen. Die Regel `3PdF-LAN-HTTP-8000` erlaubt eingehendes TCP auf Port 8000 ausschliesslich aus lokalen Subnetzen. Eine Router-Portweiterleitung wird dafür nicht benötigt. Andere Geräte müssen den Server-PC im selben Netz erreichen können; Gast-WLANs können Geräte voneinander isolieren. Die Anmeldung verwendet die bestehenden Symbole und Passwörter. Der passwortlose DEV-Wechsel bleibt auf Loopback-Verbindungen beschränkt; PostgreSQL bleibt ebenfalls lokal gebunden.

Die Geräteortung des Browsers benötigt auf anderen Geräten **HTTPS**. Die LAN-Adresse über HTTP erlaubt die übrige Nutzung, aber keine browserseitige Standortfreigabe. Auf dem Server-PC ist die Ortung weiterhin über `http://localhost:8000/` bzw. `http://127.0.0.1:8000/` möglich, sofern Browser und Gerät sie freigeben.

### Anmeldung über taktische Symbole

Die aktualisierte Startdatei mit der Symbolanmeldung liegt unter **3PdF-Start.exe**. Die bisherige `3PdF-Server.exe` war bei der Erstellung geöffnet und wurde daher nicht überschrieben. Neu erstellen: `powershell -ExecutionPolicy Bypass -File scripts/build_launcher.ps1 -OutputName 3PdF-Start.exe`.

Die normale Startseite `/` führt zur Anmeldung unter `/login/`. Zug- bzw. Kompaniesymbol auswählen und im Dialog das Passwort des zugeordneten Kontos eingeben; ein Benutzername muss nicht eingegeben werden. Die Administration ist ebenfalls über eine eigene Kachel erreichbar. Der Button **Logout** beendet die Sitzung per POST und führt zur Symbolauswahl zurück. Die lokale DEV-Ansicht unter `/dev/` bietet weiterhin den ausdrücklich eingerichteten passwortlosen Kontowechsel; Gast bleibt unter `/gast/` erreichbar.

Unter **Administration → Login-Symbole** lassen sich Grundsymbol, Zugehörigkeit, Hierarchiestufe und die Nummern links bzw. rechts unten mit einer Vorschau einstellen. Pro Rolle kann ein konkretes aktives Benutzerkonto zugeordnet werden. Ohne feste Zuordnung verwendet die Anmeldung das erste aktive Konto dieser Rolle in alphabetischer Reihenfolge. Kennwörter werden über die vorhandene Django-Anmeldung geprüft und nicht in der Symbolkonfiguration gespeichert. Die Konfiguration wird gemeinsam in PostgreSQL gespeichert; Änderungen in der Gastansicht dienen nur als lokale Vorschau.

`python scripts/seed_demo.py` erstellt bzw. erneuert den simulierten Testbestand in der echten lokalen Datenbank: pro Zug 1 Lt, 4 Wm/Grfhr und 15 Sdt; Kdo zusätzlich 1 Hptfw und 1 Four. Ambos, Bivio und Canale erhalten je 5 Eagle III; Kdo erhält 2 Duro, 1 Fis Pz, 1 Fis Duro und 2 G-Klassen. Namen, Personenstatus, Fahrzeugzustand, Prozentwerte und Ausbildungsstände werden zufällig erzeugt. Vorhandene Personen ausserhalb dieses Testbestands bleiben erhalten; die bisherigen Personen und Statusabschnitte werden vor dem Import unter `.local/demo-backup-*.json` gesichert. Gast nutzt denselben Generator in einem separaten Browserspeicher.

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

### Eigene SVG-Signaturen · Kapitel 2.1.1

Die Lagekarte verwendet ausschliesslich die eigene SVG-Bibliothek aus `assets/signatures/` und `assets/signatures.js`. Unter **+ Signatur** stehen wenige Formationsvorlagen und einfache Linien-/Flächenwerkzeuge zur Verfügung. Alle Formationsvorlagen öffnen denselben Editor mit den Bestandteilen des Reglements 52.003, Kapitel 2.1.1:

- **A:** Artzeichen, zweites Artzeichen und eigene Angabe im Artzeichen.
- **B:** Ergänzungszeichen, zweites Ergänzungszeichen und eigene ergänzende Angabe.
- **C:** Hierarchiezeichen oder eigenes Hierarchiezeichen.
- **D:** Datum / Zeit; **E:** Ort; **F:** Typisierung / Kaliber.
- **G:** Formationsnummer / -bezeichnung; **H:** vermindert / verstärkt.
- **J:** Bemerkung des Stabes; **K:** ergänzende Information / Sprache.
- **L:** vorgesetzte Stufe; **M:** Stabsindikator.

Zusätzlich sind Zugehörigkeit, Status, Darstellung und Grösse einstellbar. A und B werden innerhalb des Grundzeichens gezeichnet, die übrigen Angaben entsprechend dem Aufbau um das Grundzeichen platziert. Bei aktiviertem Stabsindikator liegt der Kartenanker am Ende des Stabsstrichs. Die Vorlagen sind eine eigene Zeichnungssammlung mit Fokus auf den Aufbau aus 2.1.1; sie bilden nicht sämtliche Signaturen des Reglements ab.

Die Login-Seite verwendet denselben SVG-Renderer. Unter **Administration → Login-Symbole** entsprechen die Nummern links und rechts unten den Feldern G und L; weitere Angaben lassen sich im aufklappbaren Bereich für Kapitel 2.1.1 bearbeiten. DEV speichert die Angaben in PostgreSQL, Gast separat im Browser. Vorhandene Kartenobjekte behalten ihre Geometrien und Beschriftungen; frühere Punktzeichen werden beim Laden als neue allgemeine Formationszeichen dargestellt. Beim nächsten Speichern erhalten sie das neue Format.

Die alte Symbolbibliothek und ihre Kataloge sind entfernt. Das neue Katalogschema wird mit `python scripts/build_signature_catalogue.py` aus dem eigenen Quelltext erzeugt; es wird kein Paketarchiv benötigt. Nach Änderungen am Backend den Server neu starten und die Seite neu laden.

### Taktische Signaturen · Kapitel 3.1–3.4

### Eigene Kartenlayer

In der Lagekarte **Eigenen Kartenlayer erstellen** aufklappen, Namen, Farbe und Sichtbarkeit wählen und **Layer erstellen** anklicken. Der neue Layer wird unmittelbar als aktiver Zeichenlayer ausgewählt. Seine Objekte lassen sich über die Layerliste ein- und ausblenden. Der Ersteller darf zeichnen und bearbeiten; andere berechtigte Konten erhalten Lesezugriff. Sichtbarkeit: **Nur ich**, **Eigener Zug und Kp Kdt** oder beim Kp Kdt zusätzlich **Alle Züge und Kp Kdt**. Private Layer sind ausschliesslich für den Ersteller sichtbar. DEV speichert die Layerkonfiguration in PostgreSQL; Gast im separaten Browserspeicher. Die bestehende Datenbanktabelle für Konfigurationen wird verwendet; eine neue Schema-Migration ist dafür nicht erforderlich.

### Synchromatrix: blaue Linien und aktuelle Zeit

Der Kp Kdt kann unter **BLAU → Neue Linie für** die Kp oder einen Zug auswählen und mit **+ Zeile** eine Linie hinzufügen. Die blauen Linien der Züge sowie der Kp sind einzeln sichtbar und benennbar; Einträge verwenden die gespeicherten Linienkennungen. In Zugansichten sind die eigenen Zuglinien und die Kp-Linien sichtbar.

Eine rote senkrechte Linie markiert die aktuelle Schweizer Ortszeit in der Synchromatrix. Sie aktualisiert sich alle 15 Sekunden sowie beim Einblenden und bei Grössenänderungen. Liegt die aktuelle Zeit ausserhalb des dargestellten Datumsbereichs, wird die Markierung ausgeblendet.

### Bedienung der taktischen Signaturen

Die Galerie bietet zusätzliche Kategorien für Abschnittsgrenzen (3.1), Punktzeichen (3.2), Linienzeichen (3.3) sowie Flächen und Ereignisse (3.4, einschliesslich Schadenlagen und Minen/Ladungen). Die Vorlagen und ihre Seitenreferenzen stehen in `scripts/tactical_catalogue.py`; der eigene Renderer liegt in `assets/tactical-signatures.js`. Die Funktionen verwenden SVG und die vorhandene Leaflet-Karte ohne weitere Symbolbibliothek.

- **Abschnittsgrenzen:** Verlauf setzen, Hierarchie und Verbandsnummern auf beiden Seiten eingeben. Hierarchiezeichen werden zwischen den Schnittpunkten mit anderen sichtbaren Grenzen platziert; die relative Position je Abschnitt ist einstellbar. Zugewiesene Räume können eine verantwortliche Formation enthalten.
- **Punktzeichen:** Unter anderem Führungs-, Anschluss-, Check- und Fixpunkte, Anfangs-/Endpunkte, Logistik- und Patientensammelpunkte. Nummer, Beschriftung, Grösse, Ausrichtung und je nach Vorlage permanent/temporär oder Versorgungsklassen sind bearbeitbar. Ereignisse und Ladungen aus 3.4 werden technisch als gerichtete Punktzeichen geführt.
- **Linienzeichen:** Unter anderem Führungslinien, vordere Linien, Phasen-/Ablauf-/Feuerkoordinationslinien, Transport-/Verschiebungsarten, Angriffe, Aufklärung, elektronische Kriegführung, Hindernisse und befestigte Linien. Zusatzzeichen werden entlang des Verlaufs angeordnet. **Richtung umkehren** kehrt den Verlauf um; **Seite der Zusatzzeichen** wählt die Seite für dafür vorgesehene Darstellungen.
- **Angriffsachse:** Zwei Zwischenziele und ein Angriffsziel gehören zum selben Kartenobjekt. Die Zwischenziele lassen sich über die gelben Rautengriffe entlang der Achse oder über Prozentwerte verschieben; Namen und Zielradius bleiben bearbeitbar. Das Angriffsziel liegt am Ende der Achse.
- **Flächen:** Freie Randpunkte für Räume und Gebiete, zwei gegenüberliegende Ecken für rechteckige Minenfelder, Mittellinie plus Breite in Metern für Streifen/Korridore. Kreise benötigen Zentrum und Randpunkt; Sektoren Zentrum und zwei Randrichtungen. Radius und Öffnungswinkel können auch im Formular geändert werden. Der Sektor öffnet im Uhrzeigersinn. Innenmuster werden auf die Fläche begrenzt; Randzeichen folgen der Kontur.

Die GeoJSON-Geometrie enthält die abgeleitete Kartenform. Zusätzlich werden die ursprünglichen Stützpunkte und Parameter gespeichert, damit Kreise, Sektoren, Korridore und zusammengesetzte Achsen nach dem Neuladen weiterbearbeitet werden können. Abstände und Zusatzzeichen in Pixeln bleiben bei Zoomwechseln lesbar; Radius, Zielradius und Breiten beziehen sich auf Meter. DEV und Gast verwenden dieselben Werkzeuge mit ihrer jeweiligen Speicherung.

In der Lagekarte zeigt **Mein Standort** nach der Standortfreigabe einen blauen Punkt mit Genauigkeitskreis an und zentriert die Karte darauf. Die Geräteposition wird laufend aktualisiert. Erneutes Anklicken zentriert die Karte und aktiviert das Folgen der Position. Manuelles Verschieben der Karte pausiert die Zentrierung. **Standort ausblenden** entfernt die Anzeige und beendet den Standortzugriff; beim Verlassen der Lagekarte wird die laufende Abfrage ebenfalls beendet. Die Position bleibt nur im Arbeitsspeicher der geöffneten Seite und wird nicht an die Anwendungsdatenbank übertragen. Standortzugriff benötigt die Freigabe im Browser, aktivierte Standortdienste des Geräts und HTTPS oder einen lokalen Zugriff über `localhost` bzw. `127.0.0.1`. Eingebettete Browseransichten können den Zugriff blockieren; in diesem Fall die Seite direkt in einem eigenen Browserfenster öffnen. Die Anzeige verwendet die Position des Geräts mit einem blauen Punkt und einem Genauigkeitskreis. Eine schnelle erste Position und eine genauere laufende Standortabfrage werden kombiniert. Ein Neuzeichnen derselben Kartenansicht beendet diese Abfrage nicht.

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

- Fahrzeuge und Material erhalten ergänzende Fantasiedaten: Zustände, Tank-/Munitions-/Materialwerte, Besatzung und beispielhafte Verlustmaterialpositionen sowie Schlüsselsysteme und Schlüsselgüter mit plausiblen Beständen, Ausfällen und Verbrauch. Bestehende Angaben bleiben erhalten. Die Gastvorschau ergänzt fehlende Daten einmal pro Einheit; neu angelegte Gast-Detachemente erhalten ebenfalls Beispiele. **`python scripts/seed_logistics.py`** ergänzt die echten Serverdaten für die vier bisherigen Einheiten und alle bestehenden Detachemente, ohne Personen zu verändern. Vorherige Fahrzeug- und Materialabschnitte werden unter `.local/logistics-backup-*.json` gesichert.
- Unter **Administration → Detachemente** werden zusätzliche Einheiten mit Namen (maximal 16 Zeichen), Zugehörigkeit (eigene Kräfte / Gegner in U), eigenem Passwort und Sichtbarkeit für Kp Kdt und/oder Admin erstellt. Der Name bleibt nach dem Erstellen unverändert. Das Konto erscheint automatisch als Symbol auf der Loginseite; die Darstellung wird unter **Login-Symbole** gestaltet. Ein leeres Passwortfeld beim Bearbeiten behält das bestehende Passwort.
- Detachemente bearbeiten ihre eigene Statusübersicht, Personen, Fahrzeuge, Synchromatrix und Kartenlayer. Personen werden unter **Konfiguration → Personen** erfasst. Die Arbeitsbereichsauswahl öffnet freigegebene Detachemente für Kp Kdt und Admin lesend. Detachementdaten erscheinen weder in Rapporten und deren Teilnehmerauswahl noch in den Kp-Bestands- und Ausbildungssummen. «Alle Z» bleibt auf die bisherigen vier Einheiten beschränkt.
- **Detachemente → Personen und Fahrzeuge zuteilen** verschiebt einzelne Personen oder Fahrzeuge zwischen einem Detachement und einer anderen Einheit. Stammeinheit, Personenidentität und Fahrzeugdetails einschliesslich Verlustmaterial bleiben erhalten. Die gleiche Funktion teilt sie zurück. Nicht mehr passende Besatzungsplätze werden freigegeben; gleichzeitige Änderungen werden über Versionsstände abgefangen. Gastvorschau und Serverdaten führen getrennte Detachemente und Zuteilungen. In der Gastvorschau bleibt der Benutzerwechsel ohne Passwort.
- Die Migration **0012_detachments** ergänzt die Einheitenverwaltung und die Stammeinheit bestehender Personen. Sie entfernt die bisherigen Datenbankbeschränkungen auf vier feste Einheitsnamen; die API prüft weiterhin Einheitszuordnung und Zugriffsrechte.
- Die Synchromatrix zeigt den Blockstatus durch Füllmuster: Geplant schraffiert, In Arbeit gepunktet, Abgeschlossen flächig und Abgebrochen kreuzschraffiert. Eine Legende erklärt die Muster; Tooltip und barrierefreie Beschriftung enthalten weiterhin den Status.
- Jedes Fahrzeug kann eine Verlustmaterialliste mit Bezeichnung, ganzer Stückzahl und Bemerkung führen. Positionen werden im Fahrzeugdialog hinzugefügt oder entfernt und zusammen mit dem Fahrzeug gespeichert. Die Kp-Übersicht zeigt die Listen lesend. Bestehende Fahrzeuge beginnen mit einer leeren Liste; eine Datenmigration ist nicht erforderlich.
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
