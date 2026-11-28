# AGENTS.md

## Omläsning och Influx-inloggning i 0.1.8

- Influx-inloggning kan anges i HA-alternativ eller i en lokal JSON-fil i skrivskyddad SSL-mapp. Filen har företräde och innehåller username/password. Konfigurerad inloggning används av både formuläranrop och sparade jobb för samma server. Gamla jobb med sparad inloggning fungerar som tidigare.

- Efter 0.1.7 finns ett separat månadsjobb under Inställningar. Det använder den sparade Influx-anslutningen, läser redan behandlade timmar i block om högst sju dagar och kompletterar bara timmar som saknar ett sparat värde. Jobbet fortsätter när den ordinarie importen är ikapp, kan pausas med den ordinarie importen och sparar sin position separat. November är ännu inte omräknad i HA.

## Loggade nolltimmar i 0.1.7

- Loggade timmar med oförändrad Wh-räknare sparas som 0 kWh när timmens båda gränser kan fastställas, även om det är mer än tio minuter mellan lika värden. En hel timme utan mätpunkt kan inte bekräftas som noll. Tiominutersgränsen gäller fortfarande där räknaren ändras och en lucka gör timfördelningen osäker. Befintliga luckor behöver läsas om från Influx för att räknas med den nya regeln. Regressionsprov täcker loggad noll, tom timme och ändrad räknare över ett långt glapp.

## Grafer och historisk simulering i 0.1.6

- Historik visar månadstäckning och timstatus per vald lokal dag med UTC-offset vid sommartidsbyten. Timstatus anger lagrat värde, saknat värde eller källkonflikt. Rådataanalys av orsaken till luckorna återstår.
- Tariffvyn visar staplar för fast avgift, överföring, effekt och komplett månadstotal. Åren 2021–2025 använder simulerade UAT-priser och 2026 års referenstariff. UAT verifierades för januari 2025 med 744 prisrader för var och en av småhusprodukterna. Reservpriser från början av 2026 används inte.

## Tariffjämförelse i 0.1.5

- Influx-servern konfigureras lokalt med HA-alternativet `influx_url`. Prioritet för formulär och anslutningstest är miljövariabel, HA-alternativ, sedan adress från sparat jobb. Befintligt jobb läser fortsatt sina egna anslutningsuppgifter och behöver konfigureras på nytt vid ett avsiktligt serverbyte.

- Dataverifiering är flyttad till steg två. I HA verifierades att Influx-importen nådde målet och väntade på nästa färdiga timme. Månadsstatistik visades. Verifiering av paus och sparad importposition i riktig HA återstår.
- Tariffvyn har en lokal månadsberäkning för Göteborg Energi Elnäts valbara tidsindelade villatariff enligt 2026 års prislista. Tariffkalendern använder fast svensk normaltid enligt nätägaren. Visa endast total vid full datatäckning utan källkonflikter, och dölj effektavgiften om någon högpristimme saknas eller har en konflikt. Energiskatt och elhandel ingår inte. Källa: https://www.goteborgenergi.se/privat/elnat/valj-tidsindelad-elnatsavgift
- Tariffvyn kan jämföra småhuspiloten för 6, 10 och 14 kW. Produktions-API:t verifierades för november 2026 för alla tre nivåer. Beräkningen använder fastställda timpriser inklusive moms och tariffens fasta avgift och överföringsavgift från API:t. November märks som simulering före avtalsstart, december omfattas av pilotens giltighet. Total och skillnad visas bara när underlaget räcker för båda modellerna.

## Aktuell överlämning — 2026-11-28, publicerad 0.1.4

**Läs detta avsnitt först.** Äldre anteckningar längre ned är utvecklingshistorik; deras uppgifter om att tester inte körts gäller inte längre. Källan är `main` i `https://github.com/hogust/tariffkollen`. Projektet är en HA OS-app via Ingress och en lokal Docker-app. `ha_tariffkollen/` är Supervisorns byggkontext. Rotens `tariffkollen/` och appens `ha_tariffkollen/tariffkollen/` måste vara byte-identiska vid varje release; `tests/test_web_smoke.py::test_packaged_source_matches_root` stoppar CI vid drift. Även `requirements.txt` kontrolleras. SQLite i `/data` ska bevaras vid uppdatering. Ingen migrering eller radering av databasen ingår i 0.1.4.

### Bekräftat fel och åtgärd

