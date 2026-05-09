# MASCOT Health PWA — Complete System Architecture

## A Privacy-First Student Sexual Health Portal for Zimbabwe

---

## Executive Summary

**MASCOT Health** is a Progressive Web App (PWA) designed for university students in Zimbabwe to access confidential sexual health information, make informed decisions about prevention, and request health commodities anonymously. The system prioritizes privacy, offline functionality, and accessibility.

**Why This Architecture?**

- **PWA for Offline**: Students may have intermittent connectivity; everything works offline-first
- **Anonymous by Design**: No email/phone required; only optional 4-digit PIN for tracking requests
- **Privacy-Focused**: Stealth mode hides the app's real purpose; uses generic branding
- **Low Bandwidth**: Designed for slow networks; no video or heavy media
- **Accessible**: Works on any Android/iOS device with a browser; no app store needed

---

## System Components Overview

```
┌─────────────────────────────────────────────────┐
│  MASCOT Health PWA System                       │
├─────────────────────────────────────────────────┤
│                                                 │
│  Frontend (index.html + JavaScript)             │
│  ├─ Responsive PWA UI (Tailwind CSS)           │
│  ├─ Stealth Mode (hides brand identity)        │
│  ├─ Swipe Card Decision Hub                    │
│  ├─ Prevention Method Library                  │
│  ├─ Anonymous Commodity Requests               │
│  └─ PIN-based Request Tracking                 │
│                                                 │
│  Service Worker (sw.js)                        │
│  ├─ Offline-first caching strategy             │
│  ├─ Background sync for queued requests        │
│  └─ IndexedDB for local data storage           │
│                                                 │
│  Backend API (Django + DRF)                    │
│  ├─ RESTful endpoints for data                 │
│  ├─ Anonymous session tokens                  │
│  ├─ Rate limiting (privacy-preserving)        │
│  └─ CORS for secure cross-origin access       │
│                                                 │
│  Database (PostgreSQL/MySQL)                   │
│  ├─ Student profiles (optional)                │
│  ├─ Prevention methods library                 │
│  ├─ Campus clinic locations                    │
│  └─ Anonymous commodity requests               │
│                                                 │
└─────────────────────────────────────────────────┘
```

---

## 1. FRONTEND (index.html + JavaScript)

### Purpose

Provides a **beautiful, accessible, mobile-first interface** for students to:

- Explore health information
- Use the decision hub to create a personalized health plan
- Request commodities (condoms, contraceptives, PrEP, etc.)
- Track their requests anonymously
- Toggle stealth mode for privacy

### Key Features

#### A. **Stealth Mode**

**Why?** Students may not want others to know they're using a health app. When toggled ON:

- Branding changes from "MASCOT Health" to "Study Planner"
- Color scheme changes from green health theme to neutral blue
- Navigation icons become generic (calendar, notes, etc.)
- The app looks like a calendar or academic planning tool

**Code Pattern:**

```javascript
function toggleStealth() {
  const isStealth = document.body.classList.toggle("stealth");
  localStorage.setItem("stealth_mode", isStealth);
  // Updates both visual theme and header/nav appearance
}
```

#### B. **Decision Hub (Swipe Cards)**

**Why?** Engaging UX that feels less like a "health form" and more like a game. Students swipe through:

1. **Situation**: "I'm sexually active" / "Just starting" / "Not yet"
2. **Concern**: "HIV worried" / "Pregnancy worried" / "Both" / "Just curious"
3. **Privacy**: "Home alone" / "Shared house" / "Campus" / "Anywhere"

**Algorithm**: After 3 swipes, the app generates a personalized action plan with:

- Specific prevention methods for their situation
- Nearest campus clinics
- Direct request form for commodities

**Why Swipes?** More engaging than a form; students aren't intimidated by a long questionnaire.

#### C. **Prevention Method Library**

**Why?** Many students don't know what options exist. The library shows:

- HIV prevention: Condoms, PrEP, abstinence
- Pregnancy prevention: Pills, IUDs, injectables
- STI prevention: Barrier methods, testing
- Each with: effectiveness %, duration, cost, side effects

**Why Cached?** This data rarely changes; cached on first load for offline access.

#### D. **Commodity Request System**

**Why?** Students can request health commodities discreetly through their campus clinic. Process:

