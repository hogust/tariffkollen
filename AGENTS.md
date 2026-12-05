# AGENTS.md

## Arbetsflöde med pull requests

1. Utgå från aktuell `main` och skapa en separat arbetsgren för varje ändring.
2. Gör lokala kontroller, publicera arbetsgrenen och öppna en PR mot `main`. Även dokumentation och versionshöjningar går via PR. Skicka inga ändringar direkt till `main`.
3. Beskriv vad som ändrats, vilka tester som faktiskt körts och vad som återstår att verifiera. Länka till PR:n i överlämningen.
4. Kontrollera GitHub Actions. En PR är redo att slås ihop när relevanta kontroller passerar och den har granskats. Slå ihop PR:n när arbetet är klart och relevanta kontroller är gröna. Användarens godkännande gäller löpande, så en separat fråga behövs bara om användaren uttryckligen vill avvakta. En versionshöjning blir tillgänglig från appförrådet när den har landat på `main`.

README beskriver installation och användning. AGENTS innehåller utvecklingsregler, beslut och aktuell överlämning. Versionshistorik förs i CHANGELOG.

## Kod och verifiering

- `tariffkollen/` är huvudkällan. `ha_tariffkollen/` är Home Assistant Supervisorns avgränsade byggkontext och innehåller en kopia av appkoden och `requirements.txt`. Håll kopiorna byte-identiska. `test_packaged_source_matches_root` kontrollerar detta i CI.
- FastAPI använder lifespan för att starta och stoppa en enda importworker. SQLite och jobbstatus i `/data` ska bevaras vid uppgradering.
- Installera testberoenden med `python -m pip install -r requirements.txt pytest httpx`. Kör `python -m pytest -q`. Bygg HA-paketet med `docker build ha_tariffkollen` när ändringen berör körning eller paketering. Testflödet finns i `.github/workflows/test.yml`.
- Håll lösenord, tokens, privata mätvärden och miljöspecifika adresser utanför repot och testloggar. Använd syntetiska uppgifter i tester.

## Datakällor och import

- Opt-in `influx_change_only` bokför ökningar i timmen där det nya räknarvärdet loggas. Tomma timmar kan bli noll när de omsluts av mätpunkter högst ett dygn isär. Reset, längre avbrott och timmar över 20 kWh flaggas. Omläsning med ersättning tar bort tidigare Influx-rader som nu flaggas över 20 kWh. Manuell historikimport visar flankerna för lokal felsökning.

- InfluxDB 1.x läses via InfluxQL. Primär mätserie är `Wh/total_import`. Teckenkonventionen för `W/aktuellt_natutbyte` är ännu inte verifierad.
- Lagra timnycklar i UTC. Historikvyn använder Europe/Stockholm med UTC-förskjutning för att skilja de dubbla timmarna på hösten. Den tidsindelade tariffens kalender använder fast svensk normaltid enligt nätägaren.
- Beräkna timenergi från räknardifferens. Godkänn loggade nolltimmar när båda timgränserna kan fastställas. En helt ologgad timme får inget nollvärde. Vid ändrad räknare gör långa luckor och reset timvärdet osäkert. Den preliminära gränsen för interpolation vid ändring är tio minuter.
- CSV/XLSX kan komplettera historiken. Nuvarande sammanslagning prioriterar `file:` och flaggar konflikter. På sikt ska verifierade nätägarvärden ha högst prioritet och källan gå att följa per timme. Samma filnamn återanvänder i dag käll-ID.
- Ordinarie import använder högst sju dagars block och väntar tio minuter efter timskiftet. Omläsning körs när det ordinarie jobbet är ikapp, har en egen sparad position och kompletterar endast helt tomma timmar. Äldre jobb kan innehålla okrypterade inloggningsuppgifter i `/data/influx-job.json` med Linux-behörighet 0600. Nya jobb kan använda HA-konfiguration eller en lokal JSON-fil via appens skrivskyddade SSL-mapp.
- Importen läser upp till ett dygn utanför blockets gränser för att kunna fastställa loggade nolltimmar. Omläsningens `repair.unresolved_reasons` räknar luckor som kvarstår efter skrivning. `missing_samples` avser timmar utan punkter i importräknaren. `missing_boundary` betyder att punkter finns men att en timgräns inte kan fastställas. `counter_decreased` och `changing_counter_gap` anger sjunkande räknare respektive för lång lucka vid ändring.

