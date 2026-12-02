# Publishing RepoForge AI to GitHub

Push the unified repository (`RepoForge-AI-Frontend`, `RepoForge-AI-Backend`, and `AI-Integration`) from the project root:

```bash
git status
git add .
git commit -m "Fix integration, upgrade UI, and prepare hackathon submission"
git push -u origin main
```

Do not commit real `.env` files, API keys, or local `.venv` / `node_modules` directories. Template `.env.example` and `.env.development` files contain only safe local defaults.
