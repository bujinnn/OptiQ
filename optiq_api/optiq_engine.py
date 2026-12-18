"""
OptiQ engine: (1) ирэх 28 хоногийн таамаглал (d_1942 - d_1969)
              (2) захиалгын хэмжээний тооцоолол

Ашиглах:
    python optiq_engine.py            # таамаглал гаргаад forecast_next28.csv хадгалах + self-test
    from optiq_engine import load_engine, recommend_order
"""
import math
import numpy as np
import pandas as pd
import hashlib
import json
import os
import xgboost as xgb

# ---- Замууд (Colab/FastAPI дээр өөрийн замаар солино) ----
CLEAN_CSV = "optiq_clean_CA1_FOODS_top100.csv"
CALENDAR_CSV = "calendar.csv"
PRICES_CSV = "sell_prices.csv"
MODEL_PATH = "optiq_xgb.json"   # XGBoost native формат (хувилбараас үл хамаарна)
ITEM_RMSE_CSV = "item_rmse.csv"
FORECAST_CSV = "forecast_next28.csv"

LAST_TRAIN_D = 1941
HORIZON = 28


# ======================================================================
# 1. Feature engineering (optiq_model.py-тай яг ижил)
# ======================================================================
def make_features(df, lags, roll_windows, horizon, maps):
    df = df.sort_values(["item_id", "date"]).reset_index(drop=True)
    g = df.groupby("item_id")

    for lag in lags:
        df[f"lag_{lag}"] = g["sales"].shift(lag)

    shifted = g["sales"].shift(horizon)
    for w in roll_windows:
        roll = shifted.groupby(df["item_id"]).rolling(w, min_periods=1)
        df[f"roll_mean_{w}"] = roll.mean().reset_index(level=0, drop=True)
        df[f"roll_std_{w}"] = roll.std().reset_index(level=0, drop=True)

    df["price_change_1w"] = g["sell_price"].pct_change(7).fillna(0)
    df["price_ratio_28"] = df["sell_price"] / g["sell_price"].transform(
        lambda s: s.rolling(28, min_periods=1).mean())

    df["dayofmonth"] = df["date"].dt.day
    df["weekofyear"] = df["date"].dt.isocalendar().week.astype(int)
    df["is_weekend"] = df["wday"].isin([1, 2]).astype(int)  # M5: 1=Sat, 2=Sun
    # Кодыг сургалтын өгөгдлийн mapping-оор тогтооно (ирээдүйд код нь хэвээр байх ёстой)
    # pandas "None" текстийг CSV уншихад NaN болгодог -> сургалтад NaN нь -1 код авсан. Ижил байлгана.
    et = df["event_type_1"].replace("None", np.nan)
    df["event_type_1_code"] = et.map(maps["event_type_1"]).fillna(-1).astype(int)
    df["dept_code"] = df["dept_id"].map(maps["dept_id"]).fillna(-1).astype(int)
    df["item_code"] = df["item_id"].map(maps["item_id"]).fillna(-1).astype(int)
    return df


def _code_maps(hist):
    # .astype("category").cat.codes = цагаан толгойн эрэмбээр 0,1,2...
    return {c: {v: i for i, v in enumerate(sorted(hist[c].dropna().unique()))}
            for c in ["event_type_1", "dept_id", "item_id"]}


