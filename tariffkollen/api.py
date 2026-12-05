"""Raw Grid Tariff API client. No assumptions about tariff payload structure."""
import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote

class GridAPI:
    def __init__(self, environment="production"):
        domains = {"production":"api.goteborgenergi.cloud","uat":"api.uat.goteborgenergi.cloud"}
        self.environment = environment
        self.base = "https://" + domains[environment] + "/gridtariff/v0"
    def get(self, path, **params):
        url = self.base + path
        if params:
            url += "?" + urlencode(params)
        req = Request(url, headers={"User-Agent":"Tariffkollen/0.1","Accept":"application/json"})
        with urlopen(req, timeout=30) as response:
            return json.load(response)
    def tariffs(self):
        return self.get("/tariffs/")
    def tariff(self, identifier):
        return self.get("/tariffs/" + quote(identifier, safe=""))
    def prices(self, product, start, end, forward=False):
        if start.utcoffset() is None or end.utcoffset() is None or end <= start:
            raise ValueError("Expected valid aware time interval")
        if (end-start).days > 366:
            raise ValueError("Use shorter price intervals")
        if self.environment!="production" or start.year<2026:
            return self.get("/prices", product=product, fromIncluding=start.isoformat(), toExcluding=end.isoformat())
        from .price_cache import cached_prices
        from .core import expected_hours
        cached=cached_prices(product,start,end)
        if not forward and len(cached)==sum(1 for _ in expected_hours(start,end)):
            return {"currency":"SEK","unit":"kW","actual":cached,"preview":[]}
        payload=self.get("/prices", product=product, fromIncluding=start.isoformat(), toExcluding=end.isoformat())
        actual=cached_prices(product,start,end,payload)
        return {**payload,"actual":actual}

