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

Välj från- och tillmånad under **Tariffer**. Varje månad får två staplar på samma skala och en knapp för kostnadsdetaljer. För pågående månad visas kostnad hittills med hela den fasta månadsavgiften och preliminära rörliga avgifter. Timmar efter importens normala brytpunkt räknas som återstående timmar.

Den tidsindelade modellen använder 2026 års prislista som referens även för äldre månader. Timprispiloten stöder 6, 10 och 14 kW. Hösten 2021 till slutet av 2025 använder simulerade UAT-priser. November 2026 visas som en simulering med publicerade produktionspriser. Pilotavtalet gäller från december 2026. Januari–oktober 2026 saknar pilotjämförelse i appen.

## Kör fristående med Docker

Kör `docker compose up --build` i repot och öppna [http://localhost:8000](http://localhost:8000). Compose sparar appens data i `./data` och binder webbgränssnittet till datorns lokala adress. För en ny Influx-anslutning anger du `TARIFFKOLLEN_INFLUX_URL` i containerns miljö, till en adress som är åtkomlig från containern.

## Läs vidare

- [Versionshistorik](CHANGELOG.md)
- [Utvecklingsregler och projektöverlämning](AGENTS.md)
- [Göteborg Energis API och prishistorik](https://www.goteborgenergi.se/utvecklarportal/prishistorik)

## Flytta energihistorik

Under Datakällor: exportera historik till en lokal JSON-fil och importera i den andra appen. Bevarar UTC-timmar och käll-ID, ingen jobbstatus eller inloggning. Befintliga observationer med samma tid/källa skrivs aldrig över; avvikelser räknas. Gräns 32 MiB/250 000 observationer. Filen innehåller privata mätvärden och ska hållas utanför GitHub. Dev är verifierad att starta enligt användaren. Importera innan full Influx-import. Nya tester tillagda; CI och HA-test återstår.
