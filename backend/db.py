import os
import psycopg2
from psycopg2.extras import RealDictCursor, execute_values


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "retail"),
        user=os.getenv("POSTGRES_USER", "retail_user"),
        password=os.getenv("POSTGRES_PASSWORD", "retail_pass"),
    )


def fetch_all(sql, params=None):
    conn = get_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def save_run(model_name, task, metrics, result_table, result_columns, result_rows):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO MODEL_RUN (ModelName, Task) VALUES (%s, %s) RETURNING RunID",
        (model_name, task),
    )
    run_id = cur.fetchone()[0]

    metric_rows = []
    for name, value in metrics.items():
        metric_rows.append((run_id, name, float(value)))
    execute_values(
        cur,
        "INSERT INTO MODEL_METRIC (RunID, MetricName, MetricValue) VALUES %s",
        metric_rows,
    )

    rows_with_run = []
    for row in result_rows:
        rows_with_run.append((run_id,) + tuple(row))
    sql = "INSERT INTO " + result_table + " (RunID, " + ", ".join(result_columns) + ") VALUES %s"
    execute_values(cur, sql, rows_with_run, page_size=5000)

    conn.commit()
    cur.close()
    conn.close()
    return run_id
