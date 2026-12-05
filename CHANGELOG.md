# Ändringslogg

## 0.1.14

- Grupperade staplade kostnadsstaplar med gemensam kr-skala och komponentfärger.
- Inkluderar explicit märkt reservprisscenario januari–oktober 2026 och publicerade oktoberpriser.

## 0.1.13

- Jämför ett månadsintervall med två kostnadsstaplar per månad på samma skala.
- Visar kostnad hittills och preliminär effektavgift för pågående månad. Återstående timmar redovisas separat från luckor i avslutade timmar.

## 0.1.12

- Ändringsloggning räknar en ökning till timmen där det nya värdet registrerades och flaggar timmar över 20 kWh.

## 0.1.11

- Stöd för Influx-serier som loggar vid ändring. Med `influx_change_only` kan en tom timme räknas som 0 kWh om lika mätvärden omsluter timmen inom ett dygn.
- Manuell historikimport visar antalet punkter i varje saknad timme och närmaste mätvärden före och efter.

## 0.1.10

- Influx-importen hämtar mätpunkter upp till ett dygn utanför varje importblock. Det hjälper vid loggade nolltimmar nära blockgränsen. Gränsen för interpolation när räknaren ändras är fortfarande tio minuter.
- Omläsning räknar kvarvarande luckor efter orsak, inklusive timmar utan punkter i importräknaren och timmar med osäkra timgränser.

## 0.1.9

- Databasen kan anges i HA-konfigurationen med `influx_database`. Webbformuläret fyller i server och databas automatiskt och använder den lokala inloggningen.
- **Läs om hela historiken** går igenom allt som den ordinarie importen redan behandlat. Välj **Uppdatera även redan sparade Influx-värden** om du vill räkna om dem. Filimporterade värden bevaras.

## 0.1.8

- Läs om saknade timmar för en vald månad med sparad Influx-anslutning.
- Hantera Influx-inloggning i HA-konfigurationen eller via en lokal JSON-fil.

## 0.1.7

- Räknar loggade timmar med bekräftat oförändrad Wh-räknare som 0 kWh. Helt tomma timmar förblir markerade som saknade.
- Tidigare underkända timmar kan räknas om via manuell historikimport.

## 0.1.6

- Visar månadstäckning som staplar och saknade timmar eller källkonflikter per dag.
- Visar tariffavgifterna sida vid sida och kompletta månadstotaler när underlaget räcker.
- Hämtar historiska simulerade timpriser från UAT för 2021–2025. Tidsindelad avgift beräknas med 2026 års prislista som referens.

## 0.1.5

- Ny tariffvy för Göteborg Energi Elnäts tidsindelade villatariff och timprispilot. November 2026 visas som simulering före pilotavtalets start.
- Influx-servern konfigureras lokalt i HA. Befintliga importjobb behåller sin adress.
- Produktions-API:t verifierades för november för pilotens tre effektnivåer. Dataverifiering av mätluckor återstår.

## 0.1.4 — 2026-11-28

- Rättar 0.1.3:s uppstartskrasch genom FastAPI lifespan.
- Lägger till tidszonsdata för Europe/Stockholm på Windows och i Docker.
- Testar HTTP, simulerad InfluxDB, worker, paus/återuppta, omstart, sekretess och synkade HA-källor. CI bygger och startar HA-bilden.
- Lokal verifiering: 11 tester passerade; båda Docker-bilderna byggdes; HA-bilden svarade HTTP 200 på dashboard och jobbstatus.
- Efter publicering: CI passerade båda jobben. HA OS visade 0.1.4, Ingress öppnades och bevarad SQLite-historik visade full täckning före och efter omstart.
- Kvarstår: testa Influx-inloggning och ny bakgrundsimport i HA med användarens uppgifter; tariffkostnader är inte implementerade eller verifierade.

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
