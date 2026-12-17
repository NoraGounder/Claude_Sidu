"""Geocoding (Nominatim), door-to-door public transport time (MVG journey planner), supermarkets nearby."""
from __future__ import annotations

import datetime as dt
import math
import re
from zoneinfo import ZoneInfo

NOMINATIM = "https://nominatim.openstreetmap.org/search"
MVG_ROUTES = "https://www.mvg.de/api/bgw-pt/v3/routes"
MVG_NEARBY = "https://www.mvg.de/api/bgw-pt/v3/stations/nearby"  # stations within roughly 750-950 m
BERLIN = ZoneInfo("Europe/Berlin")


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def next_monday_8am_utc() -> str:
    today = dt.datetime.now(BERLIN).date()
    days = (7 - today.weekday()) % 7 or 7
    local = dt.datetime.combine(today + dt.timedelta(days=days), dt.time(8, 0), BERLIN)
    return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class Enricher:
    def __init__(self, client, store, cfg):
        self.c, self.st, self.cfg = client, store, cfg
        self.work = cfg.get("work") or {}
        self.when = next_monday_8am_utc()

    # geocoding
    def _nominatim(self, q: str):
        if self.st.cache_has("geo", q):
            return self.st.cache_get("geo", q)
        r = self.c.get(NOMINATIM, api=True, delay=1.2, params={"q": q, "format": "json", "limit": 1, "countrycodes": "de"})
        if r is None or r.status_code != 200:
            return None  # transient: try again next run
        val = None
        if r.json():
            hit = r.json()[0]
            val = [float(hit["lat"]), float(hit["lon"])]
        self.st.cache_put("geo", q, val)
        return val

    def geocode(self, it: dict):
        street, pc, district = it.get("street"), it.get("postcode"), it.get("district") or ""
        if street and re.search(r"besichtigung|auf anfrage|on request", street, re.I):
            street = None
        if re.search(r"zimmer|wohnung|\bwg\b", it.get("city") or "", re.I):
            it["city"] = "München"
        munich = (pc or "").startswith(("80", "81")) or "münchen" in (it.get("city") or "").lower() and not pc
        if munich:
            city = "München"
        elif it.get("city") and "münchen" not in it["city"].lower():
            city = it["city"].split(" - ")[0]
        else:
            city = district.split("-")[0] if district else ""
        tries = []
        if street:
            tries.append((f"{street}, {pc + ' ' if pc else ''}{city}".strip(", "), "street"))
        if pc:
            tries.append((f"{pc} {city}".strip(), "postcode"))
        if district:
            tries.append((f"{district.split('-')[0]}, {city or 'Bayern'}", "district"))
        for q, precision in tries:
            hit = self._nominatim(q)
            if hit:
                it["lat"], it["lon"], it["geo_precision"] = hit[0], hit[1], precision
                return
        it["geo_precision"] = None

    def crow_km(self, it: dict) -> float | None:
        if not self.work.get("lat") or it.get("lat") is None:
            return None
        return round(haversine_km((it["lat"], it["lon"]), (self.work["lat"], self.work["lon"])), 1)

    # commute
    def _route(self, origin: tuple[float, float], dest: tuple[float, float]):
        key = f"{origin[0]:.3f},{origin[1]:.3f}>{dest[0]:.4f},{dest[1]:.4f}@{self.when[11:16]}"
        if self.st.cache_has("route", key):
            return self.st.cache_get("route", key)
        r = self.c.get(MVG_ROUTES, api=True, delay=0.6, params={
            "originLatitude": origin[0], "originLongitude": origin[1],
            "destinationLatitude": dest[0], "destinationLongitude": dest[1],
            "routingDateTime": self.when, "routingDateTimeIsArrival": "false",
            "transportTypes": "SCHIFF,RUFTAXI,BAHN,UBAHN,TRAM,SBAHN,BUS,REGIONAL_BUS",
        })
        best = None
        if r is None or r.status_code != 200:
            return None  # transient: not cached
        if r.status_code == 200:
            try:
                conns = r.json()
            except ValueError:
                conns = []
            for c in conns[:6]:
                parts = c.get("parts") or []
                if not parts:
                    continue
                t0 = dt.datetime.fromisoformat(parts[0]["from"]["plannedDeparture"])
                t1 = dt.datetime.fromisoformat(parts[-1]["to"]["plannedDeparture"])
                mins = round((t1 - t0).total_seconds() / 60)
                legs = [p["line"].get("label") for p in parts if p["line"].get("label") not in ("Fussweg", None)]
                walk = 0
                station = None
                if parts[0]["line"].get("label") == "Fussweg" and len(parts) > 1:
                    walk = round((dt.datetime.fromisoformat(parts[1]["from"]["plannedDeparture"]) - t0).total_seconds() / 60)
                    station = parts[1]["from"].get("name")
                elif parts:
                    station = parts[0]["from"].get("name")
                cand = {"min": mins, "legs": legs, "walk_to_first_stop": walk, "first_stop": station}
                if best is None or mins < best["min"]:
                    best = cand
        self.st.cache_put("route", key, best)
        return best

    def commute(self, it: dict):
        if not self.work.get("lat") or it.get("lat") is None:
            return
        home = (it["lat"], it["lon"])
        office = (self.work["lat"], self.work["lon"])
        it["crow_km"] = round(haversine_km(home, office), 1)
        if it["crow_km"] > self.cfg["search"]["max_crow_km"]:
            it["commute_min"] = None
            it["commute_note"] = "too far to route"
            return
        prefs = self.cfg.get("prefs", {})
        limit = self.cfg["search"]["max_commute_min"]
        best = None
        if prefs.get("last_mile_bike") and self.work.get("station_lat"):
            st = self._route(home, (self.work["station_lat"], self.work["station_lon"]))
            if st:
                it["commute_bike"] = st["min"] + prefs.get("bike_last_mile_min", 6)
                it["walk_to_stop"], it["first_stop"] = st["walk_to_first_stop"], st["first_stop"]
                best = it["commute_bike"]
                if best > limit + 10:  # hopeless even with a bike: skip the second request
                    it["commute_min"] = best
                    return
        pt = self._route(home, office)
        if pt:
            it["commute_pt"] = pt["min"]
            it["commute_legs"] = pt["legs"]
            if it.get("walk_to_stop") is None:
                it["walk_to_stop"], it["first_stop"] = pt["walk_to_first_stop"], pt["first_stop"]
            best = min(best, pt["min"]) if best is not None else pt["min"]
        it["commute_min"] = best

    def airports(self, it: dict):
        """Minutes by public transport from each airport to the home, Monday 08:00 (arriving on an early flight)."""
        if it.get("lat") is None:
            return
        got = dict(it.get("airports") or {})
        for ap in self.cfg["search"].get("airports") or []:
            if ap["code"] in got:
                continue
            r = self._route((ap["lat"], ap["lon"]), (it["lat"], it["lon"]))
            if r:
                got[ap["code"]] = r["min"]
        it["airports"] = got

    def sbahn(self, it: dict):
        """Nearest S-Bahn station in MVG's nearby list (sbahn_m stays None when none is within its ~800 m reach)."""
        if it.get("lat") is None:
            return
        key = f"{it['lat']:.4f},{it['lon']:.4f}"
        if self.st.cache_has("sbahn", key):
            hit = self.st.cache_get("sbahn", key)
        else:
            r = self.c.get(MVG_NEARBY, api=True, delay=0.6, params={"latitude": it["lat"], "longitude": it["lon"]})
            if r is None or r.status_code != 200:
                return  # transient: try again next run
            try:
                stations = r.json()
            except ValueError:
                return
            sb = sorted((s.get("distanceInMeters") or 0, s.get("name")) for s in stations if "SBAHN" in (s.get("transportTypes") or []))
            hit = [sb[0][0], sb[0][1]] if sb else None
            self.st.cache_put("sbahn", key, hit)
        it["sbahn_m"], it["sbahn_station"] = (hit[0], hit[1]) if hit else (None, None)

    # daily life
    def supermarkets(self, it: dict):
        if it.get("lat") is None:
            return
        lat, lon = it["lat"], it["lon"]
        key = f"{lat:.3f},{lon:.3f}"
        if self.st.cache_has("poi", key):
            hits = self.st.cache_get("poi", key)
        else:
            dlat, dlon = 0.0065, 0.0095  # roughly 700 m each way
            r = self.c.get(NOMINATIM, api=True, delay=1.2, params={
                "q": "supermarket", "format": "json", "limit": 40, "bounded": 1,
                "viewbox": f"{lon - dlon},{lat + dlat},{lon + dlon},{lat - dlat}",
            })
            if r is None or r.status_code != 200:
                return
            hits = [[float(h["lat"]), float(h["lon"]), h.get("name") or ""] for h in r.json()]
            self.st.cache_put("poi", key, hits)
        dists = sorted((haversine_km((lat, lon), (h[0], h[1])) * 1000, h[2]) for h in hits)
        it["supermarkets_600m"] = sum(1 for d, _ in dists if d <= 600)
        it["nearest_supermarket_m"] = round(dists[0][0]) if dists else None
        it["nearest_supermarket"] = dists[0][1] if dists else None
