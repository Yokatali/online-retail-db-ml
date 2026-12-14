from flask import Flask, jsonify, render_template
from db import fetch_all
from forecast_model import train_forecast
from anomaly_model import train_anomaly

app = Flask(__name__)


def latest_run_id(task):
    rows = fetch_all("SELECT MAX(RunID) AS run_id FROM MODEL_RUN WHERE Task = %s", (task,))
    return rows[0]["run_id"]


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/summary")
def summary():
    rows = fetch_all("""
        SELECT
            (SELECT COUNT(*) FROM COUNTRY) AS countries,
            (SELECT COUNT(*) FROM CUSTOMER) AS customers,
            (SELECT COUNT(*) FROM PRODUCT) AS products,
            (SELECT COUNT(*) FROM INVOICE) AS invoices,
            (SELECT COUNT(*) FROM INVOICE_LINE) AS invoice_lines,
            (SELECT ROUND(SUM(Quantity * UnitPrice), 2)::float FROM INVOICE_LINE) AS total_sales
    """)
    return jsonify(rows[0])


@app.route("/api/runs")
def runs():
    rows = fetch_all("""
        SELECT r.RunID AS run_id,
               r.ModelName AS model_name,
               r.Task AS task,
               TO_CHAR(r.RunDate, 'YYYY-MM-DD HH24:MI') AS run_date,
               m.MetricName AS metric_name,
               m.MetricValue::float AS metric_value
        FROM MODEL_RUN r
        JOIN MODEL_METRIC m ON m.RunID = r.RunID
        ORDER BY r.RunID DESC, m.MetricName
    """)
    return jsonify(rows)


@app.route("/api/forecast/products")
def forecast_products():
    run_id = latest_run_id("FORECAST")
    rows = fetch_all("""
        SELECT DISTINCT f.StockCode AS stock_code, p.Description AS description
        FROM SALES_FORECAST f
        JOIN PRODUCT p ON p.StockCode = f.StockCode
        WHERE f.RunID = %s
        ORDER BY p.Description
    """, (run_id,))
    return jsonify(rows)


@app.route("/api/forecast/<stock_code>")
def forecast(stock_code):
    run_id = latest_run_id("FORECAST")
    actual = fetch_all("""
        SELECT TO_CHAR(DATE_TRUNC('week', i.InvoiceDate), 'YYYY-MM-DD') AS week,
               SUM(l.Quantity) AS quantity
        FROM INVOICE_LINE l
        JOIN INVOICE i ON i.InvoiceNo = l.InvoiceNo
        WHERE l.StockCode = %s
          AND LEFT(i.InvoiceNo, 1) <> 'C'
          AND l.Quantity > 0
          AND i.InvoiceDate >= '2011-05-30'
          AND i.InvoiceDate < '2011-12-05'
        GROUP BY week
        ORDER BY week
    """, (stock_code,))
    predicted = fetch_all("""
        SELECT TO_CHAR(WeekStart, 'YYYY-MM-DD') AS week,
               PredictedQty::float AS quantity
        FROM SALES_FORECAST
        WHERE RunID = %s AND StockCode = %s
        ORDER BY WeekStart
    """, (run_id, stock_code))
    return jsonify({"run_id": run_id, "actual": actual, "predicted": predicted})


@app.route("/api/anomalies")
def anomalies():
    run_id = latest_run_id("ANOMALY")
    rows = fetch_all("""
        SELECT a.InvoiceNo AS invoice_no,
               TO_CHAR(i.InvoiceDate, 'YYYY-MM-DD HH24:MI') AS invoice_date,
               c.CountryName AS country,
               COUNT(*) AS line_count,
               SUM(l.Quantity) AS total_quantity,
               ROUND(SUM(l.Quantity * l.UnitPrice), 2)::float AS total_amount,
               ROUND(a.AnomalyScore, 3)::float AS anomaly_score
        FROM ANOMALY_RESULT a
        JOIN INVOICE i ON i.InvoiceNo = a.InvoiceNo
        JOIN COUNTRY c ON c.CountryID = i.CountryID
        JOIN INVOICE_LINE l ON l.InvoiceNo = a.InvoiceNo
        WHERE a.RunID = %s AND a.IsAnomaly = TRUE
        GROUP BY a.InvoiceNo, i.InvoiceDate, c.CountryName, a.AnomalyScore
        ORDER BY a.AnomalyScore DESC
        LIMIT 50
    """, (run_id,))
    count = fetch_all(
        "SELECT COUNT(*) AS total, SUM(CASE WHEN IsAnomaly THEN 1 ELSE 0 END) AS anomalies "
        "FROM ANOMALY_RESULT WHERE RunID = %s",
        (run_id,),
    )
    return jsonify({"run_id": run_id, "counts": count[0], "invoices": rows})


@app.route("/api/train/forecast", methods=["POST"])
def train_forecast_route():
    run_id, metrics = train_forecast()
    return jsonify({"run_id": run_id, "metrics": metrics})


@app.route("/api/train/anomaly", methods=["POST"])
def train_anomaly_route():
    run_id, metrics = train_anomaly()
    return jsonify({"run_id": run_id, "metrics": metrics})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
