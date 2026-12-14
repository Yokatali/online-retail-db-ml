import time
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from db import fetch_all, save_run

FEATURES = ["line_count", "total_quantity", "total_amount", "avg_price"]

INVOICE_FEATURES_SQL = """
SELECT i.InvoiceNo AS invoice_no,
       COUNT(*) AS line_count,
       SUM(l.Quantity) AS total_quantity,
       SUM(l.Quantity * l.UnitPrice)::float AS total_amount,
       AVG(l.UnitPrice)::float AS avg_price
FROM INVOICE i
JOIN INVOICE_LINE l ON l.InvoiceNo = i.InvoiceNo
WHERE LEFT(i.InvoiceNo, 1) <> 'C'
GROUP BY i.InvoiceNo
HAVING SUM(l.Quantity) > 0 AND SUM(l.Quantity * l.UnitPrice) > 0
"""


def make_reference_labels(scaled):
    return (np.abs(scaled) > 3).any(axis=1).astype(int)


def train_anomaly():
    start = time.time()
    invoices = pd.DataFrame(fetch_all(INVOICE_FEATURES_SQL))
    query_seconds = time.time() - start

    values = np.log1p(invoices[FEATURES].clip(lower=0))
    scaler = StandardScaler()
    scaled = scaler.fit_transform(values)
    labels = make_reference_labels(scaled)

    x_train, x_test, y_train, y_test = train_test_split(
        scaled, labels, test_size=0.3, random_state=42, stratify=labels
    )

    start = time.time()
    model = IsolationForest(n_estimators=200, contamination=y_train.mean(), random_state=42)
    model.fit(x_train)
    train_seconds = time.time() - start

    test_predictions = (model.predict(x_test) == -1).astype(int)

    metrics = {
        "Accuracy": accuracy_score(y_test, test_predictions),
        "Precision": precision_score(y_test, test_predictions),
        "Recall": recall_score(y_test, test_predictions),
        "F1": f1_score(y_test, test_predictions),
        "AnomalyRate": y_train.mean(),
        "TrainRows": len(x_train),
        "TestRows": len(x_test),
        "QuerySeconds": query_seconds,
        "TrainSeconds": train_seconds,
    }

    scores = -model.score_samples(scaled)
    is_anomaly = model.predict(scaled) == -1

    result_rows = []
    for invoice_no, score, flag in zip(invoices["invoice_no"], scores, is_anomaly):
        result_rows.append((invoice_no, round(float(score), 6), bool(flag)))

    run_id = save_run(
        "IsolationForest",
        "ANOMALY",
        metrics,
        "ANOMALY_RESULT",
        ["InvoiceNo", "AnomalyScore", "IsAnomaly"],
        result_rows,
    )
    return run_id, metrics


if __name__ == "__main__":
    run_id, metrics = train_anomaly()
    print("Anomaly run", run_id, "saved")
    for name, value in metrics.items():
        print(name, round(value, 4))
