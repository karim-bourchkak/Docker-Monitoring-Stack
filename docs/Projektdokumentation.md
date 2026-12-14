# Projektdokumentation: Dockerisiertes Monitoring-Labor

| | |
|---|---|
| **Projektart** | Portfolio- und Lernprojekt, private Laborumgebung |
| **Bezug** | Fachinformatiker für Systemintegration |
| **Bearbeitungszeitraum** | 12.–14.12.2026 |
| **Technischer Schwerpunkt** | Containerisierung, Netzwerktrennung, Monitoring, Alerting, TLS, Image-Scan |
| **Ergebnis** | lauffähiger Stack mit neun Containern, 12 bestandenen Tests, 4/4 Scrape-Zielen, nachgewiesener Alarmzustellung und geprüften Images |
| **Kurzdokumentation** | [README](../README.md), [Verifikationsausgabe](Verifikation.md) |

## 1. Projektbezeichnung

**Dockerisiertes Monitoring-Labor** – eine Flask-Webanwendung mit MySQL hinter
nginx, überwacht von Prometheus, node_exporter, einem selbst entwickelten
Ping-Exporter und Grafana. Prometheus übergibt Alarme an einen Alertmanager, der
sie per Webhook an einen eigenen Empfänger zustellt. nginx veröffentlicht alle
Oberflächen über HTTPS und schützt Prometheus sowie Alertmanager mit Basic Auth.
Der gesamte Stack wird mit Docker Compose gestartet und ist so konfiguriert, dass
Datenquelle, Dashboard und Alarmregeln beim Start automatisch vorhanden sind.

Das Projekt führt vier frühere Einzelübungen zusammen:

1. eine Flask-Demo ohne Datenbank und ohne Dokumentation,
2. einen Prometheus/Grafana-Aufbau, der nur sich selbst überwachte,
3. ein Windows-Ping-Skript, das Ergebnisse nur auf der Konsole ausgab,
4. ein nginx/MySQL-Beispiel mit ungenutzter Datenbank und fest eingebautem
   Passwort.

Statt diese Fragmente getrennt zu veröffentlichen, entstand ein
zusammenhängender Stack mit echten Abhängigkeiten, Tests und nachvollziehbaren
Betriebsgrenzen.

## 2. Ausgangssituation

Die vier Ausgangsprojekte waren technisch zu dünn für ein Portfolio:

- Zusammen rund 40 Zeilen Anwendungscode, keine Tests, keine READMEs.
- Der Monitoring-Aufbau überwachte ausschließlich Prometheus selbst. Es fehlten
  Host-Metriken, echte Ziele und Alarmregeln.
- Das Ping-Skript war an Windows und `os.system` gebunden und lieferte keine
  maschinenlesbaren Werte.
- Im nginx/MySQL-Beispiel war MySQL zwar gestartet, wurde aber von der
  Anwendung nicht verwendet. Zusätzlich lag ein Klartext-Passwort im
  Repository, und deutsche Umlaute waren durch fehlerhafte Kodierung zerstört.

Einzelne Screenshots hätten diese Schwächen nur verdeckt. Deshalb wurden die
Projekte nicht separat veröffentlicht, sondern in einem neuen, ehrlichen
Gesamtprojekt zusammengeführt. Die alten Ordner bleiben als Archiv erhalten.

## 3. Zielsetzung

Das Projekt soll zeigen, dass ein mehrschichtiger Dienst nicht nur „läuft“,
sondern auch **beobachtbar**, **prüfbar** und **reproduzierbar** betrieben wird.

Konkrete Ziele:

- Eine Webanwendung mit echter Datenbankanbindung und Persistenz.
- Klare Netztrennung: Datenbank im internen Netz, Webzugang nur über nginx.
- Metriken aus drei Perspektiven: Anwendung, Host und Netzwerk.
- Ein Dashboard, das ohne manuelle Klicks nach dem Start verfügbar ist.
- Alarmregeln, die einen echten Ausfall sichtbar machen.
- Automatisierte Tests und ein wiederholbares Abnahmeskript.
- Dokumentation der Grenzen statt einer Darstellung als Produktivsystem.

