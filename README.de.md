# Systemdesign-Lab mit Docker Compose: Load Balancer, Cache und Warteschlange unter Last gemessen

[English](README.md) | [Français](README.fr.md) | [Español](README.es.md) | [日本語](README.ja.md) | [Deutsch](README.de.md)

[![check](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml/badge.svg)](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml)

Ein fertiges Lab für den Unterricht, von der [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning), auf der Schulen, Berufsschulen und Hochschulen allen Lernenden eigene Datenbanken, Container und ein Terminal im Browser geben. Es lehrt Systemdesign durch Messen: das Back-End eines kleinen Shops, mit nginx als Load Balancer vor zwei Kopien eines Webdienstes, einer absichtlich langsamen Datenbank, einem Valkey-Cache und einer Warteschlange mit einem Worker, dazu ein Lastgenerator, der Anfragen pro Sekunde, p50-, p95- und p99-Latenz und Fehler ausgibt. Die Lernenden fügen eine zweite Kopie hinzu, stoppen eine, schalten den Cache ein und verlagern langsame Arbeit in eine Warteschlange, und sehen, was jede Änderung mit den Zahlen macht.

Es ist eine einzige `docker-compose`-Datei, `compose.yaml`, und sie läuft auf Ihrem eigenen Rechner genauso wie auf der Plattform, wo alle Lernenden eine private Kopie ohne Weg ins Internet bekommen. Beim Start wird außer den drei festgelegten Images nichts heruntergeladen.

## Was drin ist

Sechs Dienste aus drei offiziellen Images (`nginx:1.27.5-alpine`, `python:3.12.15-alpine`, `valkey/valkey:8.1.10-alpine`), zusammen 352 MB Speicher. Die Entrypoints schreiben jede Datei aus festem Text, nur mit der Standardbibliothek von Python; `src/` enthält dieselben Dateien zum Lesen, und `test/check.sh` prüft, dass sie übereinstimmen.

- `lb`, nginx, verteilt die Anfragen abwechselnd auf `app1` und `app2` (Round Robin). Er schlägt den Namen jeder Kopie alle zwei Sekunden neu nach, sodass eine gestartete Kopie auch mit einer neuen Adresse zurückkommt. Eine gestoppte Kopie fällt nicht heraus: nginx behält ihre letzte Adresse und probiert sie alle paar Sekunden erneut, und jeder Versuch wartet eine Sekunde, bevor die Anfrage an die andere Kopie geht.
- `app1` und `app2`, zwei Kopien von `app.py`. Eine Kopie beantwortet eine Anfrage nach der anderen, braucht für jede 20 ms und sagt, welche Kopie geantwortet hat.
- `db`, `db.py`, eine Datenbank mit 20 Artikeln, bei der jeder Lesezugriff 100 ms wartet.
- `cache`, Valkey, für Cache-Aside-Lesezugriffe mit einer Lebensdauer (TTL) und als Warteschlange.
- `worker`, verschickt die Bestellbestätigung jeder Bestellung aus der Warteschlange (je 500 ms) und enthält `load.py`, den Lastgenerator, und `ctl.py`, die Schalter für Cache, TTL und Warteschlange.

## Was es zeigt

Auf einem Rechner gemessen; Ihre Zahlen schwanken von Lauf zu Lauf ein wenig.

```bash
docker exec worker python3 load.py --to http://app1:8000
```

Eine Kopie: 80 Anfragen, je 4 gleichzeitig, etwa 8 pro Sekunde mit einem p50 von etwa 500 ms, weil jede Anfrage auf die vor ihr wartet.

```bash
docker exec worker python3 load.py
```

Zwei Kopien hinter `lb`: `answered by: app1 40, app2 40`, etwa 16 pro Sekunde, p50 etwa 250 ms. Nach `docker stop app2` und ein paar Sekunden beantwortet `app1` denselben Lauf allein, mit `errors: 0`, auch wenn ein paar Anfragen etwa eine Sekunde warten, weil nginx die gestoppte Kopie noch probiert. Das p99 liegt dann über einer Sekunde. Mit `python3 ctl.py cache on` fallen die Lesezugriffe auf die Datenbank von 80 auf 20 und dann auf 0, und ein in der Datenbank geänderter Preis kommt aus dem Cache noch alt zurück, bis die TTL abläuft. Mit `python3 ctl.py queue on` antworten Bestellungen, die etwa 1.050 ms dauerten, in etwa 45 ms, und `docker logs worker` zeigt, wie die Bestätigungen verschickt werden.

## Auf der Plattform

Die Plattform gibt allen Lernenden eine eigene Kopie des Labs im Browser, mit einem Terminal daneben. Das Terminal hat `curl`, also fragt `curl http://lb/item/3` sofort einen Artikel ab, und `docker exec worker python3 load.py` startet den Lastgenerator.

