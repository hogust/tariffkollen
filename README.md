# Tariffkollen

Jämför Göteborg Energi Elnäts tidsindelade villatariff med timprispiloten på samma förbrukningsprofil. Appen kan köras i Home Assistant OS eller fristående med Docker.

## Installera i Home Assistant OS

1. Öppna appbutiken i Home Assistant och lägg till [Tariffkollens GitHub-repo](https://github.com/hogust/tariffkollen) som appförråd.
2. Installera och starta **Tariffkollen**.
3. Välj **Öppna webbgränssnitt** för att använda appen via Home Assistant Ingress.

### Anslut till InfluxDB

Öppna **Tariffkollen → Konfiguration** i Home Assistant. Använd en läsanvändare för InfluxDB 1.x.

| Fält | Värde |
| --- | --- |
| `influx_url` | InfluxDB-serverns adress, inklusive `http://` eller `https://` och vid behov port. En befintlig installation kan använda adressen från sitt sparade importjobb. |
| `influx_username`, `influx_password` | Inloggningen för läsanvändaren. |
| `influx_key_file` | Alternativ till inloggningsfälten. Ange filnamnet på en lokal JSON-fil i HA:s SSL-mapp med fälten `username` och `password`. Filen har företräde. |
| `influx_change_only` | Aktivera om Influx bara sparar förändringar för importräknaren. En ökning räknas till timmen där det nya värdet loggas. En tom timme kan räknas som 0 kWh om loggningen omsluter timmen inom ett dygn. Över 20 kWh under en timme flaggas. Läs om berörda månader med uppdatering av redan sparade Influx-värden. |

Öppna sedan **Inställningar** i Tariffkollen. Välj databas (normalt `homeassistant`), testa anslutningen och starta automatisk import. Lämna formulärets inloggningsfält tomma om du har konfigurerat inloggningen i HA. Vid serverbyte behöver du pausa jobbet och spara anslutningen på nytt.

## Använd appen

- **Importera timvärden** från InfluxDB under **Inställningar** eller från en CSV-/XLSX-fil under **Datakällor**. Filtidsstämplar behöver ange UTC-förskjutning. Effektvärden ska vara timmedeleffekt.
- **Granska datatäckningen** under **Historik**. Välj en månad och klicka på en dag för att se saknade timmar och källkonflikter. En loggad timme med bekräftat oförändrad importräknare räknas som 0 kWh.
- **Läs om tidigare luckor** under **Inställningar → Läs om saknade timmar**. Välj en månad. Omläsningen använder den sparade anslutningen, fyller bara tomma timmar och visar antalet återställda timmar i `repair.recovered`. `waiting` betyder att den löpande importen väntar på nästa färdiga timme. Manuell historikimport tar högst sju dagar per anrop.
- **Jämför kostnader** under **Tariffer**. Välj månad och effektnivå. Appen visar fast avgift, överföring och effekt inklusive moms, exklusive energiskatt och elhandel. Fullständiga månadstotaler och prisskillnader kräver täckning för båda modellerna.

### Prisperioder

Välj från- och tillmånad under **Tariffer**. Varje månad får två grupperade, staplade staplar på samma kr-skala (fast avgift, överföring och effekt) och en knapp för kostnadsdetaljer. För pågående månad visas kostnad hittills med hela den fasta månadsavgiften och preliminära rörliga avgifter. Timmar efter importens normala brytpunkt räknas som återstående timmar.

Den tidsindelade modellen använder 2026 års prislista som referens även för äldre månader. Timprispiloten stöder 6, 10 och 14 kW. Hösten 2021 till slutet av 2025 använder simulerade UAT-priser. November 2026 visas som en simulering med publicerade produktionspriser. Pilotavtalet gäller från december 2026. Januari–28 oktober 2026 använder UAT-reservpriser som ett uttryckligen märkt statiskt jämförelsescenario, inte historik. Oktober kombinerar reservpriser med UAT:s publicerade priser 29–30 oktober och produktionspriser från 31 oktober.

## Kör fristående med Docker

Kör `docker compose up --build` i repot och öppna [http://localhost:8000](http://localhost:8000). Compose sparar appens data i `./data` och binder webbgränssnittet till datorns lokala adress. För en ny Influx-anslutning anger du `TARIFFKOLLEN_INFLUX_URL` i containerns miljö, till en adress som är åtkomlig från containern.

## Läs vidare

- [Versionshistorik](CHANGELOG.md)
- [Utvecklingsregler och projektöverlämning](AGENTS.md)
- [Göteborg Energis API och prishistorik](https://www.goteborgenergi.se/utvecklarportal/prishistorik)

## History transfer

Stable 0.1.13.1 (PR #10) merged after successful pytest and addon smoke checks. Dev 0.1.14-dev.2 includes the same transfer code and tests. Export from stable Datakällor, import JSON in Dev; no credentials or job state transferred. Never upload private export to GitHub. Dev combined build and real HA import still need verification. PR #9 passed CI before history transfer merged; reconcile with main before merging it.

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
