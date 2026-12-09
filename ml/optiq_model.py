# %% [markdown]
# # OptiQ: Feature engineering + Seasonal Naive + XGBoost + Random Forest
# Colab дээр cell-ээр нь (# %% тэмдэглэгээгээр) хуулж ажиллуулж болно.
# Эхлээд: !pip install xgboost scikit-learn

# %% 1. Тохиргоо
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from sklearn.ensemble import RandomForestRegressor

DATA = "optiq_clean_CA1_FOODS_top100.csv"   # Colab дээр файлынхаа замыг зас
HORIZON = 28                                 # ирээдүйн хэдэн өдрийг таамаглах
LAGS = [HORIZON, HORIZON + 7, HORIZON + 14]  # 28, 35, 42 (доороос тайлбарлав)
ROLL_WINDOWS = [7, 28]

# %% 2. Өгөгдөл унших
df = pd.read_csv(DATA, parse_dates=["date"])
df = df.sort_values(["item_id", "date"]).reset_index(drop=True)
print(df.shape, df.item_id.nunique(), "бараа")

# %% 3. Feature engineering
g = df.groupby("item_id")

# 3.1 Lag: HORIZON өдрөөс богино lag ашиглахгүй.
# Учир нь 28 хоногийг нэг дор таамаглахад t-7 өдрийн бодит борлуулалт
# тест үед мэдэгдэхгүй (өөрөө таамагласан хугацаанд орчихно) -> leakage.
for lag in LAGS:
    df[f"lag_{lag}"] = g["sales"].shift(lag)

# 3.2 Rolling mean/std: заавал shift(HORIZON) хийсний дараа тооцно
shifted = g["sales"].shift(HORIZON)
for w in ROLL_WINDOWS:
    roll = shifted.groupby(df["item_id"]).rolling(w, min_periods=1)
    df[f"roll_mean_{w}"] = roll.mean().reset_index(level=0, drop=True)
    df[f"roll_std_{w}"] = roll.std().reset_index(level=0, drop=True)

# 3.3 Үнийн шинжүүд (үнэ нь өмнө нь төлөвлөгддөг тул ирээдүйн үнэ мэдэгдэнэ)
df["price_change_1w"] = g["sell_price"].pct_change(7)            # өмнөх 7 хоногоос хувь
df["price_ratio_28"] = df["sell_price"] / g["sell_price"].transform(
    lambda s: s.rolling(28, min_periods=1).mean())               # дундаж үнэтэй харьцуулсан
df["price_change_1w"] = df["price_change_1w"].fillna(0)

# 3.4 Календарь
df["dayofmonth"] = df["date"].dt.day
df["weekofyear"] = df["date"].dt.isocalendar().week.astype(int)
df["is_weekend"] = (df["wday"].isin([1, 2])).astype(int)         # M5: 1=Sat, 2=Sun
df["event_type_1_code"] = df["event_type_1"].astype("category").cat.codes
df["dept_code"] = df["dept_id"].astype("category").cat.codes
df["item_code"] = df["item_id"].astype("category").cat.codes

FEATURES = (
    [f"lag_{l}" for l in LAGS]
    + [f"roll_mean_{w}" for w in ROLL_WINDOWS]
    + [f"roll_std_{w}" for w in ROLL_WINDOWS]
    + ["sell_price", "price_change_1w", "price_ratio_28"]
    + ["wday", "month", "dayofmonth", "weekofyear", "is_weekend",
       "snap", "is_event", "event_type_1_code", "dept_code", "item_code"]
)
TARGET = "sales"
print(len(FEATURES), "feature:", FEATURES)

# %% 4. Хугацааны дагуу хуваалт (random split ХИЙХГҮЙ)
last_d = df["d_num"].max()                     # 1941
test_start = last_d - HORIZON + 1              # 1914
valid_start = test_start - HORIZON             # 1886

train = df[df.d_num < valid_start].dropna(subset=[f"lag_{LAGS[-1]}"])
valid = df[(df.d_num >= valid_start) & (df.d_num < test_start)]
test = df[df.d_num >= test_start]
print("train", len(train), "valid", len(valid), "test", len(test))

# %% 5. Үнэлгээний хэмжүүр
def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    mae = np.mean(np.abs(y - p))
    rmse = np.sqrt(np.mean((y - p) ** 2))
    wape = np.abs(y - p).sum() / y.sum() * 100
    return {"MAE": round(mae, 3), "RMSE": round(rmse, 3), "WAPE_%": round(wape, 2)}

