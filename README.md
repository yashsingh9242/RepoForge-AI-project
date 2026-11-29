# RepoForge AI — Frontend

React 18 + Vite dashboard for RepoForge AI. Existing UI source is preserved.

## Requirements
- Node.js 18+ (recommended)
- npm

## Run locally
```bash
npm install
npm run dev
```
Open http://localhost:5173. The API base URL is configured through `VITE_API_BASE_URL`; use `.env.example` as a template.

## Build
```bash
npm run build
```

## Backend connection
The frontend expects the FastAPI service to be available at `http://localhost:8000` by default.
See `BACKEND_INTEGRATION.md` for the existing API integration notes.
