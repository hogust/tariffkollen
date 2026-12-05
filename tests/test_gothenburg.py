from datetime import datetime

from tariffkollen.core import Hour, expected_hours
from tariffkollen.gothenburg import high_price, month_bounds, monthly_cost, pilot_cost, pilot_price_environment


def test_high_price_uses_normal_time_and_holidays():
    assert not high_price(datetime.fromisoformat("2026-03-30T07:00+02:00"))
    assert high_price(datetime.fromisoformat("2026-03-30T20:00+02:00"))
    assert not high_price(datetime.fromisoformat("2026-03-30T21:00+02:00"))
    assert not high_price(datetime.fromisoformat("2026-12-24T12:00+01:00"))


def test_full_month_and_missing_peak():
    hours = list(expected_hours(*month_bounds("2026-11")))
    rows = [Hour(hour, 1, "influx") for hour in hours]
    result = monthly_cost("2026-11", 6, rows)
    assert result["expected_hours"] == 720
    assert result["effect_sek"] == 135
    assert result["total_sek"] == 381.8

    partial = monthly_cost("2026-11", 6, [row for row in rows if not high_price(row.start)])
    assert partial["unresolved_high_price_hours"] > 0
    assert partial["effect_sek"] is None
    assert partial["total_sek"] is None

    conflict = monthly_cost("2026-11", 6, rows + [Hour(hours[0], 2, "file:grid.csv")])
    assert conflict["conflicting_hours"] == 1
    assert conflict["total_sek"] is None


def test_pilot_uses_vat_price_and_ignores_preview():
    validity = {"fromIncluding": "2026-12-01", "toExcluding": "2028-01-01"}
    actual = {"start": "2026-11-01T00:00:00+01:00", "end": "2026-11-01T01:00:00+01:00",
              "priceIncVat": 0.5, "priceExVat": 0.4}

    class API:
        def tariffs(self):
            return {"tariffs": [{
                "id": "tariff", "product": "GN6KWST", "direction": "consumption", "validPeriod": validity,
                "fixedPrice": {"components": [{"pricedPeriod": "P1Y", "validPeriod": validity,
                                               "price": {"priceIncVat": 2400, "currency": "SEK"}}]},
                "energyPrice": {"components": [{"reference": "main", "type": "fixed", "unit": "kWh",
                                                "validPeriod": validity,
                                                "price": {"priceIncVat": 0.06, "currency": "SEK"}}]},
                "powerPrice": {"costFunction": "sum(power(h)*price(h))",
                               "components": [{"type": "dynamic", "unit": "kW", "validPeriod": validity}]},
            }]}

        def prices(self, product, start, end):
            return {"currency": "SEK", "unit": "kW", "actual": [actual], "preview": [actual]}

    row = Hour(datetime.fromisoformat(actual["start"]), 4, "influx")
    result = pilot_cost(API(), "2026-11", 6, [row])
    assert result["simulation"] is True
    assert result["matched_hours"] == 1
    assert result["missing_price_hours"] == 719
    assert result["fixed_sek"] == 200
    assert result["known_transfer_sek"] == 0.24
    assert result["known_effect_sek"] == 2
    assert result["total_sek"] is None


def test_history_includes_uat_reserve_scenario():
    assert pilot_price_environment("2025-12") == "uat"
    assert pilot_price_environment("2026-01") == "uat"
    assert pilot_price_environment("2026-10") == "uat"
    assert pilot_price_environment("2026-11") == "production"
    assert pilot_price_environment("2026-12") == "production"
    assert not high_price(datetime.fromisoformat("2024-03-29T12:00+01:00"))


def test_november_cost_so_far_excludes_the_remaining_55_hours():
    start, _ = month_bounds("2026-11")
    cutoff = datetime.fromisoformat("2026-11-28T17:00+01:00")
    rows = [Hour(hour, 1, "influx") for hour in expected_hours(start, cutoff)]
    result = monthly_cost("2026-11", 14, rows, cutoff=cutoff)
    assert result["expected_hours"] == 665
    assert result["remaining_hours"] == 55
    assert result["missing_hours"] == 0
    assert result["unresolved_high_price_hours"] == 0
    assert result["effect_sek"] == 135
    assert result["period_total_sek"] == 548.23
    assert result["total_sek"] is None


def test_first_two_days_preliminary_effect():
    from tariffkollen.analysis import peak_days
    start,_=month_bounds("2026-12")
    cutoff=datetime.fromisoformat("2026-12-02T13:00+01:00")
    rows=[Hour(h,5 if h.astimezone(start.tzinfo).day==1 else 4,"influx") for h in expected_hours(start,cutoff)]
    result=monthly_cost("2026-12",14,rows,cutoff=cutoff)
    assert result["effect_provisional"]
    assert result["peak_days_count"]==2
    assert result["effect_sek"]==607.5
    assert result["effect_estimate_sek"]==607.5
    assert result["period_total_sek"] is None
    report=peak_days("2026-12",rows,cutoff)
    assert report["effect_sek"]==607.5
    assert report["effect_estimate_sek"]==607.5
