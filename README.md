# IKONOIJOY Ranking

A Django fan project for ranking songs by =LOVE, ≠ME, and ≒JOY. Choose between pairs of songs to create a full ranking, or pick songs directly to make a shareable bookmark. Both workflows produce a PNG and a text list.

## Run locally

Use Python 3.11 or newer.

```bash
git clone https://github.com/mangoz34/IKONOIJOY_Ranking.git
cd IKONOIJOY_Ranking
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The song catalog is included. YouTube access is needed for video previews. The song picker and comparisons work without it.

### Result images

The app generates a plain ranking card if the original artwork is unavailable. If you have permission to use the original images, place the logo, card artwork, and optional PNG backgrounds in `static/images/`. The recognized backgrounds are `equal_love_back.png`, `not_equal_me_back.png`, `nearly_equal_joy_back.png`, and `ikonoijoy_back.png`.

Set `DJANGO_RESULT_FONT` to a Unicode font file with Japanese glyphs if your system does not provide one. On Debian or Ubuntu, the app can find the font provided by `fonts-noto-cjk` automatically. The results page also provides the song titles as text.

## Deployment

The original deployment used Gunicorn on AWS EC2. Use a deployment-specific `DJANGO_SECRET_KEY`, set `DJANGO_DEBUG=False` and `DJANGO_ALLOWED_HOSTS`, and configure `DJANGO_CSRF_TRUSTED_ORIGINS` if your HTTPS proxy setup requires it. Hosts and trusted origins take comma-separated values.

```bash
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn IKONOIJOY_Ranking.wsgi:application
```

Serve the collected assets from `staticfiles/` with your web server. Keep the local SQLite database on persistent storage. New ranking records store selected songs and favorite members.

## Project layout

| Path | Purpose |
| --- | --- |
| [`IKONOIJOY_Ranking/`](IKONOIJOY_Ranking/) | Django settings, routes, and server entry points |
| [`ranking/files/songs.py`](ranking/files/songs.py) | Song titles, group membership, YouTube IDs, and seven catalog combinations |
| [`ranking/function/ranking.py`](ranking/function/ranking.py) | Resumable pairwise merge sort |
| [`ranking/function/plot.py`](ranking/function/plot.py) | Result PNG rendering |
| [`ranking/views.py`](ranking/views.py) and [`templates/`](templates/) | Ranking, bookmarks, results, and statistics |
| [`ranking/tests.py`](ranking/tests.py) | Ranking, session, API, and PNG regression tests |

## Checks

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```