- 0.1.3 kraschar vid import av `web.py` rad 123, innan Influx-anrop, eftersom installerad FastAPI saknar `add_event_handler`. 0.1.4 använder FastAPI `lifespan` för att starta och stoppa bakgrundsarbete. Inget belägg för att kraschen berodde på Influx.
- Windows hade inte `Europe/Stockholm` i systemets zoneinfo. `tzdata` finns därför i båda kravfilerna.
- Lokalt 2026-11-28: `python -m pytest -q` i projektets venv gav **11 passed, 1 deprecation warning** med FastAPI 0.165.0. Testerna omfattar uppstart och HTML/HTTP, simulerad InfluxDB via lokal HTTP-server med rätt/fel autentisering, bakgrundsimport, paus/återupptagning, omstart och cursor, hemlighetsmaskning i status, månadsstatistik, 23/25-timmars DST, mätarlucka/reset samt källkonflikt och filimport. Varningen gäller nuvarande TestClient/httpx-kombination; testerna passerar.
- Båda Docker-byggena lyckades lokalt (`.` och `ha_tariffkollen`). HA-bilden startade med Uvicorn, `GET /` och `GET /jobs/status` gav HTTP 200. CI för publicerad 0.1.4-commit passerade både `pytest` och `addon-smoke`.
- Home Assistant Supervisor visade 0.1.4 som installerad. Appen startades och Ingress/dashboard visades. Befintlig SQLite-historik för ett tidigare verifierat dygn visade 24/24 timmar, 0 luckor och samma energitotal före och efter en kontrollerad omstart. Verklig Influx-inloggning, ny bakgrundsimport och cursor-resume i HA är ännu inte retestade i 0.1.4.

### Verifierad miljö och mätdata

- HA OS; InfluxDB 1.x add-on 5.0.2 med autentisering. Databas `homeassistant`. Befintlig anslutning i 0.1.2 fungerar med användarens uppgifter. Faktisk TLS-transport mellan add-ons behöver kontrolleras på HA. Förvara aldrig riktiga uppgifter i repo eller tester.
- Primär energikälla är ackumulerad `Wh/total_import`, Wh. `W/aktuellt_natutbyte` har ej verifierad teckenkonvention; använd den inte som importenergi eller i tariffberäkning ännu.
- Användaren har verifierat ett helt lokalt dygn mot HA Energy för samma energisensor, utan luckor. Exakta privata mätvärden och tidsstämplar finns i Work-konversationen och hör inte hemma i det publika repot. Den kontrollen gjordes i en tidigare version, inte mot 0.1.4.

### Aktuella beslut och begränsningar

- Läs endast från InfluxDB. `total_import` differenseras till timenergi. UTC internt, Europe/Stockholm för fakturering och 23/25-timmarsdygn. Interpolation till timgräns tillåts bara över högst 10 minuter (preliminär gräns). Längre luckor och mätarreset blir saknade timmar, aldrig nollor.
- Filimport CSV/XLSX kan komplettera timmar. Nuvarande policy ger `file:` företräde framför Influx vid konflikt och rapporterar konflikttimmar, men nätägarens debiteringsvärden ska långsiktigt ha högst prioritet. Proveniens och kvalitet behöver bli starkare; samma filnamn återanvänder käll-ID.
- 0.1.3-arbetaren hämtar högst sju dagar per chunk från första hela timmen. Cursor och credentials sparas okrypterat i `/data/influx-job.json` med mode 0600 på Linux; detta ska skyddas med HA:s filbehörigheter och aldrig committas. Retry sker efter 60 s, nya timmar tas först med 10 min fördröjning. Saknade historiska timmar återförsöks inte automatiskt. Endast en workerprocess får köras. Månadsstatistik är JSON, inte fakturaunderlag.
- Det finns ännu ingen verifierad tariffkostnad. Göteborg Energi Elnäts tidsdifferentierade modell kontra timprispilot ska jämföras både historiskt och för löpande månad, men officiella tariffregler och faktiska API-payloads måste verifieras före beräkning. Tidigare rå API-adapter är inte liveverifierad. Skilj faktisk giltig prisversion från simulerad historik och demo. Fasta/energi/effektavgifter, moms, skatt, toppdefinition och täckning ska redovisas separat. Inga osäkra värden får se ut som faktiska kostnader.

### Kvarstående tester och nästa arbete

1. Nästa HA-integration: testa befintlig Influx-inloggning med läsanvändaren, starta bakgrundsimport, kontrollera paus/återuppta och cursor efter omstart. Supervisor, Ingress och bevarad SQLite-historik är redan verifierade. Användaren behöver själv ange eller godkänna användning av sina Influx-uppgifter; inga credentials ska föras in i repo eller chatt.
2. Bekräfta Influx TLS-transport, rättigheterna för `/data/influx-job.json`, och att status aldrig röjer lösenord. Verifiera automatisk synk över en hel månad mot HA Energy samt luckor och omimport.
3. Hämta och spara anonymiserade, verkliga API-payloads och officiella tariffdefinitioner före kostnadsmotorn. Verifiera produkt, giltighetsperiod, kalender, effektpeak, pris och moms. Den tidigare adaptern är bara rå JSON-hämtning/cache.
4. Förbättra källproveniens, importkonflikter och kvalitetsetiketter; definiera nätägarprioritet. Lägg test för dåliga Influx-svar och långvarigt nätverksavbrott. Undersök feltext i worker utan att exponera credentials.
5. Uppdatera README och detta dokument vid varje release med faktisk testning och begränsningar. Uppdatera båda källkodskopiorna samtidigt; kör `python -m pytest -q` och bygg HA-kontext före versionshöjning. Dubbla kopior behövs med nuvarande HA-byggkontext.

