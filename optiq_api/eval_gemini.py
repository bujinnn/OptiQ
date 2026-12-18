"""
Gemini тайлбарын шалгалт: 15 тест кейс дээр тайлбар дахь тоо ML/захиалгын тооцоотой таарч буй эсэхийг шалгана.
Ажиллуулах (optiq_api хавтсанд):
    python eval_gemini.py          # жинхэнэ Gemini дуудна (GEMINI_API_KEY хэрэгтэй)
    python eval_gemini.py --dry    # Gemini-гүй, бэлэн загварын тайлбараар скриптийг шалгана
Үр дүн: eval_results.csv
"""
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from optiq_engine import load_engine, recommend_order, calendar_context
from explainer import build_llm_payload, explain_with_gemini, fallback_explanation, verify_numbers

DATA = Path(__file__).parent / "data"
DRY = "--dry" in sys.argv
# (барааны эрэмбэ, үлдэгдлийн түвшин, lead time, үйлчилгээний түвшин)
CASES = [(0, "zero", 3, .95), (0, "high", 3, .95), (1, "low", 7, .90), (2, "mid", 3, .95), (5, "high", 14, .99),
         (10, "zero", 1, .95), (15, "low", 5, .95), (20, "mid", 7, .99), (30, "high", 3, .90), (40, "low", 10, .95),
         (50, "zero", 3, .99), (60, "mid", 14, .95), (70, "high", 7, .95), (85, "low", 3, .90), (99, "mid", 28, .95)]
Z = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}

eng = load_engine(clean_csv=str(DATA / "optiq_clean_CA1_FOODS_top100.csv"), calendar_csv=str(DATA / "calendar.csv"),
                  prices_csv=str(DATA / "sell_prices_CA1_top100.csv"), model_path=str(DATA / "optiq_xgb.json"),
                  item_rmse_csv=str(DATA / "item_rmse.csv"))
cal = calendar_context(eng)
ranked = eng["hist"].groupby("item_id")["sales"].sum().sort_values(ascending=False).index.tolist()
rows = []
for n, (rank, lvl, lead, sl) in enumerate(CASES, 1):
    item = ranked[rank]
    avg = eng["forecast"][eng["forecast"].item_id == item]["pred"].mean()
    stock = {"zero": 0, "low": round(avg * lead * .5), "mid": round(avg * lead * 1.2), "high": round(avg * lead * 4)}[lvl]
    r = recommend_order(eng, item, stock, lead, z=Z[sl])
    p = build_llm_payload(r, eng["hist"][eng["hist"].item_id == item].sort_values("date"), cal)
    source, err = "fallback", ""
    try:
        if DRY:
            raise RuntimeError("dry-run")
        expl, source = explain_with_gemini(p), "gemini"
        time.sleep(4)   # үнэгүй квотын хурдны хязгаарт баригдахгүйн тулд
    except Exception as e:
        expl, err = fallback_explanation(p), str(e)[:80]
    v = verify_numbers(expl, p)
    rows.append({"case": n, "item": item, "stock": stock, "lead": lead, "service": sl, "order_qty": r["order_quantity"],
                 "source": source, "numbers_ok": v["numbers_ok"], "qty_mentioned": v["order_quantity_mentioned"],
                 "unverified": v["unverified_numbers"], "summary": expl["summary"], "error": err})
    print(f"#{n:>2} {item} stock={stock:<4} lead={lead:<2} qty={r['order_qty'] if False else r['order_quantity']:<4} "
          f"{source:<8} numbers_ok={v['numbers_ok']}")

df = pd.DataFrame(rows)
df.to_csv("eval_results.csv", index=False, encoding="utf-8-sig")
g = df[df.source == "gemini"]
print(f"\nНийт: {len(df)} | Gemini хариулсан: {len(g)} | тоо таарсан: {int(g.numbers_ok.sum())}/{len(g)}"
      if len(g) else f"\nGemini дуудагдаагүй (dry-run эсвэл алдаа). Бэлэн загварын шалгалт: {int(df.numbers_ok.sum())}/{len(df)}")
print("Үр дүн: eval_results.csv")