Nicht Ziele waren: Hochverfügbarkeit, Mandantenfähigkeit, ein echter
Kundennutzen oder der Betrieb mit sensiblen Daten.

## 4. Projektumfeld und Rahmenbedingungen

| Rahmenbedingung | Ausprägung |
|---|---|
| Arbeitsplatz | privater Rechner, Windows 11 |
| Containerlaufzeit | Docker Desktop mit WSL2 |
| Docker-Version | Client und Server 29.9.1 |
| Compose-Version | v5.6.0 |
| Programmiersprachen | Python 3.11.9, Konfiguration in YAML/JSON, PowerShell für das Prüfskript |
| Netzwerk | lokaler Rechner, Internetzugang für öffentliche Ping-Ziele |
| Daten | ausschließlich synthetische Besuche der Testseite |
| Auftraggeber | keiner; eigenständiges Lernprojekt |

Die Umgebung ist bewusst lokal. Es gibt keine Firmeninfrastruktur, keine
Domänenrichtlinien und keine personenbezogenen Daten. Dadurch sind Experimente
mit Ports, Netzen und Containern gefahrlos möglich.

## 5. Projektorganisation und Zeitplan

Das Projekt wurde allein bearbeitet. Eine formale Zeiterfassung gab es nicht;
die folgende Einteilung beschreibt die tatsächliche Reihenfolge, nicht
nachträglich erfundene Stundenzahlen.

| Phase | Inhalt | Ergebnis |
|---|---|---|
| Analyse | alte Projekte sichten, Schwachstellen notieren, Zielbild festlegen | Entscheidung für einen zusammengeführten Stack |
| Konzeption | Dienste, Netze, Ports, Metriken und Alarmideen festlegen | Architektur und Dateistruktur |
| Aufbau | Anwendung, Proxy, Exporter, Prometheus, Grafana, Compose | lauffähiger Stack |
| Inbetriebnahme | Build, Start, Fehleranalyse | neun Container, alle Ziele erreichbar |
| Sicherheit und Alerting | TLS, Basic Auth, Grafana-Login, Alertmanager, Webhook-Empfänger | HTTPS erzwungen, Alarme zugestellt |
| Test | pytest, Endpunkte, Scrape-Ziele, Alarmfall, Image-Scan, CI | 12 Tests und 17 Abnahmeprüfungen |
| Dokumentation | README, Projektdokumentation, Verifikationsausgabe | veröffentlichungsfähiges Repository |

Arbeitsweise: kleine, überprüfbare Schritte. Nach jeder Änderung wurde der
Zustand mit `docker compose ps`, den HTTP-Endpunkten und den Prometheus-Zielen
kontrolliert. Vermutungen wurden durch Ausgaben belegt, nicht als Ergebnis
angenommen.

## 6. Anforderungsanalyse

### Funktionale Anforderungen

| ID | Anforderung | Priorität | Nachweis |
|---|---|---|---|
| F1 | Webseite über nginx auf Port 8080 erreichbar | muss | T4 |
| F2 | Jeder Seitenaufruf wird in MySQL gespeichert | muss | T4, `app_visits_total` |
| F3 | Anwendung meldet Datenbankfehler, ohne abzustürzen | muss | Fehlerbehandlung, T5 |
| F4 | Prometheus scraped Anwendung, Host, Ping-Exporter und sich selbst | muss | T7 |
| F5 | Grafana zeigt ein provisioniertes Dashboard | muss | T8, Screenshot |
| F6 | Alarm bei nicht erreichbarem Ziel | muss | T11 |
| F7 | Alarm bei fehlender Datenbankverbindung | soll | Regel vorhanden |
| F8 | Alarm bei hoher CPU-Last | soll | Regel vorhanden |
| F9 | Wiederholbares Prüfskript für die Abnahme | soll | `scripts/verify.ps1` |
| F10 | Automatisierte Tests für App und Exporter | muss | T9, T10 |
| F11 | Oberflächen über HTTPS erreichbar | muss | T13, T14 |
| F12 | Prometheus und Alertmanager ohne Login nicht nutzbar | muss | T13 |
| F13 | Alarme werden an einen Empfänger zugestellt | muss | T11, T12 |

