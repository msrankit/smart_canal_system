"""In-memory store with optional MongoDB mirroring (set MONGO_URI)."""
import os
from collections import defaultdict, deque


class Store:
    def __init__(self):
        self.readings = defaultdict(lambda: deque(maxlen=2000))
        self.alerts = deque(maxlen=300)
        self.state = {}  # node_id -> {"ema": float|None, "level": str, "active_rules": set}
        self.mongo = None
        uri = os.getenv("MONGO_URI")
        if uri:
            try:
                from pymongo import MongoClient
                c = MongoClient(uri, serverSelectionTimeoutMS=2000)
                c.admin.command("ping")
                self.mongo = c[os.getenv("MONGO_DB", "canal")]
                print("MongoDB connected")
            except Exception as e:  # keep running in memory-only mode
                print("MongoDB unavailable, using memory only:", e)

    def _mirror(self, coll, doc):
        if self.mongo is not None:
            try:
                self.mongo[coll].insert_one(dict(doc))
            except Exception:
                pass

    def add_reading(self, rec):
        self.readings[rec["node_id"]].append(rec)
        self._mirror("readings", rec)

    def add_alert(self, alert):
        self.alerts.appendleft(alert)
        self._mirror("alerts", alert)

    def reset(self):
        self.readings.clear(); self.alerts.clear(); self.state.clear()
