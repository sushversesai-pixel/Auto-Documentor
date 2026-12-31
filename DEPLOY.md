# Deploy Auto Documenter

## Local / VPS with Docker

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) or Docker Engine (Linux).
2. Copy `backend/.env.example` → `backend/.env` and set at least `GOOGLE_API_KEY` (and GitHub OAuth vars if you use **Connect GitHub**).
3. From the repo root:

   ```bash
   docker compose up --build -d
   ```

4. Open **http://localhost:3000** (dashboard: **/dashboard**). API: **http://localhost:8000/docs**.

Data is stored in Docker volumes: SQLite under `backend_data`, clones under `backend_storage`, generated sites under `backend_generated_docs`.

### Stop / remove

```bash
docker compose down
```

Remove volumes as well (wipes DB and generated docs):

```bash
docker compose down -v
```

## Cloud deploy (outline)

- **Backend:** Run the `backend` image on a host that has **Git** in the image (already in the Dockerfile). Set the same env vars as `backend/.env`. Expose port **8000** (or put behind a reverse proxy with HTTPS).
- **Frontend:** Build the `frontend` image with a build arg matching your public API URL, e.g.  
  `NEXT_PUBLIC_API_URL=https://api.yourdomain.com`  
  Browsers must be able to reach that URL (CORS is open today; tighten for production).

Services such as Railway, Render, Fly.io, or a small VPS can run these two containers; use managed secrets for API keys.