# ======================================================================
# 2. Ирээдүйн 28 хоногийн хүрээ бэлтгэх
# ======================================================================
def _build_future_rows(hist, calendar_csv, prices_csv):
    cal = pd.read_csv(calendar_csv)
    cal["d_num"] = cal["d"].str[2:].astype(int)
    cal = cal[(cal.d_num > LAST_TRAIN_D) & (cal.d_num <= LAST_TRAIN_D + HORIZON)]
    cal = cal.rename(columns={"snap_CA": "snap"})
    for c in ["event_name_1", "event_type_1", "event_name_2", "event_type_2"]:
        cal[c] = cal[c].fillna("None")
    cal["date"] = pd.to_datetime(cal["date"])
    cal["is_event"] = (cal.event_name_1 != "None").astype(int)

    items = hist[["item_id", "dept_id", "cat_id", "store_id"]].drop_duplicates()
    fut = items.merge(cal, how="cross")
    fut["id"] = fut["item_id"] + "_" + fut["store_id"] + "_evaluation"

    # Үнэ: зөвхөн CA_1 ба сонгосон барааг chunk-аар уншина (том файл)
    keep = []
    for ch in pd.read_csv(prices_csv, chunksize=2_000_000):
        keep.append(ch[(ch.store_id == "CA_1") & ch.item_id.isin(items.item_id)])
    prices = pd.concat(keep).drop(columns="store_id")
    fut = fut.merge(prices, on=["item_id", "wm_yr_wk"], how="left")
    # Үнэ олдохгүй бол тухайн барааны сүүлийн мэдэгдэх үнийг ашиглана
    last_price = hist.sort_values("date").groupby("item_id")["sell_price"].last()
    fut["sell_price"] = fut["sell_price"].fillna(fut["item_id"].map(last_price))
    fut["sales"] = np.nan
    return fut[hist.columns.intersection(fut.columns).tolist()]


# ======================================================================
# 2.5 Загвар ачаалах / таамаглах (pickle БИШ, XGBoost-ийн өөрийн JSON формат)
# ======================================================================
def load_model_bundle(model_path):
    """optiq_xgb.json + optiq_meta.json (ижил хавтсанд) уншина. sklearn/pickle-аас хамаарахгүй."""
    meta_path = os.path.join(os.path.dirname(os.path.abspath(model_path)), "optiq_meta.json")
    if not os.path.exists(model_path) or not os.path.exists(meta_path):
        raise FileNotFoundError(f"Загвар олдсонгүй: {model_path} эсвэл {meta_path}")
    meta = json.load(open(meta_path, encoding="utf-8"))
    sha = hashlib.sha256(open(model_path, "rb").read()).hexdigest()
    if meta.get("model_sha256") and meta["model_sha256"] != sha:
        raise RuntimeError(
            "optiq_xgb.json файл гэмтсэн эсвэл өөрчлөгдсөн байна (sha256 таарсангүй). "
            "Файлыг дахин хуулж/татаж авна уу. Git ашиглаж байвал *.json-г binary биш текстээр, "
            "мөн CRLF хөрвүүлэлтгүй хадгалсан эсэхээ шалгана уу."
        )
    booster = xgb.Booster()
    booster.load_model(model_path)
    meta["booster"] = booster
    return meta


def predict(bundle, X):
    """X = feature DataFrame. Сөрөг утгыг 0 болгоно."""
    dm = xgb.DMatrix(X[bundle["features"]], feature_names=bundle["features"])
    return np.clip(bundle["booster"].predict(dm), 0, None)


# ======================================================================
# 3. Ачаалах + 28 хоногийн таамаглал
# ======================================================================
def load_engine(clean_csv=CLEAN_CSV, calendar_csv=CALENDAR_CSV, prices_csv=PRICES_CSV,
                model_path=MODEL_PATH, item_rmse_csv=ITEM_RMSE_CSV):
    """FastAPI эхлэх үед НЭГ УДАА дуудаад үр дүнг хадгална."""
    bundle = load_model_bundle(model_path)
    hist = pd.read_csv(clean_csv, parse_dates=["date"])
    maps = _code_maps(hist)
    fut = _build_future_rows(hist, calendar_csv, prices_csv)

    full = pd.concat([hist, fut], ignore_index=True)
    full = make_features(full, bundle["lags"], bundle["roll_windows"], bundle["horizon"], maps)

    future = full[full.d_num > LAST_TRAIN_D].copy()
    future["pred"] = predict(bundle, future)
    forecast = future[["item_id", "date", "d_num", "pred"]].reset_index(drop=True)

    rmse = pd.read_csv(item_rmse_csv).set_index("item_id")["rmse"]
    return {"forecast": forecast, "item_rmse": rmse, "hist": hist, "full": full, "bundle": bundle}


