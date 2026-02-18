"""Claude API integration for roadmap generation."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv

# Load .env from project root if it exists
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from .prompts import build_prompt
from .schemas import AssessmentResult, Roadmap


def parse_roadmap_response(text: str) -> Roadmap:
    """Parse Claude JSON response into Roadmap model with fallback handling."""
    # Strip markdown code fences if present
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    data = json.loads(cleaned)
    return Roadmap(**data)


def generate_roadmap(result: AssessmentResult) -> Roadmap:
    """Call Claude API with assessment results, return structured roadmap."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY environment variable is required")

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt, user_prompt = build_prompt(result)

    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=8192,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    text = response.content[0].text
    return parse_roadmap_response(text)
