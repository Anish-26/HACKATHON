# 🤖 AI Business Intelligence Dashboard

> **Conversational AI for Instant Business Intelligence**  
> Ask questions in plain English and get beautiful charts, SQL queries, and AI-generated insights — instantly.

---

## 📖 Table of Contents
- [Overview](#-overview)
- [Dashboard Features](#-dashboard-features)
- [How It Works — The AI Pipeline](#-how-it-works--the-ai-pipeline)
- [Project Architecture](#-project-architecture)
- [Technology Stack](#-technology-stack)
- [How to START the App](#-how-to-start-the-app-step-by-step)
- [How to STOP the App](#-how-to-stop-the-app)
- [API Reference](#-api-reference)
- [Security](#-security)

---

## 🧠 Overview

The **AI Business Intelligence Dashboard** is a full-stack web application that bridges the gap between raw data and human understanding. Instead of writing SQL queries or using complex BI tools, you simply type a question in plain English — and the AI pipeline automatically:

1. Converts your question into a SQL query using **Google Gemini 1.5 Flash**
2. Executes the query against your uploaded data stored in **SQLite**
3. Renders a **dynamic, interactive chart** (bar, line, or horizontal bar)
4. Returns **3 AI-generated insights** summarizing the key findings

You can upload **any CSV file** and immediately start querying it — no schema setup required.

---

## ✨ Dashboard Features

### 1. 🗣️ Natural Language Query Box
**Location:** Left sidebar — `"Ask anything..."` input field

The core of the dashboard. Type any business question in plain English and press **Send** (or hit Enter). The AI automatically understands your intent and generates the appropriate SQL query.

**Example questions you can ask:**
- *"Show me monthly sales trend"*
- *"Compare sales by region"*
- *"What are the top 5 products by revenue?"*
- *"Show revenue by category"*
- *"What is the average order value?"*

> The input box updates live as you type and disables the Send button while a query is being processed to prevent duplicate requests.

---

### 2. ⚡ One-Click Suggested Queries
**Location:** Left sidebar — `"Suggest a Query"` panel above the text input

Four pre-built query buttons are available for immediate use:

| Button | What it does |
|---|---|
| **Show monthly sales trend** | Generates a line chart of sales over time |
| **Compare sales by region** | Generates a bar chart comparing regions |
| **Top 5 products** | Generates a horizontal bar chart of top products |
| **Revenue by category** | Generates a bar chart of category-level revenue |

Clicking any button immediately fires the query — no typing required.

---

### 3. 📊 Dynamic Chart Visualization
**Location:** Main area — large chart panel (400px height)

The dashboard renders interactive charts powered by **Recharts**. The AI automatically selects the most appropriate chart type for your question:

| Chart Type | When it's used | Example question |
|---|---|---|
| **Line Chart** | Time series / trends | *"Show monthly sales trend"* |
| **Bar Chart** | Category comparisons | *"Revenue by category"* |
| **Horizontal Bar Chart** | Top-N rankings | *"Top 5 products"* |
| **Histogram** | Distributions | *"Distribution of order values"* |

**Chart features include:**
- ✅ **Responsive** — scales to any screen/window size
- ✅ **Interactive Tooltip** — hover over any data point to see exact values
- ✅ **Legend** — color-coded labels for each data series
- ✅ **Auto axis detection** — automatically detects x-axis (text) and y-axis (numeric) columns from query results
- ✅ **Multi-series support** — plots multiple numeric columns simultaneously
- ✅ **Styled grid lines** — clean, minimal dashed grid for readability

---

### 4. 💡 AI-Generated Key Insights Panel
**Location:** Bottom-left panel, below the chart

After every query, **Google Gemini** analyzes the returned data and generates exactly **3 actionable, data-grounded insights**. These are short, plain-English sentences that:
- Directly answer your original question
- Reference specific numbers and values from the data
- Highlight trends, rankings, or anomalies

**Example insights for "Top 5 products":**
- *"Product A leads with $45,200 in total revenue, accounting for 23% of all sales."*
- *"Products A and B together generate over 40% of total revenue."*
- *"Product E, ranked 5th, has grown by 18% compared to the previous period."*

---

### 5. 🖥️ Generated SQL Viewer
**Location:** Bottom-right panel, below the chart (dark terminal-style panel)

Every query you ask is transparently shown as the raw **SQL statement** that was executed against your database. This panel:
- Uses a **dark terminal aesthetic** (slate-900 background, green monospace text)
- Shows the exact `SELECT` query Gemini generated
- Scrollable for long or complex queries
- Helps advanced users understand and verify the AI's logic

---

### 6. 📁 CSV File Upload
**Location:** Top-right corner of the header — **"Upload CSV"** button

Upload any CSV dataset from your computer to analyze it instantly.

**How it works:**
1. Click the **"Upload CSV"** button (shows a spinner while uploading)
2. Select any `.csv` file from your computer
3. The backend automatically:
   - Detects the file encoding (UTF-8, Windows-1252, Latin-1, etc.) using `chardet`
   - Detects the delimiter (comma, semicolon, tab, etc.) automatically
   - Cleans and sanitizes column names to be SQL-friendly
   - Creates a new table in the SQLite database named after your file
4. The **Active Table indicator** updates to show your new table is now the query target
5. The dashboard resets, ready for you to start asking questions about your new data

**Supported file formats:**
- CSV with comma, semicolon, or tab delimiters
- Encodings: UTF-8, UTF-8-BOM, Windows-1252 (cp1252), Latin-1, ISO-8859-1
- Any number of rows and columns

---

### 7. 🏷️ Active Table Indicator
**Location:** Top-right corner, left of the Upload button

A small pill-shaped badge showing the **currently active database table** being queried. Defaults to `sales` on startup. Updates automatically to your uploaded CSV filename (sanitized) when you upload a new file.

This lets you always know which dataset your questions are targeting.

---

### 8. ⏳ Loading States
The dashboard provides clear visual feedback during operations:

| State | Visual indicator |
|---|---|
| **Query loading** | Blue spinning loader + *"Analyzing data and generating insights..."* message |
| **CSV uploading** | Spinner inside the Upload button + *"Uploading..."* text |
| **Initial/empty state** | Sparkles icon + *"Ask a question to generate a dashboard"* prompt |

---

### 9. ❌ Error Handling
User-friendly error banners appear for:
- Backend not running (CORS/connection errors)
- Non-CSV file upload attempts
- CSV parsing or encoding failures
- AI-generated queries blocked for safety
- Database table not found

---

## ⚙️ How It Works — The AI Pipeline

```
User types question
        │
        ▼
  Frontend sends POST /query
  { question, target_table }
        │
        ▼
  Backend fetches table schema
  from SQLite (column names + types)
        │
        ▼
  Gemini 1.5 Flash generates SQL
  + recommends chart type
        │
        ▼
  SQL Safety Validation
  (blocks DROP, DELETE, UPDATE, etc.)
        │
        ▼
  SQL executes against SQLite database
        │
        ▼
  Gemini 1.5 Flash analyzes results
  → generates 3 key insights
        │
        ▼
  Response: { sql, chart_type, data, insights }
        │
        ▼
  Frontend renders chart + insights + SQL
```

---

## 🏗 Project Architecture

```mermaid
graph TD
    subgraph Client [Frontend - Next.js]
        A[Dashboard UI] --> B[Recharts Visualization]
        A --> C[CSV Upload Manager]
    end

    subgraph Server [Backend - FastAPI]
        D[FastAPI Router] --> E[SQL Generator]
        D --> F[Insight Engine]
        D --> G[Data Processor]
    end

    subgraph Intelligence [AI Layer]
        H[Google Gemini 1.5 Flash]
    end

    subgraph Storage [Data Layer]
        I[(SQLite DB)]
    end

    User([User]) <--> A
    E <--> H
    F <--> H
    G <--> I
    D <--> I
```

### 📁 Project Structure

```
HACKATHON/
├── backend/
│   ├── main.py              # FastAPI app — /upload and /query endpoints
│   ├── sql_generator.py     # Gemini-powered NL → SQL conversion
│   ├── insight_engine.py    # Gemini-powered AI insight generation
│   ├── requirements.txt     # Python dependencies
│   └── .env                 # GEMINI_API_KEY (you must add this!)
├── frontend/
│   ├── components/
│   │   └── Dashboard.tsx    # Main dashboard React component
│   ├── charts/
│   │   └── DynamicChart.tsx # Recharts-based chart renderer
│   ├── pages/
│   │   ├── index.tsx        # Entry page (renders Dashboard)
│   │   └── _app.tsx         # Next.js app wrapper
│   └── styles/              # Global CSS / Tailwind config
├── database/
│   └── sales.db             # SQLite database (auto-created on first upload)
└── README.md
```

---

## 🛠 Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend Framework** | Next.js 14 + React | Server-side rendering, routing, component model |
| **UI Styling** | Tailwind CSS | Utility-first responsive styling |
| **Charts** | Recharts | Interactive, responsive chart components |
| **Icons** | Lucide React | Clean SVG icons (Sparkles, Upload, Database, Send) |
| **Backend Framework** | FastAPI (Python) | High-performance REST API |
| **Data Processing** | Pandas + chardet | CSV parsing with encoding auto-detection |
| **Database** | SQLite | Lightweight, zero-config relational storage |
| **AI / LLM** | Google Gemini 1.5 Flash | NL→SQL generation + insight analysis |
| **Server** | Uvicorn | ASGI server for FastAPI |

---

## 🚀 How to START the App (Step-by-Step)

You need to run **two** separate terminals for this app to work.

### Step 1: Add Your Gemini API Key

Open `backend/.env` in your editor and set:
```
GEMINI_API_KEY=your_actual_api_key_here
```
> Get a free API key at [aistudio.google.com](https://aistudio.google.com)

---

### Step 2: Start the Python Backend

Open a terminal in the `HACKATHON` folder and run:

```powershell
cd backend
pip install -r requirements.txt

# Start the backend server
python -m uvicorn main:app --reload
```

*(Leave this terminal running! DO NOT CLOSE IT. The backend runs on **http://localhost:8000**)*

---

### Step 3: Start the Next.js Frontend

Open a **brand new** terminal (do not reuse the backend terminal) and run:

```powershell
cd frontend
npm install
npm run dev
```

*(Wait until it says "Ready" or "Compiled successfully". The frontend runs on **http://localhost:3000**)*

---

### Step 4: Open the Dashboard

1. Open your browser and go to: **http://localhost:3000**
2. If port 3000 is busy, try **http://localhost:3001** or **http://localhost:3002**
3. Start asking questions or upload your own CSV!

---

## 🛑 How to STOP the App

1. Go to your **Backend Terminal** → Press `Ctrl + C`
2. Go to your **Frontend Terminal** → Press `Ctrl + C`
3. Both servers are now stopped. You can safely close VS Code.

---

## 📡 API Reference

| Endpoint | Method | Description |
|---|---|---|
| `POST /upload` | `multipart/form-data` | Upload a CSV file. Returns `table_name`, `row_count`, and `columns`. |
| `POST /query` | `application/json` | Submit a natural language question. Returns `sql`, `chart_type`, `data`, and `insights`. |
| `GET /health` | — | Health check. Returns `{ status: "ok", api_key_set: true/false }` |

**Query Request Body:**
```json
{
  "question": "Show me top 5 products by revenue",
  "target_table": "sales"
}
```

**Query Response:**
```json
{
  "sql": "SELECT product, SUM(revenue) AS total_revenue FROM sales GROUP BY product ORDER BY total_revenue DESC LIMIT 5;",
  "chart_type": "horizontal bar",
  "data": [ ... ],
  "insights": [
    "Product A leads with $45,200 in total revenue.",
    "Top 2 products together contribute 40% of all revenue.",
    "Product E recorded the fastest growth at 18% month-over-month."
  ]
}
```

---

## 🔐 Security

The backend includes multiple layers of SQL safety to prevent injection attacks:

- ✅ **SELECT-only enforcement** — All AI-generated queries must start with `SELECT`
- ✅ **Keyword blocklist** — Queries containing `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `CREATE`, or `TRUNCATE` are rejected immediately
- ✅ **Table name sanitization** — Uploaded filenames are sanitized to safe alphanumeric identifiers before use in SQL
- ✅ **Parameterized table validation** — The target table is verified to exist in the database before any query executes
- ✅ **File type validation** — Only `.csv` files are accepted for upload

---

Enjoy your AI Dashboard! 🚀