### Nicht funktionale Anforderungen

| ID | Anforderung | Umsetzung |
|---|---|---|
| NF1 | Reproduzierbarer Start mit einem Befehl | `docker compose up -d --build` |
| NF2 | Keine Geheimnisse im Repository | `.env` und `secrets/` ignoriert, `.env.example` mit Platzhaltern |
| NF3 | Datenbank nicht vom Host erreichbar | kein Port-Mapping, internes Backend-Netz |
| NF4 | Dienste starten in der richtigen Reihenfolge | Healthchecks und `depends_on` |
| NF5 | Konfiguration als Code | YAML, JSON und Dockerfiles im Repository |
| NF6 | Nachvollziehbare Dokumentation | README, Projektdokumentation, Verifikationsausgabe |
| NF7 | Geringe Ressourcenlast im Leerlauf | kleine Images, ein App-Worker, 15-Sekunden-Intervall |
| NF8 | Zugriff auf die Oberflächen nur authentifiziert | Basic Auth für Prometheus/Alertmanager, Grafana-Login |
| NF9 | Images reproduzierbar pinnen und auf Schwachstellen prüfen | Version plus `sha256`-Digest, Trivy-Scan in der CI, aktuelle Basis-Distribution |

## 7. Entwurf und Architektur

### Datenfluss

1. Der Browser ruft `https://localhost:8443` (oder HTTP auf `8080`) auf.
2. nginx beendet TLS und leitet die Anfrage an `app:5000` weiter.
3. Die App schreibt einen Datensatz in die Tabelle `visits` und liest die
   Gesamtzahl sowie die letzten Zeitstempel.
4. Die App aktualisiert ihre Prometheus-Metriken.
5. Prometheus scraped die App alle 15 Sekunden und speichert die Zeitreihen.
6. Grafana fragt Prometheus per PromQL ab und zeigt die Werte im Dashboard.
7. Die Alert-Regeln werden ebenfalls alle 15 Sekunden ausgewertet.
8. Ein ausgelöster Alarm geht an den Alertmanager und wird von dort per Webhook
   an `alert-sink` zugestellt; der Empfänger protokolliert Status und Labels.

### Netztrennung

```text
Browser
  │ 8080/8443          │ 9090/9093              │ 3000
  ▼                    ▼                       ▼
nginx (TLS, Auth) ── frontend ── app      prometheus ── grafana
  │                              │              │
  ├── monitoring ────────────────┼──────────────┤
  │                              │              ├── alertmanager ── alert-sink
  │                              │ backend      ├── node-exporter
  │                              ▼              └── ping-exporter
  │                            mysql
  └── monitoring (Prometheus/Alertmanager/Grafana)
```

| Netz | Mitglieder | Begründung |
|---|---|---|
| `frontend` | nginx, app | Nur der Proxy darf die App direkt ansprechen. |
| `backend` | app, mysql | Datenbankverkehr bleibt intern; `internal: true` verhindert ausgehenden Verkehr. |
| `monitoring` | app, prometheus, alertmanager, alert-sink, node-exporter, ping-exporter, grafana, nginx | Prometheus muss alle Ziele erreichen; nginx veröffentlicht die Oberflächen und braucht dafür Zugang zu den Diensten. |

nginx liegt zusätzlich im Monitoring-Netz, weil es die Oberflächen von
Prometheus, Alertmanager und Grafana als einziger Zugang nach außen
veröffentlicht. Die Dienste selbst haben keine Host-Ports; der Zugriff ist auf
den Proxy beschränkt.

