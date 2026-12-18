"""
Gemini тайлбарлагч.
ML + захиалгын тооцоог кодоор бодсон тул LLM зөвхөн ТАЙЛБАРЛАНА (тоо бодохгүй).
Орчны хувьсагч: GEMINI_API_KEY, (заавал биш) GEMINI_MODEL
"""
import json
import os
import re

from pydantic import BaseModel, Field

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

SYSTEM_PROMPT = """Чи OptiQ системийн нөөцийн зөвлөх. Хүнсний дэлгүүрийн менежерт захиалгын саналыг ойлгомжтой тайлбарлана.
Захиалгын хэмжээг ML таамаглал болон кодоор бодсон. Чиний үүрэг зөвхөн тайлбарлах, тоо бодох биш.

ДҮРЭМ:
1. Зөвхөн хэрэглэгчийн өгсөн JSON доторх тоог ашигла. Өөрөө тоо бодохгүй, шинэ тоо зохиохгүй, тооцоог өөрчлөхгүй.
2. Захиалах хэмжээг (calc.order_quantity) JSON-д байгаагаар нь ЯГ ТЭР ТООГООР бич.
3. Зөвхөн Монгол хэлээр, энгийн, товч бич. Нэгжийг "ширхэг", "хоног" гэж хэрэглэ.
4. "RMSE", "lag", "XGBoost" гэх мэт техникийн нэр томьёо бүү хэрэглэ. Оронд нь "таамаглалын алдаа", "эрэлтийн савлагаа" гэж хэл.
5. calc.needs_order=false бол "захиалах шаардлагагүй" гэж ойлгомжтой хэлж, calc.days_of_cover-ийг ашиглан хэзээ дахин шалгахыг санал болго.
6. calc.needs_order=true бол яагаад захиалах ёстойг (эрэлт, аюулгүйн нөөц, одоогийн үлдэгдэл) холбож тайлбарла.
7. model_error.volatility нь "өндөр" бол аюулгүйн нөөц өндөр байгааг энэ савлагаатай холбож тайлбарла. "бага" бол нөөц бага байгааг хэл.
8. calendar дахь баяр, SNAP өдрийг эрэлтэд нөлөөлж болзошгүй гэж дурд. Хоосон бол дурдахгүй.
9. Өгөгдөлд байхгүй зүйлийг (нийлүүлэгчийн нөхцөл, хадгалах хугацаа, үнийн хөнгөлөлт) мэдэгдэхгүй.
10. Хүнсний хаягдлын тухай зөвхөн өгөгдсөн тоон дээр үндэслэн, нэг өгүүлбэрээс хэтрэхгүй дурд.

ХАРИУГ ӨГӨГДСӨН JSON СХЕМЭЭР ӨГ:
- summary: 1-2 өгүүлбэрт захиалгын санал (хэдэн ширхэг, хэзээнээс хэзээ хүртэлх эрэлтэд)
- reasons: 3-4 богино шалтгаан (жагсаалт)
- risk: нэг өгүүлбэрт гол эрсдэл
- action: нэг өгүүлбэрт менежер юу хийх вэ
"""


class Explanation(BaseModel):
    summary: str = Field(description="1-2 өгүүлбэрт захиалгын санал")
    reasons: list[str] = Field(description="3-4 богино шалтгаан")
    risk: str
    action: str


# ----------------------------------------------------------------------
# LLM-д өгөх JSON (бүх тоог кодоор урьдчилан бодсон)
# ----------------------------------------------------------------------
def volatility_label(rmse, avg_daily_forecast):
    # Алдаа нь өдрийн дундаж эрэлтийн хэдэн хувь вэ. Босгыг 100 барааны тархалтаар (33%/67% квантил) тогтоосон.
    if avg_daily_forecast <= 0:
        return "тодорхойгүй"
    r = rmse / avg_daily_forecast
    return "бага" if r < 0.45 else ("дунд" if r < 0.6 else "өндөр")