# %% 6. Суурь загвар: Seasonal Naive (улирал = 7 хоног)
# Таамаглалын эхлэх өдрөөс өмнөх сүүлийн 7 өдрийг давтана.
def seasonal_naive(frame, start_d, horizon=HORIZON, season=7):
    preds = []
    for item, gi in df.groupby("item_id"):
        hist = gi[gi.d_num < start_d].sort_values("d_num")["sales"].values[-season:]
        target_days = gi[(gi.d_num >= start_d) & (gi.d_num < start_d + horizon)].sort_values("d_num")
        p = np.resize(hist, len(target_days))          # 7 өдрийн хэв маягийг давтана
        preds.append(pd.DataFrame({"idx": target_days.index, "pred": p}))
    out = pd.concat(preds).set_index("idx")["pred"]
    return out.reindex(frame.index)

sn_valid = seasonal_naive(valid, valid_start)
sn_test = seasonal_naive(test, test_start)
results = {
    "SeasonalNaive": {"valid": metrics(valid[TARGET], sn_valid), "test": metrics(test[TARGET], sn_test)}
}

# %% 7. XGBoost
# reg:tweedie нь тэг ихтэй, эерэг тоон борлуулалтад тохиромжтой
xgb = XGBRegressor(
    objective="reg:tweedie", tweedie_variance_power=1.3,
    n_estimators=1000, learning_rate=0.05, max_depth=7,
    subsample=0.8, colsample_bytree=0.8, min_child_weight=5,
    early_stopping_rounds=50, n_jobs=-1, random_state=42,
)
xgb.fit(train[FEATURES], train[TARGET],
        eval_set=[(valid[FEATURES], valid[TARGET])], verbose=100)
xgb_valid = np.clip(xgb.predict(valid[FEATURES]), 0, None)
xgb_test = np.clip(xgb.predict(test[FEATURES]), 0, None)
results["XGBoost"] = {"valid": metrics(valid[TARGET], xgb_valid), "test": metrics(test[TARGET], xgb_test)}

# %% 8. Random Forest (харьцуулах)
rf = RandomForestRegressor(n_estimators=200, max_depth=14, min_samples_leaf=5,
                           n_jobs=-1, random_state=42)
rf.fit(train[FEATURES].fillna(0), train[TARGET])
rf_valid = np.clip(rf.predict(valid[FEATURES].fillna(0)), 0, None)
rf_test = np.clip(rf.predict(test[FEATURES].fillna(0)), 0, None)
results["RandomForest"] = {"valid": metrics(valid[TARGET], rf_valid), "test": metrics(test[TARGET], rf_test)}

# %% 9. Харьцуулсан хүснэгт
rows = []
for model, r in results.items():
    for split in ["valid", "test"]:
        rows.append({"model": model, "split": split, **r[split]})
comparison = pd.DataFrame(rows)
print(comparison.to_string(index=False))
comparison.to_csv("model_comparison.csv", index=False)

# %% 10. Feature importance
imp = pd.Series(xgb.feature_importances_, index=FEATURES).sort_values(ascending=False)
print(imp.head(10))

# %% 11. Бараа тус бүрийн RMSE (захиалгын аюулгүйн нөөцөд хэрэгтэй)
# Аюулгүйн нөөц = 1.65 * RMSE * sqrt(lead_time)
tmp = test[["item_id", TARGET]].copy()
tmp["pred"] = xgb_test
item_rmse = tmp.groupby("item_id").apply(
    lambda x: np.sqrt(np.mean((x[TARGET] - x["pred"]) ** 2)), include_groups=False
).rename("rmse").reset_index()
item_rmse.to_csv("item_rmse.csv", index=False)

# %% 12. Хадгалах (FastAPI дээр ашиглана)
# pickle/joblib ашиглахгүй: XGBoost хувилбар солигдоход "input stream corrupted" алдаа өгдөг.
# Native JSON формат + тусдаа meta файл хадгална.
import json, hashlib
xgb.get_booster().save_model("optiq_xgb.json")
sha = hashlib.sha256(open("optiq_xgb.json", "rb").read()).hexdigest()
import xgboost
json.dump({"features": FEATURES, "horizon": HORIZON, "lags": LAGS, "roll_windows": ROLL_WINDOWS,
           "xgboost_version": xgboost.__version__, "model_sha256": sha},
          open("optiq_meta.json", "w"), indent=1)
print("Хадгалсан: optiq_xgb.json, optiq_meta.json, item_rmse.csv, model_comparison.csv")