1. Select items (condoms, contraceptive pills, etc.)
2. Choose clinic + preferred collection time
3. Receive a reference code (e.g., "UZ-4231")
4. Clinic staff notify them via session token when ready

**Why Anonymous?** No student name/ID needed. Reference + session token = privacy + trackability.

#### E. **PIN-Based Request Tracking**

**Why?** Students can check request status without authentication. Instead of email:

1. Student enters reference code + 4-digit PIN
2. Shows status: submitted → processing → ready → collected
3. Optional: notify when ready (via SMS if configured)

---

## 2. SERVICE WORKER (sw.js)

### Purpose

Enables **offline-first functionality** — the app works completely without internet.

### Architecture Strategy

```
Network Request
       ↓
   ┌───┴────┐
   │ API    │ (Network-first for fresh data)
   │ call?  │
   └───┬────┘
       ├─ YES: Try network → Cache result → Serve
       │       └─ If offline: Serve cached version
       └─ NO: Check cache first (fast)
              └─ If miss: Try network → Cache → Serve
```

**Why This Strategy?**

- **Network-first for API**: Always gets fresh clinic status, current requests, new methods
- **Cache-first for static**: HTML, CSS, fonts load instantly, even offline
- **Graceful degradation**: Works perfectly offline; syncs when back online

### Key Components

#### 1. **Install Event**

```javascript
self.addEventListener("install", (event) => {
  // Pre-cache static assets on first install
  caches.open(CACHE_NAME).then((cache) => {
    cache.addAll(STATIC_ASSETS); // HTML, fonts, Tailwind
  });
});
```

**Why?** Ensures the app skeleton is always available, even if user has 0 bars.

#### 2. **Activate Event**

```javascript
self.addEventListener("activate", (event) => {
  // Clean up old cache versions when new version deployed
  Promise.all(
    caches
      .keys()
      .then((keys) => keys.filter((k) => k !== CACHE_NAME))
      .map((k) => caches.delete(k)),
  );
});
```

**Why?** Prevents disk bloat; only keeps current cache version.

#### 3. **Fetch Event (Offline-first)**

- **API calls** (`/api/...`): Network first → Cache fallback
- **Static assets**: Cache first → Network fallback

#### 4. **Background Sync**

```javascript
self.addEventListener("sync", (event) => {
  if (event.tag === "sync-requests") {
    // When back online, automatically submit queued requests
    syncPendingRequests();
  }
});
```

**Why?** Student requested commodities offline? App queues it locally and auto-submits when connected. No manual retry needed.

#### 5. **IndexedDB for Queue**

```javascript
// When offline, requests stored in IndexedDB:
{
  data: { items: [...], clinic_id: 3, preference: 'morning' },
  csrf: '<token>',
  timestamp: 1234567890
}
// When online, background sync retrieves and submits all.
```

---

## 3. BACKEND API (Django + Django REST Framework)

### Purpose

Provides **secure, scalable, anonymous data endpoints** for the frontend.

### Database Models & Their Purpose

#### A. **Student Model**

```python
class Student(AbstractUser):
    student_code: UUID  # Unique identifier (not their student ID)
    campus: str         # Which campus (optional)
    pin_hash: str       # bcrypt hash of 4-digit PIN
    stealth_mode: bool  # Remember their preference
```

**Why?**

- Extends Django's AbstractUser for optional authentication
- `student_code` is a UUID, NOT their real student ID (privacy)
- Pin-based access to requests (no email, no SMS required)

#### B. **PreventionMethod Model**

```python
class PreventionMethod(models.Model):
    name: str           # "Condom (Male)"
    category: str       # hiv | pregnancy | sti | dual
    effectiveness: str  # "98%"
    duration: str       # "Single use"
    how_to_use: str     # Instructions
    requires_clinic: bool # Do they need to visit?
```

**Why?**

- Single source of truth for prevention info
- Admin can update methods without code changes
- Searchable by category/name
- Cached by frontend for offline access

#### C. **CampusClinic Model**

```python
class CampusClinic(models.Model):
    name: str           # "UZ Health Centre"
    latitude/longitude  # For maps integration
    status: str         # open | busy | closed
    hours: str          # "Mon-Fri 8am-5pm"
    services: FK[]      # Types of commodities available
```