### Zentrale Entwurfsentscheidungen

| Entscheidung | Begründung | Verworfene Alternative |
|---|---|---|
| Pull-Monitoring mit Prometheus | Ziele bleiben passiv, `up` macht Ausfälle direkt sichtbar | Push-Gateway |
| Eigener Ping-Exporter | ersetzt das alte Skript, liefert echte Zeitreihen | Ping per Cron und Textlog |
| Provisioning per Datei | Dashboard und Datenquelle sind versioniert und sofort da | manuelles Einrichten in der Oberfläche |
| Alertmanager mit Webhook-Empfänger | Zustellung ist real prüfbar, ohne externe Zugangsdaten | nur Prometheus-Oberfläche |
| TLS und Basic Auth über nginx | alle Oberflächen über einen Zugangspunkt geschützt | TLS in jedem Dienst einzeln |
| Selbstsigniertes Zertifikat | keine CA und keine Geheimnisse im Repository nötig | Zertifikat einchecken oder manuell verteilen |
| Getrennte Netze | Minimale Rechte, klare Datenflüsse | ein gemeinsames Bridge-Netz |
| Non-root-Benutzer | reduziert Rechte im Container | root in allen Containern |
| Teststufe im Dockerfile | Tests laufen in derselben Umgebung wie die Anwendung | Tests nur auf dem Host |
| CI in GitHub Actions | Tests und Compose-Prüfung laufen bei jedem Push | nur lokale Teststufe |
| Version plus Digest | Image-Bytes sind reproduzierbar, Tags können sich nicht unbemerkt verschieben | nur Tag-Pinning |
| Trivy-Scan der eigenen Images | behebbare HIGH/CRITICAL-Treffer stoppen die CI | Scan nur manuell oder gar nicht |
| Sicherheitsupdates im Build | Basis-Distribution wird beim Build aktualisiert | veraltete Basis-Images übernehmen |

## 8. Komponenten und Konfiguration

| Komponente | Version | Konfiguration | Besonderheit |
|---|---|---|---|
| MySQL | 8.0.46 (Digest) | `docker-compose.yml` | Volume, eigener Benutzer, Healthcheck über `mysqladmin ping` |
| Flask-App | Python 3.11 (Digest) | `app/app.py` | Verbindungs-Timeouts, idempotentes Schema, drei Metriken |
| Gunicorn | 23.0.0 | Dockerfile-CMD | ein Worker, vier Threads, Access-Log auf stdout |
| nginx | 1.27-alpine (Digest) + OpenSSL | `nginx/nginx.conf` | TLS-Terminierung, Basic Auth, Proxy-Timeouts, Security-Header |
| Prometheus | v3.17.0 (Digest) | `prometheus/prometheus.yml` | vier Scrape-Jobs, Alertmanager-Ziel, 15 Tage Retention |
| Alertmanager | v0.35.1 (Digest) | `alertmanager/alertmanager.yml` | Gruppierung, Webhook-Zustellung, `send_resolved` |
| alert-sink | Eigenbau | `alert-sink/app.py` | Webhook-Empfänger, Statusprotokoll, Healthcheck |
| node_exporter | v1.13.1 (Digest) | Compose-Command | liest `/proc`, `/sys` und `/` des Linux-Kontexts |
| Ping-Exporter | Eigenbau | `ping-exporter/exporter.py` | ICMP, RTT-Parsing, Port 9101, `NET_RAW` |
| Grafana | 12.4.17 (Digest) | Provisioning + JSON | Datenquelle `prometheus`, Ordner `Monitoring-Labor`, Login Pflicht |
| Prüfskript | PowerShell 5+ | `scripts/verify.ps1` | Endpunkte, TLS, Login, Ziele, Containerstatus |

### Metriken

