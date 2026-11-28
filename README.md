# Tariffkollen

Jämför Göteborg Energi Elnäts tariffer på samma förbrukningsprofil, historiskt och för innevarande månad.

## Status
Planeringsfas. Ingen körbar implementation eller verifierad installation ännu.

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
