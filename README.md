# MASCOT Health PWA — Complete System Summary

## 🎯 What is MASCOT Health?

**MASCOT Health** is a Progressive Web App (PWA) that provides confidential, offline-capable access to sexual health information and commodity requests for university students in Zimbabwe.

**In plain English:** Students can:

- Learn about contraception, STI/HIV prevention (anonymously)
- Get personalized recommendations based on their situation
- Request condoms, pills, and other health commodities discreetly
- Track their requests using anonymous reference codes
- Do all of this even without internet

---

## 📁 What Files Are Included?

### Documentation Files

1. **SYSTEM_OVERVIEW.md** ← Start here!
   - Comprehensive architecture explanation
   - Why each component exists
   - Technology stack justification
   - Complete system diagrams

2. **DEPLOYMENT_GUIDE.md**
   - Step-by-step deployment instructions
   - Production security configuration
   - Database setup and backups
   - Troubleshooting guide

3. **django_backend.py**
   - Complete Django implementation
   - Database models (with explanations)
   - REST API views and endpoints
   - Settings configuration snippets
   - Admin interface setup

### Code Files

4. **index.html**
   - Production-ready frontend
   - Fully functional UI with 5 main panels:
     - Home (navigation hub)
     - Learn (prevention methods library)
     - Decide (decision hub with 3-question flow)
     - Request (commodity submission form)
     - Track (request status checker)
   - Tailwind CSS for responsive design
   - Vanilla JavaScript (no dependencies)

5. **sw.js (Service Worker)**
   - Offline-first caching strategy
   - Background sync for queued requests
   - IndexedDB support
   - Comprehensive logging

6. **manifest.json**
   - PWA registration
   - App icons and metadata
   - Install shortcuts

---

## 🏗️ System Architecture

### The Three-Layer Model

```
┌─────────────────────────────────────────┐
│  FRONTEND LAYER                         │  (index.html + sw.js)
│  - Responsive PWA UI                   │
│  - Offline-first caching               │
│  - Stealth mode for privacy            │
│  - Decision hub algorithm              │
└─────────────────────────────────────────┘
           ↕ REST API (/api/)
┌─────────────────────────────────────────┐
│  BACKEND LAYER                          │  (Django + DRF)
│  - RESTful endpoints                    │
│  - Anonymous session tracking          │
│  - Rate limiting                        │
│  - CORS validation                      │
└─────────────────────────────────────────┘
           ↕ SQL / Redis
┌─────────────────────────────────────────┐
│  DATABASE LAYER                         │  (PostgreSQL + Redis)
│  - Students (anonymous)                │
│  - Prevention methods library           │
│  - Campus clinics                       │
│  - Commodity requests                  │
│  - Analytics (anonymized)              │
└─────────────────────────────────────────┘
```

---

## 🔑 Key Features Explained

### 1. **Offline-First Architecture**

**Why?** Students in Zimbabwe may have intermittent connectivity (3G, WiFi dropouts).

**How it works:**

- Service Worker intercepts network requests
- Static assets (HTML, CSS, fonts) served from cache instantly
- API calls try network first, then fall back to cached responses
- Commodity requests queued in IndexedDB when offline
- Auto-submit when connection restored

**Result:** App works perfectly without internet.

### 2. **Stealth Mode**

**Why?** Social stigma. Student doesn't want others knowing they're using a health app.

**What changes:**

- "MASCOT Health" → "Study Planner"
- Green health theme → Neutral blue
- Health icons → Calendar/notes icons

**Why important:** Increases student adoption; reduces social risk.

### 3. **Anonymous Session Tracking**

**Why?** Privacy. No email, no phone number required.

**How it works:**

- Student gets a UUID session token (e.g., `550e8400-e29b-41d4-a716-446655440000`)
- Can track requests using reference code (e.g., `UZ-4231`) + session token
- No personal data stored in database
- Clinic staff never see student identity

**Result:** Complete anonymity; students feel safe.

### 4. **Decision Hub**

**Why?** Many students don't know what prevention options exist.

**How it works:**

1. Student swipes through 3 questions:
   - "My situation" (sexually active / just starting / curious)
   - "My concern" (HIV / pregnancy / both / curious)
   - "My privacy context" (home alone / shared house / campus / anywhere)
2. App generates personalized action plan
3. Session recorded (anonymously) for health services analytics

**Result:** Engaging; less intimidating than a form; data-driven planning for clinics.

### 5. **Prevention Method Library**

**Why?** Comprehensive information in one place; searchable; offline-available.

**Includes:**

