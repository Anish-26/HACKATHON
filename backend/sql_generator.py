import os
import re
from google import genai
import json
from dotenv import load_dotenv

load_dotenv(override=True)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

def get_client():
    """Lazily initialize the GenAI client."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception as e:
        print(f"[ERROR] Failed to initialize GenAI client: {e}")
        return None

client = None


def parse_schema_columns(schema_info: str) -> list[dict]:
    columns = []
    for line in schema_info.splitlines():
        match = re.match(r'-\s+([a-zA-Z0-9_]+)\s+\((.*?)\)', line.strip())
        if match:
            columns.append({"name": match.group(1), "type": match.group(2).upper()})
    return columns


def heuristic_sql(question: str, schema_info: str) -> dict:
    table_name = extract_table_name(schema_info)
    question_lower = question.lower()
    columns = parse_schema_columns(schema_info)
    column_names = [col["name"] for col in columns]
    numeric_cols = [
        col["name"] for col in columns
        if any(token in col["type"] for token in ["INT", "REAL", "NUM", "DEC", "FLOAT", "DOUBLE"])
    ]
    date_cols = [
        col["name"] for col in columns
        if any(token in col["name"].lower() for token in ["date", "time", "timestamp"])
    ]
    categorical_cols = [
        col["name"] for col in columns
        if col["name"] not in numeric_cols and col["name"] not in date_cols and not col["name"].endswith('_id')
    ]

    def choose_metric():
        for keyword, column in [
            ("view", "views"),
            ("like", "likes"),
            ("comment", "comments"),
            ("share", "shares"),
            ("sentiment", "sentiment_score"),
            ("duration", "duration_sec")
        ]:
            if keyword in question_lower and column in column_names:
                return column
        for candidate in ["views", "likes", "comments", "shares", "duration_sec", "sentiment_score"]:
            if candidate in numeric_cols:
                return candidate
        return numeric_cols[0] if numeric_cols else None

    def choose_dimension():
        for preferred in ["category", "region", "language"]:
            if preferred in question_lower and preferred in column_names:
                return preferred
        if "category" in column_names:
            return "category"
        if "trend" in question_lower or "over time" in question_lower:
            return date_cols[0] if date_cols else (categorical_cols[0] if categorical_cols else None)
        return categorical_cols[0] if categorical_cols else (date_cols[0] if date_cols else None)

    metric = choose_metric()
    dimension = choose_dimension()
    limit = 5 if any(term in question_lower for term in ["top", "best", "highest"]) else 10

    if "trend" in question_lower or "over time" in question_lower:
        dimension = date_cols[0] if date_cols else dimension
        metric = metric or (numeric_cols[0] if numeric_cols else None)
        sql = f"SELECT [{dimension}], SUM([{metric}]) AS metric_value FROM [{table_name}] GROUP BY [{dimension}] ORDER BY [{dimension}] LIMIT {limit};"
        return {"sql": sql, "chart_type": "line"}

    if any(term in question_lower for term in ["count", "how many", "number of"]) and dimension:
        sql = f"SELECT [{dimension}], COUNT(*) AS result_count FROM [{table_name}] GROUP BY [{dimension}] ORDER BY result_count DESC LIMIT {limit};"
        return {"sql": sql, "chart_type": "bar"}

    if any(term in question_lower for term in ["average", "avg", "mean"]) and dimension and metric:
        sql = f"SELECT [{dimension}], AVG([{metric}]) AS average_value FROM [{table_name}] GROUP BY [{dimension}] ORDER BY average_value DESC LIMIT {limit};"
        return {"sql": sql, "chart_type": "bar"}

    if any(term in question_lower for term in ["best", "highest", "largest", "top", "maximum"]) and dimension and metric:
        alias = f"best_{metric}"
        sql = f"SELECT [{dimension}], MAX([{metric}]) AS {alias} FROM [{table_name}] GROUP BY [{dimension}] ORDER BY {alias} DESC LIMIT {limit};"
        return {"sql": sql, "chart_type": "horizontal bar" if limit <= 5 else "bar"}

    if any(term in question_lower for term in ["lowest", "smallest", "minimum", "worst"]) and dimension and metric:
        alias = f"lowest_{metric}"
        sql = f"SELECT [{dimension}], MIN([{metric}]) AS {alias} FROM [{table_name}] GROUP BY [{dimension}] ORDER BY {alias} ASC LIMIT {limit};"
        return {"sql": sql, "chart_type": "bar"}

    if dimension and metric:
        sql = f"SELECT [{dimension}], SUM([{metric}]) AS metric_value FROM [{table_name}] GROUP BY [{dimension}] ORDER BY metric_value DESC LIMIT {limit};"
        return {"sql": sql, "chart_type": "bar"}

    return {"sql": f"SELECT * FROM [{table_name}] LIMIT 10;", "chart_type": "bar"}

# ----------------------------------------------------------------
# FIX 1: Extract table name dynamically from schema_info
# ----------------------------------------------------------------
def extract_table_name(schema_info: str) -> str:
    """
    Extract the table name from the schema string.
    Schema format is: "Table: <table_name>\nColumns:\n- col1 (type)\n..."
    Falls back to 'uploaded_data' if extraction fails.
    """
    match = re.search(r'Table:\s*(\S+)', schema_info)
    if match:
        return match.group(1).strip()
    return "uploaded_data"


# ----------------------------------------------------------------
# FIX 3: SQL Safety Validation
# ----------------------------------------------------------------
DANGEROUS_SQL_PATTERNS = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE)\b',
    re.IGNORECASE
)

def validate_sql(sql: str) -> bool:
    """Validate that the SQL is a safe SELECT-only query."""
    sql_stripped = sql.strip().rstrip(';').strip()
    if not sql_stripped.upper().startswith('SELECT'):
        return False
    if DANGEROUS_SQL_PATTERNS.search(sql_stripped):
        return False
    return True


# ----------------------------------------------------------------
# FIX 4: Robust JSON parsing from Gemini responses
# ----------------------------------------------------------------
def parse_gemini_json(raw_text: str) -> dict:
    """
    Robustly parse JSON from Gemini's response.
    Handles:
    - Markdown code fences: ```json ... ```
    - Raw JSON objects
    - Partial/malformed JSON with regex extraction
    """
    text = raw_text.strip()

    # Step 1: Strip markdown code fences like ```json ... ``` or ``` ... ```
    fence_pattern = re.compile(r'```(?:json)?\s*\n?(.*?)\n?\s*```', re.DOTALL)
    match = fence_pattern.search(text)
    if match:
        text = match.group(1).strip()

    # Step 2: Try direct JSON parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Step 3: Try to extract the first { ... } JSON object
    obj_match = re.search(r'\{.*\}', text, re.DOTALL)
    if obj_match:
        try:
            return json.loads(obj_match.group(0))
        except json.JSONDecodeError:
            pass

    # Step 4: Last resort — manually extract "sql" and "chart_type" with regex
    sql_match = re.search(r'"sql"\s*:\s*"(.*?)"', text, re.DOTALL)
    chart_match = re.search(r'"chart_type"\s*:\s*"(.*?)"', text)
    if sql_match:
        return {
            "sql": sql_match.group(1).replace('\\n', ' ').strip(),
            "chart_type": chart_match.group(1) if chart_match else "bar"
        }

    return {}


# ----------------------------------------------------------------
# MAIN FUNCTION: Generate SQL from natural language question
# ----------------------------------------------------------------
def generate_sql(question: str, schema_info: str) -> dict:
    # FIX 1: Extract table name dynamically for fallback
    table_name = extract_table_name(schema_info)
    llm_client = get_client()

    if not llm_client:
        print(f"[WARN] GEMINI_API_KEY not set or client init failed. Using fallback for table: {table_name}")
        result = heuristic_sql(question, schema_info)
        result["error"] = "API key is not configured or client failed. Using heuristic SQL."
        return result

    # FIX 2: Strict LLM prompt that prevents inventing table names
    prompt = f"""You are an expert SQL database analyst.

