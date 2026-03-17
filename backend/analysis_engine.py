import os
import re
import json
from google import genai
from dotenv import load_dotenv

load_dotenv(override=True)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

def get_client():
    """Lazily initialize the GenAI client to ensure environment variables are loaded."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception as e:
        print(f"[ERROR] Failed to initialize GenAI client: {e}")
        return None

# For backward compatibility if needed, though we should use get_client()
client = None 


def parse_schema_columns(schema_info: str):
    columns = []
    for line in schema_info.splitlines():
        match = re.match(r'-\s+([a-zA-Z0-9_]+)\s+\((.*?)\)', line.strip())
        if match:
            columns.append({"name": match.group(1), "type": match.group(2).upper()})
    return columns


def heuristic_analysis_plan(question: str, schema_info: str) -> dict:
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
        return numeric_cols[0] if numeric_cols else "count"

    def choose_dimension():
        for preferred in ["category", "region", "language"]:
            if preferred in question_lower and preferred in column_names:
                return preferred
        if "category" in column_names:
            return "category"
        if "trend" in question_lower or "over time" in question_lower:
            return date_cols[0] if date_cols else (categorical_cols[0] if categorical_cols else None)
        return categorical_cols[0] if categorical_cols else (date_cols[0] if date_cols else None)

    metric1 = choose_metric()
    dimension = choose_dimension()
    limit = 5 if any(term in question_lower for term in ["top", "best", "highest"]) else 10
    operation = "sum"
    chart_type = "bar"

    if any(term in question_lower for term in ["average", "avg", "mean"]):
        operation = "average"
    elif any(term in question_lower for term in ["count", "how many", "number of"]):
        operation = "count"
    elif any(term in question_lower for term in ["ratio", "rate"]):
        operation = "ratio"
    elif any(term in question_lower for term in ["trend", "over time"]):
        operation = "trend"
        chart_type = "line"
        dimension = date_cols[0] if date_cols else dimension
    elif any(term in question_lower for term in ["distribution", "breakdown"]):
        operation = "distribution"
        chart_type = "pie"
    elif any(term in question_lower for term in ["lowest", "smallest", "worst", "minimum"]):
        operation = "min"
    elif any(term in question_lower for term in ["best", "highest", "largest", "top", "maximum"]):
        operation = "max"

    dimension_label = (dimension or "result").replace('_', ' ').title()
    metric_label = metric1.replace('_', ' ').title()

    if "best video" in question_lower and dimension == "category" and metric1 == "views":
        chart_title = "Best Video Performance by Category"
        hero_label = "Best Performing Category"
        additional_context = "This category contains the highest-performing video in the dataset."
    elif operation == "trend":
        chart_title = f"{metric_label} Trend Over Time"
        hero_label = "Trend Highlight"
        additional_context = "This view shows how the selected metric changes over time."
    else:
        chart_title = f"{metric_label} by {dimension_label}" if dimension else f"{metric_label} Overview"
        hero_label = "Key Finding"
        additional_context = "This result leads the current query output."

    return {
        "metric1": metric1,
        "metric2": "comments" if operation == "ratio" and "comments" in column_names and metric1 != "comments" else None,
        "operation": operation,
        "dimension": dimension,
        "limit": limit,
        "sort": "desc",
        "chart_type": chart_type,
        "chart_title": chart_title,
        "hero_label": hero_label,
        "additional_context": additional_context
    }

def parse_analysis_plan(question: str, schema_info: str) -> dict:
    """
    Parses a natural language question into a structured Analysis Plan.
    Returns: {
        "metric1": "col_name",
        "metric2": "col_name" | None,
        "operation": "ratio" | "sum" | "average" | "trend" | "count" | "distribution" | "max" | "min" | "none",
        "dimension": "col_name",
        "limit": int,
        "sort": "desc" | "asc",
        "chart_type": "bar" | "line" | "pie" | "scatter",
        "hero_label": "Short label"
    }
    """
    llm_client = get_client()
    if not llm_client:
        print("[WARN] No GenAI client available. Using heuristic analysis plan.")
        return heuristic_analysis_plan(question, schema_info)

    prompt = f"""You are a senior data analyst. Convert the user's question into a structured data analysis plan.
    
    Current Dataset Schema:
    {schema_info}
    
    User Question: "{question}"
    
    Respond ONLY with a JSON object in this format:
    {{
        "metric1": "main numeric column to analyze",
        "metric2": "secondary numeric column (optional, e.g. for ratios or scatter)",
        "operation": "one of: [ratio, sum, average, count, trend, distribution, max, min]",
        "dimension": "the categorical column to group or label by",
        "limit": 5,
        "sort": "desc",
        "chart_type": "one of: [bar, line, pie, scatter]",
        "chart_title": "A descriptive title based on the query (e.g. 'Top 5 Videos by View-to-Comment Ratio')",
        "hero_label": "A very short label for the key finding (e.g. 'Top Video Ratio')",
        "additional_context": "A short sentence (max 15 words) providing deeper context for the key finding (e.g. 'This video performs significantly better than others in the dataset.')"
    }}
    
    Rules:
    - If the user asks for "top 5", set limit=5 and sort="desc".
    - If "trend" or "over time", set chart_type="line" and operation="trend".
    - If "ratio" or "vs", set operation="ratio" or "scatter".
    - If the user asks for "best", "highest", "largest", or "top single item in each group", prefer operation="max".
    - If the user asks for "lowest", "smallest", or "worst", prefer operation="min".
    - Generate a DYNAMIC and DESCRIPTIVE chart_title.
    - ONLY use column names from the schema.
    """

    try:
        response = llm_client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt,
        )
        
        # Robust parsing (similar to sql_generator)
        text = response.text.strip()
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        return json.loads(text)
    except Exception as e:
        print(f"[ERROR] Analysis Plan generation failed: {e}")
        return heuristic_analysis_plan(question, schema_info)

def execute_analysis_plan(df, plan):
    """
    Executes the analysis plan using Pandas.
    """
    try:
        metric1 = plan.get('metric1')
        metric2 = plan.get('metric2')
        dimension = plan.get('dimension')
        operation = plan.get('operation')
        limit = plan.get('limit', 10)
        sort_order = plan.get('sort', 'desc') == 'desc'

        result_df = df.copy()

        # 1. Handle Filtering/Aggregation
        if dimension:
            if operation == 'sum':
                result_df = result_df.groupby(dimension)[metric1].sum().reset_index()
            elif operation == 'average':
                result_df = result_df.groupby(dimension)[metric1].mean().reset_index()
            elif operation == 'max':
                result_df = result_df.groupby(dimension)[metric1].max().reset_index()
            elif operation == 'min':
                result_df = result_df.groupby(dimension)[metric1].min().reset_index()
            elif operation == 'count':
                result_df = result_df.groupby(dimension).size().reset_index(name='count')
                metric1 = 'count'
            elif operation == 'trend':
                # Attempt to sort by date if it's a trend
                result_df = result_df.groupby(dimension)[metric1].sum().reset_index()
            elif operation == 'distribution':
                result_df = result_df[dimension].value_counts().reset_index()
                result_df.columns = [dimension, 'count']
                metric1 = 'count'
            else: # Default
                result_df = result_df.groupby(dimension)[metric1].sum().reset_index()

        # 2. Handle Ratios
        if operation == 'ratio' and metric1 and metric2:
            # Avoid division by zero
            result_df = result_df[result_df[metric2] > 0].copy()
            result_df['ratio'] = result_df[metric1] / result_df[metric2]
            metric1 = 'ratio'

        # 3. Sorting & Limits
        if metric1 in result_df.columns:
            result_df = result_df.sort_values(metric1, ascending=not sort_order).head(limit)

        return result_df
    except Exception as e:
        print(f"[ERROR] Pandas execution failed: {e}")
        return df.head(10)