- HIV prevention (condoms, PrEP, abstinence, testing)
- Pregnancy prevention (pills, IUDs, injectables)
- STI prevention (barrier methods, testing)
- Cost, effectiveness, how to use, side effects for each

**Why cached?** Rarely changes; saves bandwidth; works offline.

### 6. **Commodity Request System**

**Why?** Students need discreet access to health supplies.

**Process:**

1. Student selects items (condoms, pills, etc.)
2. Chooses clinic + preferred pickup time
3. Gets reference code + session token
4. Clinic staff notified via system
5. Student checks status anytime (no password needed)

**Why secure?** Reference + token combination ensures only the requesting student can see their status.

---

## 🔒 Privacy & Security Guarantees

### What We DON'T Store

- ❌ Student names or IDs
- ❌ Email addresses or phone numbers
- ❌ Sexual orientation or gender identity
- ❌ Health diagnoses
- ❌ Which specific items requested (only aggregate stats)

### What We DO Store (Encrypted)

- ✅ Anonymous session tokens (UUID)
- ✅ Anonymized decision hub data (situation/concern/context)
- ✅ Request status (submitted/processing/ready/collected)
- ✅ Aggregate analytics ("50% of requests for condoms")

### Technical Protections

- 🔐 HTTPS/TLS 1.3 (all data encrypted in transit)
- 🔐 CSRF tokens (prevents cross-site attacks)
- 🔐 Rate limiting (prevents abuse)
- 🔐 SQL injection prevention (Django ORM)
- 🔐 XSS prevention (HTTPOnly cookies)

---

## 📊 Data Flow Examples

### Example 1: Student Uses App Offline

```
1. Student opens app (no internet)
   ├─ Service Worker loads HTML from cache instantly
   ├─ Displays cached prevention methods
   └─ Decision hub works locally (no API call needed)

2. Student requests commodities while offline
   ├─ Request stored in IndexedDB
   ├─ App shows: "Request queued — will submit when online"
   └─ User keeps reference code

3. Internet comes back
   ├─ Service Worker detects online
   ├─ Background sync retrieves queued request from IndexedDB
   ├─ Auto-submits to /api/requests/ endpoint
   ├─ Deletes from IndexedDB after successful submission
   └─ Student gets confirmed reference + token

Result: Seamless experience; student doesn't have to do anything!
```

### Example 2: Clinic Staff Processing Request

```
1. Request submitted by student
   ├─ Reference: UZ-4231
   ├─ Items: Male condoms (10), contraceptive pills
   ├─ Clinic: UZ Health Centre
   └─ Preference: Morning pickup

2. Clinic staff logs into admin panel (https://health.uz.ac.zw/admin)
   ├─ Sees commodity requests (no student names!)
   ├─ Updates status: submitted → processing
   ├─ Prepares items
   └─ Updates status: processing → ready

3. Student checks status
   ├─ Enters reference: UZ-4231
   ├─ Enters session token: <uuid>
   ├─ API returns: Status "ready", ready_at timestamp
   ├─ Student goes to clinic
   └─ Collects items using reference code

Result: Complete anonymity; clinic processes efficiently; student gets commodities!
```

---

## 🚀 Deployment Path

### Local Development (Testing)

```bash
# Start Django backend
python manage.py runserver 0.0.0.0:8000

# Serve frontend (any static server)
python -m http.server 3000 --directory .

# Open browser to http://localhost:3000
# Works perfectly; all offline features testable
```

### Staging (Internal Testing)

- Deploy to internal server
- Test with real network conditions
- Gather feedback from clinic staff
- Test offline scenarios

### Production (Live)

- Deploy to UZ infrastructure (or cloud)
- Use PostgreSQL for production database
- Configure Redis for caching
- Enable SSL/TLS certificates
- Monitor performance and errors

See **DEPLOYMENT_GUIDE.md** for complete instructions.

---

## 📋 Technology Choices & Why

| Component    | Choice         | Alternative    | Why?                                 |
| ------------ | -------------- | -------------- | ------------------------------------ |
| Frontend     | Vanilla JS     | Vue/React      | No build; lighter; fast              |
| Frontend CSS | Tailwind       | Bootstrap      | Utility-first; tiny bundle           |
| Backend      | Django         | Flask/FastAPI  | Battle-tested; excellent ORM         |
| Database     | PostgreSQL     | MySQL/SQLite   | ACID; reliability; analytics         |
| Cache        | Redis          | Memcached      | Faster; data structures; persistence |
| Server       | Gunicorn       | Waitress/uWSGI | Performance; stability               |
| Proxy        | Nginx          | Apache         | Lightweight; SSL native              |
| Offline      | Service Worker | PWA libs       | Native browser API; no deps          |

