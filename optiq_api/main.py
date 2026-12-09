"""
OptiQ FastAPI backend

Ажиллуулах:
    pip install -r requirements.txt
    export GEMINI_API_KEY=...            # Windows: set GEMINI_API_KEY=...
    uvicorn main:app --reload --port 8000
Docs: http://localhost:8000/docs
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path
from statistics import NormalDist
from typing import Literal

from dotenv import load_dotenv
load_dotenv()  # .env файлаас GEMINI_API_KEY уншина (бусад import-оос өмнө)

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from optiq_engine import load_engine, recommend_order, LAST_TRAIN_D
from explainer import (build_llm_payload, explain_with_gemini, fallback_explanation,
                       verify_numbers, GEMINI_MODEL)

DATA = Path(os.getenv("OPTIQ_DATA_DIR", Path(__file__).parent / "data"))
ALLOWED_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

# Үйлчилгээний түвшин -> z утга
Z_TABLE = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}

state = {}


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

    # Бараа бүрийн товч мэдээлэл
    last365 = hist[hist.d_num > LAST_TRAIN_D - 365].groupby("item_id")["sales"].sum()
    last28 = hist[hist.d_num > LAST_TRAIN_D - 28].groupby("item_id")["sales"].mean()
    price = hist.sort_values("date").groupby("item_id")["sell_price"].last()
    dept = hist.drop_duplicates("item_id").set_index("item_id")["dept_id"]
    fut_mean = fc.groupby("item_id")["pred"].mean()
    state["items"] = sorted(
        [{
            "item_id": i,
            "dept_id": dept[i],
            "units_last_365d": int(last365[i]),
            "avg_daily_last_28d": round(float(last28[i]), 1),
            "avg_daily_forecast": round(float(fut_mean[i]), 1),
            "current_price": round(float(price[i]), 2),
            "forecast_error": round(float(eng["item_rmse"][i]), 2),
        } for i in eng["item_rmse"].index],
        key=lambda x: -x["units_last_365d"],
    )
    state["item_ids"] = {x["item_id"] for x in state["items"]}

    # Календарь: ирэх 28 хоногийн баяр, SNAP өдрүүд (бүх бараанд адил)
    one = eng["full"][eng["full"].d_num > LAST_TRAIN_D].drop_duplicates("d_num").sort_values("d_num")
    state["calendar"] = {
        "dates": [str(d.date()) for d in one["date"]],
        "events": [{"date": str(r.date.date()), "name": r.event_name_1, "type": r.event_type_1}
                   for r in one.itertuples() if r.event_name_1 != "None"],
        "snap_dates": [str(r.date.date()) for r in one.itertuples() if r.snap == 1],
    }
    state["engine"] = eng
    yield
    state.clear()


app = FastAPI(title="OptiQ API", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def _check_item(item_id: str):
    if item_id not in state["item_ids"]:
        raise HTTPException(404, f"Бараа олдсонгүй: {item_id}")


# ----------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "items": len(state["items"]), "gemini_model": GEMINI_MODEL,
            "gemini_key_set": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))}


@app.get("/items")
def list_items():
    """Бараа сонгох dropdown-д зориулсан жагсаалт (борлуулалтаар эрэмбэлсэн)."""
    return state["items"]


@app.get("/forecast/{item_id}")
def get_forecast(item_id: str, history_days: int = Query(56, ge=7, le=365)):
    """График зурахад: сүүлийн N өдрийн бодит борлуулалт + ирэх 28 хоногийн таамаглал."""
    _check_item(item_id)
    eng = state["engine"]
    h = eng["hist"][eng["hist"].item_id == item_id].tail(history_days)
    f = eng["forecast"][eng["forecast"].item_id == item_id].sort_values("date")
    return {
        "item_id": item_id,
        "history": [{"date": str(r.date.date()), "sales": int(r.sales)} for r in h.itertuples()],
        "forecast": [{"date": str(r.date.date()), "pred": round(float(r.pred), 1)} for r in f.itertuples()],
        "forecast_error": round(float(eng["item_rmse"][item_id]), 2),
        "calendar_events": state["calendar"]["events"],
    }


class OrderRequest(BaseModel):
    item_id: str
    current_stock: int = Field(20, ge=0, description="Одоогийн үлдэгдэл (ширхэг)")
    lead_time: int = Field(3, ge=1, le=28, description="Нийлүүлэлтийн хугацаа (хоног)")
    service_level: Literal[0.90, 0.95, 0.99] = 0.95
    explain: bool = True


@app.post("/order")
def order(req: OrderRequest):
    """Захиалгын хэмжээ + (сонголтоор) Gemini-ийн Монгол тайлбар."""
    _check_item(req.item_id)
    eng = state["engine"]
    result = recommend_order(eng, req.item_id, req.current_stock, req.lead_time, z=Z_TABLE[req.service_level])
    result["service_level"] = req.service_level

    if not req.explain:
        return {"order": result, "explanation": None}

    item_hist = eng["hist"][eng["hist"].item_id == req.item_id].sort_values("date")
    payload = build_llm_payload(result, item_hist, state["calendar"])
    try:
        expl, source, error = explain_with_gemini(payload), "gemini", None
        check = verify_numbers(expl, payload)
        if not check["numbers_ok"]:           # Тоо таарахгүй бол найдваргүй тайлбарыг ашиглахгүй
            expl, source, error = fallback_explanation(payload), "fallback", "gemini_numbers_mismatch:" + str(check)
            check = verify_numbers(expl, payload)
    except Exception as e:                    # түлхүүр алга, квот, сүлжээ г.м.
        expl, source, error = fallback_explanation(payload), "fallback", f"{type(e).__name__}: {e}"[:300]
        check = verify_numbers(expl, payload)

    return {"order": result, "explanation": expl, "explanation_source": source,
            "verification": check, "explanation_error": error}
