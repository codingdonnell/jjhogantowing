# JJ Hogan Towing

Website and backend for JJ Hogan Towing Inc, 2205 N Main St, Danville, VA. Dispatch: (434) 791-2828.

- `site/` static website (Home, Careers, Owner Portal) with a "Talk to Dispatch" Vapi voice button.
- `backend/` Flask API: online tow requests, job applications, optional Vapi webhook, owner call list.
- `render.yaml` deploys both on Render (static site + Python web service).

Secrets (OWNER_PASSWORD, NOTIFY_URL, VAPI_PRIVATE_KEY) are set in Render's dashboard, never in this repo.
