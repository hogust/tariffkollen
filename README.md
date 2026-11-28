# Tariffkollen

## 0.1.8

Ange `influx_url`, `influx_username` och `influx_password` under **Home Assistant → Appar → Tariffkollen → Konfiguration**. Du kan också lägga en JSON-fil med fälten `username` och `password` i HA:s SSL-mapp och ange enbart filnamnet i `influx_key_file`. Filen har företräde framför de två inloggningsfälten. Det är en fil med Influx-inloggning, och appen läser den via sin skrivskyddade SSL-mapp. Håll filen lokal i HA.

Med den här konfigurationen kan användarnamn och lösenord lämnas tomma i webbformuläret. En befintlig sparad anslutning kan också användas. Starta om appen om HA begär det när du sparar inställningarna.

**Inställningar → Läs om saknade timmar** kompletterar en vald månad med den sparade Influx-anslutningen, även när den ordinarie importen står i `waiting`. Efter omläsningen visar `repair.recovered` hur många nya timmar som sparades.

## 0.1.7

En loggad timme med bekräftat oförändrad Wh-räknare räknas som 0 kWh. Tidigare underkända timmar behöver läsas om från Influx. Den manuella historikimporten kan läsa om högst sju dagar per anrop.

## 0.1.6

**Historik** visar staplar för månadstäckning. Välj en månad för att se täckning per dag och klicka på en dag för att se saknade timmar och källkonflikter. Klassificeringen visar status i den lokala databasen. Råvärdenas samplingsglapp och mätarreset granskas separat.

**Tariffer** visar staplar för varje avgift och en jämförelse av kompletta månadstotaler när underlaget räcker. Historiska månader från hösten 2021 till slutet av 2025 använder simulerade timpriser från Göteborg Energis UAT. Den tidsindelade jämförelsen använder 2026 års prislista som referens även för äldre månader. Januari–oktober 2026 saknar pilotjämförelse i appen. November 2026 är en simulering med publicerade produktionspriser före avtalsstart.

## 0.1.5

Ange InfluxDB-serverns URL under **Home Assistant → Appar → Tariffkollen → Konfiguration**, i fältet `influx_url`. En befintlig installation använder annars adressen i sitt sparade importjobb. Fristående installationer kan använda `TARIFFKOLLEN_INFLUX_URL`. Om du byter server för ett pågående importjobb behöver du pausa jobbet och spara anslutningen på nytt i Tariffkollen.

Under **Tariffer** går det att beräkna 2026 års tidsindelade elnätsavgift för småhus i Göteborg. Kryssa i jämförelsen för att hämta pilotens publicerade timpriser för november eller december 2026 vid 6, 10 eller 14 kW. November visas som simulering före pilotavtalets start. Beloppen inkluderar moms. Energiskatt och elhandel ligger utanför jämförelsen. Månadstotaler kräver fullständiga timvärden och priser.

## Föregående version 0.1.4

0.1.4 rättar uppstartskraschen i HA-appen genom att använda FastAPI lifespan för bakgrundsarbetaren. Verifiering 2026-11-28: 11 Python-tester passerar; båda Docker-byggena lyckas; CI:s Python- och HA-smokejobb passerar. Appen är installerad och startar i HA OS via Ingress. Tidigare SQLite-historik finns kvar efter omstart. Ny Influx-inloggning och bakgrundsimport i HA återstår att kontrollera med användarens uppgifter. Ingen kostnadsjämförelse är ännu verifierad.

### Start och test

- Lokal app: `docker compose up --build` och öppna `http://localhost:8000`.
- HA OS: lägg till `https://github.com/hogust/tariffkollen` som appförråd och installera/uppdatera Tariffkollen. Appen kör via Ingress och sparar SQLite samt importstatus i `/data`.
- Tester: `python -m pip install -r requirements.txt pytest httpx` följt av `python -m pytest -q`.

InfluxDB-servern måste matcha `TARIFFKOLLEN_INFLUX_URL`; databasen är normalt `homeassistant`. Den automatiska importen använder `Wh/total_import` och sparar autentiseringsuppgifter i `/data/influx-job.json` med Linux-behörighet 0600, okrypterat. Använd en separat läsanvändare. Skrivning till Influx sker inte. Långa mätluckor blir saknade timmar. Dashboardens demo visar enbart syntetiska belopp.

För verifierade mätvärden, beslut, öppna frågor och slutliga HA-testkrav, se [AGENTS.md](AGENTS.md).

---

## Tidigare projektbeskrivning

Jämför Göteborg Energi Elnäts tariffer på samma förbrukningsprofil, historiskt och för innevarande månad.

## Status
Grundläggande Pythonmoduler finns. Ingen komplett webbapp eller verifierad installation ännu.

## Planerad funktionalitet
- CSV/XLSX-import av timenergi och tariffpriser.
- InfluxDB 1.x: automatisk inventering och löpande synkronisering av energi och effekt.
- Datakvalitetsvy, luckor, komplettering med fil, spårbarhet och konflikthantering.
- Valbara tariffmodeller, referenstariff, månadskostnad och historisk simulering.
- Göteborg Energis Grid Tariff API, lokal cache av tariffversioner och priser.
- Fristående Docker Compose och Home Assistant OS-app med Ingress.