# ======================================================================
# 4. Захиалгын тооцоолол
# ======================================================================
def recommend_order(engine, item_id, current_stock, lead_time, z=1.65, offset=0):
    """
    Нийлүүлэлтийн хугацааны эрэлт = эхний `lead_time` өдрийн таамаглалын нийлбэр
    Аюулгүйн нөөц              = z * RMSE * sqrt(lead_time)     (z=1.65 -> 95% үйлчилгээний түвшин)
    Захиалах хэмжээ            = max(0, эрэлт + аюулгүйн нөөц - одоогийн үлдэгдэл)
    """
    if current_stock < 0:
        raise ValueError("current_stock сөрөг байж болохгүй")
    f = engine["forecast"]
    f = f[f.item_id == item_id].sort_values("date")
    if f.empty:
        raise KeyError(f"{item_id} бараа олдсонгүй")

    f = f.iloc[offset:]                                # демо: offset өдөр өнгөрсөн бол таамаглал түүнээс эхэлнэ
    daily = f["pred"].tolist()
    if not (1 <= lead_time <= len(daily)):
        raise ValueError(f"lead_time 1-{len(daily)} хооронд байх ёстой")
    lead_demand = float(sum(daily[:lead_time]))
    rmse = float(engine["item_rmse"][item_id])
    safety = float(z * rmse * math.sqrt(lead_time))
    raw = lead_demand + safety - current_stock
    qty = max(0, math.ceil(raw))                       # бүхэл тоо руу дээш дугуйлна

    hist = engine["hist"]
    last4w = hist[hist.item_id == item_id].tail(28)
    weekly = last4w["sales"].groupby(np.arange(len(last4w)) // 7).sum().astype(int).tolist()

    return {                                           # Gemini-д JSON болгон дамжуулахад бэлэн
        "item_id": item_id,
        "current_stock": current_stock,
        "lead_time_days": lead_time,
        "service_level_z": z,
        "daily_forecast_next28": [round(x, 1) for x in daily],
        "lead_time_demand": round(lead_demand, 1),
        "item_rmse": round(rmse, 2),
        "safety_stock": round(safety, 1),
        "reorder_point": round(lead_demand + safety, 1),
        "order_quantity": qty,
        "needs_order": qty > 0,
        "last_4_weeks_sales": weekly,                  # хуучнаас шинэ рүү
        "forecast_start": str(f.date.min().date()),
        "forecast_end": str(f.date.max().date()),
    }


def calendar_context(eng):
    """Ирэх 28 хоногийн огноо, баяр, SNAP өдрүүд (бүх бараанд адил)."""
    one = eng["full"][eng["full"].d_num > LAST_TRAIN_D].drop_duplicates("d_num").sort_values("d_num")
    return {
        "dates": [str(d.date()) for d in one["date"]],
        "events": [{"date": str(r.date.date()), "name": r.event_name_1, "type": r.event_type_1}
                   for r in one.itertuples() if r.event_name_1 != "None"],
        "snap_dates": [str(r.date.date()) for r in one.itertuples() if r.snap == 1],
    }


# ======================================================================
# 5. Self-test
# ======================================================================
if __name__ == "__main__":
    eng = load_engine()
    eng["forecast"].to_csv(FORECAST_CSV, index=False)
    print("Таамаглал:", eng["forecast"].shape, eng["forecast"].date.min().date(), "->",
          eng["forecast"].date.max().date())

    # Шалгалт 1: ижил кодоор тест үеийн (d_1914-1941) алдаа optiq_model.py-тай таарах ёстой
    full, b = eng["full"], eng["bundle"]
    t = full[(full.d_num > LAST_TRAIN_D - HORIZON) & (full.d_num <= LAST_TRAIN_D)]
    p = predict(b, t)
    print("Тест WAPE (optiq_model.py: 40.95):",
          round(np.abs(t.sales - p).sum() / t.sales.sum() * 100, 2))

    # Шалгалт 2: жишээ захиалга
    top_item = eng["hist"].groupby("item_id").sales.sum().idxmax()
    import json
    r = recommend_order(eng, top_item, current_stock=20, lead_time=3)
    print(json.dumps({k: v for k, v in r.items() if k != "daily_forecast_next28"},
                     ensure_ascii=False, indent=2))