## Tariff och prisdata

- Den tidsindelade villatariffen använder 2026 års prislista. Effektdelen baseras på de tre högsta högpristopparna från olika dygn. Källan är [Göteborg Energis prislista och villkor](https://www.goteborgenergi.se/privat/elnat/valj-tidsindelad-elnatsavgift).
- Piloten använder Grid Tariff API `/gridtariff/v0` (tariffdefinition och `/prices`) för `GN6KWST`, `GN10KWST` och `GN14KWST`. Validera enhet, valuta, moms, giltighet och kostnadsregel vid förändringar. Energiskatt och elhandel ligger utanför jämförelsen.
- Skilj simulerad UAT-historik (28 september 2021 till slutet av 2025), publicerade produktionspriser före avtalsstart (november 2026) och giltiga pilotpriser från december 2026. Reservpriser 1 januari–28 oktober 2026 ingår som ett separat märkt scenario, aldrig som historik. Oktober kombinerar UAT och produktion vid 31 oktober. Preview-priser används inte i beräkningen. Visa tydligt när pris- eller energiunderlaget är ofullständigt. [Grid Tariff API](https://www.goteborgenergi.se/utvecklarportal/oversikt)

## Överlämning

### Verifierat

- 0.1.8 är publicerad. 20 lokala tester, lokalt bygge av HA-paketet och CI passerade. Testerna omfattar bland annat autentisering, omstart av importjobbet, komplettering av en loggad nolltimme och bevarade timvärden. [CI för 0.1.8](https://github.com/hogust/tariffkollen/actions/runs/46163267168)
- HA OS har tidigare verifierats med Ingress, bevarad SQLite-historik efter omstart och löpande InfluxDB-import. Ett helt dygn har jämförts med HA Energy för samma sensor.
- Produktionspriser för november 2026 och simulerade UAT-priser för januari 2025 verifierades mot API:t för alla tre pilotprodukterna. Kostnadsjämförelse mot faktisk faktura återstår.

### Öppet

- Verifiera 0.1.8 i riktig HA med inloggning via konfiguration eller fil. Läs om november och kontrollera antal återställda timmar, paus och sparad position efter omstart.
- Granska kvarvarande luckor och reset mot Influx-rådata. Kontrollera TLS-transporten i HA. Jämför gärna en hel månads timvärden med HA Energy och nätägarens debiteringsvärden.
- Förbättra spårbarheten för importerade och interpolerade värden. Prisversionshistorik, beständig priscache och bredare historiskt tariffstöd återstår.

### Nästa ändring (0.1.14)
Användaren kräver grupperade staplade staplar med fast avgift, överföring och effekt per tariff och månad. Inkludera tillgängliga förpilotpriser, med tydlig skillnad mellan simulerad historik och reservprisscenario. Kontrollera särskilt oktobergränsen och att inga preview-priser används. Lokala körtester inte genomförda i Chat-läge; CI och HA-verifiering återstår.

## HA-utvecklingskanal

- `develop` är en testkanal baserad på aktuell PR. Lägg till förrådet med suffix `#develop` i HA. Utvecklingskanalen har en separat appslug, paneltitel och datakatalog. Ändringar av kanalens identitet får aldrig mergeas till main. Behåll samma dev-slug över uppdateringar och höj dev-versionen för varje ny testbuild.
- Ordinarie PR går fortfarande till main. Kontrollera CI, testa PR-versionen i Dev och dokumentera resultat innan stabil merge. Kopiera aldrig autentiseringsuppgifter eller privata timvärden till GitHub. Dev använder egen Influx-läsanslutning och egen SQLite. Säker export/import av historik återstår.
- Plotly 6.5.0 paketeras lokalt via Python-paketet. Gemensam charts.js används för månadsgrafen. Nästa steg: kostnadsanalys per timme/dygn/vecka/månad och realtidsjämförelse av båda tarifferna med grupperade staplar och ackumulerat/periodkostnad. Grafisk omarbetning följer. Ingen fiktiv timtaxa för tidsindelad månadseffekt.
- CI för tidigare PR #9-head: 23 passerade, ett gammalt test krävde uteslutning av reservpriser; HA Docker smoke passerade. Testet uppdaterat; ny CI måste kontrolleras. Livepris och visuell verifiering kvarstår.

## History transfer

Stable 0.1.13.1 (PR #10) merged after successful pytest and addon smoke checks. Dev 0.1.14-dev.2 includes the same transfer code and tests. Export from stable Datakällor, import JSON in Dev; no credentials or job state transferred. Never upload private export to GitHub. Dev combined build and real HA import still need verification. PR #9 passed CI before history transfer merged; reconcile with main before merging it.

Dev 0.1.14-dev.2 screenshot: Plotly SVG clipped at 240px by global legacy SVG CSS; scope CSS to demo only, explicitly label every month. No change to tariff calculations. Visual verification in HA pending.

Månadstäckning utgår från sparade timvärden även utan Influx-jobb. Dev.3 verifierades visuellt av användaren: alla tolv månader och kostnadskomponenter visas. Regressionstest för importerad historik tillagt; ny CI och HA-verifiering återstår.

## Dev 0.1.14-dev.5 – kostnadsanalys

Ny vy med datumintervall (slutdatum exklusive), timme/dygn/vecka/månad, periodkostnad eller ackumulerat inom vald period, Plotly och komponenttabell. Fast avgift bokförs vid tariffmånadens första timme. Tidsindelad effekt är förändringen av månadens toppavgift, med lägsta möjliga avgift innan tre dygn och okänd efter saknade högpristimmar. Max ett år eller 32 dagar för timvis analys. Horisontella filter. Tester tillagda, CI/HA ännu ej verifierade. Dev-only prototyp; portera via separat PR innan stabil release, behåll dev-identiteten separat. Realtidsvyn och fullständig grafisk omarbetning återstår.

## Dev 0.1.14-dev.6

Fix analysis form handler incorrectly inserted inside external Plotly script. Monthly comparison now shows all selected months and period totals, with clickable detail table; rounded stack totals above bars for up to 36 intervals, hover total for all intervals, partial totals marked ~. Source policy unchanged: file: observations first (lexical source ordering among files); conflicts preserved and block complete cost. Same filename replaces its previous observations. JSON transfer retains source. User requests authoritative grid operator priority; future explicit source classification and resolution required. No runtime or visual verification yet.

## Dev 0.1.14-dev.7

Kostnadsanalys: grupperade staplar och ackumulerade kostnadslinjer på sekundär Y-axel. Stapellägen: rörliga avgifter (överföring och timprisets effekt), bokförda förändringar, jämn fördelning (fast avgift per hel månads timmar, tidsindelad effekt per avslutade timmar i beräkningsperioden). Linjer visar bokförda förändringar i valt intervall, inte omräknad fördelning; vid start mitt i månad ingår inte tidigare kostnader. Separat dygnstoppsdiagram per tariffmånad med topp-3 och medelvärde, saknade högpristimmar markeras som ofullständigt. Nya tester tillagda; CI och HA ännu ej verifierade. Realtidsvyn och källprioritering återstår.

## Dev 0.1.14-dev.8

Cachekorrigering: dashboard skickas med no-store, charts.js får innehållsbaserad SHA-256-version i URL och no-cache/must-revalidate. Användaren bekräftade att Dev.7 fungerar i inkognitoläge men inte i vanlig webbläsare. Båda web.py-kopiorna är identiska. HA-verifiering av cachekorrigeringen återstår.

## Dev 0.1.14-dev.9 – aktuell månad

Översikt ersätter demo med faktiska avslutade timvärden, kostnadsjämförelse för båda modellerna, besparing, komponenttabell, aktuellt publicerat timpris (ej preview), ackumulerade grupperade staplar och dimensionerande effekttoppar. Uppdateras var 60:e sekund när vyn visas; val av effektnivå sparas lokalt i webbläsaren. Timvärden fördröjs 10 minuter efter timskifte som tidigare. Ingen momentan effekt eller pågående timmes uppskattning ännu; separat Influx-anslutning i Dev behövs för fortsatt synk. Prislista stöder ännu endast 2021-09–2026-12. Regressionstest tillagt, CI/HA ej verifierade. Källprioritering, priscache och prognos återstår.

## Dev 0.1.14-dev.10

Översikt visar delbelopp (≈) när alla kostnadskomponenter har kända belopp men timdata är ofullständig. Skillnad anges som besparing eller merkostnad med timpris; preliminär jämförelse kan ändras. Ackumulerade timdiagram använder linjer, streckade vid luckor, med glesare datumetiketter och zoom; dygn/vecka behåller grupperade staplar. Aggregering bevarar kända delbelopp separat från strikta totaler. Ingen ändring av källprioritering eller debiteringsregler. Regressionstest tillagt, CI/HA ännu ej verifierade.

## Dev 0.1.14-dev.11 – källprioritering

Filimport har uttryckligt val av källtyp: grid: för användarverifierade nätägarvärden, file: för övriga filer. Prioritet grid, file, influx/övrigt, power:. Bara en entydig nätägarkälla (eller flera överensstämmande nätägarkällor) löser avvikelse mot lägre prioritet; övriga konflikter behåller tidigare strikta regler. Inga observationer från annan källa raderas. Samma källtyp och filnamn uppdaterar tidigare observationer. Gamla filer klassas inte om automatiskt. Källjämförelse per timme under Datakällor, max 32 dagar, visar vald källa, alla observationer, avvikelse i kWh, luckor och lösta/olösta konflikter. Källklassning är användarens intyg, inte extern autentisering. Dev.10 visuellt godkänd av användaren; Dev.11 regressionstester tillagda, CI/HA ännu ej verifierade.

## Dev 0.1.14-dev.12

Preliminär tidsindelad effektavgift vid 1–2 högprisdygn med komplett högprisunderlag: summan av hittillsvarande dygnstoppar delad med tre, gånger 135 kr/kW, visas som miniminivå och ingår i preliminär total. Separat uppskattning = medel av tillgängliga dygnstoppar gånger 135. Strikt total förblir okänd tills tre dygn finns. Diagram och översikt visar antal dygn. Saknade högpristimmar behåller strikt hantering. Regressionstest tillagt; CI och HA ännu ej verifierade.

## Dev 0.1.14-dev.13

Översikt visar synkstatus, senast sparade timme och fördröjning mot förväntad brytpunkt, även utan importjobb. Aktuellt nätutbyte från W/aktuellt_natutbyte hämtas läsande via konfigurerat importjobb, var 10:e sekund när översikten visas. Teckenkonvention ej verifierad, visas därför som signerat nätutbyte utan import/exportetikett. Mätvärden äldre än 60 sekunder markeras som äldre; sökfönster 10 minuter. Inga nya råvärden sparas. Pågående timmes energiberäkning, kommande timpriser, effektivare historikåteranvändning och priscache återstår. Regressionstest tillagt; CI/HA ännu ej verifierade.

## Dev 0.1.14-dev.14 – pågående timme

Läsande hämtning av Wh/total_import var tionde sekund när översikten visas. Visar importerad energi sedan timgräns, medeleffekt under uppmätt del av timmen och lägsta möjliga slutliga timmedeleffekt (kWh/1h). Hanterar interpolerad gräns respektive change-only, avvisar räknarreset, lucka, motstridiga och gamla värden. Visar tidsindelad överföringskostnad och pilotens effekt+överföring när validerat pris för exakt aktuell timme/effektnivå finns. Ingen extrapolering, ingen uppskattning av tillkommande toppavgift ännu, inga preliminära värden sparas eller adderas till avslutade timmar. Kommande timpriser, prognos och priscache återstår. Regressionstest tillagt; CI/HA ej verifierade.

## Dev 0.1.14-dev.15 – kommande priser

Översikt visar kommande 48 timmars effektpriser från produktions-API för vald effektnivå. Actual har företräde framför preview, preliminära priser visas randigt, saknade timmar lämnas tomma. Preview används aldrig i historisk kostnadsberäkning. Uppdateras var femte minut när översikten visas. Enkel prognos för slutlig timmedeleffekt antar fortsatt uppmätt medeleffekt efter minst fem uppmätta minuter. Prognos påverkar inte kostnadshistoriken. API:s faktiska framtida täckning och HA/CI ej verifierade. Regressionstest för prisvalidering tillagt. Månadsprognos, toppvarning, priscache och historikoptimering återstår.

## Dev 0.1.14-dev.16 – prisprognos och cache

Hämtar från aktuell timme till slutet av sjunde kalenderdygnet i svensk normaltid. Visningsval 24/48 timmar eller hela perioden, utan ny hämtning vid byte. Visar API:s created om det finns, samt hämtningstid. Fastställda produktionspriser valideras och sparas i prices.sqlite bredvid energidatabasen, separat per produkt och UTC-timme. Fullständiga cacheintervall återanvänds i kostnadsberäkning; ofullständiga intervall hämtas igen. Prognos hämtas alltid från API och lagras inte. UAT cachas inte. Cache ingår inte i historikexport. API:s faktiska svar, CI och HA ännu ej verifierade; regressionstest tillagt.

## Dev 0.1.14-dev.17 – nollimport vid solöverskott

Tomma timmar kan i normalt räknarläge återställas till 0 kWh om identiska, omslutande observationer finns inom 24 timmar. Ändrad räknarställning över en tom timme antas inte vara noll i normalt läge. Change-only-läge behåller tidigare explicita händelsebaserade semantik. Importarbetaren försöker automatiskt återställa saknade avslutade timmar de senaste tre dygnen var 15:e minut när ordinarie import är ikapp; befintliga observationer skrivs inte över. Äldre luckor hanteras via Läs om vald månad. Kontrollera influx_change_only i HA vid ändringsloggning. Tester för omslutande nollvärden, oklara luckor och solöverskott tillagda; CI/HA och rådata 3 december ej verifierade.

## Dev 0.1.14-dev.18

Kommande effektpriser visas i öre/kW. Ackumulerad översikt visar hela tariffmånadens x-axel utan framtida kostnadsvärden. Effektavgift hittills beräknas som medelvärdet av upp till tre tillgängliga dygnstoppar gånger 135 kr/kW, på samma rad; vid färre än tre dygn kan värdet minska. Historisk slutlig total och dataluckor behåller strikt validering. Pågående timme visar effektutrymme och prognostiserad ökning relativt avslutade dygnstoppar; lågpristid påverkar inte toppavgiften. Vid otillräckligt underlag visas ingen säker gräns. Prognos bygger på uppmätt medeleffekt, ej styrning eller avisering. Regressionstester tillagda; CI/HA ej verifierade.

## Dev 0.1.14-dev.19

Ackumulerad kostnad i översikten: vid dygn/vecka behålls ackumulerade grupperade komponentstaplar på vänster Y-axel och två totalkostnadslinjer läggs till på separat höger Y-axel. Linjer visar strikt total när tillgänglig, annars känt delbelopp med streckad linje. Hela månadens x-axel behålls utan framtida kostnadsvärden. Timvyn behåller befintliga linjer utan täta staplar. Gemensam linjerendering i kostnadsanalysen visar också kända delbelopp när strikt total saknas. Inga tariffberäkningar ändrade. CI och HA-visuell verifiering återstår.

## Dev 0.1.14-dev.20

Översiktens kombinationsdiagram skiljer periodkostnader (rows, ej ackumulerade) från löpande månadstotaler (cumulative_rows). Staplar visar kostnad per dygn/vecka, linjer visar summan från månadens början på höger axel. Timvyn använder cumulative_rows. Hela månadens axel kvarstår. Fast avgift bokförs vid månadsstart och effektavgiftens förändringar kan vara negativa innan tre dygnstoppar finns. Regressionstest kontrollerar att summan av periodkostnader motsvarar varje ackumulerad punkt för båda modellerna. CI/HA ej verifierade.

## Dev 0.1.14-dev.21

Översiktens kostnadsdiagram fördelar hela den fasta avgiften för båda modellerna samt hittills beräknad tidsdifferentierad effektavgift jämnt över månadens avslutade timmar. Överföring och timprisets effekt förblir faktiska timkostnader. Staplar visar fördelad periodkostnad, linjer dess ackumulerade summa; sista punkten motsvarar månadens kostnad hittills vid komplett underlag. Fördelningen är retrospektiv och tidigare punkter ändras när fler timmar tillkommer. Framtida timmar är tomma. Historisk kostnadsanalys och tariffregler oförändrade. Regressionstest uppdaterat; CI/HA ej verifierade.
