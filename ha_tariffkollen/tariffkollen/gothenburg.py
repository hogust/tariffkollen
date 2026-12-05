"""Göteborg Energi Elnät's published 2026 time-of-use tariff for homes."""
from datetime import datetime, timedelta, timezone
from math import isfinite

from .core import daily_peak_average, dynamic_cost, expected_hours, hour_key, merge_hours, resolve_hours

NORMAL_TIME = timezone(timedelta(hours=1))
FIXED_SEK = {6: 200, 10: 240, 14: 370, 43: 990}
# Good Friday and Easter Monday, plus the fixed exclusions in the tariff.
HOLIDAYS = {(1, 1), (1, 6), (12, 24), (12, 25), (12, 26), (12, 31)}
# March Easter holidays within the supported comparison years.
MARCH_EASTER_HOLIDAYS = {(2024, 3, 29)}
SOURCE = "https://www.goteborgenergi.se/privat/elnat/valj-tidsindelad-elnatsavgift"


def month_bounds(month):
    start = datetime.strptime(month, "%Y-%m").replace(tzinfo=NORMAL_TIME)
    if start.strftime("%Y-%m") != month or not "2021-09" <= month <= "2026-12":
        raise ValueError("Välj en månad från september 2021 till december 2026.")
    end = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
    return start, end


def high_price(hour):
    local = hour.astimezone(NORMAL_TIME)
    return (local.month in (11, 12, 1, 2, 3) and local.weekday() < 5
            and (local.month, local.day) not in HOLIDAYS
            and (local.year, local.month, local.day) not in MARCH_EASTER_HOLIDAYS
            and 7 <= local.hour < 20)


def monthly_rows(observations):
    selected, conflicts, _ = resolve_hours(observations)
    return selected, conflicts


def monthly_cost(month, level, observations, cutoff=None):
    start, end = month_bounds(month)
    period_end = max(start, min(end, cutoff)) if cutoff is not None else end
    rows, conflicts = monthly_rows(observations)
    hours = list(expected_hours(start, period_end))
    full_hours = len(list(expected_hours(start, end)))
    conflict_hours = set(conflicts)
    missing = [hour for hour in hours if hour not in rows]
    peak_hours = [hour for hour in hours if high_price(hour)]
    missing_peak = sum(hour not in rows or hour in conflict_hours for hour in peak_hours)
    daily = {}
    for h in peak_hours:
        if h in rows and h not in conflict_hours:
            day = h.astimezone(NORMAL_TIME).date()
            daily[day] = max(daily.get(day, 0), rows[h].kw)
    top = sorted(daily.values(), reverse=True)[:3]
    provisional = period_end < end and not missing_peak and 0 < len(top) < 3
    peak = None
    if not missing_peak:
        if not peak_hours:
            peak = 0
        elif len({hour.astimezone(NORMAL_TIME).date() for hour in peak_hours}) >= 3:
            peak = daily_peak_average(rows[hour] for hour in peak_hours)
        elif provisional:
            peak = sum(top) / len(top)
    energy = sum(rows[hour].kwh for hour in hours if hour in rows)
    fixed = FIXED_SEK[level]
    transfer = energy * 0.065
    effect = peak * 135 if peak is not None else None
    subtotal = round(fixed + transfer + effect, 2) if hours and effect is not None and not missing and not conflicts else None
    return {
        "month": month, "price_year": 2026, "power_level_kw": level,
        "source": SOURCE, "includes_vat": True,
        "expected_hours": len(hours), "missing_hours": len(missing),
        "month_hours": full_hours, "remaining_hours": full_hours - len(hours),
        "period_end": period_end.isoformat(), "period_total_sek": None if provisional else subtotal,
        "conflicting_hours": len(conflicts),
        "resolved_conflict_hours": len(resolve_hours(observations)[2]), "unresolved_high_price_hours": missing_peak,
        "known_energy_kwh": energy, "peak_average_kw": peak,
        "peak_days_count": len(top), "effect_provisional": provisional,
        "effect_estimate_sek": round(sum(top) / len(top) * 135, 2) if provisional else None,
        "fixed_sek": fixed, "known_transfer_sek": round(transfer, 2),
        "effect_sek": round(effect, 2) if effect is not None else None,
        "total_sek": subtotal if period_end == end else None,
    }


def pilot_price_environment(month):
    if "2021-09" <= month <= "2026-10":
        return "uat"
    if month in ("2026-11", "2026-12"):
        return "production"
    return None


