"""Нөөцийн бүртгэл: SUPABASE_URL + SUPABASE_KEY байвал Supabase, үгүй бол локал JSON файл."""
import json
import os
from pathlib import Path

import httpx


def _env(name):
    """Орчны хувьсагчийн хоосон зай, хашилтыг цэвэрлэнэ (хуулахдаа төгсгөлд орсон зай HTTP header-ийг эвддэг)."""
    return (os.getenv(name) or "").strip().strip('"').strip("'")

META = "__meta__"   # Supabase-д sim_day-г энэ мөрт (stock талбарт) хадгална


class Store:
    def __init__(self, local_dir, ns="default"):
        self.ns = ns
        self.url = _env("SUPABASE_URL").rstrip("/")
        self.key = _env("SUPABASE_KEY")
        self.mode = "supabase" if self.url and self.key else "local"
        self.path = Path(local_dir) / f"inventory_{ns}.json"

    def _h(self):
        if self.key.startswith("sb_publishable_") or self.key.startswith("sb_anon"):
            raise RuntimeError("SUPABASE_KEY нь нийтийн (publishable/anon) түлхүүр байна. Supabase → Settings → API Keys дахь SECRET түлхүүр (sb_secret_... эсвэл service_role) хэрэгтэй.")
        return {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates"}

    def load(self):
        """-> (items {id: {stock, lead_time}}, sim_day)"""
        if self.mode == "supabase":
            p = f"{self.ns}:"
            r = httpx.get(f"{self.url}/rest/v1/inventory", params={"select": "item_id,stock,lead_time", "item_id": f"like.{p}*"},
                          headers=self._h(), timeout=15)
            r.raise_for_status()
            rows = {x["item_id"][len(p):]: x for x in r.json()}
            sim = rows.pop(META, {}).get("stock", 0)
            return {k: {"stock": v["stock"], "lead_time": v["lead_time"]} for k, v in rows.items()}, sim
        if self.path.exists():
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d.get("items", {}), d.get("sim_day", 0)
        return {}, 0

    def save(self, items, sim_day):
        """items = {id: {stock, lead_time}} (өөрчлөгдсөн хэсэг эсвэл бүгд)"""
        if self.mode == "supabase":
            rows = [{"item_id": f"{self.ns}:{k}", "stock": int(v["stock"]), "lead_time": int(v["lead_time"])} for k, v in items.items()]
            rows.append({"item_id": f"{self.ns}:{META}", "stock": int(sim_day), "lead_time": 0})
            r = httpx.post(f"{self.url}/rest/v1/inventory?on_conflict=item_id", headers=self._h(), json=rows, timeout=20)
            r.raise_for_status()
            return
        cur, _ = self.load()
        cur.update(items)
        self.path.write_text(json.dumps({"items": cur, "sim_day": sim_day}, ensure_ascii=False), encoding="utf-8")