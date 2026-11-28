# 3 PdF – Lagekarte

Die HTML-Datei kann als lokaler Prototyp geöffnet werden. Dort werden Karteneinträge im Browserspeicher abgelegt. Im Serverbetrieb lädt und speichert die Lagekarte die Daten über Django in PostgreSQL. Die anderen Ansichten sind weiterhin lokale Prototypen mit Beispieldaten.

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

## KADAS-Layer importieren

In KADAS die gewünschten Layer als KML oder KMZ exportieren. In der Lagekarte **KADAS-Layer importieren** öffnen und die Datei auswählen. Jeder Import erscheint unter **Sichtbare Layer** als eigener, ein- und ausblendbarer Layer mit Schreibschutz. Wer den Import sehen darf, richtet sich nach der Zug- oder Kp-Rolle des importierenden Kontos.

Der Import übernimmt Namen, Punkte, Linien und Flächen ohne Innenringe. Raster, Bilder, KML-Formateinstellungen und MSS/MilX-Signaturen werden nicht übernommen. Pro Import sind maximal 500 Kartenobjekte zulässig.

Die Bezeichnung von Karteneinträgen ist freiwillig. Beschriftet werden nur Einträge mit einem Namen.

## Swisstopo-Layer per URL hinzufügen

In der Lagekarte **Swisstopo-Layer per URL** öffnen. Unterstützt werden vollständige Links von [map.geo.admin.ch mit Layer-Parameter](https://docs.geo.admin.ch/map-viewer/url-parameters.html#layer-parameters), WMS-Links mit `LAYERS` und WMTS-Kachel-URLs in EPSG:3857. Die hinzugefügten Layer erscheinen unter **Sichtbare Layer** und werden im aktuellen Browser gespeichert.

## Übergabe für die nächste KI-Session

### Starten

- **HTML-Vorschau:** `3PdF-Grundgeruest.html` direkt im Browser öffnen. Oben können **Kdo Z**, **Ambos**, **Bivio**, **Canale** und **Kp-Kommandant** ausgewählt werden. Die Eingaben der Vorschau liegen im Browserspeicher. Leaflet und die swisstopo-Kacheln benötigen Internetzugriff.
- **Django:** Die Schritte unter [Server vorbereiten](#server-vorbereiten) ausführen. Das Repository-Verzeichnis ist das Arbeitsverzeichnis für die Django-Befehle. Den Entwicklungsserver per `python -m django runserver --settings=kartenserver.settings` starten und `http://127.0.0.1:8000/` öffnen. Direkt danach die Rollen mit getrennten Konten für **Kdo Z** und **Kp Kdt** prüfen.

### Stand

- `3PdF-Grundgeruest.html` enthält die gesamte Oberfläche. Die Statusübersicht zeigt alle gewählten Abschnitte auf einer Seite. Dort werden Meldungen und Funknetze pro Zug erfasst. Funknetze und Fahrzeuge haben jeweils einen eigenen Änderungszeitpunkt.
- In der Mittelübersicht gibt es vier Fahrzeuge pro Zug. Tank, Munition und Material sind Prozentwerte mit einstellbarer roter Warnschwelle. Für die Besatzung werden Personen aus dem jeweiligen Zug ausgewählt.
- Auf der Lagekarte öffnet **+ Signatur** eine durchsuchbare Galerie mit Fixpunkt, Abschnittsgrenze, eigener Aufklärungsformation und freien Formen. Die Auswahl bestimmt, wie viele Stützpunkte zu setzen sind und welche Angaben erfasst werden. Der gemeinsame Signaturkatalog steht als JSON im HTML und wird auch von der Django-API gelesen. Bestehende Signatur-IDs bleiben gültig. Zeichenlayer und sichtbare Layer sind getrennt. **RED** und **BLUE** zeigen der Kp die Objekte aus den zugehörigen Zuglayern.
- `kartenserver/urls.py` enthält die Rollenauflösung sowie `/api/session/` und `/api/map/`. Der Kp Kdt kann **General** bearbeiten. Zugkonten einschliesslich **Kdo Z** bearbeiten ihre eigenen Layer. Im Serverbetrieb speichert Django die Kartenobjekte über `kartenserver/models.py` in der Datenbank. Statusübersicht, Mittelübersicht, Synchromatrix und die übrigen Eingaben verwenden weiterhin den Browserspeicher.

### Geprüft und pendent

- Mit JavaScript-Funktionstests wurden unter anderem Zugrechte, Status- und Fahrzeugdaten, Zeitstempel sowie die Layer- und Signaturauswahl geprüft. Die Django-Karten-API wurde mit einer temporären SQLite-Testdatenbank geprüft, einschliesslich getrennten Sitzungsrollen und Schreibrechten.
- Der End-to-End-Test mit einem laufenden PostgreSQL-Server und echten Konten steht aus. Dafür nach den Migrationen mit **Kdo Z** und **Kp Kdt** anmelden, ein Testobjekt mit Signatur zeichnen, neu laden und die Anzeige im Kp-Sammellayer prüfen.
- Der visuelle Browsertest der aktuellen Lagekarte und der mobilen Statusübersicht steht aus. Besonders prüfen, wie sich dauerhafte Beschriftungen bei verschiedenen Zoomstufen und nahe beieinanderliegenden Objekten verhalten.