**Zum Ausprobieren:** Öffnen Sie die [Container-Seite](https://mitsurutech.co.uk/container), suchen Sie dieses Lab unter **Sample labs** und drücken Sie Start. Ein kostenloses Konto ist nötig.

**Als Aufgabe für eine Klasse:**

1. Legen Sie in Ihrem Modul eine Aufgabe vom Typ **Lab** an und wählen Sie **In a GitHub repository**.
2. Geben Sie `https://github.com/mitsurutech/lab-sysdesign-lab` mit dem Branch `main` an. Die Compose-Datei ist die Standarddatei `compose.yaml`. Forken Sie das Repository zuerst, wenn Sie es ändern möchten, zum Beispiel um die Datenbank langsamer zu machen.
3. Veröffentlichen Sie. Jede Kopie startet von dem veröffentlichten Commit, sodass eine spätere Änderung hier ein bereits gestelltes Lab nicht verändert.

Die [Handbuchseite zum Systemdesign-Lab](https://mitsurutech.co.uk/de/help/lab-sysdesign-lab) und der [Leitfaden zu Container-Labs](https://mitsurutech.co.uk/de/help/labs) decken den Rest ab. Die passende Grundlagenlektion ist [System Design Basics](https://mitsurutech.co.uk/de/resources/basics/system-design-basics), ohne Konto lesbar. Noch kein Konto für Ihre Einrichtung? [Das erste Jahr ist kostenlos](https://mitsurutech.co.uk/de/pricing) für bis zu 50 Lernende, und [die Anmeldung](https://mitsurutech.co.uk/signup) braucht nur eine E-Mail-Adresse.

## Auf dem eigenen Rechner

Sie brauchen Docker mit dem Compose-Plugin.

```bash
docker compose -f compose.yaml -f local.yaml up
```

Dann startet in einem zweiten Terminal `docker compose exec worker python3 load.py` den Lastgenerator, und `curl http://127.0.0.1:8080/item/3` fragt den Load Balancer nach einem Artikel. `local.yaml` veröffentlicht den Port des Load Balancers nur auf `127.0.0.1`, also ist er nur von Ihrem eigenen Rechner aus erreichbar. Mit `Strg+C` stoppen, mit `docker compose -f compose.yaml -f local.yaml down -v` entfernen.

## Was in einem Lab nicht geht

Das Lab hat keinen Weg ins Internet, also lässt sich nichts installieren oder herunterladen. **Nichts wird gespeichert**: Beim Stoppen gehen alle Dateien verloren, also kopieren Lernende ihre Arbeit vorher heraus. Die Datenbank und die Bestätigungen sind absichtlich langsam, durch feste Wartezeiten, damit die Zahlen die Wirkung jeder Änderung zeigen und nicht, wie schnell ein echter Shop wäre. Der Kommentar am Anfang von `compose.yaml` sagt, was das Lab ist und was abzugeben ist.

## Das Lab prüfen

`test/check.sh` startet das Lab so, wie der Runner der Plattform jeden Dienst startet (alle Capabilities entfernt, `no-new-privileges`, ein Prozesslimit, Speicherlimits und kein Weg ins Internet), und prüft dann, was jeder Befehl ausgibt: welche Kopie geantwortet hat, die Fehler, die Lesezugriffe auf die Datenbank und die Preise genau, die Zeiten nach ihrem Verlauf. Es braucht Docker und läuft bei jedem Push, das ist das Abzeichen oben.

```bash
test/check.sh
```

## Lizenz

Dieses Werk steht unter [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.de). Sie dürfen es zum Lernen und Lehren teilen und bearbeiten, wenn Sie Mitsuru Technologies Ltd nennen, es nicht kommerziell nutzen und alles, was Sie daraus machen, unter derselben Lizenz teilen. Der vollständige Text steht in der Datei `LICENSE`.

## Über

Erstellt von [Mitsuru Technologies](https://mitsurutech.co.uk) für die [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning): Python, Java, Go, Node, SQL und Linux im Browser für Schulen und Berufsschulen, mit Container-Labs, aus GitHub bereitgestellten Web-Apps und Quizzen, die sich selbst korrigieren. Code ohne Konto ausprobieren im [Playground](https://mitsurutech.co.uk/playground).

Weitere Labs: [lab-valkey](https://github.com/mitsurutech/lab-valkey), [lab-kafka](https://github.com/mitsurutech/lab-kafka), [lab-harden-nginx](https://github.com/mitsurutech/lab-harden-nginx), [lab-observability](https://github.com/mitsurutech/lab-observability).