| Metrik | Typ | Bedeutung |
|---|---|---|
| `app_http_requests_total` | Counter | Anfragen nach Methode, Pfad und Status |
| `app_db_up` | Gauge | 1, wenn die Datenbank erreichbar ist, sonst 0 |
| `app_visits_total` | Gauge | Anzahl der in MySQL gespeicherten Besuche |
| `ping_up` | Gauge | 1, wenn das Ziel per ICMP antwortet |
| `ping_rtt_seconds` | Gauge | gemessene Round-Trip-Zeit |
| `ping_check_duration_seconds` | Gauge | Dauer der Prüfung |
| `up` | Gauge | Ergebnis des letzten Scrapes (Prometheus-Standard) |

### Alarmregeln

| Regel | Ausdruck | Wartezeit | Bedeutung |
|---|---|---|---|
| `InstanceDown` | `up == 0` | 1 m | ein Scrape-Ziel ist ausgefallen |
| `DatenbankNichtErreichbar` | `app_db_up == 0` | 1 m | App läuft, Datenbank nicht |
| `PingZielAusgefallen` | `ping_up == 0` | 1 m | ICMP-Ziel antwortet nicht |
| `HoheCPUAuslastung` | `100 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100 > 85` | 5 m | anhaltende Last |

Die Regel `HoheCPUAuslastung` nutzt die Idle-Zeit über fünf Minuten. Ein kurzer
Build oder ein Containerstart löst sie deshalb nicht sofort aus.

Prometheus sendet ausgelöste Alarme an `alertmanager:9093`. Der Alertmanager
gruppiert nach `alertname` und `job`, wartet zehn Sekunden und stellt den Alarm
per Webhook an `alert-sink` zu. Auch die Entwarnung wird gesendet
(`send_resolved: true`). Der Empfänger protokolliert Status, Alarmname, Job und
Instanz und antwortet mit HTTP 200; damit ist die Zustellkette ohne externe
Zugangsdaten nachweisbar.

## 9. Umsetzungsschritte

1. **Gerüst und Konfiguration.** Verzeichnisse für App, Proxy, Exporter,
   Prometheus, Grafana, Tests und Skripte angelegt. `.env.example`,
   `.gitignore` und Compose-Datei erstellt. Die Compose-Datei wurde mit
   `docker compose config --quiet` validiert.
2. **Anwendung.** Flask-App mit `pymysql`, kurzen Timeouts und idempotentem
   `CREATE TABLE IF NOT EXISTS`. Die Startseite zeigt Besuche und Datenbank-
   status; `/healthz` liefert JSON, `/metrics` die Prometheus-Werte.
3. **Teststufe.** Mehrstufiges Dockerfile mit `test` und `runtime`. Beim ersten
   Lauf konnte pytest die Anwendung nicht importieren; die Lösung war
   `PYTHONPATH=/app` in der Teststufe. Danach: fünf Tests bestanden.
4. **Ping-Exporter.** Umstellung von `os.system` auf `subprocess.run` mit
   Timeout, Parsing der RTT und drei Metriken. Im Image wird `ping` per
   `setcap` vorbereitet; der Container läuft als `exporter` mit `NET_RAW`.
   Sieben Tests bestanden.
5. **Proxy und Netze.** nginx als einziger Webzugang, App und MySQL in
   getrennten Netzen, MySQL ohne Host-Port. Healthchecks verbinden die
   Startreihenfolge.
6. **Monitoring.** Prometheus mit vier Jobs und Regeldatei. Grafana mit
   provisionierter Datenquelle und Dashboard. Beim ersten Start waren die
   Ports 3000 und 8080 durch alte Übungscontainer belegt; nach deren Stopp und
   einem sauberen `docker compose down`/`up` liefen alle Dienste.
7. **Sicherheit.** nginx erzeugt beim Start ein selbstsigniertes Zertifikat und
   eine htpasswd-Datei. Die Oberflächen werden über HTTPS veröffentlicht;
   Prometheus und Alertmanager erhalten Basic Auth, Grafana verliert den
   anonymen Zugriff und verlangt den Admin-Login. Beim ersten Lauf antwortete
   nginx mit HTTP 500, weil die htpasswd-Datei für die Worker nicht lesbar war;
   die Rechte wurden auf 644 korrigiert.
