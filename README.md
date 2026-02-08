# Your Content Engine

Turn YouTube podcasts, videos, articles, and raw notes into ready-to-publish social media posts in minutes.

## How It Works

A 4-agent AI pipeline processes your content sources:

1. **Extractor** - Pulls key insights, data points, and quotes from your source material
2. **Researcher** - Picks the strongest angle (surprising truth, practical framework, or personal take)
3. **Writer** - Drafts a polished post in your voice using your style profile and writing examples
4. **Judge** - Scores the draft on 7 criteria and sends it back for revision if needed

The result: a publication-ready draft scored for quality before you ever see it. Just review, edit if you like, and post.

## Features

- **Voice DNA** - Add 2-5 of your best posts and the system learns your personal writing style
- **Style Profile** - Configure tone, length, sentence structure, CTA style, and banned words
- **Pipeline Streaming** - Watch each agent work in real-time via Server-Sent Events
- **Content Library** - Browse, edit, approve, and copy drafts with full score breakdowns
- **Trends Dashboard** - Track approval rates, edit rates, score distributions, and pipeline performance
- **Judge Override** - Force-approve or request re-evaluation on any draft
- **Email Notifications** - Get notified when a batch of drafts is ready for review

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 (App Router), shadcn/ui, Tailwind CSS |
| Backend | FastAPI (Python 3.12), SQLAlchemy async |
| AI | Anthropic Claude (Sonnet 4.5 for Writer, Haiku 4.5 for other agents) |
| Database | SQLite + aiosqlite |
| Real-time | Server-Sent Events (SSE) |
| Content Extraction | youtube-transcript-api, trafilatura, newspaper3k |

## Getting Started

### Prerequisites

- Python 3.9+
- Node.js 18+
- Anthropic API key

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000

### Environment Variables

**Backend** (`backend/.env`):
```
ANTHROPIC_API_KEY=sk-ant-...
DATABASE_URL=sqlite+aiosqlite:///./data/contentengine.db
ALLOWED_ORIGINS=http://localhost:3000
APP_URL=http://localhost:3000
```

**Frontend** (`frontend/.env.local`):
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Project Structure

```
ContentEngineMultiAgentSystem/
  backend/
    app/
      agents/          # 4 AI agents + prompts
      models/          # SQLAlchemy ORM models
      routers/         # API endpoints
      schemas/         # Pydantic request/response schemas
      pipeline/        # Orchestrator + SSE events
      services/        # Content extraction, email
  frontend/
    src/
      app/             # Next.js pages (create, library, dashboard, settings)
      components/      # UI components (shadcn/ui + custom)
      lib/             # API client, types, utilities
```

## Deployment

- **Frontend**: Deploy to Vercel (set root directory to `frontend`)
- **Backend**: Deploy to Railway (set root directory to `backend`, uses included Dockerfile)

Set `NEXT_PUBLIC_API_URL` on Vercel to point to your Railway backend URL.
Set `ALLOWED_ORIGINS` on Railway to your Vercel frontend URL.

## API Documentation

Once the backend is running, visit http://localhost:8000/docs for the interactive Swagger UI.
