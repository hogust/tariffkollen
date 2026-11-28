# Ändringslogg

## 0.1.4 — 2026-11-28

- Rättar 0.1.3:s uppstartskrasch genom FastAPI lifespan.
- Lägger till tidszonsdata för Europe/Stockholm på Windows och i Docker.
- Testar HTTP, simulerad InfluxDB, worker, paus/återuppta, omstart, sekretess och synkade HA-källor. CI bygger och startar HA-bilden.
- Lokal verifiering: 11 tester passerade; båda Docker-bilderna byggdes; HA-bilden svarade HTTP 200 på dashboard och jobbstatus.
- Efter publicering: CI passerade båda jobben. HA OS visade 0.1.4, Ingress öppnades och bevarad SQLite-historik visade full täckning före och efter omstart.
- Kvarstår: testa Influx-inloggning och ny bakgrundsimport i HA med användarens uppgifter; tariffkostnader är inte implementerade eller verifierade.
