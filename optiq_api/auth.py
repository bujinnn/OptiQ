"""Энгийн бүртгэл/нэвтрэлт (demo түвшин): scrypt нууц үг + HMAC гарын үсэгтэй token (хугацаатай).
Хэрэглэгчийг SUPABASE_URL+KEY байвал app_users хүснэгтэд, үгүй бол локал users_local.json-д хадгална."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from pathlib import Path

import httpx


def _env(name):
    """Орчны хувьсагчийн хоосон зай, хашилтыг цэвэрлэнэ (хуулахдаа төгсгөлд орсон зай HTTP header-ийг эвддэг)."""
    return (os.getenv(name) or "").strip().strip('"').strip("'")

SECRET = (os.getenv("AUTH_SECRET") or "dev-only-change-me").encode()
TTL = 7 * 24 * 3600


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(pw.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()


def check_pw(pw, stored):
    return hmac.compare_digest(hash_pw(pw, stored.split("$", 1)[0]), stored)


def _b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def make_token(user):
    body = _b64(json.dumps({"uid": user["id"], "email": user["email"], "exp": int(time.time()) + TTL}).encode())
    return body + "." + _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())


def read_token(tok):
    try:
        body, sig = tok.split(".")
        if not hmac.compare_digest(sig, _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())):
            return None
        d = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return d if d["exp"] > time.time() else None
    except Exception:
        return None


def public(u):
    return {"id": u["id"], "name": u["name"], "store_name": u["store_name"], "email": u["email"]}


class UserStore:
    def __init__(self, local_path):
        self.url = _env("SUPABASE_URL").rstrip("/")
        self.key = _env("SUPABASE_KEY")
        self.remote = bool(self.url and self.key)
        self.path = Path(local_path)
        self.cache = {}

    def _h(self):
        if self.key.startswith("sb_publishable_") or self.key.startswith("sb_anon"):
            raise RuntimeError("SUPABASE_KEY нь нийтийн (publishable/anon) түлхүүр байна. Supabase → Settings → API Keys дахь SECRET түлхүүр (sb_secret_... эсвэл service_role) хэрэгтэй.")
        return {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}

    def find(self, email):
        if email in self.cache:
            return self.cache[email]
        u = None
        if self.remote:
            r = httpx.get(f"{self.url}/rest/v1/app_users", params={"email": f"eq.{email}", "select": "*"}, headers=self._h(), timeout=15)
            r.raise_for_status()
            u = r.json()[0] if r.json() else None
        elif self.path.exists():
            u = json.loads(self.path.read_text(encoding="utf-8")).get(email)
        if u:
            self.cache[email] = u
        return u

    def create(self, name, store_name, email, password):
        u = {"id": uuid.uuid4().hex, "email": email, "name": name, "store_name": store_name, "pw_hash": hash_pw(password)}
        if self.remote:
            httpx.post(f"{self.url}/rest/v1/app_users", headers=self._h(), json=u, timeout=15).raise_for_status()
        else:
            d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
            d[email] = u
            self.path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.cache[email] = u
        return u