8. **Alerting.** Alertmanager mit Webhook-Empfänger ergänzt. Prometheus wurde
   um das Alertmanager-Ziel erweitert. Der Alarmtest stoppte den
   `ping-exporter`; nach rund 85 Sekunden kam `InstanceDown` als `firing` beim
   Empfänger an, nach dem Neustart auch `resolved`.
9. **Abnahme und CI.** `scripts/verify.ps1` prüft Endpunkte über HTTP und HTTPS,
   die 401-Antworten ohne Login, den Grafana-Login, Scrape-Ziele und
   Containerstatus. Die CI führt beide Teststufen, Compose-Validierung,
   Image-Build, Trivy-Scan und einen Integrationstest mit Alarmfall aus.
10. **Image-Härtung.** Alle Fremdimages wurden auf aktuelle Versionen angehoben
    und zusätzlich per `sha256`-Digest gepinnt. Die selbst gebauten Images
    spielen beim Build die Sicherheitsupdates der Basis-Distribution ein und
    entfernen `pip`, `setuptools` und `wheel` aus der Laufzeitstufe. Ein
    Trivy-Scan bestätigte für alle vier Eigenbauten `0 HIGH / 0 CRITICAL`
    (behebbar); die CI wiederholt den Scan bei jedem Push.

## 10. Test und Abnahme

### Abnahmekriterien

Das Projekt gilt als abgenommen, wenn:

- alle neun Container starten und die Healthchecks `healthy` melden,
- die Webseite über nginx (HTTP und HTTPS) erreichbar ist und Daten aus MySQL
  anzeigt,
- alle vier Prometheus-Ziele `up` sind,
- das Grafana-Dashboard ohne manuelle Einrichtung vorhanden ist und nur nach
  Login erreichbar ist,
- Prometheus und Alertmanager ohne Zugangsdaten mit HTTP 401 antworten,
- beide Testsuiten vollständig bestehen,
- ein echter Ausfall einen Alarm im Status `firing` erzeugt und per Webhook
  zugestellt wird,
- nach dem Neustart die Entwarnung zugestellt und der normale Zustand
  wiederhergestellt ist,
- die selbst gebauten Images keine bekannten behebbaren HIGH/CRITICAL-
  Schwachstellen enthalten,
- keine Geheimnisse im Repository liegen.

### Ergebnisse

| Nr. | Prüfung | Ergebnis |
|---|---|---|
| T1 | Compose-Konfiguration gültig | bestanden |
| T2 | Build und Start von neun Containern | bestanden |
| T3 | Containerstatus und Healthchecks | bestanden |
| T4 | Webseite über nginx, HTTP und HTTPS 200 | bestanden |
| T5 | `/healthz`, Datenbank erreichbar | bestanden |
| T6 | `/metrics`, Anwendungsmetriken vorhanden | bestanden |
| T7 | 4/4 Scrape-Ziele `up` | bestanden |
| T8 | Grafana gesund, Dashboard provisioniert, Login Pflicht | bestanden |
| T9 | 5 App-Tests | bestanden |
| T10 | 7 Exporter-Tests | bestanden |
| T11 | Alarm `InstanceDown` zugestellt (`firing`) | bestanden |
| T12 | Entwarnung zugestellt (`resolved`) | bestanden |
| T13 | HTTPS und Basic Auth (401 ohne Login, 200 mit Login) | bestanden |
| T14 | `scripts/verify.ps1` vollständig bestanden | bestanden |
| T15 | GitHub Actions CI inklusive Trivy-Scan und Integrationstest | bestanden (Lauf 49187554214, drei Jobs) |
| T16 | Trivy-Scan der selbst gebauten Images | bestanden (4 Images, je 0 HIGH / 0 CRITICAL) |
| T17 | Alle Images per Digest gepinnt | bestanden |

