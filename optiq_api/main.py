"""
OptiQ FastAPI backend

Ажиллуулах:
    pip install -r requirements.txt
    uvicorn main:app --reload --port 8000
Docs: http://localhost:8000/docs
"""
import math
import os
from contextlib import asynccontextmanager
from itertools import accumulate
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
load_dotenv()  # .env файлаас GEMINI_API_KEY, SUPABASE_* уншина (бусад import-оос өмнө)

import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from optiq_engine import load_engine, recommend_order, calendar_context, LAST_TRAIN_D
from explainer import (build_llm_payload, explain_with_gemini, fallback_explanation,
                       verify_numbers, GEMINI_MODEL)
from inventory import Store
from auth import UserStore, make_token, read_token, check_pw, public
from names import friendly_name

DATA = Path(os.getenv("OPTIQ_DATA_DIR", Path(__file__).parent / "data"))
ALLOWED_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
Z_TABLE = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}   # үйлчилгээний түвшин -> z
MAX_SIM_DAY = 7                                  # демо: хамгийн ихдээ 7 өдөр урагшлуулна
SEED_MULT = [2.0, 4.0, 6.0, 10.0]               # эхний үлдэгдэл = өдрийн таамаглал × (2 / 4 / 6 / 10 хоног), төлөв олон янз гарна

state = {}


def _seed():
    """Бараа бүрийн анхны үлдэгдэл = өдрийн дундаж × (2 / 4 / 6 / 10 хоног). Төлөв олон янз гарна."""
    return {x["item_id"]: {"stock": math.ceil(x["avg_daily_forecast"] * SEED_MULT[i % 4]), "lead_time": 3}
            for i, x in enumerate(state["items"])}


def current_user(authorization: Optional[str] = Header(None)):
    tok = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
    d = read_token(tok)
    try:
        u = state["users"].find(d["email"]) if d else None
    except Exception as e:
        raise _db_error(e)
    if not u or u["id"] != d["uid"]:
        raise HTTPException(401, "Нэвтрэх шаардлагатай")
    return u


def ctx_of(user):
    """Менежер бүрт өөрийн нөөцийн бүртгэл, өөрийн демо өдөр."""
    c = state["ctx"].get(user["id"])
    if c is None:
        store = Store(DATA, user["id"])
        items, sim = store.load()
        inv = _seed()
        inv.update({k: v for k, v in items.items() if k in inv})
        c = state["ctx"][user["id"]] = {"store": store, "inv": inv, "sim_day": min(int(sim), MAX_SIM_DAY)}
    return c


@asynccontextmanager
async def lifespan(app: FastAPI):
    eng = load_engine(
        clean_csv=str(DATA / "optiq_clean_CA1_FOODS_top100.csv"),
        calendar_csv=str(DATA / "calendar.csv"),
        prices_csv=str(DATA / "sell_prices_CA1_top100.csv"),
        model_path=str(DATA / "optiq_xgb.json"),
        item_rmse_csv=str(DATA / "item_rmse.csv"),
    )
    hist, fc = eng["hist"], eng["forecast"]
    last365 = hist[hist.d_num > LAST_TRAIN_D - 365].groupby("item_id")["sales"].sum()
    last28 = hist[hist.d_num > LAST_TRAIN_D - 28].groupby("item_id")["sales"].mean()
    price = hist.sort_values("date").groupby("item_id")["sell_price"].last()
    dept = hist.drop_duplicates("item_id").set_index("item_id")["dept_id"]
    fut_mean = fc.groupby("item_id")["pred"].mean()
    ranked = sorted(eng["item_rmse"].index, key=lambda i: -last365[i])
    state["items"] = [{
        "item_id": i, "name": friendly_name(rank), "dept_id": dept[i],
        "units_last_365d": int(last365[i]), "avg_daily_last_28d": round(float(last28[i]), 1),
        "avg_daily_forecast": round(float(fut_mean[i]), 1), "current_price": round(float(price[i]), 2),
        "forecast_error": round(float(eng["item_rmse"][i]), 2),
    } for rank, i in enumerate(ranked)]
    state["item_ids"] = {x["item_id"] for x in state["items"]}
    state["names"] = {x["item_id"]: x["name"] for x in state["items"]}
    state["calendar"] = calendar_context(eng)
    state["fc_by_item"] = {i: g.sort_values("date")["pred"].tolist() for i, g in fc.groupby("item_id")}
    state["engine"] = eng
    state["users"] = UserStore(DATA / "users_local.json")
    state["ctx"] = {}
    yield
    state.clear()


