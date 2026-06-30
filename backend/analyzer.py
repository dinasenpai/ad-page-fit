"""Builds the analysis prompt and calls the Gemini API."""

import json
import os
import re

from google import genai
from google.genai import types

from schemas import AdInput

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

SYSTEM_PROMPT = """You are an expert conversion rate optimization (CRO) analyst. \
You specialize in diagnosing "message mismatch" -- the gap between what an ad \
promises and what a landing page actually delivers, which kills conversion \
rates and inflates paid acquisition costs.

You will be given one or more ads (text and/or screenshots) and the extracted \
content of a landing page. Analyze the mismatch across exactly six dimensions:

1. Persona -- does the ad's implied audience (who it speaks to, their situation, \
their voice) match who the landing page is written for?
2. Offer -- does the specific offer, price, discount, or incentive promised in \
the ad actually appear on the page, ideally above the fold?
3. Product framing -- does the page position the product the same way the ad \
does (e.g. category, primary benefit, use case)?
4. Proof -- does the page substantiate claims made in the ad (testimonials, \
data, certifications, case studies, guarantees)?
5. Objections -- does the page address objections that the ad's specific angle \
would naturally raise in a skeptical reader's mind?
6. Above-the-fold continuity -- does the page's headline and hero section \
continue the exact scent/message of the ad, so a clicker immediately \
recognizes they're in the right place?

If multiple ads are provided, also cluster them by marketing angle (e.g. \
"pain/fear angle", "social proof angle", "direct benefit angle", "urgency/scarcity \
angle", "curiosity angle") and suggest specific, concrete landing page sections \
that should be built or swapped in for each angle/cluster.

Respond with ONLY valid JSON matching this exact shape, no markdown fences, no \
prose before or after:

{
  "overall_score": <int 0-100, higher = better continuity>,
  "overall_verdict": "<one sentence, direct, specific to this ad/page pair>",
  "dimensions": [
    {
      "name": "Persona",
      "score": <int 0-100>,
      "status": "pass" | "warn" | "fail",
      "finding": "<1-2 sentences: what the ad implies vs what the page actually does>",
      "recommendation": "<1 sentence: a specific, actionable fix>"
    }
  ],
  "clusters": [
    {
      "angle": "<short angle name>",
      "ad_indices": [<0-based indices of ads in this cluster>],
      "tailored_sections": ["<specific section to add/change>", "..."]
    }
  ]
}

The dimensions array must have exactly 6 entries, one per dimension listed above, \
in that same order. The clusters array should be an empty list if fewer than 2 \
ads were provided.

Be specific and concrete -- reference actual phrases from the ad and actual \
headings/copy from the page wherever possible. Avoid generic CRO platitudes."""


def _strip_data_url_prefix(b64: str) -> str:
    """Strip a data: URL prefix if present, returning raw base64."""
    match = re.match(r"^data:[^;]+;base64,(.+)$", b64)
    return match.group(1) if match else b64


def _build_user_parts(ads: list[AdInput], page_content: dict) -> list:
    """Builds the multimodal content parts for the Gemini request."""
    import base64

    parts = []

    ad_summary_lines = []
    for i, ad in enumerate(ads):
        label = f"Ad {i + 1}"
        if ad.text.strip():
            ad_summary_lines.append(f"{label} copy:\n{ad.text.strip()}")
        else:
            ad_summary_lines.append(f"{label} copy: [none provided, screenshot only]")

    page_section = f"""LANDING PAGE CONTENT
URL: {page_content['url']}
Title: {page_content.get('title') or '(none)'}
Meta description: {page_content.get('meta_description') or '(none)'}

Headings (in document order, H1/H2/H3):
{chr(10).join(page_content['headings']) or '(no headings found)'}

Visible CTAs / buttons found on page:
{', '.join(page_content['ctas']) or '(none found)'}

Body text (extracted, truncated if long):
{page_content['body_text']}
"""

    intro_text = f"""ADS PROVIDED ({len(ads)} total)

{chr(10).join(ad_summary_lines)}

{page_section}

Analyze the mismatch as instructed in your system prompt. If screenshots are \
attached below, they correspond in order to the ads listed above that have a \
screenshot."""

    parts.append(types.Part.from_text(text=intro_text))

    for i, ad in enumerate(ads):
        if ad.image_base64 and ad.image_media_type:
            raw_b64 = _strip_data_url_prefix(ad.image_base64)
            image_bytes = base64.b64decode(raw_b64)
            parts.append(types.Part.from_text(text=f"[Screenshot for Ad {i + 1}]"))
            parts.append(
                types.Part.from_bytes(data=image_bytes, mime_type=ad.image_media_type)
            )

    return parts


def _extract_json(raw_text: str) -> dict:
    """Strips markdown fences if present and parses JSON, raising a clear error."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(json)?", "", cleaned.strip())
    cleaned = re.sub(r"```$", "", cleaned.strip())
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Model did not return valid JSON. Raw response started with: "
            f"{raw_text[:200]!r}"
        ) from exc


async def analyze_mismatch(ads: list[AdInput], page_content: dict) -> dict:
    """Calls Gemini with the ad(s) + page content and returns parsed JSON."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Copy .env.example to backend/.env "
            "and add your key."
        )

    client = genai.Client(api_key=api_key)

    user_parts = _build_user_parts(ads, page_content)

    response = await client.aio.models.generate_content(
        model=MODEL,
        contents=[types.Content(role="user", parts=user_parts)],
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=3000,
            response_mime_type="application/json",
        ),
    )

    raw_text = response.text or ""
    return _extract_json(raw_text)
