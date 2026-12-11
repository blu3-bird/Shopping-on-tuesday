# Free Deployment Strategy

## Status
Approved architecture (not yet deployed): **Render free web service + Neon free Postgres + Upstash free Redis + Cloudflare R2 (or cardless object storage) + UptimeRobot**, on a **₹0 free subdomain**.

## Constraints
- ₹0 budget — free tiers only, no hosting card required for Render/Neon/Upstash
- Must support Python/Flask (WSGI)
- Persistent external PostgreSQL (Render wipes local disk and expires its own free Postgres after 30 days)
- Persistent external object storage for product uploads
- Must support environment variables (`SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, etc.)
- Free subdomain (`*.onrender.com` or `*.pp.ua` / `*.us.kg`)

## Chosen Stack

| Layer | Choice | Notes |
|------|--------|-------|
| Web host | **Render free** (1 web service only, Singapore) | 750 free hours/month; UptimeRobot pings `/healthz` every 5–10 min to prevent 15-min idle spin-down |
| Database | **Neon free Postgres** (Singapore, 1 GB) | No card required; persists across Render redeploys |
| Sessions / Cache | **Upstash Redis** (Mumbai, TLS) | 256 MB, 500K commands/month free |
| Media uploads | **Cloudflare R2** (10 GB free) | Requires a payment method on file to enable; if none is available, use Cloudinary free or Supabase Storage |
| Scheduled jobs | **GitHub Actions** | Nightly `pg_dump` backups and `ffmpeg` reel rendering (avoids Render worker hours / 512 MB RAM limits) |

## Free Domain Options
- `shopping-on-tuesday.onrender.com` (built-in Render subdomain with instant HTTPS; safest ₹0 option)
- `shoppingontuesday.pp.ua` / `shoppingontuesday.us.kg` via Cloudflare DNS (free community subdomains; avoid `is-a.dev` as its ToS prohibits commercial stores; Freenom `.tk`/`.ml`/`.ga` is no longer free)

## Deployment artifacts needed
- `pyproject.toml` and `poetry.lock` (or exported `requirements.txt`)
- `render.yaml` (start command: `gunicorn -w 2 --threads 4 -b 0.0.0.0:$PORT wsgi:app`)
- `/healthz` route (lightweight, without heavy DB queries so Neon compute can suspend when idle)
- Environment variables (`FLASK_CONFIG=production`, `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, object-storage keys)