app = FastAPI(title="OptiQ API", version="2.0", lifespan=lifespan)
# Vercel deploy бүр өөрийн хаягтай (opti-xxxx-optiq3.vercel.app). Тэдгээрийг regex-ээр зөвшөөрч болно.
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_origin_regex=os.getenv("CORS_ORIGIN_REGEX") or None,
                   allow_methods=["*"], allow_headers=["*"])


def _check_item(item_id: str):
    if item_id not in state["item_ids"]:
        raise HTTPException(404, f"Бараа олдсонгүй: {item_id}")


def _meta(c):
    dates = state["calendar"]["dates"]
    return {"storage": c["store"].mode, "sim_day": c["sim_day"], "max_sim_day": MAX_SIM_DAY,
            "today": dates[c["sim_day"]], "max_lead_time": 28 - c["sim_day"]}


def _persist(c, items):
    try:
        c["store"].save(items, c["sim_day"])
    except Exception as e:
        raise HTTPException(502, f"Нөөцийн бүртгэл хадгалж чадсангүй ({c['store'].mode}): {e}")


# ----------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "items": len(state["items"]), "gemini_model": GEMINI_MODEL,
            "gemini_key_set": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
            "storage": "supabase" if state["users"].remote else "local"}


@app.get("/model-info")
def model_info(user=Depends(current_user)):
    p = DATA / "model_comparison.csv"
    if not p.exists():
        return {"models": []}
    df = pd.read_csv(p)
    return {"models": df[df.split == "test"].to_dict("records")}


@app.get("/items")
def list_items(user=Depends(current_user)):
    return state["items"]


@app.get("/forecast/{item_id}")
def get_forecast(item_id: str, history_days: int = Query(56, ge=7, le=365), user=Depends(current_user)):
    _check_item(item_id)
    eng = state["engine"]
    h = eng["hist"][eng["hist"].item_id == item_id].tail(history_days)
    f = eng["forecast"][eng["forecast"].item_id == item_id].sort_values("date")
    return {
        "item_id": item_id, "name": state["names"][item_id],
        "history": [{"date": str(r.date.date()), "sales": int(r.sales)} for r in h.itertuples()],
        "forecast": [{"date": str(r.date.date()), "pred": round(float(r.pred), 1)} for r in f.itertuples()],
        "forecast_error": round(float(eng["item_rmse"][item_id]), 2),
        "calendar_events": state["calendar"]["events"],
    }


# ---------------- Бүртгэл / нэвтрэлт ----------------
class RegisterBody(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    store_name: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=100)


class LoginBody(BaseModel):
    email: str
    password: str


def _db_error(e):
    """Өгөгдлийн сангийн алдааг ойлгомжтой болгож, CORS толгойтой хамт (500 биш) буцаана."""
    r = getattr(e, "response", None)
    detail = (r.text[:200] if r is not None else str(e)[:200])
    return HTTPException(502, f"Өгөгдлийн сангийн алдаа ({type(e).__name__}): {detail}")


@app.post("/auth/register")
def register(b: RegisterBody):
    email = b.email.strip().lower()
    try:
        if state["users"].find(email):
            raise HTTPException(409, "Энэ и-мэйл аль хэдийн бүртгэгдсэн байна")
        u = state["users"].create(b.name.strip(), b.store_name.strip(), email, b.password)
    except HTTPException:
        raise
    except Exception as e:
        raise _db_error(e)
    return {"token": make_token(u), "user": public(u)}


@app.post("/auth/login")
def login(b: LoginBody):
    try:
        u = state["users"].find(b.email.strip().lower())
    except Exception as e:
        raise _db_error(e)
    if not u or not check_pw(b.password, u["pw_hash"]):
        raise HTTPException(401, "И-мэйл эсвэл нууц үг буруу байна")
    return {"token": make_token(u), "user": public(u)}


@app.get("/auth/me")
def me(user=Depends(current_user)):
    return public(user)


# ---------------- Нөөцийн бүртгэл ----------------
class StockBody(BaseModel):
    stock: int = Field(ge=0)
    lead_time: Optional[int] = Field(None, ge=1, le=28)


class ReceiveBody(BaseModel):
    quantity: int = Field(gt=0)


@app.get("/inventory/meta")
def inventory_meta(user=Depends(current_user)):
    return _meta(ctx_of(user))


