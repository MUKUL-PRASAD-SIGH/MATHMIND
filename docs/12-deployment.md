# Deployment

MathMind needs **no API keys, accounts or paid services**. Everything runs on one machine: the web app (nginx), the
backend (FastAPI + SymPy + SQLite) and, optionally, the local LLM (Ollama). Pick one of the setups below.

| Setup | Who it is for | AI explanations | Handwriting OCR |
|---|---|---|---|
| [A. Docker on your laptop](#a-docker-on-your-laptop-recommended) | demo, judges, quick test | optional (`--profile ai`) | optional (`WITH_ML=true`) |
| [B. Same, reachable from a tablet on your Wi-Fi](#b-reach-it-from-a-tablet-or-phone-on-the-same-wi-fi) | real pen input (T7.4) | optional | optional |
| [C. A Linux server with HTTPS](#c-a-linux-server-with-https) | public demo link | optional, needs ≥ 8 GB RAM | optional |
| [D. Without Docker](../README.md#run-locally-without-docker) | development | optional | optional |

## Requirements

- Docker Desktop (Windows/macOS) or Docker Engine + compose plugin (Linux).
- Without AI: 2 GB RAM, ~1.5 GB disk. With AI (`qwen2.5:3b` on CPU): 8 GB RAM (16 GB comfortable), +3 GB disk.
  With OCR (`WITH_ML=true`): +4 GB disk for CPU torch and pix2tex.
- Free ports on the host: `WEB_HOST_PORT` (default 8080) and `BACKEND_HOST_PORT` (default 8000).

## A. Docker on your laptop (recommended)

```bash
git clone https://github.com/MUKUL-PRASAD-SIGH/MATHMIND.git && cd MATHMIND
cp .env.example .env              # change WEB_HOST_PORT / BACKEND_HOST_PORT if 8080 / 8000 are taken

# 1. App only: notebook + SymPy step checking, "AI explanation unavailable" banner
docker compose up -d --build

# 2. Or with the local LLM
docker compose --profile ai up -d --build
docker compose exec ollama ollama pull qwen2.5:3b       # once, ~2 GB
docker compose exec ollama ollama run qwen2.5:3b "hi"   # warm it before a demo (first load 1-2 min on CPU)
```

Open `http://localhost:8080`. Check it is healthy:

```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok", ..., "ollama":"up", "ollama_model":"qwen2.5:3b", "pix2tex":"not_installed"}
```

`"ollama":"down"` is fine without the `ai` profile; reviews then come back with SymPy verdicts only.

**Handwriting OCR:** set `WITH_ML=true` in `.env` and rebuild (`docker compose up -d --build`). Without it, typed input
and photo import still work, but handwritten lines cannot be read.

**Demo data** (wipes the database, see [11-demo-script.md](11-demo-script.md)):

```bash
docker compose exec backend sh -c 'cd /app/backend && python /app/scripts/seed_demo.py'          # dry run, changes nothing
docker compose exec backend sh -c 'cd /app/backend && python /app/scripts/seed_demo.py --reset'  # DELETES ALL DATA, loads the demo
docker compose restart backend
```

**Update / stop / reset**

```bash
git pull && docker compose --profile ai up -d --build   # update
docker compose --profile ai down                         # stop, data kept in volumes
docker compose --profile ai down -v                      # stop and DELETE all notebooks, uploads and models
```

Learner data lives in the `backend-data` volume (SQLite + uploads) and, for offline drafts, in each browser's
IndexedDB. Back up with `docker compose cp backend:/app/backend/data ./backup-data`.

## B. Reach it from a tablet or phone on the same Wi-Fi

The compose file binds ports to `127.0.0.1` on purpose, so nothing is exposed by default. For a real-device test:

1. Find the laptop's LAN address (`ipconfig` on Windows, `ip addr` on Linux), e.g. `192.168.1.20`.
2. Create `docker-compose.override.yml` next to `docker-compose.yml` (it is merged automatically; do not commit it):

   ```yaml
   services:
     frontend:
       ports: !override
         - "0.0.0.0:8080:80"
   ```
3. `docker compose --profile ai up -d`, allow port 8080 through the OS firewall for **private** networks only.
4. On the tablet open `http://192.168.1.20:8080`.

Only the web port is opened; the API is reached through nginx at `/api`, so the backend port stays local. The app works
over plain HTTP on a LAN (IndexedDB does not need HTTPS); the "keep data on this device" storage request may be
refused, which only means the browser could evict drafts under storage pressure. Remove the override file afterwards.

## C. A Linux server with HTTPS

Any VPS with 8 GB RAM for AI (2 GB without). There is no free host that can run the LLM; free static hosts
(GitHub Pages, Netlify) can only serve the frontend in mock mode, which is not a real deployment.

```bash
# on the server (Ubuntu): install Docker Engine + compose plugin, then
git clone https://github.com/MUKUL-PRASAD-SIGH/MATHMIND.git && cd MATHMIND && cp .env.example .env
docker compose --profile ai up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
```

Put a TLS reverse proxy in front of `127.0.0.1:8080`. With [Caddy](https://caddyserver.com/) (free certificates from
Let's Encrypt), point a DNS record at the server and use this `Caddyfile`:

```
mathmind.example.org {
    reverse_proxy 127.0.0.1:8080
}
```

Before making it public, know what is **not** built: there are **no user accounts**. The backend serves one implicit
learner, so everyone who opens the link shares the same notebooks and progress, and anyone can delete them through
the privacy endpoint. Keep a public instance to a short demo, protect it (Caddy `basic_auth`, or a private network
such as Tailscale), and reset it with `docker compose down -v` afterwards.

## Configuration

All settings are environment variables (see [`.env.example`](../.env.example)); compose passes the important ones.

| Variable | Default (compose) | Meaning |
|---|---|---|
| `WEB_HOST_PORT` / `BACKEND_HOST_PORT` | 8080 / 8000 | host ports, bound to 127.0.0.1 |
| `OLLAMA_MODEL` | `qwen2.5:3b` | must be pulled into the `ollama` service |
| `TIMEOUT_LLM` | 120 s | after this the review falls back to SymPy verdicts only |
| `OCR_CONFIDENCE_THRESHOLD` | 0.75 | below it, the learner is asked to confirm a line; never marked wrong |
| `WITH_ML` | false | build arg: include pix2tex for handwriting |
| `ALLOW_REMOTE_OLLAMA` | false | learner work is sent to `OLLAMA_URL`; non-local hosts are refused unless true |

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "AI explanation unavailable" on every review | `ai` profile not started, model not pulled, or first call after a start exceeded `TIMEOUT_LLM`: warm the model (`ollama run qwen2.5:3b "hi"`) |
| `port is already allocated` | change `WEB_HOST_PORT` / `BACKEND_HOST_PORT` in `.env` |
| Frontend container stays "starting" | it waits for the backend health check: `docker compose logs backend` |
| Handwriting is never recognised | backend built without `WITH_ML=true` (`/api/v1/health` shows `"pix2tex":"not_installed"`) |
| Reviews slow (> 1 min) | CPU-only LLM; close other heavy apps, or give Docker Desktop more CPUs/RAM |
