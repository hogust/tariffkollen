"""Raw Grid Tariff API client. No assumptions about tariff payload structure."""
import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote

class GridAPI:
    def __init__(self, environment="production"):
        domains = {"production":"api.goteborgenergi.cloud","uat":"api.uat.goteborgenergi.cloud"}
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
    def prices(self, product, start, end):
        if start.utcoffset() is None or end.utcoffset() is None or end <= start:
            raise ValueError("Expected valid aware time interval")
        if (end-start).days > 366:
            raise ValueError("Use shorter price intervals")
        return self.get("/prices", product=product, fromIncluding=start.isoformat(), toExcluding=end.isoformat())
