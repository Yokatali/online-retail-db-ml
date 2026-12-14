import os
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

DATA_FILE = os.getenv("DATA_FILE", "../../data/online_retail_II.csv")


def connect():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "retail"),
        user=os.getenv("POSTGRES_USER", "retail_user"),
        password=os.getenv("POSTGRES_PASSWORD", "retail_pass"),
    )


def count_rows(cur, table):
    cur.execute("SELECT COUNT(*) FROM " + table)
    return cur.fetchone()[0]


def read_and_clean(path):
    df = pd.read_csv(path, dtype={"Invoice": str, "StockCode": str})
    print("Raw rows:", len(df))

    df = df.rename(columns={
        "Invoice": "InvoiceNo",
        "Price": "UnitPrice",
        "Customer ID": "CustomerID",
    })

    df["InvoiceNo"] = df["InvoiceNo"].str.strip()
    df["StockCode"] = df["StockCode"].str.strip().str.upper()
    df["Description"] = df["Description"].str.strip()
    df["Country"] = df["Country"].str.strip()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    df["CustomerID"] = df["CustomerID"].astype("Int64")

    before = len(df)
    df = df.drop_duplicates()
    print("Duplicate rows removed:", before - len(df))
    return df


def most_common(values):
    values = values.dropna()
    if len(values) == 0:
        return None
    return values.mode().iloc[0]


def build_tables(df):
    countries = pd.DataFrame({"CountryName": sorted(df["Country"].unique())})

    products = df.groupby("StockCode")["Description"].agg(most_common).reset_index()

    customers = df.dropna(subset=["CustomerID"])
    customers = customers.groupby("CustomerID")["Country"].agg(most_common).reset_index()

    invoices = df.groupby("InvoiceNo").agg(
        InvoiceDate=("InvoiceDate", "min"),
        CustomerID=("CustomerID", "first"),
        Country=("Country", "first"),
    ).reset_index()

    df["Amount"] = df["Quantity"] * df["UnitPrice"]
    lines = df.groupby(["InvoiceNo", "StockCode"]).agg(
        Quantity=("Quantity", "sum"),
        Amount=("Amount", "sum"),
        MeanPrice=("UnitPrice", "mean"),
    ).reset_index()
    lines["UnitPrice"] = lines["MeanPrice"]
    has_quantity = lines["Quantity"] != 0
    lines.loc[has_quantity, "UnitPrice"] = lines["Amount"] / lines["Quantity"]
    lines["UnitPrice"] = lines["UnitPrice"].round(3)

    return countries, customers, products, invoices, lines


def to_rows(df):
    df = df.astype(object).where(df.notna(), None)
    return list(df.itertuples(index=False, name=None))


def insert(cur, table, df):
    columns = ", ".join(df.columns)
    sql = "INSERT INTO " + table + " (" + columns + ") VALUES %s"
    execute_values(cur, sql, to_rows(df), page_size=5000)
    print(table, "rows inserted:", len(df))


def main():
    conn = connect()
    cur = conn.cursor()

    if count_rows(cur, "INVOICE") > 0:
        print("Data is already loaded. Nothing to do.")
        conn.close()
        return

    df = read_and_clean(DATA_FILE)
    countries, customers, products, invoices, lines = build_tables(df)

    insert(cur, "COUNTRY", countries)

    cur.execute("SELECT CountryName, CountryID FROM COUNTRY")
    country_ids = dict(cur.fetchall())
    customers["CountryID"] = customers["Country"].map(country_ids)
    invoices["CountryID"] = invoices["Country"].map(country_ids)

    insert(cur, "CUSTOMER", customers[["CustomerID", "CountryID"]])
    insert(cur, "PRODUCT", products[["StockCode", "Description"]])
    insert(cur, "INVOICE", invoices[["InvoiceNo", "InvoiceDate", "CustomerID", "CountryID"]])
    insert(cur, "INVOICE_LINE", lines[["InvoiceNo", "StockCode", "Quantity", "UnitPrice"]])

    conn.commit()
    cur.close()
    conn.close()
    print("Loading finished.")


main()