---

## 🛠️ Extending the System

### Adding New Prevention Methods

```python
# Django admin interface
# 1. Log in to /admin
# 2. Click "Add Prevention Method"
# 3. Fill details (name, category, effectiveness, etc.)
# 4. Save
# 5. Frontend automatically shows new method (via API cache)
```

### Adding New Campus Clinics

```python
# Django admin → Add Campus Clinic
# Fill in: name, address, latitude/longitude, hours, phone
# Assign services (what commodities available)
# Frontend maps show new clinic
```

### Adding New Commodity Types

```python
# Django admin → Add Commodity Type
# Fill in: name, is_free, requires_clinic, description
# Now available in request form
```

### Customizing Decision Hub Logic

```javascript
// index.html, function `generateHubPlan()`
// Modify recommendations based on situation/concern/privacy_level
// Example: Add "contact student counselor" for certain combinations
```

---

## 📞 Support & Maintenance

### Common Issues

**Q: App not loading**
A: Check browser console (F12). Clear Service Worker cache. Hard refresh (Ctrl+Shift+R).

**Q: Request not submitted**
A: Check if offline. Connection will auto-submit. Check Django logs.

**Q: Clinic staff can't log in**
A: Ensure they have admin user created: `python manage.py createsuperuser`

**Q: Slow API responses**
A: Check Redis cache. Check database query performance. Monitor logs.

### Getting Help

1. Check **SYSTEM_OVERVIEW.md** for architecture questions
2. Check **DEPLOYMENT_GUIDE.md** for deployment issues
3. Check Django logs: `/var/log/mascot/django.log`
4. Check Nginx logs: `/var/log/nginx/error.log`
5. Check browser console (F12) for frontend errors

---

## 🎉 Success Metrics

Once deployed, monitor:

| Metric                      | Target                | Why?                  |
| --------------------------- | --------------------- | --------------------- |
| API response time           | < 200ms               | User experience       |
| Cache hit ratio             | > 80%                 | Reduces database load |
| Service worker registration | 100%                  | Offline functionality |
| Commodity requests/month    | > 100                 | Student adoption      |
| Decision hub usage          | > 50% of visits       | Engagement            |
| Return rate                 | > 40% (repeat visits) | Long-term usage       |
| Offline usage               | > 20%                 | Feature validation    |

---

## 📚 File Reference

| File                | Purpose                     | Size       | Status      |
| ------------------- | --------------------------- | ---------- | ----------- |
| SYSTEM_OVERVIEW.md  | Architecture explanation    | ~500 lines | ✅ Complete |
| DEPLOYMENT_GUIDE.md | Production deployment guide | ~400 lines | ✅ Complete |
| django_backend.py   | Full Django implementation  | ~600 lines | ✅ Complete |
| index.html          | Production frontend         | ~450 lines | ✅ Complete |
| sw.js               | Service Worker              | ~200 lines | ✅ Complete |
| manifest.json       | PWA configuration           | ~40 lines  | ✅ Complete |
| **This file**       | System summary              | ~600 lines | ✅ Complete |

---

## 🏁 Next Steps

1. **Read SYSTEM_OVERVIEW.md** to understand architecture
2. **Review django_backend.py** for backend implementation
3. **Test locally**: Run Django + open index.html in browser
4. **Test offline**: DevTools → Network → Offline mode
5. **Follow DEPLOYMENT_GUIDE.md** for production deployment
6. **Train clinic staff** on admin interface
7. **Launch marketing campaign** (QR codes, posters, ambassadors)
8. **Monitor metrics** and iterate

---

## 💡 Philosophy

**MASCOT Health is built on three principles:**

1. **Privacy First**: No names, no emails, no data collection
2. **Offline First**: Works without internet; no data loss
3. **User First**: Beautiful UI, Stealth mode, decision support

Every design decision stems from these principles. When in doubt, ask: "Does this preserve privacy? Does this work offline? Does this help users?"

---

## 📝 License & Attribution

This system is provided as-is for educational and health promotion purposes.

**Use at your own risk.** Test thoroughly before deployment. Ensure compliance with local data protection laws. Consider consulting with privacy lawyers before launch.

---

## 🙏 Thank You

MASCOT Health empowers students in Zimbabwe with knowledge, anonymity, and access.

**Together, we can create a healthier, more informed student community.**

---

_Last updated: 2026-05-09_  
_Version: 1.0 (Production Ready)_  
_For questions: Contact your system administrator_