@app.get("/overview")
def overview(user=Depends(current_user)):
    """Бүх барааны төлөв: аль нь яаралтай / захиалах / хангалттай."""
    c = ctx_of(user)
    eng, off = state["engine"], c["sim_day"]
    rows = []
    for it in state["items"]:
        inv = c["inv"][it["item_id"]]
        lead = min(inv["lead_time"], 28 - off)
        r = recommend_order(eng, it["item_id"], inv["stock"], lead, z=Z_TABLE[0.95], offset=off)
        daily = r["daily_forecast_next28"]
        avg = sum(daily) / len(daily)
        cover = inv["stock"] / avg if avg else 99
        status = "urgent" if cover < lead else ("order" if r["needs_order"] else "ok")
        rows.append({"item_id": it["item_id"], "name": it["name"], "stock": inv["stock"], "lead_time": lead,
                     "avg_daily_forecast": round(avg, 1), "days_of_cover": round(cover, 1),
                     "order_quantity": r["order_quantity"], "status": status})
    rank = {"urgent": 0, "order": 1, "ok": 2}
    rows.sort(key=lambda x: (rank[x["status"]], x["days_of_cover"]))
    counts = {s: sum(1 for x in rows if x["status"] == s) for s in rank}
    return {"meta": _meta(c), "counts": counts, "rows": rows}


@app.put("/inventory/{item_id}")
def set_stock(item_id: str, body: StockBody, user=Depends(current_user)):
    _check_item(item_id)
    c = ctx_of(user)
    inv = c["inv"][item_id]
    inv["stock"] = body.stock
    if body.lead_time:
        inv["lead_time"] = body.lead_time
    _persist(c, {item_id: inv})
    return {"item_id": item_id, **inv}


@app.post("/inventory/{item_id}/receive")
def receive_order(item_id: str, body: ReceiveBody, user=Depends(current_user)):
    """Баталгаажуулсан захиалга ирэхэд үлдэгдэлд нэмнэ."""
    _check_item(item_id)
    c = ctx_of(user)
    inv = c["inv"][item_id]
    inv["stock"] += body.quantity
    _persist(c, {item_id: inv})
    return {"item_id": item_id, **inv}


@app.post("/inventory/next-day")
def next_day(user=Depends(current_user)):
    """Демо: нэг өдөр өнгөрүүлнэ. Бараа бүрийн үлдэгдлээс тэр өдрийн таамагласан борлуулалтыг хасна."""
    c = ctx_of(user)
    if c["sim_day"] >= MAX_SIM_DAY:
        raise HTTPException(400, f"Демо {MAX_SIM_DAY} өдрөөс хэтрэхгүй. 'Дахин эхлүүлэх' дарна уу.")
    d = c["sim_day"]
    for i, inv in c["inv"].items():
        inv["stock"] = max(0, inv["stock"] - round(state["fc_by_item"][i][d]))
    c["sim_day"] += 1
    _persist(c, c["inv"])
    return _meta(c)


@app.post("/inventory/reset")
def reset_inventory(user=Depends(current_user)):
    c = ctx_of(user)
    c["inv"], c["sim_day"] = _seed(), 0
    _persist(c, c["inv"])
    return _meta(c)


# ---------------- Захиалгын тооцоо ----------------
class OrderRequest(BaseModel):
    item_id: str
    current_stock: int = Field(20, ge=0)
    lead_time: int = Field(3, ge=1, le=28)
    service_level: Literal[0.90, 0.95, 0.99] = 0.95
    explain: bool = True


@app.post("/order")
def order(req: OrderRequest, user=Depends(current_user)):
    _check_item(req.item_id)
    eng, off = state["engine"], ctx_of(user)["sim_day"]
    try:
        result = recommend_order(eng, req.item_id, req.current_stock, req.lead_time,
                                 z=Z_TABLE[req.service_level], offset=off)
    except ValueError as e:
        raise HTTPException(400, str(e))
    result["service_level"] = req.service_level
    daily = result["daily_forecast_next28"]
    dates = state["calendar"]["dates"][off:]
    result["stock_runs_out_on"] = next((dates[i] for i, c in enumerate(accumulate(daily)) if c >= req.current_stock), None)
    result["days_of_cover"] = round(req.current_stock / (sum(daily) / len(daily)), 1) if sum(daily) else None
    if not req.explain:
        return {"order": result, "explanation": None}

    item_hist = eng["hist"][eng["hist"].item_id == req.item_id].sort_values("date")
    payload = build_llm_payload(result, item_hist, state["calendar"], offset=off)
    payload["item_name"] = state["names"][req.item_id]
    try:
        expl, source, error = explain_with_gemini(payload), "gemini", None
        check = verify_numbers(expl, payload)
        if not check["numbers_ok"]:
            expl, source, error = fallback_explanation(payload), "fallback", "gemini_numbers_mismatch:" + str(check)
            check = verify_numbers(expl, payload)
    except Exception as e:
        expl, source, error = fallback_explanation(payload), "fallback", f"{type(e).__name__}: {e}"[:300]
        check = verify_numbers(expl, payload)
    return {"order": result, "explanation": expl, "explanation_source": source,
            "verification": check, "explanation_error": error}