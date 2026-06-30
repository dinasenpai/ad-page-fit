"""FastAPI application: serves the frontend and exposes the analysis API."""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from analyzer import analyze_mismatch
from page_fetcher import PageFetchError, fetch_page_content
from schemas import (
    AdCluster,
    AnalyzeRequest,
    AnalyzeResponse,
    DimensionResult,
)

load_dotenv()  # reads backend/.env

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

app = FastAPI(title="ad-page-fit")

# Wide open for local dev. Tighten this before deploying anywhere public.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    non_empty_ads = [
        ad for ad in request.ads if ad.text.strip() or ad.image_base64
    ]
    if not non_empty_ads:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one ad with text and/or a screenshot.",
        )

    try:
        page_content = await fetch_page_content(str(request.landing_page_url))
    except PageFetchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        result = await analyze_mismatch(non_empty_ads, page_content)
    except RuntimeError as exc:
        # e.g. missing API key
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ValueError as exc:
        # model returned non-JSON
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Analysis request failed: {exc}"
        ) from exc

    try:
        dimensions = [DimensionResult(**d) for d in result.get("dimensions", [])]
        clusters = [
            AdCluster(
                angle=c["angle"],
                ad_indices=c.get("ad_indices", []),
                tailored_sections=c.get("tailored_sections", []),
            )
            for c in result.get("clusters", [])
        ]
    except (KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Model response was missing expected fields: {exc}",
        ) from exc

    return AnalyzeResponse(
        overall_score=result.get("overall_score", 0),
        overall_verdict=result.get("overall_verdict", ""),
        landing_page_url=page_content["url"],
        landing_page_title=page_content.get("title"),
        dimensions=dimensions,
        clusters=clusters,
    )


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "api_key_configured": bool(os.environ.get("GEMINI_API_KEY")),
    }


# --- Frontend serving (vanilla HTML/CSS/JS, no build step) ---

app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")
