import sqlite3
import os
import re
import pandas as pd
import chardet
from fastapi import FastAPI, HTTPException, UploadFile, File
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import io
import numpy as np

# Load the API key from the .env file automatically
load_dotenv(override=True)
print(f"[DEBUG] GEMINI_API_KEY loaded: {os.environ.get('GEMINI_API_KEY', 'NOT SET')[:15]}...")

from sql_generator import generate_sql
from analysis_engine import parse_analysis_plan, execute_analysis_plan

app = FastAPI(title="AI Data Analyst API", version="1.0.0")

# Enable CORS for frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

from fastapi.responses import JSONResponse
from fastapi import Request

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"[GLOBAL ERROR] {exc}")
    import traceback
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "sales.db")
DEFAULT_CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "youtube_content_creation_clean.csv")
DEFAULT_TABLE_NAME = "youtube_content_creation_clean"


def load_default_dataset():
    """
    Auto-load the default CSV into SQLite on startup if it exists.
    Skips if the table already exists and has rows.
    """
    if not os.path.exists(DEFAULT_CSV_PATH):
        print(f"[STARTUP] Default CSV not found at: {DEFAULT_CSV_PATH}")
        return

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        # Check if table already has data
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (DEFAULT_TABLE_NAME,))
        if cursor.fetchone():
            cursor.execute(f"SELECT COUNT(*) FROM [{DEFAULT_TABLE_NAME}]")
            count = cursor.fetchone()[0]
            if count > 0:
                print(f"[STARTUP] Default table '{DEFAULT_TABLE_NAME}' already loaded ({count} rows). Skipping.")
                return

        # Load CSV into SQLite
        df = pd.read_csv(DEFAULT_CSV_PATH)
        # Clean column names
        df.columns = (
            df.columns
            .str.strip()
            .str.lower()
            .str.replace(' ', '_', regex=False)
            .str.replace('[^a-zA-Z0-9_]', '', regex=True)
        )
        df = df.loc[:, df.columns != '']
        df.to_sql(DEFAULT_TABLE_NAME, conn, if_exists='replace', index=False)
        print(f"[STARTUP] Loaded default dataset: {len(df)} rows into table '{DEFAULT_TABLE_NAME}'")
    except Exception as e:
        print(f"[STARTUP ERROR] Failed to load default dataset: {e}")
    finally:
        conn.close()


# Load default dataset on startup
load_default_dataset()

# ----------------------------------------------------------------
# FIX 7: Table name sanitization
# ----------------------------------------------------------------
TABLE_NAME_PATTERN = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]{0,63}$')

def sanitize_table_name(raw_name: str) -> str:
    """
    Convert a raw filename into a safe SQL table name.
    Only letters, numbers, and underscores remain.
    """
    name = os.path.splitext(raw_name)[0].lower().strip()
    name = re.sub(r'[\s\-\.]+', '_', name)          # Replace separators with _
    name = re.sub(r'[^a-zA-Z0-9_]', '', name)       # Remove invalid chars
    if name and name[0].isdigit():
        name = f"t_{name}"                           # Can't start with digit
    if not name:
        name = "uploaded_data"                       # Fallback
    return name[:64]


class QueryRequest(BaseModel):
    question: str
    target_table: str = "sales"

class FilterRequest(BaseModel):
    target_table: str
    filters: Dict[str, str]


class WhyRequest(BaseModel):
    question: str
    target_table: str
    focus_dimension: Optional[str] = None
    focus_value: Optional[str] = None
    metric_hint: Optional[str] = None


def humanize_identifier(value: Optional[str]) -> str:
    if not value:
        return "Result"
    return str(value).replace('_', ' ').strip().title()


def pluralize_label(value: str) -> str:
    if value.endswith('y') and len(value) > 1 and value[-2].lower() not in 'aeiou':
        return f"{value[:-1]}ies"
    if value.endswith('s'):
        return value
    return f"{value}s"


def format_number(value: Any) -> str:
    if value is None or (isinstance(value, float) and (np.isnan(value) or np.isinf(value))):
        return "N/A"
    if isinstance(value, (bool, int)):
        return f"{int(value):,}"

    try:
        numeric_value = float(value)
    except (TypeError, ValueError):
        return str(value)

    if pd.isna(numeric_value):
        return "N/A"
    if numeric_value.is_integer():
        return f"{int(numeric_value):,}"
    return f"{numeric_value:,.2f}".rstrip('0').rstrip('.')


