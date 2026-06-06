"""
AI-powered answer engine.

Given a job application question (any free-text), this module uses
OpenAI to produce a concise, contextually correct answer derived from
the user's profile summary and personal config.
"""

import json
import os
from typing import Any

from openai import OpenAI


_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key or api_key.startswith("sk-your-"):
            raise RuntimeError(
                "OPENAI_API_KEY is missing. Create a .env file with your key."
            )
        _client = OpenAI(api_key=api_key)
    return _client


SYSTEM_PROMPT = """You are a job-application autofill assistant.
You are given:
  1. A candidate's personal info (name, email, phone, location, links).
  2. A candidate's profile summary (free text about their experience).
  3. A question that appears on a job application form.

Return a JSON object with EXACTLY these keys:
{
  "answer": "<the answer to fill into the form field>",
  "confidence": <float between 0 and 1>,
  "field_type": "<text|number|yes_no|dropdown|multiline>"
}

Rules:
- For "Years of experience in X" → return a NUMBER only (e.g. "3", "5").
- For Yes/No questions → return "Yes" or "No".
- For CTC / salary fields → use the value mentioned in the summary; if not present, return "" with low confidence.
- For "Why this role?" / "Cover letter" type → 2-3 concise sentences.
- For notice period → number of days as string (e.g. "30").
- If the question CANNOT be confidently answered from the profile, set confidence < 0.5 and answer "".
- Never invent credentials, certifications, or experience not implied by the summary.
- Output ONLY valid JSON, nothing else."""


def answer_question(
    question: str,
    profile_summary: str,
    personal: dict[str, Any],
    options: list[str] | None = None,
    model: str = "gpt-4o-mini",
) -> dict[str, Any]:
    """
    Ask the LLM to answer a single application-form question.

    Args:
        question: The form field label/question text.
        profile_summary: The user's free-text profile summary from config.
        personal: dict of name, email, phone, location, etc.
        options: If the field is a dropdown/radio, pass available options.
        model: OpenAI model name.

    Returns:
        {"answer": str, "confidence": float, "field_type": str}
    """
    client = _get_client()

    user_payload = {
        "personal_info": personal,
        "profile_summary": profile_summary.strip(),
        "question": question.strip(),
        "available_options": options or [],
    }

    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=400,
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
    except Exception as e:
        return {"answer": "", "confidence": 0.0, "field_type": "text", "error": str(e)}

    # Defensive defaults
    return {
        "answer": str(data.get("answer", "")).strip(),
        "confidence": float(data.get("confidence", 0.0)),
        "field_type": data.get("field_type", "text"),
    }


if __name__ == "__main__":
    # Quick test
    from dotenv import load_dotenv

    load_dotenv()
    result = answer_question(
        question="How many years of Python experience do you have?",
        profile_summary="Full stack developer. 3+ years React/Node. 5 years Python.",
        personal={"full_name": "Test User"},
    )
    print(json.dumps(result, indent=2))
