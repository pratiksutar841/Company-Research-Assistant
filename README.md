# AI Company Research Assistant

🚀 **Live Web Application:** [https://company-research-assistant-azure.vercel.app](https://company-research-assistant-azure.vercel.app)
⚙️ **Backend API Service:** [https://company-research-assistant-0m4y.onrender.com](https://company-research-assistant-0m4y.onrender.com)

![Dashboard Output](./Out-Put.png)

A production-quality, high-profile automated research application. Users enter a company name or website URL, and the platform discovers and recursively crawls corporate pages, scrapes Serper.dev knowledge entries, reads current news indices, parses competitors, streams an AI-synthesized intelligence report via OpenRouter, exports a ReportLab PDF, and uploads reports directly to Discord.

## Project Structure

```
├── backend/                  # FastAPI Application
│   ├── app/
│   │   ├── crawler/          # Concurrent robots.txt-aware crawler
│   │   ├── integrations/     # Serper, OpenRouter, and Discord clients
│   │   ├── logging/          # Logger formatters
│   │   ├── pdf/              # ReportLab flowable PDF generator
│   │   ├── prompts/          # OpenRouter system & user prompts
│   │   ├── routers/          # API endpoints (research, settings)
│   │   ├── schemas/          # Pydantic serialization models
│   │   └── services/         # Orchestrator (ResearchManager)
│   ├── main.py               # Application entry point
│   ├── requirements.txt      # Python dependencies
│   └── settings.json         # Dynamic settings overrides storage
│
├── frontend/                 # Next.js React Dashboard (Tailwind CSS v4)
│   ├── src/
│   │   ├── app/              # App Router Pages
│   │   ├── components/       # StatusTracker, ReportRenderer
│   │   └── ...
```

---

## Getting Started

### 1. Backend Setup

Prerequisites: Python 3.8+

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Linux/macOS:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the `.env` template and populate your keys:
   ```bash
   # From root workspace
   cp .env.example .env
   ```
   *Edit `.env` to include your `SERPER_API_KEY` and `OPENROUTER_API_KEY`.*
5. Run the FastAPI development server:
   ```bash
   python main.py
   # or
   uvicorn main:app --reload --port 8000
   ```
   *The Swagger interactive docs will be available at [http://localhost:8000/docs](http://localhost:8000/docs).*

### 2. Frontend Setup

Prerequisites: Node.js 18+

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install package node modules:
   ```bash
   npm install
   ```
3. Run the development bundler server:
   ```bash
   npm run dev
   ```
4. Open your browser and navigate to [http://localhost:3000](http://localhost:3000) to access the dashboard.

---

## Production Deployment

### Backend (Render / Heroku)
- Deploy your backend code from the `backend/` folder.
- Add env variables in your host panel:
  - `SERPER_API_KEY`
  - `OPENROUTER_API_KEY`
  - `HOST=0.0.0.0`
  - `PORT=10000` (Render will automatically detect this or bind custom ports)

### Frontend (Vercel)
- Set up a Vercel project referencing the `frontend/` directory.
- Configure Environment Variables:
  - `NEXT_PUBLIC_API_URL`: Your backend URL (e.g. `https://my-backend-app.onrender.com`).

---

## Key Features & Architectural Patterns

### 1. Intelligent Concurrent Crawler
- Uses `asyncio.Semaphore` to crawl up to 3 URLs concurrently without hammering server limits.
- Checks `robots.txt` per-domain and caches results dynamically.
- Filters out duplicate URLs, fragments, and blacklisted pages (like logins, cart paths, privacy policies).
- Strips navigation boilers, footers, script files, and sheets using BeautifulSoup text parsers.

### 2. Double-Pass PDF Generation
- Employs a custom `NumberedCanvas` flow to draw professional corporate-colored headers, running borders, and dynamic footer counts ("Page X of Y").
- Safely sanitizes incoming Markdown characters into ReportLab XML-compliant markup.

### 3. Server-Sent Events (SSE) Stream
- Streams pipeline operations and AI text generation chunk-by-chunk in real time.
- Uses client-side buffer assemblies to guard against split-chunk JSON errors.

### 4. Discord Bot Reporting Hooks
- Uploads complete PDF attachments directly to target channels using raw Discord API POST streams (no bloated `discord.py` dependencies needed).