Die vollständigen Rohausgaben stehen in [Verifikation.md](Verifikation.md).
Die Screenshots liegen unter `images/` und zeigen Webseite über HTTPS,
Prometheus-Ziele, Grafana-Login, Dashboard, den Alarmfall und den Alertmanager.

### Auffälligkeiten

- Der Alarm wechselte erst nach Scrape-Intervall plus Wartezeit auf `firing`
  (rund 85 Sekunden). Das ist beabsichtigt, aber für eine Demo
  erklärungsbedürftig.
- Aktiv ausgelöst wurde nur `InstanceDown` durch Stoppen des `ping-exporter`.
  Die übrigen drei Regeln waren konfiguriert und laut Regel-API `health=ok`,
  wurden aber im Abnahmelauf nicht in den Status `firing` gebracht.
- Die Zustellung endet beim internen Webhook-Empfänger. Das belegt die Kette
  Prometheus → Alertmanager → Empfänger, ersetzt aber keinen echten
  Benachrichtigungskanal.
- Das TLS-Zertifikat ist selbstsigniert. Browser zeigen eine Warnung; eine
  automatische Erneuerung gibt es nicht.
- `app_visits_total` wurde beim ersten Request aus MySQL initialisiert. Ein
  Neustart der App führt damit nicht mehr zu einem kurzzeitigen Wert von `0`;
  die Metrik bleibt an den Datenbankstand gekoppelt.
- Auf Docker Desktop bezieht sich `node_exporter` auf den Linux-Kontext der
  virtuellen Maschine, nicht auf Windows selbst. Die Werte sind real, aber
  nicht mit einem nativen Windows-Monitoring gleichzusetzen.
- Der Trivy-Scan der Fremdimages zeigt weiterhin einzelne behebbare Treffer
  (MySQL: 1 critical, Prometheus/Alertmanager: je 1 high, Grafana: 7 high). Sie
  stammen aus Distributionspaketen, die nur der jeweilige Hersteller mit einem
  neuen Image aktualisiert. Deshalb prüft das CI-Gate nur die vier selbst
  gebauten Images; ein automatischer Update-Mechanismus (Renovate/Dependabot)
  fehlt weiterhin.

## 11. Wirtschaftliche Betrachtung

Eine belastbare Kostenrechnung ist für dieses Laborprojekt nicht möglich und
wäre Scheingenauigkeit. Die Betrachtung bleibt deshalb qualitativ:

| Faktor | Bewertung |
|---|---|
| Softwarelizenzen | 0 € – alle Komponenten sind Open Source |
| Hardware | vorhandener Arbeitsplatz, keine Zusatzbeschaffung |
| Betriebskosten | Strom und Internet des vorhandenen Rechners, nicht separat gemessen |
| Einarbeitungsaufwand | eigenständige Lernzeit, nicht formal erfasst |
| Nutzen | reproduzierbarer Aufbau, Übung in Netzwerk, Containern und Monitoring |
| Übertragbarkeit | Muster für kleine interne Monitoring-Umgebungen |

Der praktische Nutzen liegt nicht in einer Einsparung, sondern in der
Übungswirkung und in der Wiederverwendbarkeit: Compose-Datei, Provisioning und
Alert-Regeln lassen sich als Vorlage für ähnliche Umgebungen anpassen. Für
einen Produktivbetrieb müssten zusätzlich Aufwand für eine verwaltete
Zertifikatskette, Einzelkonten, Backups, Updates und Betrieb über mehrere Hosts
eingeplant werden. TLS und eine einfache Authentifizierung sind im Labor
umgesetzt, aber nicht produktionsreif.

## 12. Dokumentation und Übergabe

### Bestandteile

| Datei | Zweck |
|---|---|
| `README.md` | Einstieg, Schnellstart, Architektur, Testprotokoll, Grenzen |
| `docs/Projektdokumentation.md` | diese ausführliche Dokumentation |
| `docs/Verifikation.md` | reale Ausgaben aus Tests und Abnahme |
| `scripts/verify.ps1` | wiederholbare Prüfung der laufenden Umgebung |
| `.env.example` | Vorlage für alle benötigten Geheimnisse |
| `images/` | Screenshots der realen Umgebung |

