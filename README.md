# ad-page-fit

Paste ad copy (and optionally screenshots) plus a landing page URL, and get a
structured gap report across six dimensions: persona, offer, product framing,
proof, objections, and above-the-fold continuity. Multiple ads are also
clustered by marketing angle, with suggested tailored landing page sections
per cluster.

## Stack

- **Backend:** FastAPI (Python), calls the Google Gemini API server-side so
  your API key never touches the browser. Fetches the landing page HTML and
  extracts readable text before sending it to the model.
- **Frontend:** vanilla HTML / CSS / JS, no build step, no framework.

## Project layout

```
ad-page-fit/
├── backend/
│   ├── main.py            FastAPI app, routes, static file serving
│   ├── analyzer.py        Gemini API call + prompt construction
│   ├── page_fetcher.py    Landing page fetch + text extraction
│   ├── schemas.py         Pydantic request/response models
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   └── static/
│       ├── css/styles.css
│       └── js/app.js
├── .env.example
└── README.md
```

## Setup

1. **Create a virtual environment and install dependencies**

   ```bash
   cd ad-page-fit/backend
   python3 -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Get a Gemini API key**

   Go to https://aistudio.google.com/apikey and create a key. Gemini has a
   free tier (rate-limited), so this works without billing for light use.

   Never paste a real key into a chat tool or commit it to source control --
   treat any key you've shared elsewhere as compromised and regenerate it.

3. **Set your key**

   Copy `.env.example` to `.env` in the `backend/` folder and fill it in:

   ```bash
   cp ../.env.example .env
   ```

   ```
   GEMINI_API_KEY=your-key-here
   ```

4. **Run the server**

   ```bash
   uvicorn main:app --reload --port 8000
   ```

5. **Open the app**

   Visit http://localhost:8000 -- the FastAPI app serves the frontend
   directly, so there's nothing else to start.

## How it works

1. The browser sends ad copy (text, and optionally base64 image data) plus a
   landing page URL to `POST /api/analyze`.
2. The backend fetches the landing page (`page_fetcher.py`), strips it down
   to readable text (title, headings, hero copy, visible body text, CTAs) so
   the prompt stays small and relevant.
3. The backend builds a single prompt combining the ad(s) and the extracted
   page content, and calls Gemini (`analyzer.py`) requesting strict JSON back
   covering dimension scores, findings, recommendations, and ad clustering by
   angle.
4. The JSON is validated against a Pydantic schema and returned to the
   frontend, which renders the gap report and cluster view.

## Notes for submission / extending

- No database -- entirely stateless, request/response.
- CORS is wide open for local dev in `main.py`; tighten `allow_origins`
  before deploying anywhere public.
- Swap `gemini-2.0-flash` for a different model string in `analyzer.py`
  (via the `GEMINI_MODEL` env var) if you want a different Gemini model.
- Ad screenshots are sent to Gemini as inline bytes alongside the ad text,
  so visual-only ads (no pasted copy) still get analyzed.
- If the landing page fetch fails (JS-rendered SPA, bot blocking, etc.), the
  API returns a clear error rather than silently analyzing nothing -- check
  `page_fetcher.py` to swap in a headless-browser fetch (e.g. Playwright) if
  you need to handle heavy client-side rendering.
