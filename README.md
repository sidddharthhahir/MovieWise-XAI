# MovieWise XAI

[![checks](https://github.com/sidddharthhahir/MovieWise-XAI/actions/workflows/checks.yml/badge.svg)](https://github.com/sidddharthhahir/MovieWise-XAI/actions/workflows/checks.yml)

A Django application for movie discovery, personalized recommendations, and explainable recommendation output.

## Project Overview

MovieWise XAI combines TMDB ingestion, recommendation ranking, and explanation endpoints in a single web app. Users can sign up, rate movies, complete onboarding, and request both score-based and natural-language recommendation explanations.

## Key Features

- Personalized recommendations with a LightFM-first pipeline and a content-based fallback
- Explainability endpoints with SHAP-like and LIME-like feature signals
- RAG-style context retrieval over local movie metadata
- TMDB-backed discovery and trending endpoints
- User authentication, onboarding flow, and rating capture

## Tech Stack

- **Backend:** Python 3.10, Django, Django REST Framework
- **ML/AI:** LightFM (optional), scikit-learn, local LLM via Ollama
- **Frontend:** HTML, CSS, Vanilla JavaScript
- **Data/API:** TMDB API
- **Database:** SQLite (default development setup)

## Setup & Run

1. Clone and enter the repository:
   ```bash
   git clone <repository_url> MovieWise-XAI
   cd MovieWise-XAI
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv_310
   source .venv_310/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. Configure environment variables in `.env` (see `.env.example`).
5. Apply migrations and run the app:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

## Usage

- Open `http://localhost:8000`
- Sign up or log in
- Complete onboarding by rating movies
- Explore recommendations, trending content, and explanations

## Optional Data + Model Commands

```bash
python manage.py tmdb_ingest --pages=3
python manage.py train_lightfm --epochs=8
```

LightFM training is optional. If LightFM is unavailable, the app falls back to a content/popularity-based recommender.

## Project Structure

```text
MovieWise-XAI/
├── accounts/      # Authentication and account flows
├── core/          # Core models and shared services
├── project/       # Django settings and URL configuration
├── rag/           # Retrieval and explanation logic
├── recs/          # Recommendation and rating APIs
├── static/        # Frontend assets
├── templates/     # HTML templates
├── ui/            # UI views and routes
└── manage.py
```

## Development Notes

- `python manage.py test` runs 18 tests: the content-based recommender (similar films rank first, rated films never come back, a viral but barely related title can't win on popularity alone), the explanation scores, the recommendations endpoint and the demo's recorded explanations. They use an in-memory catalogue and never call TMDB, LightFM or Ollama. CI runs them on every push.
- Use `python manage.py check` after configuration changes to validate Django settings.

## Public portfolio demo (Render, free)

`MOVIEWISE_DEMO=1` signs every visitor in to one shared demo account and serves
the Llama 3.2 explanations that were recorded on a machine running Ollama, so the
hosted demo needs no LLM. Nothing changes locally unless the variable is set.

1. On your machine, with your catalog ingested and Ollama running `llama3.2`:
   `python manage.py build_demo --likes "Movie A,Movie B,Movie C"`
   This writes `demo/fixture.json` (catalog + demo profile) and
   `demo/explanations.json` (real Llama 3.2 output). Commit the `demo/` folder.
2. On Render: New → Blueprint → this repo. `render.yaml` sets everything up;
   enter your free `TMDB_API_KEY` when asked.

Explanations for movies outside the recorded set fall back to the RAG + XAI
explanation, which is labeled as such in the API response (`type`).

## License

The code is under the [MIT License](LICENSE). Movie titles, overviews and posters come from TMDB and stay under TMDB's own terms; that includes the recorded demo data in `demo/`.

This product uses the TMDB API but is not endorsed or certified by TMDB.