def sanitize_generated_text(text: Optional[str]) -> str:
    if not text:
        return ""
    cleaned = re.sub(r'\{+[^{}]+\}+', '', str(text))
    return re.sub(r'\s+', ' ', cleaned).strip()


def find_dimension_and_metric(result_df: pd.DataFrame, plan: Dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    if result_df.empty:
        return None, None

    dimension = plan.get('dimension')
    if dimension not in result_df.columns:
        dimension = next(
            (
                col for col in result_df.columns
                if not pd.api.types.is_numeric_dtype(result_df[col])
            ),
            result_df.columns[0] if len(result_df.columns) else None
        )

    numeric_cols = [col for col in result_df.columns if pd.api.types.is_numeric_dtype(result_df[col])]
    metric = plan.get('metric1')
    if metric not in numeric_cols:
        metric = next((col for col in numeric_cols if col != dimension), numeric_cols[0] if numeric_cols else None)

    return dimension, metric


def infer_base_metric(metric_hint: Optional[str], available_numeric_cols: List[str], question: str = "") -> Optional[str]:
    candidates = [metric_hint, question]
    for candidate in candidates:
        if not candidate:
            continue
        candidate_lower = str(candidate).lower()
        for column in available_numeric_cols:
            col_lower = column.lower()
            if candidate_lower == col_lower or candidate_lower in col_lower or col_lower in candidate_lower:
                return column

    preferred = ['views', 'likes', 'comments', 'shares', 'duration_sec', 'sentiment_score']
    for column in preferred:
        if column in available_numeric_cols:
            return column
    return available_numeric_cols[0] if available_numeric_cols else None


def resolve_metric_label(question: str, metric: Optional[str]) -> str:
    question_lower = question.lower()
    metric_lower = (metric or "").lower()

    if 'best video' in question_lower and 'view' in metric_lower:
        return "Top Video Views"
    if 'engagement' in question_lower:
        return "Engagement Score"
    if metric_lower == 'count':
        return "Rows Returned"
    return humanize_identifier(metric)


def resolve_subject_label(question: str, dimension: Optional[str]) -> str:
    dimension_label = humanize_identifier(dimension)
    if not dimension:
        return "Lead Result"
    if dimension == 'category':
        return "Best Performing Category" if any(term in question.lower() for term in ['best', 'top', 'highest', 'leading']) else "Top Category"
    return f"Top {dimension_label}"


def resolve_chart_title(question: str, plan: Dict[str, Any], dimension: Optional[str], metric: Optional[str]) -> str:
    question_lower = question.lower()
    dimension_label = humanize_identifier(dimension)
    metric_label = resolve_metric_label(question, metric)
    candidate = sanitize_generated_text(plan.get('chart_title'))

    if candidate and "their best video's" not in candidate.lower() and len(candidate.split()) <= 9:
        return candidate
    if 'best video' in question_lower and dimension:
        return f"Best Video Performance by {dimension_label}"
    if any(term in question_lower for term in ['comparison', 'compare']) and dimension:
        return f"{metric_label} Comparison Across {dimension_label}"
    if any(term in question_lower for term in ['top', 'best', 'highest', 'leading']) and dimension:
        return f"Top {dimension_label} by {metric_label}"
    if dimension:
        return f"{metric_label} by {dimension_label}"
    return candidate or humanize_identifier(question.rstrip(' ?'))


def build_analysis_steps(plan: Dict[str, Any], question: str, dimension: Optional[str], metric_label: str, row_count: int) -> List[str]:
    steps: List[str] = []
    dimension_label = humanize_identifier(dimension).lower()
    operation = plan.get('operation')

    if dimension:
        steps.append(f"Group the dataset by {dimension_label}.")

    if operation == 'max':
        steps.append(f"Identify the highest {metric_label.lower()} in each {dimension_label}.")
    elif operation == 'min':
        steps.append(f"Identify the lowest {metric_label.lower()} in each {dimension_label}.")
    elif operation == 'average':
        steps.append(f"Calculate the average {metric_label.lower()} for each {dimension_label}.")
    elif operation == 'count':
        steps.append(f"Count how many records belong to each {dimension_label}.")
    elif operation == 'ratio':
        steps.append(f"Compute the requested ratio for each {dimension_label}.")
    elif operation == 'trend':
        steps.append(f"Aggregate {metric_label.lower()} over the requested time dimension.")
    else:
        steps.append(f"Aggregate {metric_label.lower()} across the relevant result groups.")

    steps.append("Sort the aggregated results to surface the strongest performers.")
    if row_count > 1:
        steps.append(f"Return the top {row_count} results for comparison.")

    return steps[:4]


def build_narrative(question: str, top_row: pd.Series, dimension: Optional[str], metric: Optional[str]) -> str:
    if top_row is None or metric is None:
        return "InsightAI completed the analysis."

    metric_value = format_number(top_row.get(metric))
    subject_value = str(top_row.get(dimension)) if dimension and dimension in top_row else "The top result"
    metric_label = resolve_metric_label(question, metric)
    question_lower = question.lower()

    if 'best video' in question_lower and 'view' in metric_label.lower():
        return f"{subject_value} contains the highest-performing video with {metric_value} views."
    if dimension:
        return f"{subject_value} leads this result with {metric_value} {metric_label.lower()}."
    return f"The leading result returns {metric_value} {metric_label.lower()}."


def build_key_finding(question: str, plan: Dict[str, Any], top_row: Optional[pd.Series], dimension: Optional[str], metric: Optional[str]) -> Dict[str, str]:
    if top_row is None or metric is None:
        return {}

    subject_label = resolve_subject_label(question, dimension)
    metric_label = resolve_metric_label(question, metric)
    subject_value = str(top_row.get(dimension)) if dimension and dimension in top_row else "Top Result"
    context = sanitize_generated_text(plan.get('additional_context'))

    if not context:
        if dimension == 'category':
            context = "This category contains the highest-performing result in the current analysis."
        elif dimension:
            context = f"This {humanize_identifier(dimension).lower()} delivers the strongest result in the current query."
        else:
            context = "This result stands out as the strongest outcome returned by the query."

    return {
        "title": "Key Finding",
        "subject_label": subject_label,
        "subject_value": subject_value,
        "metric_label": metric_label,
        "metric_value": format_number(top_row.get(metric)),
        "context": context
    }


def build_query_metrics(question: str, result_df: pd.DataFrame, top_row: Optional[pd.Series], dimension: Optional[str], metric: Optional[str]) -> List[Dict[str, str]]:
    if result_df.empty or top_row is None:
        return []

    dimension_label = humanize_identifier(dimension)
    metrics = [
        {
            "title": "Best Category" if dimension == 'category' else f"Top {dimension_label}",
            "value": str(top_row.get(dimension)) if dimension and dimension in top_row else "Top Result",
            "subtext": "Highest ranked result from the latest query"
        },
        {
            "title": resolve_metric_label(question, metric),
            "value": format_number(top_row.get(metric)) if metric else "N/A",
            "subtext": "Lead value returned by the analysis"
        },
        {
            "title": "Categories Analyzed" if dimension == 'category' else (f"{pluralize_label(dimension_label)} Analyzed" if dimension else "Rows Returned"),
            "value": format_number(len(result_df)),
            "subtext": "Distinct results included in this comparison"
        }
    ]
    return metrics


def build_observations(question: str, result_df: pd.DataFrame, top_row: Optional[pd.Series], dimension: Optional[str], metric: Optional[str]) -> List[str]:
    if result_df.empty or top_row is None or metric is None:
        return ["The current query returned results, but there was not enough structure to summarize them."]

    metric_label = resolve_metric_label(question, metric)
    subject_value = str(top_row.get(dimension)) if dimension and dimension in top_row else "The leading result"
    observations = [
        f"{subject_value} is the strongest result with {format_number(top_row.get(metric))} {metric_label.lower()}."
    ]

    average_value = result_df[metric].mean()
    observations.append(
        f"Average {metric_label.lower()} across the returned results: {format_number(average_value)}."
    )

    if len(result_df) > 1:
        second_row = result_df.iloc[1]
        second_subject = str(second_row.get(dimension)) if dimension and dimension in second_row else "the next result"
        gap = float(top_row.get(metric)) - float(second_row.get(metric))
        if second_row.get(metric) and float(second_row.get(metric)) != 0:
            gap_pct = gap / float(second_row.get(metric))
            if abs(gap_pct) < 0.1:
                observations.append(
                    f"{subject_value} and {second_subject} are performing at a similar level, separated by {format_number(gap)}."
                )
            else:
                observations.append(
                    f"{subject_value} leads {second_subject} by {format_number(gap)} {metric_label.lower()}."
                )

    return observations[:3]


def build_sql_explanation(sql: str, dimension: Optional[str], metric_label: str, limit: Any) -> List[str]:
    explanations: List[str] = []
    if re.search(r'\bSELECT\b', sql, re.IGNORECASE):
        explanations.append(f"Select the fields needed to answer the question, including {metric_label.lower()}.")
    if dimension and re.search(r'\bGROUP\s+BY\b', sql, re.IGNORECASE):
        explanations.append(f"Group rows by {humanize_identifier(dimension).lower()} so each result appears once.")
    if re.search(r'\bORDER\s+BY\b', sql, re.IGNORECASE):
        explanations.append("Sort the results so the strongest performers appear first.")
    if limit and re.search(r'\bLIMIT\b', sql, re.IGNORECASE):
        explanations.append(f"Keep the output focused on the top {limit} rows.")
    return explanations[:4]


def sanitize_output(obj: Any) -> Any:
    """Recursively replace NaN and Inf with None in any JSON-serializable structure."""
    if isinstance(obj, dict):
        return {k: sanitize_output(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_output(i) for i in obj]
    elif isinstance(obj, float):
        if np.isnan(obj) or np.isinf(obj):
            return None
    return obj

def build_pipeline(question: str, row_count: int, chart_title: str) -> List[Dict[str, str]]:
    return [
        {"label": "User Query", "detail": question},
        {"label": "LLM generates SQL", "detail": "InsightAI converts the question into a database query."},
        {"label": "Database query executed", "detail": f"{row_count} result rows were retrieved from the dataset."},
        {"label": "Results aggregated", "detail": "The query output is ranked and summarized for decision-making."},
        {"label": "Chart generated", "detail": chart_title}
    ]


def dataframe_to_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    # Replace all non-JSON compliant floats (NaN, Inf) with None
    return df.replace([np.inf, -np.inf, np.nan], None).where(pd.notnull(df), None).to_dict(orient="records")


def build_why_analysis(df_raw: pd.DataFrame, focus_dimension: Optional[str], focus_value: Optional[str], metric_hint: Optional[str], question: str) -> Optional[Dict[str, Any]]:
    if not focus_dimension or focus_dimension not in df_raw.columns or focus_value is None:
        return None

    working_df = df_raw.copy()
    working_df[focus_dimension] = working_df[focus_dimension].astype(str)
    focus_value = str(focus_value)
    if focus_value not in working_df[focus_dimension].unique():
        return None

    numeric_cols = [col for col in working_df.columns if pd.api.types.is_numeric_dtype(working_df[col])]
    base_metric = infer_base_metric(metric_hint, numeric_cols, question)
    if not base_metric:
        return None

    grouped_mean = working_df.groupby(focus_dimension)[numeric_cols].mean(numeric_only=True).reset_index()
    peak_columns = working_df.groupby(focus_dimension)[numeric_cols].max(numeric_only=True).reset_index()
    peak_columns = peak_columns.rename(columns={col: f"{col}_peak" for col in numeric_cols})
    grouped_count = working_df.groupby(focus_dimension).size().reset_index(name="record_count")
    merged = grouped_mean.merge(peak_columns, on=focus_dimension).merge(grouped_count, on=focus_dimension)

    focus_row_df = merged[merged[focus_dimension] == focus_value]
    if focus_row_df.empty:
        return None

    focus_row = focus_row_df.iloc[0]
    peak_col = f"{base_metric}_peak" if f"{base_metric}_peak" in merged.columns else base_metric
    ranking = merged.sort_values(peak_col, ascending=False).reset_index(drop=True)
    focus_rank = int(ranking.index[ranking[focus_dimension] == focus_value][0]) + 1
    second_row = ranking[ranking[focus_dimension] != focus_value].head(1)
    metric_label = humanize_identifier(base_metric)

    bullets = [
        f"{focus_value} ranks #{focus_rank} for peak {metric_label.lower()} at {format_number(focus_row[peak_col])}."
    ]

    dataset_average = working_df[base_metric].mean()
    bullets.append(
        f"Its average {metric_label.lower()} is {format_number(focus_row[base_metric])}, compared with a dataset average of {format_number(dataset_average)}."
    )

    comparison_metrics = [
        {
            "metric": f"Peak {metric_label}",
            focus_value: float(focus_row[peak_col]),
            "Dataset Average": float(dataset_average)
        }
    ]

    metrics = [
        {
            "title": f"Peak {metric_label}",
            "value": format_number(focus_row[peak_col]),
            "subtext": f"Highest {metric_label.lower()} recorded for {focus_value}"
        },
        {
            "title": f"Average {metric_label}",
            "value": format_number(focus_row[base_metric]),
            "subtext": f"Per-record average for {focus_value}"
        },
        {
            "title": "Records Analyzed",
            "value": format_number(focus_row['record_count']),
            "subtext": "Rows contributing to this deep-dive"
        }
    ]

    engagement_cols = [col for col in ['likes', 'comments', 'shares'] if col in working_df.columns]
    if engagement_cols:
        working_df['engagement_total'] = working_df[engagement_cols].sum(axis=1)
        engagement_by_group = working_df.groupby(focus_dimension)['engagement_total'].mean().reset_index()
        focus_engagement = engagement_by_group.loc[engagement_by_group[focus_dimension] == focus_value, 'engagement_total']
        if not focus_engagement.empty:
            engagement_value = float(focus_engagement.iloc[0])
            engagement_average = float(working_df['engagement_total'].mean())
            bullets.append(
                f"Average engagement per record is {format_number(engagement_value)}, versus {format_number(engagement_average)} across the full dataset."
            )
            comparison_metrics.append(
                {
                    "metric": "Average Engagement",
                    focus_value: engagement_value,
                    "Dataset Average": engagement_average
                }
            )
            metrics[1] = {
                "title": "Average Engagement",
                "value": format_number(engagement_value),
                "subtext": "Likes + comments + shares per record"
            }

    if 'duration_sec' in working_df.columns:
        duration_by_group = working_df.groupby(focus_dimension)['duration_sec'].mean().reset_index()
        focus_duration = duration_by_group.loc[duration_by_group[focus_dimension] == focus_value, 'duration_sec']
        if not focus_duration.empty:
            duration_value = float(focus_duration.iloc[0])
            duration_average = float(working_df['duration_sec'].mean())
            bullets.append(
                f"Average content length is {format_number(duration_value)} seconds, compared with {format_number(duration_average)} seconds overall."
            )
            comparison_metrics.append(
                {
                    "metric": "Average Duration (sec)",
                    focus_value: duration_value,
                    "Dataset Average": duration_average
                }
            )

    if not second_row.empty:
        competitor = second_row.iloc[0]
        bullets.append(
            f"The closest comparison is {competitor[focus_dimension]}, which peaks at {format_number(competitor[peak_col])}."
        )

    ranking_chart = ranking[[focus_dimension, peak_col]].head(5).rename(columns={peak_col: "metric_value"})
    compare_chart = pd.DataFrame(comparison_metrics)

    return {
        "headline": f"Why does {focus_value} perform best?",
        "explanation": bullets[:4],
        "metrics": metrics[:3],
        "charts": [
            {
                "title": f"{focus_value} vs Dataset Average",
                "chart_type": "bar",
                "data": dataframe_to_records(compare_chart)
            },
            {
                "title": f"Top {humanize_identifier(focus_dimension)} by Peak {metric_label}",
                "chart_type": "horizontal bar",
                "data": dataframe_to_records(ranking_chart)
            }
        ]
    }

def generate_advanced_profiling(df: pd.DataFrame, table_name: str) -> dict:
    # 1. Identify Data Types
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    date_cols = df.select_dtypes(include=['datetime']).columns.tolist()
    string_cols = df.select_dtypes(include=['object', 'string']).columns.tolist()
    
    for col in string_cols:
        if 'date' in col.lower() or 'time' in col.lower():
            try:
                df[col] = pd.to_datetime(df[col])
                date_cols.append(col)
            except:
                pass
    
    cat_cols = [c for c in string_cols if c not in date_cols]
    for col in numeric_cols:
        if df[col].nunique() < 10 and len(df) > 50:
            if col not in cat_cols:
                cat_cols.append(col)
                
    # 2. Extract Preview Data
    preview_data = df.head(5).where(pd.notnull(df), None).to_dict(orient="records")
    
    # Extract unique values for filtering dropdowns
    unique_values = {}
    for c in cat_cols:
        unique_values[c] = df[c].dropna().unique().tolist()
    
    # 3. Compute KPIs
    kpis = []
    for col in numeric_cols[:4]:
        total = float(df[col].sum())
        avg = float(df[col].mean())
        if total > 1000000:
            val_str = f"{total/1000000:.1f}M"
        elif total > 1000:
            val_str = f"{total/1000:.1f}K"
        else:
            val_str = f"{total:.1f}"
            
        kpis.append({
            "title": f"Total {col[:15].replace('_', ' ').title()}",
            "value": val_str,
            "subtext": f"Avg: {avg:.1f} | Max: {float(df[col].max()):.0f}"
        })
        
    if not kpis:
        kpis.append({
            "title": "Total Rows",
            "value": f"{len(df)}",
            "subtext": "Dataset size"
        })
        
    # 4. Generate Initial Charts
    initial_charts = []
    
    if date_cols and numeric_cols:
        d_col = date_cols[0]
        n_col = numeric_cols[0]
        agg = df.groupby(pd.Grouper(key=d_col, freq='ME')).sum(numeric_only=True).reset_index() if pd.api.types.is_datetime64_any_dtype(df[d_col]) else df.groupby(d_col)[n_col].sum().reset_index()
        agg[d_col] = agg[d_col].astype(str)
        initial_charts.append({
            "title": f"Trend: {n_col.title()} over time",
            "type": "line",
            "data": agg.where(pd.notnull(agg), None).to_dict(orient="records")
        })
        
    if cat_cols and numeric_cols:
        c_col = cat_cols[0]
        n_col = numeric_cols[-1]
        agg = df.groupby(c_col)[n_col].sum().reset_index().sort_values(n_col, ascending=False).head(10)
        initial_charts.append({
            "title": f"{n_col.title()} by {c_col.title()}",
            "type": "bar",
            "data": agg.where(pd.notnull(agg), None).to_dict(orient="records")
        })
        
    if len(cat_cols) > 1 or (cat_cols and not initial_charts):
        c_col = cat_cols[-1]
        counts = df[c_col].value_counts().reset_index().head(6)
        counts.columns = [c_col, 'count']
        initial_charts.append({
            "title": f"Distribution of {c_col.title()}",
            "type": "pie",
            "data": counts.where(pd.notnull(counts), None).to_dict(orient="records")
        })
        
    if len(numeric_cols) >= 2:
        scatter_data = df[[numeric_cols[0], numeric_cols[1]]].dropna().head(100).to_dict(orient="records")
        initial_charts.append({
            "title": f"{numeric_cols[0].title()} vs {numeric_cols[1].title()}",
            "type": "scatter",
            "data": scatter_data
        })
        
    # 5. Generate Automated Insights
    auto_insights = []
    if cat_cols and numeric_cols:
        c = cat_cols[0]
        n = numeric_cols[0]
        if not df.empty:
            top_cat = df.groupby(c)[n].sum().idxmax()
            top_val = df.groupby(c)[n].sum().max()
            auto_insights.append(f"Highest {n.replace('_', ' ')} comes from {top_cat} ({top_val:,.0f}).")
    if len(numeric_cols) > 0 and not df.empty:
        n = numeric_cols[0]
        auto_insights.append(f"Average {n.replace('_', ' ')} is {float(df[n].mean()):,.1f}.")
    auto_insights.append(f"Dataset contains {len(df)} rows and {len(df.columns)} features.")

    columns_info = [{"name": str(col), "type": str(df[col].dtype)} for col in df.columns]

    return {
        "status": "success",
        "message": f"Successfully loaded and profiled {len(df)} rows into table '{table_name}'",
        "table_name": table_name,
        "columns": columns_info,
        "row_count": len(df),
        "preview_data": preview_data,
        "kpis": kpis,
        "initial_charts": initial_charts,
        "insights": auto_insights,
        "cat_cols": cat_cols,
        "num_cols": numeric_cols,
        "unique_values": unique_values,
        "auto_insights": [
            {
                "text": insight,
                "chart": initial_charts[i % len(initial_charts)] if initial_charts else None
            }
            for i, insight in enumerate(auto_insights)
        ]
    }


@app.post("/filter")
def process_filter(req: FilterRequest):
    target_table = req.target_table.strip()
    if not TABLE_NAME_PATTERN.match(target_table):
        raise HTTPException(status_code=400, detail=f"Invalid table name: '{target_table}'")

    try:
        conn = sqlite3.connect(DB_PATH)
        # Verify table exists securely
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (target_table,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail=f"Table '{target_table}' not found in database")
            
        # Safely load the entire table as we want to filter with pandas 
        # (Could also be done via SQL, but using pandas here matches the upload profiling method closely & safely)
        df = pd.read_sql_query(f"SELECT * FROM [{target_table}]", conn)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    # Apply filters
    filtered_df = df.copy()
    for col, val in req.filters.items():
        if col in filtered_df.columns:
            filtered_df = filtered_df[filtered_df[col].astype(str) == str(val)]
    
    # Generating Advanced Profiling on the subset
    profiling_result = generate_advanced_profiling(filtered_df, target_table)
    return sanitize_output(profiling_result)



@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are supported")

    try:
        contents = await file.read()

        # Try to detect encoding and automatically determine delimiter
        df = None
        
        # 1. Try with chardet detection (robust for different encodings)
        try:
            # Using a sample for detection is usually enough and faster
            sample = contents[:50000]
            detected = chardet.detect(sample)
            encoding = detected['encoding'] or 'utf-8'
            print(f"[DEBUG] Detected encoding: {encoding} (confidence: {detected['confidence']})")
            
            # engine='python' with sep=None allows pandas to guess the delimiter (comma, semicolon, tab, etc.)
            df = pd.read_csv(io.BytesIO(contents), encoding=encoding, sep=None, engine='python')
        except Exception as e:
            print(f"[DEBUG] Chardet-based load failed: {e}")
            df = None

        # 2. Fallback to common manual encodings if detection fails
        if df is None:
            for enc in ['utf-8', 'utf-8-sig', 'cp1252', 'latin-1', 'iso-8859-1']:
                try:
                    df = pd.read_csv(io.BytesIO(contents), encoding=enc)
                    print(f"[DEBUG] Success with fallback encoding: {enc}")
                    break
                except Exception:
                    continue

        if df is None:
            raise HTTPException(
                status_code=400, 
                detail="Could not decode or parse the CSV file. Please ensure it's a valid CSV with a supported encoding (UTF-8, Windows-1252, etc.) and uses standard delimiters like comma or semicolon."
            )

        # Fix column names to be SQL friendly
        df.columns = (
            df.columns
            .str.strip()
            .str.lower()
            .str.replace(' ', '_', regex=False)
            .str.replace('[^a-zA-Z0-9_]', '', regex=True)
        )
        df = df.loc[:, df.columns != '']

        table_name = sanitize_table_name(file.filename)
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        
        conn = sqlite3.connect(DB_PATH)
        try:
            df.to_sql(table_name, conn, if_exists='replace', index=False)
        finally:
            conn.close()

        # ==========================================
        # ADVANCED DATA PROFILING
        # ==========================================
        profiling_result = generate_advanced_profiling(df, table_name)
        return sanitize_output(profiling_result)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] CSV upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.post("/query")
def process_query(req: QueryRequest):
    question = req.question.strip()
    target_table = req.target_table.strip()

    # Validate inputs
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    if not TABLE_NAME_PATTERN.match(target_table):
        raise HTTPException(status_code=400, detail=f"Invalid table name: '{target_table}'")

    # ----------------------------------------------------------------
    # Get schema from database
    # ----------------------------------------------------------------
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Verify table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (target_table,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail=f"Table '{target_table}' not found in database")

        # Get schema
        cursor.execute(f"PRAGMA table_info([{target_table}])")
        schema_rows = cursor.fetchall()
        schema_string = f"Table: {target_table}\nColumns:\n"
        for row in schema_rows:
            schema_string += f"- {row['name']} ({row['type']})\n"

    except HTTPException:
        if conn: conn.close()
        raise
    except sqlite3.Error as e:
        if conn: conn.close()
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

    
    # FIX 6: Debug logging print schema sent to LLM
    print(f"[DEBUG] Question: {question}")
    print(f"[DEBUG] Target table: {target_table}")
    print(f"[DEBUG] Schema sent to LLM:\n{schema_string}")

    plan = parse_analysis_plan(question, schema_string)

    try:
        conn = sqlite3.connect(DB_PATH)
        df_raw = pd.read_sql_query(f"SELECT * FROM [{target_table}]", conn)
    except Exception as e:
        print(f"[ERROR] Loading data for analysis: {e}")
        raise HTTPException(status_code=500, detail="Error loading data for analysis")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    sql_bundle = generate_sql(question, schema_string)
    generated_sql = sql_bundle.get('sql', f"SELECT * FROM [{target_table}] LIMIT 10;")
    sql_result_df = pd.DataFrame()

    try:
        conn = sqlite3.connect(DB_PATH)
        sql_result_df = pd.read_sql_query(generated_sql, conn)
    except Exception as e:
        print(f"[WARN] SQL execution failed, falling back to pandas plan: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    pandas_result_df = execute_analysis_plan(df_raw, plan)
    result_df = sql_result_df if not sql_result_df.empty else pandas_result_df
    if result_df.empty and not df_raw.empty:
        result_df = df_raw.head(10)

    dimension, metric = find_dimension_and_metric(result_df, plan)
    top_row = result_df.iloc[0] if not result_df.empty else None
    metric_label = resolve_metric_label(question, metric)
    chart_title = resolve_chart_title(question, plan, dimension, metric)
    narrative = sanitize_generated_text(build_narrative(question, top_row, dimension, metric)) or "InsightAI completed the analysis."
    analysis_steps = build_analysis_steps(plan, question, dimension, metric_label, len(result_df))
    key_finding = build_key_finding(question, plan, top_row, dimension, metric)
    query_metrics = build_query_metrics(question, result_df, top_row, dimension, metric)
    observations = build_observations(question, result_df, top_row, dimension, metric)
    sql_explanation = build_sql_explanation(generated_sql, dimension, metric_label, plan.get('limit', len(result_df)))
    pipeline = build_pipeline(question, len(result_df), chart_title)
    focus_value = str(top_row.get(dimension)) if top_row is not None and dimension and dimension in top_row else None

    response_data = {
        "query": question,
        "analysis_plan": plan,
        "analysis": {
            "query": question,
            "steps": analysis_steps,
            "result": narrative
        },
        "chart_type": plan.get('chart_type') or sql_bundle.get('chart_type', 'bar'),
        "chart_title": chart_title,
        "data": dataframe_to_records(result_df),
        "key_finding": key_finding,
        "highlight": {
            "label": focus_value,
            "metric_label": metric_label,
            "metric_value": format_number(top_row.get(metric)) if top_row is not None and metric else None
        },
        "sql_query": {
            "title": "Generated SQL Query",
            "query": generated_sql,
            "label": "Generated by InsightAI Query Engine",
            "explanation": sql_explanation,
            "execution_note": "Executed against the dataset" if not sql_result_df.empty else "Displayed for transparency; pandas fallback used for the final result"
        },
        "query_metrics": query_metrics,
        "observations": observations,
        "pipeline": pipeline,
        "narrative": narrative,
        "why_context": {
            "available": bool(dimension and focus_value),
            "focus_dimension": dimension,
            "focus_value": focus_value,
            "metric_hint": metric
        }
    }
    return sanitize_output(response_data)


@app.post("/query/why")
def explain_query_result(req: WhyRequest):
    question = req.question.strip()
    target_table = req.target_table.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    if not TABLE_NAME_PATTERN.match(target_table):
        raise HTTPException(status_code=400, detail=f"Invalid table name: '{target_table}'")

    try:
        conn = sqlite3.connect(DB_PATH)
        df_raw = pd.read_sql_query(f"SELECT * FROM [{target_table}]", conn)
    except Exception as e:
        print(f"[ERROR] Loading data for deep-dive: {e}")
        raise HTTPException(status_code=500, detail="Error loading data for deeper analysis")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    why_analysis = build_why_analysis(
        df_raw=df_raw,
        focus_dimension=req.focus_dimension,
        focus_value=req.focus_value,
        metric_hint=req.metric_hint,
        question=question
    )

    if not why_analysis:
        raise HTTPException(status_code=400, detail="A deeper explanation is not available for this result.")

    return sanitize_output(why_analysis)


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "api_key_set": bool(os.environ.get("GEMINI_API_KEY"))}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