## Föreslagen teknik
Python, pandas, FastAPI, SQLite, Plotly, openpyxl och pytest. Teknikvalen ska verifieras under implementation.

## Konfiguration
InfluxDB-anslutning ska vara konfigurerbar med separat läsanvändare. Ange energisensor och effektsensor samt enheter. Lagra aldrig lösenord eller tokens i git.

## Källor
- https://www.goteborgenergi.se/utvecklarportal/oversikt
- https://www.goteborgenergi.se/utvecklarportal/kom-igang
- https://www.goteborgenergi.se/utvecklarportal/prishistorik

Se AGENTS.md för utvecklingsplan och överlämning.

## Implementation status — 2026-11-28
Core hourly calculations, SQLite alternative-source storage, strict CSV/XLSX import and raw Grid Tariff API client now exist. GitHub Actions runs pytest on pushes; results not yet inspected. Local test instructions: `python -m pip install pytest openpyxl` then `python -m pytest`. These instructions are not yet locally verified. Import requires offset-aware hourly timestamps (naive Excel timestamps currently rejected), and W/kW inputs must be hourly averages. API payloads and tariff rules not yet verified live. Next: InfluxDB adapter with gap detection, price cache, tariff interpretation and web UI. No HA connection tested.

### Influx and cache progress
Added `influx.py` (read-only InfluxQL, measurement listing, bounds, samples), `meter.py` (Wh counter conversion with gap/reset rejection), `cache.py` (raw response cache) and `tests/test_meter.py`. Default maximum sampling gap is 10 minutes, provisional and configurable in code; boundary interpolation is limited to short gaps, but quality metadata for interpolated boundaries remains to implement. Fetch padded sample ranges for boundary interpolation. HA measurement names and entity tag values must be discovered; entity tags often omit sensor. prefix. No live connection or CI result verified. Next: orchestration, quality metadata, tariff payload validation and UI. Cache keys must include environment, product and interval; current cache overwrites same key and is not immutable version history.

## Första webbversionen
Starta lokalt med `docker compose up --build` och öppna http://localhost:8000. Alternativt `python -m pip install -r requirements.txt` och `python -m uvicorn tariffkollen.web:app`. Kommandona är ännu inte provkörda. Webbgränssnittet stöder filimport och datatäckning (JSON-resultat). Ingen kostnadsjämförelse, schemaläggning eller HA Ingress ännu. Ingen autentisering: använd endast lokalt; Compose binder till loopback. Filkällor prioriteras preliminärt framför andra källor; konflikter rapporteras. Samma filnamn återanvänder käll-ID; förbättra proveniens och importvalidering före produktion. Nästa steg: UI för Influx-anslutning och synk, verifiera tariffpayload, kostnadsjämförelse och HA-paketering.

## Dashboard iteration
User confirmed the previous Docker UI rendered locally, but did not test functionality. Added dashboard.html with responsive native CSS/JS, automatic dark theme, five views, illustrative demo isolated from stored data, inline JSON results and Influx measurement listing connection test. Chose dependency-free frontend rather than proposed Bootstrap/Jinja/Plotly for now. Influx credentials are not persisted; URL must match server environment TARIFFKOLLEN_INFLUX_URL (default HA internal hostname). For standalone Docker, set that variable in container environment to a reachable Influx endpoint. HA internal hostname normally only resolves inside HA add-on network. No sync, sensor mapping, actual tariff costs or automated browser tests yet. New version not runtime verified. Rebuild with git pull and docker compose up --build -d.

## Home Assistant OS test deployment
Added repository.yaml and ha_tariffkollen/config.yaml, Dockerfile and copied application source for Supervisor build context. Version 0.1.1, ingress port 8000, persistent /data. Private repository access is unresolved; do not change visibility without approval. Public repository can be added via Settings > Apps (Add-ons) > App store > Repositories. Build and ingress not tested. Source duplication is temporary: synchronize ha_tariffkollen source on every release and bump config version; automate this before further releases. Influx connection test only, no sync yet. Do not expose port publicly. Next verify HA installation and ingress, then implement sync.

## 0.1.2
User confirmed HA ingress and Influx connection. Added read-only sensor discovery (both entity tag spellings), FIRST/LAST bounds and manual historical import of cumulative total_import in Wh, max seven days per request, explicit timezone, 10-minute conservative gap policy. Credentials remain in browser form only; no persistent configuration or automatic incremental sync yet. Confirm measurement unit before import. Both source copies updated. No runtime tests performed for this release. Refresh HA store and update to 0.1.2.

## 0.1.3
Background worker imports Wh/total_import in seven-day chunks from first full hour, persists cursor and credentials in influx-job.json beside SQLite (mode 0600, not encrypted), retries after 60 seconds, pauses between chunks, resumes after restart and polls for completed hours with ten-minute delay. Settings provides start/pause/resume and progress; History provides monthly coverage JSON. Missing hours are not automatically retried; manual import remains available. Single worker process only. User verified 2026-11-01 energy against HA. New release not runtime tested. Both source copies updated.
