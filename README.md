# Online Retail: Sales Forecasting and Anomalous Invoice Detection

Database and Machine Learning Integration project.

The Online Retail II dataset is stored in a PostgreSQL database running in Docker. Two machine learning models read their data from the database with SQL, and their results are written back to the database and shown in a web page.

- **Sales forecasting:** weekly sales quantity of the 20 most popular products (RandomForestRegressor)
- **Anomaly detection:** unusual invoices (IsolationForest)

## Links

- Medium article: https://medium.com/@yusuf.okatali.7/making-a-database-think-sales-forecasting-and-fraud-like-invoice-detection-with-postgresql-docker-f0a8a8f9b0f8

## Architecture

![Architecture](diagrams/architecture.png)

| Container | Technology | Role |
|---|---|---|
| `retail_db` | PostgreSQL 16 | Sales data and model results (9 tables) |
| `retail_loader` | Python, pandas, psycopg2 | Loads the CSV into the database once |
| `retail_backend` | Python, Flask, scikit-learn | REST API, ML models and web page |

## Requirements

- Docker Desktop (Docker Compose v2)
- The dataset file `online_retail_II.csv` ("Online Retail II UCI" on Kaggle, original source: https://archive.ics.uci.edu/dataset/502/online+retail+ii)

## How to Run

1. Put `online_retail_II.csv` into the `data/` folder.
2. Create the settings file from the example:
   ```bash
   cp .env.example .env
   ```
3. Start everything:
   ```bash
   docker compose up --build -d
   ```
4. Wait about one minute for the data to load:
   ```bash
   docker logs retail_loader
   ```
5. Open http://localhost:8000 and click **Train Sales Forecast** and **Train Anomaly Detection**.

Stop: `docker compose down` (add `-v` to delete the database).

## Useful Commands

```bash
docker ps -a
docker compose exec backend python forecast_model.py
docker compose exec backend python anomaly_model.py
docker exec -it retail_db psql -U retail_user -d retail
```

## API

| Method | URL | Description |
|---|---|---|
| GET | `/api/summary` | Row counts and total sales |
| POST | `/api/train/forecast` | Train the forecast model and save the results |
| POST | `/api/train/anomaly` | Train the anomaly model and save the results |
| GET | `/api/runs` | Model runs and metrics |
| GET | `/api/forecast/products` | Products of the latest forecast |
| GET | `/api/forecast/<stock_code>` | Actual and predicted weekly sales |
| GET | `/api/anomalies` | Most anomalous invoices of the latest run |

A Postman collection is in `postman_collection.json`.

## Project Structure

```
Project/
├── docker-compose.yml
├── .env.example            database settings (copy to .env)
├── data/                     dataset (not in Git)
├── database/
│   ├── init/01_schema.sql    tables and indexes
│   ├── schema.dbml           dbdiagram.io schema
│   ├── chen_er.png           Chen ER diagram
│   └── load/                 loader container
├── backend/                  Flask + ML container
├── diagrams/                 architecture diagram
└── postman_collection.json
```

## Results

| Model | Metrics |
|---|---|
| Sales forecast (RandomForestRegressor) | MAE 242.0, RMSE 421.1, R² 0.52 (baseline MAE 259.0) |
| Anomaly detection (IsolationForest) | Accuracy 0.984, Precision 0.743, Recall 0.741, F1 0.742 |