**Why?**

- Locatable via maps/directions
- Status updated by clinic staff (queue visibility)
- Services indicate what each clinic stocks

#### D. **CommodityRequest Model**

```python
class CommodityRequest(models.Model):
    reference: str      # "UZ-4231" (auto-generated)
    session_token: UUID # Session tracking (no auth needed)
    items: FK[]         # Requested commodities
    clinic: FK          # Pickup location
    status: str         # submitted → processing → ready → collected
    submitted_at: datetime
```

**Why?**

- Reference is **human-readable** (easier than UUID)
- Session token allows tracking **without login**
- Status workflow = transparency to students

#### E. **DecisionHubSession Model**

```python
class DecisionHubSession(models.Model):
    session_id: UUID
    situation: str      # Their life situation (q1)
    concern: str        # Their health concern (q2)
    privacy_level: str  # Their context (q3)
    plan_generated: str # JSON of recommendations
```

**Why?**

- Tracks which students use decision hub (anonymously)
- No PII stored; can be used for health planning analytics
- Aggregated data → insights for health services

### API Endpoints

```
GET  /api/methods/              # List all prevention methods
GET  /api/methods/?category=hiv  # Filter by category
GET  /api/methods/?q=condom      # Search by name

GET  /api/clinics/               # List all campus clinics
GET  /api/clinics/{id}/status_check/  # Real-time queue status

POST /api/requests/              # Submit commodity request
     Body: { items: [1,3], clinic: 2, collection_preference: 'morning' }
     Response: { reference: 'UZ-4231', session_token: '...' }

GET  /api/requests/track/        # Check request status
     Query: ?ref=UZ-4231&token=...
```

### Security & Privacy Features

#### 1. **Anonymous Sessions**

- No authentication required for most endpoints
- Each request gets a `session_token` for privacy-preserving tracking
- No personal data stored

#### 2. **Rate Limiting**

```python
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/day',  # Prevent spam/abuse without blocking legitimate use
    }
}
```

**Why?** Prevents abuse while not requiring authentication (which would break anonymity).

#### 3. **CORS (Cross-Origin Resource Sharing)**

```python
CORS_ALLOWED_ORIGINS = ["https://your-student-portal.uz.ac.zw"]
CORS_ALLOW_CREDENTIALS = True
```

**Why?** Frontend and backend may be on different domains; CORS allows secure communication.

#### 4. **HTTPS Only**

```python
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

**Why?** Encrypts all data in transit; prevents man-in-the-middle attacks.

#### 5. **No Session Cookies in JS**

```python
SESSION_COOKIE_HTTPONLY = True
```

**Why?** JavaScript can't steal session cookies; prevents XSS attacks.

---

## 4. MANIFEST.JSON

### Purpose

Registers the app as a **Progressive Web App** (PWA).

### Key Properties

```json
{
  "name": "MASCOT Health — Student Portal",
  "short_name": "MASCOT",
  "display": "standalone", // Runs like a native app
  "start_url": "/", // What loads when you tap the icon
  "theme_color": "#0f4c35", // Status bar color
  "icons": [
    {
      "src": "/icons/icon-192.png",
      "sizes": "192x192",
      "purpose": "any maskable"
    },
    {
      "src": "/icons/icon-512.png",
      "sizes": "512x512",
      "purpose": "any maskable"
    }
  ],
  "shortcuts": [
    { "name": "Decision Hub", "url": "/?panel=hub" } // Quick access to key features
  ],
  "categories": ["health", "education"]
}
```

**Why Each Field?**

- `display: standalone` → Hides browser UI; looks like a native app
- `theme_color` → Colors the status bar to match app
- `maskable` icons → Look good on devices with notches
- `shortcuts` → Jumpstart to specific features

---

## Data Flow Diagram

```
User Opens App
     ↓
Check Service Worker (SW)
     ├─ Already cached? Load from cache instantly
     └─ Not cached? Download + cache
     ↓
Frontend loads (HTML + Tailwind + JS)
     ↓
   Check Online Status
     ├─ ONLINE:
     │   ├─ Fetch prevention methods from API
     │   ├─ Fetch campus clinics from API
     │   ├─ Cache results
     │   └─ Display with fresh data
     │
     └─ OFFLINE:
         └─ Display cached data
             (app works perfectly!)
     ↓
