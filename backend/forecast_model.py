import time
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from db import fetch_all, save_run

TEST_WEEKS = 8
FUTURE_WEEKS = 4
FEATURES = ["lag_1", "lag_2", "lag_3", "lag_4", "week_of_year"]

WEEKLY_SALES_SQL = """
WITH top_products AS (
    SELECT StockCode
    FROM INVOICE_LINE
    WHERE Quantity > 0 AND StockCode ~ '^[0-9]'
    GROUP BY StockCode
    ORDER BY COUNT(*) DESC
    LIMIT 20
)
SELECT l.StockCode AS stock_code,
       DATE_TRUNC('week', i.InvoiceDate)::date AS week_start,
       SUM(l.Quantity) AS quantity
FROM INVOICE_LINE l
JOIN INVOICE i ON i.InvoiceNo = l.InvoiceNo
WHERE l.StockCode IN (SELECT StockCode FROM top_products)
  AND LEFT(i.InvoiceNo, 1) <> 'C'
  AND l.Quantity > 0
GROUP BY l.StockCode, week_start
ORDER BY l.StockCode, week_start
"""


def load_weekly_sales():
    rows = fetch_all(WEEKLY_SALES_SQL)
    sales = pd.DataFrame(rows)
    sales["week_start"] = pd.to_datetime(sales["week_start"])

    last_week = sales["week_start"].max()
    sales = sales[sales["week_start"] < last_week]

    all_weeks = pd.date_range(sales["week_start"].min(), sales["week_start"].max(), freq="7D")
    all_products = sales["stock_code"].unique()
    grid = pd.MultiIndex.from_product([all_products, all_weeks], names=["stock_code", "week_start"])

    sales = sales.set_index(["stock_code", "week_start"]).reindex(grid, fill_value=0).reset_index()
    return sales


def add_features(sales):
    sales = sales.sort_values(["stock_code", "week_start"])
    for lag in [1, 2, 3, 4]:
        sales["lag_" + str(lag)] = sales.groupby("stock_code")["quantity"].shift(lag)
    sales["week_of_year"] = sales["week_start"].dt.isocalendar().week.astype(int)
    return sales.dropna()


def predict_future(model, sales):
    rows = []
    for stock_code in sales["stock_code"].unique():
        product = sales[sales["stock_code"] == stock_code]
        history = list(product["quantity"])
        week = product["week_start"].max()

        for step in range(FUTURE_WEEKS):
            week = week + pd.Timedelta(days=7)
            features = pd.DataFrame([{
                "lag_1": history[-1],
                "lag_2": history[-2],
                "lag_3": history[-3],
                "lag_4": history[-4],
                "week_of_year": week.isocalendar()[1],
            }])
            predicted = max(0, float(model.predict(features)[0]))
            history.append(predicted)
            rows.append((stock_code, week.date(), round(predicted, 2)))
    return rows


def train_forecast():
    start = time.time()
    sales = load_weekly_sales()
    query_seconds = time.time() - start

    data = add_features(sales)
    weeks = sorted(data["week_start"].unique())
    test_start = weeks[-TEST_WEEKS]
    train = data[data["week_start"] < test_start]
    test = data[data["week_start"] >= test_start]

    start = time.time()
    model = RandomForestRegressor(n_estimators=200, random_state=42)
    model.fit(train[FEATURES], train["quantity"])
    train_seconds = time.time() - start

    test_predictions = model.predict(test[FEATURES]).clip(min=0)

    metrics = {
        "MAE": mean_absolute_error(test["quantity"], test_predictions),
        "RMSE": mean_squared_error(test["quantity"], test_predictions) ** 0.5,
        "R2": r2_score(test["quantity"], test_predictions),
        "BaselineMAE": mean_absolute_error(test["quantity"], test["lag_1"]),
        "TrainRows": len(train),
        "TestRows": len(test),
        "QuerySeconds": query_seconds,
        "TrainSeconds": train_seconds,
    }

    result_rows = []
    for stock_code, week, predicted in zip(test["stock_code"], test["week_start"], test_predictions):
        result_rows.append((stock_code, week.date(), round(float(predicted), 2)))

    model.fit(data[FEATURES], data["quantity"])
    result_rows = result_rows + predict_future(model, sales)

    run_id = save_run(
        "RandomForestRegressor",
        "FORECAST",
        metrics,
        "SALES_FORECAST",
        ["StockCode", "WeekStart", "PredictedQty"],
        result_rows,
    )
    return run_id, metrics


if __name__ == "__main__":
    run_id, metrics = train_forecast()
    print("Forecast run", run_id, "saved")
    for name, value in metrics.items():
        print(name, round(value, 4))
