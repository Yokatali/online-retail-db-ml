CREATE TABLE COUNTRY (
    CountryID    SERIAL       PRIMARY KEY,
    CountryName  VARCHAR(50)  NOT NULL UNIQUE
);

CREATE TABLE CUSTOMER (
    CustomerID  INT  PRIMARY KEY,
    CountryID   INT  NOT NULL REFERENCES COUNTRY(CountryID)
);

CREATE TABLE INVOICE (
    InvoiceNo    VARCHAR(10)  PRIMARY KEY,
    InvoiceDate  TIMESTAMP    NOT NULL,
    CustomerID   INT          NULL REFERENCES CUSTOMER(CustomerID),
    CountryID    INT          NOT NULL REFERENCES COUNTRY(CountryID)
);

CREATE TABLE PRODUCT (
    StockCode    VARCHAR(20)   PRIMARY KEY,
    Description  VARCHAR(255)
);

CREATE TABLE INVOICE_LINE (
    InvoiceNo  VARCHAR(10)    NOT NULL REFERENCES INVOICE(InvoiceNo),
    StockCode  VARCHAR(20)    NOT NULL REFERENCES PRODUCT(StockCode),
    Quantity   INT            NOT NULL,
    UnitPrice  NUMERIC(10,3)  NOT NULL,
    PRIMARY KEY (InvoiceNo, StockCode)
);

CREATE TABLE MODEL_RUN (
    RunID      SERIAL       PRIMARY KEY,
    ModelName  VARCHAR(50)  NOT NULL,
    Task       VARCHAR(10)  NOT NULL CHECK (Task IN ('FORECAST', 'ANOMALY')),
    RunDate    TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE MODEL_METRIC (
    RunID        INT            NOT NULL REFERENCES MODEL_RUN(RunID) ON DELETE CASCADE,
    MetricName   VARCHAR(30)    NOT NULL,
    MetricValue  NUMERIC(14,6)  NOT NULL,
    PRIMARY KEY (RunID, MetricName)
);

CREATE TABLE SALES_FORECAST (
    RunID         INT            NOT NULL REFERENCES MODEL_RUN(RunID) ON DELETE CASCADE,
    StockCode     VARCHAR(20)    NOT NULL REFERENCES PRODUCT(StockCode),
    WeekStart     DATE           NOT NULL,
    PredictedQty  NUMERIC(12,2)  NOT NULL,
    PRIMARY KEY (RunID, StockCode, WeekStart)
);

CREATE TABLE ANOMALY_RESULT (
    RunID         INT            NOT NULL REFERENCES MODEL_RUN(RunID) ON DELETE CASCADE,
    InvoiceNo     VARCHAR(10)    NOT NULL REFERENCES INVOICE(InvoiceNo),
    AnomalyScore  NUMERIC(12,6)  NOT NULL,
    IsAnomaly     BOOLEAN        NOT NULL,
    PRIMARY KEY (RunID, InvoiceNo)
);

CREATE INDEX idx_invoice_date        ON INVOICE (InvoiceDate);
CREATE INDEX idx_invoice_customer    ON INVOICE (CustomerID);
CREATE INDEX idx_line_stockcode      ON INVOICE_LINE (StockCode);
CREATE INDEX idx_forecast_stock_week ON SALES_FORECAST (StockCode, WeekStart);
