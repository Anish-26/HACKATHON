import os
from google import genai
import json
from dotenv import load_dotenv

load_dotenv(override=True)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


def generate_insights(question: str, data: list) -> list:
    """
    Generate AI-powered insights from query results.
    FIX 5: Always returns a safe list of strings — never crashes.
    """
    if not GEMINI_API_KEY:
        return [
            "API key is not configured.",
            "Please set GEMINI_API_KEY in your .env file to enable AI insights.",
            "You can still view the raw data and SQL query above."
        ]

    # Guard against oversized payloads — truncate to prevent token overflow
    max_rows = 50
    truncated = False
    display_data = data
    if len(data) > max_rows:
        display_data = data[:max_rows]
        truncated = True

    prompt = f"""You are an AI Business Analyst. The user asked: "{question}"

Here is the query result data (JSON):
{json.dumps(display_data, indent=2, default=str)}
{"(Note: Showing first " + str(max_rows) + " of " + str(len(data)) + " total rows)" if truncated else ""}

Generate exactly 3 concise insights based ONLY on the data above.
Rules:
- Directly answer the user's question.
- Reference specific numbers from the data.
- Keep each insight to exactly 2 short sentences.
- No bullet points or markers (just plain text).
- No introductions or extra formatting.
- If data is limited, acknowledge it briefly."""

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )

        # FIX 5: Guard against blocked/empty responses
        if not response.candidates:
            print("[WARN] Insight response was blocked/empty (no parts)")
            return [
                "The AI response was filtered for safety.",
                "Your query returned data successfully — see the chart above.",
                "Try rephrasing your question for more specific insights."
            ]

        # FIX 5: Guard against None response.text
        raw_text = response.text
        if raw_text is None:
            print("[WARN] response.text is None in insight_engine")
            return [
                "AI returned an empty response.",
                "Your query returned data successfully — see the chart above.",
                "Try asking a different question."
            ]

        text = raw_text.strip()
        if not text:
            return [
                "AI returned a blank response.",
                "Your query returned data — see the chart above.",
                "Try a more specific question."
            ]

        # Parse bullet points — handle multiple bullet/number styles
        lines = []
        for line in text.split('\n'):
            cleaned = line.strip()
            if not cleaned:
                continue
            # Strip common bullet markers
            cleaned = cleaned.lstrip("•*-▪▸►◦● ")
            # Strip numbering like "1.", "2)", "3:" etc.
            if len(cleaned) > 2 and cleaned[0].isdigit() and cleaned[1] in '.):':
                cleaned = cleaned[2:].strip()
            if cleaned:
                lines.append(cleaned)

        if not lines:
            return [
                "AI could not extract insights from the response.",
                "Your query returned data — see the chart above.",
                "Try asking a more specific question."
            ]

        return lines[:3]

    except Exception as e:
        error_msg = str(e).lower()
        print(f"[ERROR] Insight generation failed: {e}")

        if "quota" in error_msg or "429" in error_msg:
            return [
                "API rate limit reached. Please wait and try again.",
                "Your data was queried successfully — check the chart above.",
                "Consider upgrading your API plan for higher limits."
            ]
        elif "403" in error_msg or "permission" in error_msg or "invalid" in error_msg:
            return [
                "API key appears to be invalid or expired.",
                "Please check your GEMINI_API_KEY in the .env file.",
                "Your data query still executed — see the chart above."
            ]
        else:
            return [
                "An unexpected error occurred while generating insights.",
                "Your data was queried successfully — see the chart above.",
                "Try refreshing or rephrasing your question."
            ]