def pilot_cost(api, month, level, observations, cutoff=None, include_hourly=False):
    environment = pilot_price_environment(month)
    if level not in (6, 10, 14) or environment is None:
        return {"message": "Timpriser finns från september 2021; reservpriser 2026 är ett separat scenario. Välj 6, 10 eller 14 kW."}

    start, end = month_bounds(month)
    period_end = max(start, min(end, cutoff)) if cutoff is not None else end
    if period_end == start:
        return {"message": "Månaden har inga avslutade timmar ännu."}
    product = f"GN{level}KWST"
    catalog = api.tariffs()
    tariff, = (entry for entry in catalog["tariffs"]
               if entry["product"] == product and entry["direction"] == "consumption"
               and entry["validPeriod"]["fromIncluding"] == "2026-12-01"
               and entry["validPeriod"]["toExcluding"] >= "2027-01-01")
    fixed, = tariff["fixedPrice"]["components"]
    transfer, = (entry for entry in tariff["energyPrice"]["components"] if entry["reference"] == "main")
    power, = tariff["powerPrice"]["components"]
    if (fixed["pricedPeriod"] != "P1Y" or transfer["type"] != "fixed"
            or transfer["unit"] != "kWh" or power["type"] != "dynamic"
            or power["unit"] != "kW" or tariff["powerPrice"]["costFunction"] != "sum(power(h)*price(h))"):
        raise ValueError("Unexpected pilot tariff structure")
    for component in (fixed, transfer, power):
        period = component["validPeriod"]
        if period["fromIncluding"] != "2026-12-01" or period["toExcluding"] < "2027-01-01":
            raise ValueError("Unexpected pilot component validity")

    def sek(price):
        value = price["priceIncVat"]
        if type(value) not in (float, int) or not isfinite(value):
            raise ValueError("Invalid SEK price")
        return value

    if any(component["price"]["currency"] != "SEK" for component in (fixed, transfer)):
        raise ValueError("Unexpected pilot currency")
    # October straddles the UAT/production boundary at Swedish local midnight.
    switch = datetime(2026, 10, 31, tzinfo=NORMAL_TIME)
    prices = {}
    intervals = [(api, start, period_end)]
    if start < switch < period_end:
        from .api import GridAPI
        intervals = [(api, start, switch), (GridAPI("production"), switch, period_end)]
    for client, a, b in intervals:
        payload = client.prices(product, a, b)
        if payload["currency"] != "SEK" or payload["unit"] != "kW":
            raise ValueError("Unexpected hourly price unit")
        for entry in payload["actual"]:
            hour = hour_key(datetime.fromisoformat(entry["start"]))
            stop = hour_key(datetime.fromisoformat(entry["end"]))
            if not a <= hour < b or stop - hour != timedelta(hours=1) or hour in prices:
                raise ValueError("Unexpected or duplicate price interval")
            prices[hour] = sek(entry)
    price_basis = ("simulated" if month < "2026-01" else
                   "reserve" if month < "2026-10" else
                   "mixed_reserve" if month == "2026-10" else
                   "published_prelaunch" if month == "2026-11" else "pilot")

    rows, conflicts = monthly_rows(observations)
    for hour in conflicts:
        rows.pop(hour)
    effect, missing = dynamic_cost(rows, prices, start, period_end)
    hours = list(expected_hours(start, period_end))
    matched = len(hours) - len(missing)
    fixed_sek = sek(fixed["price"]) / 12
    transfer_sek = sum(rows[hour].kwh for hour in hours if hour in rows) * sek(transfer["price"])
    subtotal = round(fixed_sek + transfer_sek + effect, 2) if not missing else None
    return {
        **({"hourly_prices": prices, "transfer_rate": sek(transfer["price"]), "fixed_unrounded": fixed_sek} if include_hourly else {}),
        "product": product, "tariff_id": tariff["id"],
        "simulation": month < "2026-12", "price_environment": "mixed" if len(intervals)>1 else environment,
        "price_basis": price_basis,
        "missing_price_hours": sum(hour not in prices for hour in hours),
        "matched_hours": matched,
        "fixed_sek": round(fixed_sek, 2),
        "known_transfer_sek": round(transfer_sek, 2),
        "known_effect_sek": round(effect, 2) if matched else None,
        "period_total_sek": subtotal,
        "total_sek": subtotal if period_end == end else None,
    }