### Betrieb

```powershell
# Start
docker compose up -d --build

# Status
docker compose ps

# Logs eines Dienstes
docker compose logs -f app

# Abnahme
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1

# Stoppen (Daten bleiben)
docker compose down

# Stoppen und Daten löschen
docker compose down -v
```

### Übergabehinweise

- `.env` muss neu erzeugt und mit eigenen Passwörtern gefüllt werden. Beim
  ersten Start erzeugt nginx das TLS-Zertifikat und die htpasswd-Datei in
  `secrets/`; der Ordner gehört nicht ins Repository.
- Die Ports 3000, 8080, 8443, 9090 und 9093 müssen frei sein.
- Der Grafana-Zugang ist mit `GF_SECURITY_ADMIN_USER`/`GF_SECURITY_ADMIN_PASSWORD`
  aus `.env` geschützt; anonymer Zugriff ist deaktiviert. Das Passwort wird nur
  beim ersten Start in das Volume übernommen und muss bei einer Änderung per
  `grafana cli admin reset-admin-password` angepasst werden.
- Das TLS-Zertifikat ist selbstsigniert und für `localhost` ausgestellt. Bei
  einem anderen Hostnamen muss es neu erzeugt werden.
- Die Daten liegen in den Volumes `mysql-data`, `prometheus-data`,
  `grafana-data` und `alertmanager-data`. Ein Backup muss diese Volumes
  erfassen.
- Der Alertmanager stellt nur an den internen Webhook-Empfänger zu. Für echte
  Benachrichtigungen muss `alertmanager/alertmanager.yml` um einen Kanal
  erweitert werden.
- Ein Update der Images sollte bewusst erfolgen; die Compose-Datei pinnt
  Version **und** Digest. Nach einem Update müssen die Digests neu ermittelt
  werden (`docker inspect --format '{{index .RepoDigests 0}}' <image>`), sonst
  bleibt der alte Stand aktiv.
- Die selbst gebauten Images lassen sich jederzeit erneut prüfen:
  `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.58.0 image --severity HIGH,CRITICAL --ignore-unfixed monitoring-lab-app:latest`.

## 13. Fazit und Ausblick

Das Projekt zeigt einen vollständigen Weg von der Anwendung über den Proxy und
die Datenbank bis zum Monitoring und zur Alarmierung. Die wichtigste Erkenntnis
ist, dass „der Container läuft“ nicht dasselbe ist wie „der Dienst funktioniert“:
Erst Healthchecks, Metriken, Ziele und ein getesteter Alarmfall machen den
Zustand überprüfbar.

Die ehrliche Bewertung: Der Stack ist für Lernen und Präsentation geeignet, aber
nicht für den Produktivbetrieb. TLS, Authentifizierung, Alertmanager,
Integrationstest, Digest-Pinning und ein Scan der eigenen Images sind umgesetzt.
Es fehlen weiterhin eine verwaltete Zertifikatskette, echte
Benachrichtigungskanäle, Backups, Ressourcenlimits und ein automatischer
Update-Prozess. Diese Lücken sind dokumentiert und nicht versteckt.

Sinnvolle nächste Schritte wären:

1. Ein echter Benachrichtigungskanal (E-Mail oder Matrix) mit Testalarm.
2. Eine verwaltete Zertifikatskette (step-ca oder Let's Encrypt) und HSTS.
3. OIDC und Einzelkonten statt eines gemeinsamen Basic-Auth-Kontos.
4. nginx- und MySQL-Exporter für vollständigere Metriken.
5. Ressourcenlimits, Backup-Konzept und automatische Image-Updates.

Damit wäre aus dem Labor schrittweise eine Umgebung, die auch höheren
Ansprüchen standhält – ohne die Transparenz über die Grenzen zu verlieren.
