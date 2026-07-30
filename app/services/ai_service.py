"""Analyzes contact form comments using the OpenAI API.

If OpenAI is unreachable, misconfigured, or returns something unexpected,
analyze() always falls back to a safe default instead of raising — the
contact submission must never fail because of the AI provider.
"""

import json

from openai import APIError, OpenAI
from openai.types.chat import ChatCompletion

from app.logger import get_logger
from app.schemas.contact import AIAnalysis, Category, Sentiment

logger = get_logger(__name__)

FALLBACK_ANALYSIS = AIAnalysis(
    sentiment=Sentiment.UNKNOWN,
    category=Category.OTHER,
    summary="AI unavailable",
)

SYSTEM_PROMPT = (
    "You analyze contact form messages sent to a developer's portfolio site. "
    "Respond with ONLY a JSON object with exactly these keys: "
    '"sentiment" (one of: positive, neutral, negative), '
    '"category" (one of: question, job_offer, collaboration, feedback, spam, other), '
    '"summary" (a single short sentence). No extra text.'
)


class AIService:
    """Wraps the OpenAI client and guarantees a usable result or a fallback."""

    def __init__(self, api_key: str | None, model: str, timeout_seconds: float) -> None:
        self._model = model
        self._client = OpenAI(api_key=api_key, timeout=timeout_seconds) if api_key else None

    def analyze(self, comment: str) -> AIAnalysis:
        """Analyze a comment's sentiment, category, and summary.

        Returns FALLBACK_ANALYSIS on any failure — this method never raises.
        """
        if self._client is None:
            logger.warning("AI analysis skipped: no OPENAI_API_KEY configured.")
            return FALLBACK_ANALYSIS

        logger.info("Sending comment to OpenAI for analysis.")
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": comment},
                ],
                response_format={"type": "json_object"},
            )
            return self._parse_response(response)
        except APIError as exc:
            logger.error("OpenAI request failed: %s", exc)
            return FALLBACK_ANALYSIS
        except Exception as exc:  # noqa: BLE001 - AI calls must never crash the API
            logger.error("Unexpected error during AI analysis: %s", exc)
            return FALLBACK_ANALYSIS

    def _parse_response(self, response: ChatCompletion) -> AIAnalysis:
        try:
            raw_content = response.choices[0].message.content
            parsed = json.loads(raw_content)
            return AIAnalysis(
                sentiment=Sentiment(parsed["sentiment"]),
                category=Category(parsed["category"]),
                summary=str(parsed["summary"])[:300],
            )
        except (KeyError, ValueError, json.JSONDecodeError, IndexError) as exc:
            logger.error("Could not parse OpenAI response, falling back: %s", exc)
            return FALLBACK_ANALYSIS
