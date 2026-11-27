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

4. Unter `/admin/` die Gruppen **Kp Kdt**, **Kdo Z**, **Ambos**, **Bivio** und **Canale** anlegen. Zugkonten erhalten genau eine Zuggruppe, Kdt-Konten die Gruppe **Kp Kdt**. Ein reines Administratorkonto erhält die Kontoverwaltung über den Django-Admin. Die Anwendung liegt unter `/`.

Die öffentliche swisstopo-Karte und die Leaflet-Bibliothek werden im Browser geladen. Die eigenen Kartenobjekte kommen vom 3-PdF-Server. Die Browseransicht im Serverbetrieb verwendet die serverseitig ermittelte Rolle.
