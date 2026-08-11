# ERP Aziendale

Applicazione gestionale (ERP) basata su **Django + PostgreSQL**, pensata per
girare con **lo stesso codice e la stessa immagine Docker** sia su un server
aziendale on-premise sia su un hosting web/cloud. Ciò che cambia da un
ambiente all'altro sono solo le variabili d'ambiente (file `.env`), mai il
codice.

## Stato del progetto

Impalcatura iniziale funzionante:

- Autenticazione utenti (login Django) e pannello di amministrazione dati
  (`/admin/`).
- Dashboard (`/`) con indicatori di sintesi.
- Modulo **Anagrafiche** (clienti/fornitori) e **Prodotti/Magazzino** (base).
- Endpoint di health-check (`/healthz`) per reverse proxy/orchestratori.
- Configurazione 100% via variabili d'ambiente (nessun segreto nel codice).
- Docker + Docker Compose (app + PostgreSQL) pronti per deploy.

Da qui si possono aggiungere in modo incrementale altri moduli ERP (ordini,
fatturazione, contabilità, ecc.) come nuove app Django.

## Stack tecnico

- Python 3.12 / Django 5
- PostgreSQL 16 (SQLite come fallback per sviluppo rapido senza Docker)
- Gunicorn (WSGI) + WhiteNoise (file statici) come server di produzione
- Docker / Docker Compose per il deploy

## Avvio rapido in locale (senza Docker)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Apri http://127.0.0.1:8000 — senza `DATABASE_URL` impostata, l'app usa
automaticamente SQLite (`db.sqlite3`), comodo per sviluppo/demo.

## Avvio con Docker (identico per on-prem e per il web)

1. Copia il file di configurazione ed editalo:

   ```bash
   cp .env.example .env
   ```

   Imposta almeno `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` (e la relativa
   password dentro `DATABASE_URL`) con valori reali/segreti.

2. Avvia:

   ```bash
   docker compose up -d --build
   ```

3. Crea il primo utente amministratore:

   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

L'app risponde su `http://<host>:8000`.

## Deploy su server aziendale (on-premise)

- Installa Docker + Docker Compose sul server aziendale.
- Clona il repository, configura `.env` (host/IP della rete interna in
  `DJANGO_ALLOWED_HOSTS`), lancia `docker compose up -d --build`.
- Il volume `postgres_data` mantiene i dati anche a container riavviati; per
  i backup, fai un dump periodico:
  `docker compose exec db pg_dump -U erp erp > backup.sql`.
- Se il server è raggiungibile solo dalla rete interna, l'app può girare
  anche senza HTTPS (`DJANGO_BEHIND_HTTPS_PROXY=False`); se invece è esposta
  anche verso l'esterno, mettici comunque un reverse proxy con TLS davanti
  (vedi sotto).

## Deploy sul web

Stessa immagine Docker, in più serve TLS pubblico e un dominio:

1. Metti un reverse proxy davanti al servizio `web` (porta 8000): **Caddy**
   (TLS automatico via Let's Encrypt, configurazione minima) o Nginx +
   certbot, oppure affidati a un hosting che termina TLS per te (Render,
   Railway, Fly.io, un VPS con Coolify, ecc. — tutti Docker-compatibili).
2. Nel `.env` di produzione web:
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=erp.tuaazienda.it`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://erp.tuaazienda.it`
   - `DJANGO_BEHIND_HTTPS_PROXY=True`
3. Esponi solo la porta 443 (TLS) del reverse proxy; la porta 8000 di `web`
   resta interna alla rete Docker.

## Struttura del progetto

```
erp/            # configurazione Django (settings, urls, wsgi/asgi)
core/           # app: anagrafiche, prodotti, dashboard
templates/      # template HTML (base, dashboard, login)
Dockerfile
docker-compose.yml
entrypoint.sh   # migrazioni + collectstatic + avvio gunicorn
.env.example    # variabili d'ambiente da copiare in .env
```

## Prossimi passi suggeriti

- Modulo ordini/vendite collegato ad Anagrafiche e Prodotti.
- Modulo fatturazione (con eventuale export XML per fatturazione elettronica).
- Permessi/ruoli per reparto (Django groups + permessi sui modelli).
- Backup automatico programmato del database.
- CI (lint + test) prima del deploy.
