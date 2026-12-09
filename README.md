# OptiQ — Ухаалаг захиалгын зөвлөх

Дэлгүүрийн борлуулалтын түүхээс ирэх 28 хоногийн эрэлтийг таамаглаж, **хэдэн ширхэг бараа захиалахыг** санал болгодог ML + GenAI систем. Зорилго: хүнсний хаягдлыг бууруулах.

**Өгөгдөл:** Walmart M5 (CA_1 дэлгүүр, FOODS ангилал, хамгийн их зарагддаг 100 бараа)

## Систем
```
M5 өгөгдөл → XGBoost (28 хоногийн таамаглал) → Захиалгын тооцоо → React dashboard
                                              (lead time, аюулгүйн нөөц)  + Gemini (Монгол тайлбар)
```
Захиалах хэмжээ = max(0, lead time-ийн эрэлт + 1.65 × RMSE × √lead time − одоогийн үлдэгдэл)

## Загварын үр дүн (тест: сүүлийн 28 өдөр)
| Загвар | MAE | RMSE | WAPE |
|---|---|---|---|
| Seasonal Naive | 5.54 | 8.11 | 46.5% |
| XGBoost | 4.85 | 7.10 | 40.75% |
| Random Forest | 4.92 | 7.23 | 41.35% |

## Бүтэц
```
optiq_api/   FastAPI backend (+ data/ дотор загвар ба цэвэр өгөгдөл)
optiq_web/   React (Vite) frontend
ml/          Өгөгдөл цэвэрлэх, загвар сургах код, үнэлгээний үр дүн
```

## Ажиллуулах
**Backend**
```
cd optiq_api
pip install -r requirements.txt
copy .env.example .env        # .env дотор GEMINI_API_KEY бөглөнө
uvicorn main:app --reload --port 8000
```
Docs: http://localhost:8000/docs

**Frontend**
```
cd optiq_web
npm install
npm run dev
```
Нээх: http://localhost:5173

## Загвар дахин сургах (заавал биш)
1. Kaggle "M5 Forecasting - Accuracy"-аас `calendar.csv`, `sales_train_evaluation.csv`, `sell_prices.csv`-г `raw_data/` хавтсанд хий.
2. `python ml/clean_data.py raw_data`, дараа нь `python ml/optiq_model.py`.
3. Гарсан `optiq_xgb.json`, `optiq_meta.json`, `item_rmse.csv`-г `optiq_api/data/`-д хуул.
