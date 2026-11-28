# Ändringslogg

## 0.1.4 — 2026-11-28

- Rättar 0.1.3:s uppstartskrasch genom FastAPI lifespan.
- Lägger till tidszonsdata för Europe/Stockholm på Windows och i Docker.
- Testar HTTP, simulerad InfluxDB, worker, paus/återuppta, omstart, sekretess och synkade HA-källor. CI bygger och startar HA-bilden.
- Lokal verifiering: 11 tester passerade; båda Docker-bilderna byggdes; HA-bilden svarade HTTP 200 på dashboard och jobbstatus.
- Kvarstår: verifiera 0.1.4 i riktig HA OS/Ingress med användarens InfluxDB; tariffkostnader är inte implementerade eller verifierade.
