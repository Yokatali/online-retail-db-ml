let chart = null;

async function getJson(url) {
    const response = await fetch(url);
    return response.json();
}

async function loadSummary() {
    const data = await getJson("/api/summary");
    const labels = {
        countries: "Countries",
        customers: "Customers",
        products: "Products",
        invoices: "Invoices",
        invoice_lines: "Invoice Lines",
        total_sales: "Total Sales (GBP)"
    };
    let html = "";
    for (const key in labels) {
        html += `<div class="card"><div class="label">${labels[key]}</div><div class="value">${Number(data[key]).toLocaleString()}</div></div>`;
    }
    document.getElementById("summary").innerHTML = html;
}

async function loadRuns() {
    const rows = await getJson("/api/runs");
    let html = "";
    for (const row of rows) {
        html += `<tr><td>${row.run_id}</td><td>${row.model_name}</td><td>${row.task}</td><td>${row.run_date}</td><td>${row.metric_name}</td><td>${row.metric_value.toFixed(4)}</td></tr>`;
    }
    if (rows.length === 0) {
        html = `<tr><td colspan="6">No model run yet. Click a train button.</td></tr>`;
    }
    document.getElementById("runs-table").innerHTML = html;
}

async function loadProducts() {
    const products = await getJson("/api/forecast/products");
    const select = document.getElementById("product-select");
    let html = "";
    for (const product of products) {
        html += `<option value="${product.stock_code}">${product.stock_code} - ${product.description}</option>`;
    }
    if (products.length === 0) {
        html = `<option>No forecast yet. Train the forecast model.</option>`;
    }
    select.innerHTML = html;
    if (products.length > 0) {
        loadForecast(products[0].stock_code);
    }
}

async function loadForecast(stockCode) {
    const data = await getJson("/api/forecast/" + stockCode);

    const weeks = [];
    for (const row of data.actual.concat(data.predicted)) {
        if (!weeks.includes(row.week)) {
            weeks.push(row.week);
        }
    }
    weeks.sort();

    const actualByWeek = {};
    for (const row of data.actual) {
        actualByWeek[row.week] = row.quantity;
    }
    const predictedByWeek = {};
    for (const row of data.predicted) {
        predictedByWeek[row.week] = row.quantity;
    }

    const actualValues = weeks.map(week => actualByWeek[week] ?? null);
    const predictedValues = weeks.map(week => predictedByWeek[week] ?? null);

    if (chart) {
        chart.destroy();
    }
    chart = new Chart(document.getElementById("forecast-chart"), {
        type: "line",
        data: {
            labels: weeks,
            datasets: [
                { label: "Actual quantity", data: actualValues, borderColor: "#1f3b57" },
                { label: "Predicted quantity", data: predictedValues, borderColor: "#e07a1f", borderDash: [6, 4] }
            ]
        }
    });
}

async function loadAnomalies() {
    const data = await getJson("/api/anomalies");
    let html = "";
    for (const row of data.invoices) {
        html += `<tr><td>${row.invoice_no}</td><td>${row.invoice_date}</td><td>${row.country}</td><td>${row.line_count}</td><td>${row.total_quantity}</td><td>${row.total_amount.toLocaleString()}</td><td>${row.anomaly_score}</td></tr>`;
    }
    if (data.invoices.length === 0) {
        html = `<tr><td colspan="7">No anomaly results yet. Train the anomaly model.</td></tr>`;
        document.getElementById("anomaly-count").textContent = "";
    } else {
        document.getElementById("anomaly-count").textContent =
            `Run ${data.run_id}: ${data.counts.anomalies} of ${data.counts.total} invoices flagged. Top 50 shown.`;
    }
    document.getElementById("anomaly-table").innerHTML = html;
}

async function train(url, name) {
    const status = document.getElementById("status");
    const buttons = document.querySelectorAll("button");
    buttons.forEach(button => button.disabled = true);
    status.textContent = `Training ${name}... please wait.`;

    const response = await fetch(url, { method: "POST" });
    const result = await response.json();

    status.textContent = `${name} finished. Run ${result.run_id} saved to the database.`;
    buttons.forEach(button => button.disabled = false);
    loadAll();
}

function loadAll() {
    loadSummary();
    loadRuns();
    loadProducts();
    loadAnomalies();
}

document.getElementById("train-forecast").addEventListener("click", () => train("/api/train/forecast", "Sales forecast"));
document.getElementById("train-anomaly").addEventListener("click", () => train("/api/train/anomaly", "Anomaly detection"));
document.getElementById("product-select").addEventListener("change", event => loadForecast(event.target.value));

loadAll();