def build_llm_payload(order, hist_item, calendar_ctx, offset=0):
    """order = recommend_order() үр дүн; hist_item = тухайн барааны түүх DataFrame."""
    daily = order["daily_forecast_next28"]
    lt = order["lead_time_days"]
    last7 = int(hist_item.tail(7)["sales"].sum())
    prev7 = int(hist_item.tail(14).head(7)["sales"].sum())
    next7 = round(sum(daily[:7]), 1)
    avg_daily = sum(daily) / len(daily)
    weeks = order["last_4_weeks_sales"]
    pct = lambda a, b: round((a - b) / b * 100, 1) if b else None  # noqa: E731

    ev = calendar_ctx["events"]
    snap = calendar_ctx["snap_dates"]
    first_dates = set(calendar_ctx["dates"][offset:offset + lt])
    return {
        "item_id": order["item_id"],
        "service_level_pct": round({1.28: 90, 1.65: 95, 2.33: 99}.get(order["service_level_z"], 95)),
        "inputs": {"current_stock": order["current_stock"], "lead_time_days": lt},
        "forecast": {
            "period": f'{order["forecast_start"]} - {order["forecast_end"]}',
            "lead_time_demand": order["lead_time_demand"],
            "next_7d_total": next7,
            "next_28d_total": round(sum(daily), 1),
            "last_7d_actual": last7,
            "change_next7_vs_last7_pct": pct(next7, last7),
        },
        "history": {
            "last_4_weeks_sales_oldest_to_newest": weeks,
            "last_week_vs_prev_week_pct": pct(last7, prev7),
        },
        "model_error": {
            "avg_daily_error": order["item_rmse"],
            "volatility": volatility_label(order["item_rmse"], avg_daily),
        },
        "calc": {
            "safety_stock": order["safety_stock"],
            "reorder_point": order["reorder_point"],
            "order_quantity": order["order_quantity"],
            "needs_order": order["needs_order"],
            "days_of_cover": round(order["current_stock"] / avg_daily, 1) if avg_daily else None,
        },
        "calendar": {
            "events_in_lead_time": [e for e in ev if e["date"] in first_dates],
            "events_next_28d": ev,
            "snap_days_in_lead_time": len([d for d in snap if d in first_dates]),
            "snap_days_next_28d": len(snap),
        },
        "horizon_days": len(daily),
    }


# ----------------------------------------------------------------------
# Gemini дуудлага
# ----------------------------------------------------------------------
def explain_with_gemini(payload):
    from google import genai
    from google.genai import types

    client = genai.Client()  # GEMINI_API_KEY-г орчноос авна
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents="Дараах JSON дээр үндэслэн тайлбар бич:\n" + json.dumps(payload, ensure_ascii=False),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=Explanation,
            temperature=0.2,
        ),
    )
    data = resp.parsed.model_dump() if getattr(resp, "parsed", None) else json.loads(resp.text)
    return Explanation(**data).model_dump()


# ----------------------------------------------------------------------
# Тоо баримт шалгалт: тайлбар доторх тоо бүр payload-д байгаа эсэх
# ----------------------------------------------------------------------
def _flatten_numbers(obj, out):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.add(round(float(obj), 1))
        out.add(float(round(obj)))
    elif isinstance(obj, dict):
        for v in obj.values():
            _flatten_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _flatten_numbers(v, out)
    elif isinstance(obj, str):
        for m in re.findall(r"\d+(?:\.\d+)?", obj):
            out.add(float(m))


def verify_numbers(explanation, payload):
    """Тайлбар дахь тоо бүр өгөгдсөн JSON-д байгаа эсэхийг шалгана (хаягдсан тоог буцаана)."""
    allowed = {4.0, 7.0, 28.0}
    _flatten_numbers(payload, allowed)
    text = " ".join([explanation["summary"], *explanation["reasons"], explanation["risk"], explanation["action"]])
    text = re.sub(r"\d{4}-\d{2}-\d{2}", " ", text)  # огноог алгасна
    found = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", text)]
    unknown = sorted({n for n in found if round(n, 1) not in allowed and float(round(n)) not in allowed})
    qty = float(payload["calc"]["order_quantity"])
    qty_ok = (qty == 0 and not payload["calc"]["needs_order"]) or qty in found
    return {"numbers_ok": not unknown and qty_ok, "unverified_numbers": unknown, "order_quantity_mentioned": qty_ok}


# ----------------------------------------------------------------------
# Gemini ажиллахгүй үед (түлхүүр алга, сүлжээ, квот) хэвлэмэл тайлбар
# ----------------------------------------------------------------------
def fallback_explanation(p):
    c, f, i = p["calc"], p["forecast"], p["inputs"]
    if c["needs_order"]:
        summary = (f'{i["lead_time_days"]} хоногийн нийлүүлэлтийн хугацаанд {f["lead_time_demand"]} ширхэг '
                   f'зарагдана гэж таамагласан. {c["order_quantity"]} ширхэг захиалахыг санал болгож байна.')
        action = f'{c["order_quantity"]} ширхэг захиалга өгнө үү.'
    else:
        summary = "Одоогийн үлдэгдэл хангалттай тул захиалах шаардлагагүй."
        action = f'Үлдэгдэл ойролцоогоор {c["days_of_cover"]} хоногийн эрэлтийг хангана. Дараа нь дахин шалгана уу.'
    reasons = [
        f'Нийлүүлэлтийн хугацааны эрэлт {f["lead_time_demand"]} ширхэг.',
        f'Аюулгүйн нөөц {c["safety_stock"]} ширхэг (эрэлтийн савлагаа: {p["model_error"]["volatility"]}).',
        f'Одоогийн үлдэгдэл {i["current_stock"]} ширхэг.',
    ]
    return {"summary": summary, "reasons": reasons,
            "risk": "Таамаглал бодит эрэлтээс зөрөх эрсдэлтэй тул аюулгүйн нөөцийг оруулсан.",
            "action": action}