### Arbetskommandon

Lokalt: `python -m pip install -r requirements.txt pytest httpx` och `python -m pytest -q`. App: `docker compose up --build`. HA-bygge: `docker build ha_tariffkollen`. CI finns i `.github/workflows/test.yml`. Använd `.gitignore` för `/data`, venv och lokala hemligheter. Inga lösenord eller tokens i commits, testloggar eller ChatGPT-överlämning.

---

## Tidigare utvecklingsanteckningar

## Uppdrag och status
Tariffkollen jämför elnätstariffer, särskilt tidsdifferentierad effektavgift mot timpris. 2026-11-28: grundläggande Pythonmoduler implementerade; testresultat ännu ej verifierade. Läs README.md och aktuell kod innan arbete.

## Arkitektur och krav
- Separera tariffmotor, datainsamling, persistens och webbgränssnitt. Föreslagen stack Python/pandas/FastAPI/SQLite/Plotly, Docker Compose, HA OS-app med Ingress.
- InfluxDB 1.x/InfluxQL initialt, verifiera faktisk version. Konfigurerbara anslutningar och mätserier; endast läsning. Ursprunglig miljö: HA OS och InfluxDB add-on 5.0.2. Energi: sensor.total_import (Wh, ackumulerad). Effekt: sensor.aktuellt_natutbyte (W, verifiera tecken). Denna äldre anteckning gjordes före användarens anslutnings- och historikverifiering.
- Inventera första/sista mätvärde, samplingsintervall, luckor, mätarreset och felvärden. Timenergi från räknardifferens med korrekt gränshantering; tidsviktad importeffekt som alternativ, inte nettoutbyte utan teckenkontroll. UTC internt, Europe/Stockholm för tariffkalender, 23/25 timmar vid DST.
- CSV/XLSX ska kunna fylla luckor. Bevara ursprung, kvalitet och konfliktinformation per timme; prioritera verifierade debiteringsvärden enligt konfigurerbar policy. Skriv inte tillbaka till InfluxDB. Saknade värden får aldrig implicit bli noll. Markera osäkra beräkningar.
- Valbara tariffversioner och referensmodell. Historisk backtest med uttryckligen vald prisversion kontra löpande kostnad med faktiskt giltig version. Fasta, energi- och effektavgifter separat; moms och energiskatt transparent. Visa täckning och luckor även i priser. Prognoser separat från faktisk kostnad.

## API
https://www.goteborgenergi.se/utvecklarportal/oversikt (granskat 2026-11-28). Eltariff API 0.3.2, /gridtariff/v0, /info, /tariffs/, /tariffs/{id}, /prices med product eller componentId. Verifiera faktiska JSON-svar och bas-URL före implementation. Stöd validPeriod, kalenderreferenser, costFunction, peakIdentificationSettings; okända regler ska ge tydligt fel. Dynamic: timmedeleffekt gånger timpris. Peak kan exempelvis använda tre toppar från olika dygn; läs exakt definition. Spara cache och ursprung. Skilj actual och preview. Produktion från 2026-10-31, timtariffens giltighet från 2026-12-01; UAT simulerad historik 2021-09-28–2025-12-31, reservpriser 2026-01-01–2026-10-28 ska inte användas som historik. Manuell prisimport för luckor.

## Nästa steg
1. Verifiera API-payload och tariffregler; lägg anonymiserade testfixtures.
2. Bygg datamodell, import, Influx-adapter och datakvalitetskontroller.
3. Implementera tariffmotor och enhetstest för månadsgräns, DST, helgdag, toppar, moms, saknade timmar och tariffversioner.
4. Bygg dashboard, historisk analys, tariffval och datakällor; automatisk timsynk.
5. Paketera Docker och HA Ingress; testa lokalt mot användarens HA.

## Arbetsregler
Inga hemligheter i git; använd .env.example utan credentials och ignorera lokala data. Dokumentera nya beslut och blockerare här. Uppdatera README med faktiska kör- och testkommandon när de finns. Redovisa vilka tester som verkligen körts. Använd inte fiktiva kostnader som verifierade resultat. Förslag till testkommando är pytest, ännu ej konfigurerat. Uppdatera CHANGELOG vid leveranser.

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
