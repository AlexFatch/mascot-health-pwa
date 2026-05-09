# MASCOT Health PWA — Complete Deployment & Configuration Guide

## Full System Walkthrough & Explanations

This document explains **exactly why** every component exists and **how** to deploy the complete MASCOT Health system for production.

---

## Table of Contents

1. [System Architecture Overview](#system-architecture-overview)
2. [Technology Stack Justification](#technology-stack-justification)
3. [Pre-Deployment Checklist](#pre-deployment-checklist)
4. [Backend Deployment (Django)](#backend-deployment-django)
5. [Frontend Deployment](#frontend-deployment)
6. [Database Setup](#database-setup)
7. [Security Configuration](#security-configuration)
8. [Monitoring & Maintenance](#monitoring--maintenance)
9. [Troubleshooting](#troubleshooting)

---

## System Architecture Overview

### High-Level Flow

```
Student Opens MASCOT Health App
        ↓
Service Worker Checks Cache
  ├─ Cached? Load instantly
  └─ Not cached? Download & cache
        ↓
App Loads (HTML + Tailwind CSS)
        ↓
Check Online Status
  ├─ ONLINE: Fetch fresh data from /api/
  │   ├─ Cache results for offline
  │   └─ Display fresh data
  │
  └─ OFFLINE: Use cached data
        ↓
Student Interacts with App
  ├─ View prevention methods (cached library)
  ├─ Use decision hub (local decision engine)
  ├─ Request commodities
  │   ├─ ONLINE: Submit immediately to Django API
  │   │   Response: Reference code + session token
  │   └─ OFFLINE: Queue in IndexedDB
  │       Auto-submit when connection restored
  │
  └─ Track request status (API or cached status)
        ↓
Success!
```

### Why This Architecture?

| Component          | Why?                                                            |
| ------------------ | --------------------------------------------------------------- |
| **Service Worker** | Enables offline-first functionality; app works without internet |
| **IndexedDB**      | Stores queued requests; survives page reloads                   |
| **Cache API**      | Browser-native caching; more reliable than localStorage         |
| **REST API**       | Stateless; scales horizontally; easy to version                 |
| **PostgreSQL**     | ACID compliance; reliable data storage; good for analytics      |
| **Redis**          | Fast caching layer; reduces database load                       |
| **Django + DRF**   | Proven, secure framework; excellent ORM; built-in admin         |

---

## Technology Stack Justification

### Frontend

- **HTML5**: Standards-based; works on any device
- **CSS3 + Tailwind**: Utility-first; tiny bundle size (~20KB gzipped)
- **Vanilla JavaScript**: No build step needed; simple debugging
- **Google Fonts (Sora, Space Grotesk)**: Professional look; free; fast CDN

**Why no framework?** Vue/React adds 50-100KB. For this app, vanilla JS is simpler, lighter, and faster.

### Backend

- **Django**: Battle-tested framework; built-in admin; excellent ORM
- **Django REST Framework (DRF)**: REST architecture; browsable API; throttling built-in
- **PostgreSQL**: ACID compliance; reliable backups; good query performance
- **Redis**: Sub-millisecond caching; reduces DB load 10x
- **Gunicorn**: Production-grade WSGI server; handles concurrency
- **Nginx**: Reverse proxy; handles SSL; serves static files efficiently

**Why Django?** Security (CSRF tokens, SQL injection protection), maturity (used by Instagram, Spotify), and excellent documentation.

### Deployment

- **Docker**: Reproducible environments; easy scaling; CI/CD friendly
- **PostgreSQL in Docker**: Persistent volumes ensure data survives container restarts
- **Docker Compose**: Local development matches production
- **Nginx in Docker**: SSL termination; reverse proxy; static file serving

---

## Pre-Deployment Checklist

### Requirements

- [ ] Linux server (Ubuntu 20.04 LTS recommended) or Docker-capable environment
- [ ] Domain name pointing to server (e.g., health.uz.ac.zw)
- [ ] SSL certificate (Let's Encrypt: free)
- [ ] 2+ GB RAM, 20+ GB disk
- [ ] Knowledge of SSH, basic Linux commands

### Access & Secrets

- [ ] API URL finaliz ed (production domain)
- [ ] Database password generated (use `openssl rand -base64 32`)
- [ ] CORS origins configured (only your domain)
- [ ] Admin user credentials created
- [ ] Backups strategy planned

---

## Backend Deployment (Django)

### Step 1: Create Django Project

```bash
# Create project directory
mkdir mascot-health && cd mascot-health

# Create Python virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install django djangorestframework django-cors-headers \
            psycopg2-binary redis python-dotenv gunicorn \
            django-redis

# Create Django project
django-admin startproject config .
django-admin startapp health
```

### Step 2: Configure Django Settings

**WHY each setting?**

```python
# config/settings.py

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # Load API keys from .env file (never commit to git!)

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv('SECRET_KEY', 'CHANGE-ME-IN-PRODUCTION')  # Generate: secrets.token_urlsafe(50)
DEBUG = os.getenv('DEBUG', 'False') == 'True'  # NEVER True in production!
ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost').split(',')

# ===== SECURITY =====
SECURE_SSL_REDIRECT = not DEBUG  # Force HTTPS in production
SESSION_COOKIE_SECURE = not DEBUG  # HTTPS only cookies
CSRF_COOKIE_SECURE = not DEBUG  # CSRF token over HTTPS only
SESSION_COOKIE_HTTPONLY = True  # JavaScript can't access session cookie (prevents XSS)
SECURE_BROWSER_XSS_FILTER = True  # Prevent XSS attacks

# ===== INSTALLED APPS =====
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party
    'rest_framework',
    'corsheaders',
    'django_redis',

    # Local
    'health',
]

# ===== MIDDLEWARE =====
# Order matters! CorsMiddleware must be first (before Django's SecurityMiddleware)
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # FIRST!
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# ===== CORS CONFIGURATION =====
# WHY? Frontend and backend may be on different domains.
# Only allow requests from your student portal domain.
CORS_ALLOWED_ORIGINS = [
    os.getenv('FRONTEND_URL', 'http://localhost:3000'),
]
CORS_ALLOW_CREDENTIALS = True  # Allow session cookies in CORS requests

# ===== DATABASE =====
# WHY PostgreSQL? ACID compliance, reliability, great for analytics
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME', 'mascot_health'),
        'USER': os.getenv('DB_USER', 'mascot_user'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', '5432'),
    }
}

# ===== CACHING =====
# WHY Redis? Sub-millisecond cache hits; prevents database overload
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': os.getenv('REDIS_URL', 'redis://127.0.0.1:6379/1'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        }
    }
}

# ===== REST FRAMEWORK =====
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '1000/hour',  # Generous; prevents abuse without blocking legitimate use
    },
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
}

# ===== LOGGING =====
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/mascot/django.log',
            'maxBytes': 1024 * 1024 * 100,  # 100 MB
            'backupCount': 5,
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['file', 'console'],
        'level': 'INFO',
    },
}
```

### Step 3: Database Models

**WHY each model?** (See django_backend.py for full details)

```python
# health/models.py
# See django_backend.py — includes:
# - Student (anonymous profiles)
# - PreventionMethod (info library)
# - CampusClinic (locations)
# - CommodityType (what can be requested)
# - CommodityRequest (student requests)
# - DecisionHubSession (analytics)
```

### Step 4: Create Superuser & Run Migrations

```bash
# Create tables
python manage.py makemigrations
python manage.py migrate

# Create admin user (for clinic staff to update statuses)
python manage.py createsuperuser
# Email: admin@uz.ac.zw
# Password: <strong-password>
```

### Step 5: Load Initial Data

```python
# health/management/commands/load_data.py
from django.core.management.base import BaseCommand
from health.models import PreventionMethod, CampusClinic, CommodityType

class Command(BaseCommand):
    def handle(self, *args, **options):
        # Create prevention methods
        methods = [
            {
                'name': 'Male Condom',
                'category': 'hiv',
                'emoji': '🛡️',
                'effectiveness': '98%',
                'duration': 'Single use',
                'cost': 'Free',
                'how_to_use': 'Roll onto erect penis before penetration...'
            },
            # Add more...
        ]

        for m in methods:
            PreventionMethod.objects.get_or_create(**m)

# Run:
python manage.py load_data
```

### Step 6: Production Server Setup

**Why Gunicorn + Nginx?**

- **Gunicorn**: WSGI application server; handles concurrent requests
- **Nginx**: Reverse proxy; SSL termination; static file serving

```bash
# Install production dependencies
pip install gunicorn

# Create Gunicorn startup script
cat > /etc/systemd/system/gunicorn.service << EOF
[Unit]
Description=MASCOT Health Gunicorn Service
After=network.target

[Service]
Type=notify
User=mascot
Group=mascot
WorkingDirectory=/home/mascot/mascot-health
ExecStart=/home/mascot/mascot-health/venv/bin/gunicorn \
          --workers 4 \
          --worker-class sync \
          --timeout 30 \
          --access-logfile /var/log/mascot/access.log \
          --error-logfile /var/log/mascot/error.log \
          config.wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Enable and start
sudo systemctl enable gunicorn
sudo systemctl start gunicorn
```

---

## Frontend Deployment

### Step 1: Build for Production

The frontend is already production-ready (no build step needed!).

```bash
# Copy files to web server
scp index.html sw.js manifest.json user@server:/var/www/mascot-health/
scp django_backend.py deployment_guide.md user@server:/home/mascot/docs/
```

### Step 2: Configure Nginx

**WHY Nginx?** Lightweight, fast, handles SSL, serves static files efficiently.

```nginx
# /etc/nginx/sites-available/mascot-health

upstream gunicorn {
    server 127.0.0.1:8000;  # Gunicorn running locally
}

server {
    listen 80;
    server_name health.uz.ac.zw;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;  # HTTP/2 for faster loading
    server_name health.uz.ac.zw;

    # SSL Certificates (Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/health.uz.ac.zw/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/health.uz.ac.zw/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;

    # Serve frontend files
    location / {
        root /var/www/mascot-health;
        try_files $uri /index.html;  # SPA routing
    }

    # Service worker (must be served with correct headers)
    location /sw.js {
        root /var/www/mascot-health;
        add_header Cache-Control "public, max-age=0, must-revalidate";
        add_header Service-Worker-Allowed "/";
    }

    # Manifest (PWA)
    location /manifest.json {
        root /var/www/mascot-health;
        add_header Content-Type "application/manifest+json";
    }

    # API proxy to Django backend
    location /api/ {
        proxy_pass http://gunicorn;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Static files (admin CSS/JS)
    location /static/ {
        root /home/mascot/mascot-health;
        expires 30d;  # Cache for 30 days
    }
}
```

### Step 3: Enable SSL (Let's Encrypt)

```bash
# Install Certbot
sudo apt-get install certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --nginx -d health.uz.ac.zw

# Auto-renewal (runs daily)
sudo systemctl enable certbot.timer
```

---

## Database Setup

### PostgreSQL Installation

```bash
# Install PostgreSQL
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
# In psql:
CREATE DATABASE mascot_health;
CREATE USER mascot_user WITH PASSWORD 'strong-random-password';
ALTER ROLE mascot_user SET client_encoding TO 'utf8';
ALTER ROLE mascot_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE mascot_user SET default_transaction_deferrable TO on;
ALTER ROLE mascot_user SET timezone TO 'Africa/Harare';
GRANT ALL PRIVILEGES ON DATABASE mascot_health TO mascot_user;
\q
```

### Automatic Backups

```bash
# Backup script
cat > /usr/local/bin/backup-mascot.sh << 'EOF'
#!/bin/bash
pg_dump -U mascot_user -d mascot_health | gzip > /backups/mascot-$(date +%Y%m%d-%H%M%S).sql.gz
# Keep only last 30 days
find /backups -name "mascot-*.sql.gz" -mtime +30 -delete
EOF

# Make executable
sudo chmod +x /usr/local/bin/backup-mascot.sh

# Run daily at 2 AM
(crontab -l 2>/dev/null; echo "0 2 * * * /usr/local/bin/backup-mascot.sh") | crontab -
```

---

## Security Configuration

### Environment Variables (.env file)

**WHY?** Never commit secrets to git. Use environment variables for production.

```bash
# /home/mascot/.env (not in version control!)
SECRET_KEY=<generate-with-secrets.token_urlsafe(50)>
DEBUG=False
ALLOWED_HOSTS=health.uz.ac.zw
FRONTEND_URL=https://health.uz.ac.zw

DB_NAME=mascot_health
DB_USER=mascot_user
DB_PASSWORD=<strong-password>
DB_HOST=localhost
DB_PORT=5432

REDIS_URL=redis://localhost:6379/1

# CORS: only your domain
CORS_ALLOWED_ORIGINS=https://health.uz.ac.zw
```

### Firewall Configuration

```bash
# Allow only necessary ports
sudo ufw default deny incoming
sudo ufw allow ssh
sudo ufw allow http
sudo ufw allow https
sudo ufw enable
```

### Database Hardening

```bash
# PostgreSQL pg_hba.conf: require password authentication
sudo nano /etc/postgresql/12/main/pg_hba.conf

# Change:
# host    all             all             127.0.0.1/32            md5
# host    all             all             ::1/128                 md5

sudo systemctl restart postgresql
```

---

## Monitoring & Maintenance

### Health Check Dashboard

Monitor these metrics:

- **API response time**: Should be < 200ms
- **Cache hit ratio**: Should be > 80%
- **Database query time**: Should be < 50ms
- **Service worker registration**: Check browser DevTools

### Log Rotation

```bash
# Prevent logs from filling disk
cat > /etc/logrotate.d/mascot-health << EOF
/var/log/mascot/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 0640 mascot mascot
    sharedscripts
    postrotate
        systemctl reload gunicorn > /dev/null 2>&1 || true
    endscript
}
EOF
```

### Uptime Monitoring

```bash
# Use a service like Uptime Robot or Healthchecks.io
# Ping /api/health/ endpoint every 5 minutes
# Alert if response fails or is slow
```

---

## Troubleshooting

### Issue: Service Worker not updating

**Solution**: Increment `CACHE_NAME` in sw.js:

```javascript
const CACHE_NAME = "mascot-health-v2"; // Was v1
```

### Issue: CORS errors

**Solution**: Check CORS_ALLOWED_ORIGINS in settings.py:

```python
CORS_ALLOWED_ORIGINS = [
    'https://health.uz.ac.zw',  # Must match browser URL exactly
]
```

### Issue: Database connection failed

**Solution**: Check pg_hba.conf permissions:

```bash
sudo -u postgres psql -c "SELECT version();"  # Test connection
```

### Issue: Slow API responses

**Solution**: Check Redis cache:

```bash
redis-cli
> INFO stats  # Check hit rate
> FLUSHALL   # Clear cache if corrupted (⚠️ impacts performance)
```

---

## Deployment Checklist (Final)

- [ ] Database backed up
- [ ] SSL certificate installed
- [ ] Django SECRET_KEY changed
- [ ] DEBUG = False
- [ ] ALLOWED_HOSTS configured
- [ ] CORS_ALLOWED_ORIGINS set correctly
- [ ] Email service configured (optional: for password resets)
- [ ] Static files collected: `python manage.py collectstatic`
- [ ] Service worker Cache-Name incremented
- [ ] Nginx reload: `sudo systemctl reload nginx`
- [ ] Gunicorn restarted: `sudo systemctl restart gunicorn`
- [ ] Health check: `curl https://health.uz.ac.zw/api/methods/`
- [ ] Frontend loads: Open https://health.uz.ac.zw in browser
- [ ] Admin interface works: https://health.uz.ac.zw/admin
- [ ] Clinic staff can log in
- [ ] Test commodity request submission
- [ ] Verify offline functionality (DevTools > Network > Offline)
- [ ] Monitor logs: `tail -f /var/log/mascot/error.log`

---

## Ongoing Maintenance

### Weekly

- [ ] Check database backup succeeded
- [ ] Monitor error logs
- [ ] Review access logs for suspicious activity

### Monthly

- [ ] Update clinic status/locations
- [ ] Review commodity request trends
- [ ] Check student feedback

### Quarterly

- [ ] Update prevention method information
- [ ] Security audit (SSL certificate validity, etc.)
- [ ] Performance review (cache hit ratio, query times)

---

## Success Metrics

Once deployed, measure:

- **Student engagement**: How many requests submitted?
- **Commodity usage**: Which methods most requested?
- **Offline reliability**: How many times used offline?
- **Decision hub usage**: Which scenarios most common?
- **Return rate**: Do students come back?

---

_MASCOT Health: Empowering students with knowledge, anonymity, and access._