User Interacts
     ├─ Views prevention methods (cached)
     ├─ Uses decision hub (local state)
     ├─ Requests commodities
     │   ├─ ONLINE: Submit immediately
     │   │   Response: Reference + session token
     │   └─ OFFLINE: Queue in IndexedDB
     │       Will auto-submit when back online
     │
     └─ Tracks request status
         ├─ ONLINE: Check API for latest status
         └─ OFFLINE: Show last known status
     ↓
Student Gets Commodity
     (Clinic notified; student collects discreetly)
```

---

## Technology Stack & Why Each Choice

| Layer             | Technology                         | Why?                                                |
| ----------------- | ---------------------------------- | --------------------------------------------------- |
| **Frontend**      | HTML5 + Vanilla JS                 | No framework overhead; lightweight                  |
| **Styling**       | Tailwind CSS                       | Utility-first; tiny final bundle                    |
| **Fonts**         | Google Fonts (Sora, Space Grotesk) | Modern, readable, free                              |
| **Icons**         | Inline SVG                         | No external requests; fast                          |
| **Offline**       | Service Worker                     | Native browser API; zero dependencies               |
| **Local Storage** | IndexedDB                          | Structured data; better than localStorage           |
| **Backend**       | Django + DRF                       | Mature, secure, excellent ORM                       |
| **Database**      | PostgreSQL                         | Reliable; good for analytics queries                |
| **Caching**       | Redis                              | Fast in-memory cache for clinic status, method list |
| **Server**        | Gunicorn + Nginx                   | Production-grade; minimal overhead                  |
| **Deployment**    | Docker + Kubernetes                | Scalable; easy updates                              |

---

## Privacy & Security Guarantees

### What We Track

- Anonymized decision hub usage (no names)
- Commodity request reference + status (no names)
- Aggregated stats (How many condoms requested? Peak times?)

### What We Don't Track

- ❌ Student names or IDs
- ❌ Email addresses
- ❌ Phone numbers
- ❌ Sexual orientation
- ❌ Health diagnoses
- ❌ Which specific commodities requested (only aggregated stats)
- ❌ Browsing history within the app

### Encryption

- All API calls over HTTPS (TLS 1.3)
- Session tokens are UUIDs (cryptographically random)
- PIN is bcrypt-hashed (one-way function)

---

## Deployment Checklist

- [ ] Buy SSL certificate (Let's Encrypt: free)
- [ ] Deploy Django backend to production server
- [ ] Configure CORS allowed origins
- [ ] Set up PostgreSQL with automatic backups
- [ ] Configure Redis for caching
- [ ] Deploy frontend to CDN or static host
- [ ] Register service worker and manifest
- [ ] Add PWA install prompts (optional)
- [ ] Monitor API rate limits and cache hits
- [ ] Test offline functionality on slow 3G
- [ ] Get clinic staff trained on request system
- [ ] Create admin dashboard for clinic staff

---

## FAQ for Stakeholders

**Q: Is it really anonymous?**  
A: Yes. Students don't need an email, phone, or student ID. They get a random reference code. Only the clinic staff (with the code) can see what was requested.

**Q: What if a student loses their PIN?**  
A: They can request a new reference code any time. Old one expires after 30 days.

**Q: Does it work without internet?**  
A: Yes. Prevention information, decision hub, and requests all work offline. Requests queue automatically and submit when online.

**Q: Why not use a native app?**  
A: PWAs work on any phone without app store. Plus, no one notices you installing a "web app"—less social stigma than a health app icon.

**Q: What if clinic staff abuse the reference codes?**  
A: Reference codes show only what was requested, not who. Clinic staff see "3 condoms + lube" but not "Sarah Jones requested...". Additionally, audit logs track all access.

---

## Next Steps

1. **Deploy Backend**: Set up production Django server with PostgreSQL
2. **Configure API**: Update CORS origins, SSL certificates
3. **Train Clinic Staff**: Show them how to process requests
4. **Market App**: QR code posters, student ambassador program
5. **Monitor**: Track usage, gather feedback, iterate

---

_MASCOT Health: Empowering students with knowledge, anonymity, and access._