Given the following SQLite database schema:
{schema_info}

Convert the user's natural language question into a valid SQLite SELECT query.

STRICT RULES — YOU MUST FOLLOW ALL OF THESE:
1. ONLY use the EXACT table name shown in the schema above: "{table_name}"
2. ONLY use column names that are listed in the schema above.
3. NEVER invent or guess table names. The ONLY table that exists is: "{table_name}"
4. ONLY generate SELECT queries. Never generate INSERT, UPDATE, DELETE, DROP, or ALTER.
5. Always add LIMIT 100 unless the user explicitly asks for all rows.
6. The output must be valid JSON and nothing else.

Also recommend a chart type (one of: 'line', 'bar', 'histogram', 'horizontal bar', 'pie', 'area').
Chart rules:
- Time series or trends -> 'line' or 'area' (use 'area' for volume/totals over time)
- Category comparison -> 'bar'
- Top N ranking -> 'horizontal bar'
- Distribution -> 'histogram'
- Part-to-whole / percentages -> 'pie'

User's question: "{question}"

Respond with ONLY this JSON object, no markdown, no extra text:
{{
    "sql": "<your SELECT query here>",
    "chart_type": "<chart_type>"
}}"""

    try:
        response = llm_client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt,
        )

        # FIX 5 (partial): Guard against None response text
        if not response.candidates:
            print("[WARN] Gemini returned empty/blocked response")
            result = heuristic_sql(question, schema_info)
            result["error"] = "AI response was blocked. Using heuristic SQL."
            return result

        raw_text = response.text
        if not raw_text:
            print("[WARN] Gemini response.text is None")
            result = heuristic_sql(question, schema_info)
            result["error"] = "AI returned empty response. Using heuristic SQL."
            return result

        text = raw_text.strip()
        print(f"[DEBUG] Raw Gemini response: {text[:200]}")

        # FIX 4: Robust JSON parsing
        result = parse_gemini_json(text)

        sql = result.get("sql", "")
        chart_type = result.get("chart_type", "bar")

        # Validate chart_type
        valid_charts = ['line', 'bar', 'histogram', 'horizontal bar', 'pie', 'area']
        if chart_type not in valid_charts:
            chart_type = "bar"

        # FIX 3: Validate SQL safety
        if sql and not validate_sql(sql):
            print(f"[SECURITY] Blocked unsafe SQL: {sql}")
            result = heuristic_sql(question, schema_info)
            result["error"] = "Generated query was blocked for safety. Using heuristic SQL."
            return result

        # If no SQL was parsed, use dynamic fallback
        if not sql:
            print("[WARN] Could not parse SQL from Gemini response")
            result = heuristic_sql(question, schema_info)
            result["error"] = "Could not parse AI response. Using heuristic SQL."
            return result

        print(f"[DEBUG] Generated SQL: {sql}")
        return {"sql": sql, "chart_type": chart_type}

    except Exception as e:
        print(f"[ERROR] SQL generation failed: {e}")
        result = heuristic_sql(question, schema_info)
        result["error"] = f"AI error: {str(e)}. Using heuristic SQL."
        return result
