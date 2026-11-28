# AGENTS.md

## Uppdrag och status
Tariffkollen jämför elnätstariffer, särskilt tidsdifferentierad effektavgift mot timpris. 2026-11-28: grundläggande Pythonmoduler implementerade; testresultat ännu ej verifierade. Läs README.md och aktuell kod innan arbete.

## Arkitektur och krav
- Separera tariffmotor, datainsamling, persistens och webbgränssnitt. Föreslagen stack Python/pandas/FastAPI/SQLite/Plotly, Docker Compose, HA OS-app med Ingress.
- InfluxDB 1.x/InfluxQL initialt, verifiera faktisk version. Konfigurerbara anslutningar och mätserier; endast läsning. Ursprunglig miljö: HA OS, InfluxDB add-on 5.0.2, internt hostname a0d7b954-influxdb, port 8086 och databas homeassistant är antaganden. Energi: sensor.total_import (Wh, ackumulerad). Effekt: sensor.aktuellt_natutbyte (W, verifiera tecken). Ingen direkt åtkomst till databasen ännu; historik okänd.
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
