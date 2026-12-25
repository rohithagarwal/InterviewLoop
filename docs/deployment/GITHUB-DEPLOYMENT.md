# GitHub Deployment

1. Verify `.gitignore` excludes `.env`, `*.db`, `database/recordings/`, `.venv/`, `node_modules/`, `frontend/dist/`.
2. Stage and commit all source files:
   ```powershell
   cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop
   git add .
   git commit -m "Prepare InterviewLoop for GitHub, Render, Cloudflare Pages, and Neon"
   ```
3. Create and push the repository via GitHub CLI:
   ```powershell
   gh repo create <repo-name> --private --source=. --remote=origin --push
   ```
4. Verify no secrets were committed: `git ls-files | Select-String "\.env$|\.db$"`.
