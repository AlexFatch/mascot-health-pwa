/**
 * MASCOT Health Service Worker
 * =============================
 * Implements offline-first PWA functionality with background sync.
 *
 * WHY?
 * - Students may have intermittent connectivity
 * - Data should load instantly from cache
 * - API calls sync when connection is available
 * - Form submissions queue and retry automatically
 */

const CACHE_NAME = "mascot-health-v1";
const STATIC_ASSETS = [
  "/",
  "/index.html",
  "/manifest.json",
  "https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700&family=Space+Grotesk:wght@300;400;500;600&display=swap",
  "https://cdn.tailwindcss.com",
];

/**
 * INSTALL EVENT
 * Pre-caches static assets when service worker is first installed.
 * This ensures the app shell loads instantly, even on first visit.
 */
self.addEventListener("install", (event) => {
  console.log("[SW] Installing, caching static assets...");
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => {
        console.log("[SW] Caching", STATIC_ASSETS.length, "assets");
        return cache.addAll(STATIC_ASSETS);
      })
      .then(() => {
        // Skip waiting — activate immediately
        console.log("[SW] Installed, skipping wait...");
        return self.skipWaiting();
      }),
  );
});

/**
 * ACTIVATE EVENT
 * Clean up old cache versions. Called when new SW is activated.
 * WHY? Previous versions may cache old methods/clinics that change.
 */
self.addEventListener("activate", (event) => {
  console.log("[SW] Activating, cleaning old caches...");
  event.waitUntil(
    caches
      .keys()
      .then((keys) => {
        const toDelete = keys.filter((k) => k !== CACHE_NAME);
        console.log(
          "[SW] Deleting",
          toDelete.length,
          "old cache(s):",
          toDelete,
        );
        return Promise.all(toDelete.map((k) => caches.delete(k)));
      })
      .then(() => {
        console.log("[SW] Claiming clients...");
        return self.clients.claim();
      }),
  );
});

/**
 * FETCH EVENT
 * Main offline-first logic.
 *
 * Strategy:
 * - API calls: network-first (always try fresh data first)
 * - Static assets: cache-first (fast, works offline)
 */
self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Don't cache browser extensions, dev tools, etc
  if (request.method !== "GET") {
    return;
  }

  // ===== API REQUESTS: NETWORK-FIRST =====
  // Always try to fetch fresh data, but fall back to cache if offline
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          // Good response — cache it for offline fallback
          if (
            response &&
            response.status === 200 &&
            response.type === "basic"
          ) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(request, clone);
            });
          }
          return response;
        })
        .catch((error) => {
          // Network failed — try cache
          console.log(
            "[SW] Network failed for",
            url.pathname,
            "— trying cache",
          );
          return caches.match(request).then((cached) => {
            if (cached) {
              console.log("[SW] Serving from cache:", url.pathname);
              return cached;
            }
            // No cache either — return offline response
            return new Response(
              JSON.stringify({ error: "Offline — no cached data available" }),
              { status: 503, headers: { "Content-Type": "application/json" } },
            );
          });
        }),
    );
    return;
  }

  // ===== STATIC ASSETS: CACHE-FIRST =====
  // Load from cache first (instant), then try network to update cache
  event.respondWith(
    caches
      .match(request)
      .then((cached) => {
        if (cached) {
          // In background, try to update cache with fresh version
          fetch(request)
            .then((response) => {
              if (response && response.status === 200) {
                caches
                  .open(CACHE_NAME)
                  .then((cache) => cache.put(request, response));
              }
            })
            .catch(() => {}); // Ignore network errors in background

          return cached;
        }

        // Not in cache — fetch from network
        return fetch(request).then((response) => {
          // Cache successful responses
          if (
            response &&
            response.status === 200 &&
            response.type === "basic"
          ) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
          }
          return response;
        });
      })
      .catch(() => {
        // Network failed and not in cache
        // Return offline placeholder based on request type
        if (request.destination === "image") {
          return new Response("<svg></svg>", {
            headers: { "Content-Type": "image/svg+xml" },
          });
        }
        return new Response("Offline", { status: 503 });
      }),
  );
});

/**
 * BACKGROUND SYNC
 * When device comes back online, automatically retry failed requests.
 * WHY? User submitted a commodity request while offline; auto-submit when connected.
 */
self.addEventListener("sync", (event) => {
  console.log("[SW] Background sync event:", event.tag);

  if (event.tag === "sync-requests") {
    // Sync pending commodity requests
    event.waitUntil(syncPendingRequests());
  }
});

/**
 * Sync pending requests stored in IndexedDB.
 * Called when device comes back online.
 */
async function syncPendingRequests() {
  console.log("[SW] Starting sync of pending requests...");
  try {
    const db = await openDB();
    const pending = await db.getAll("pending-requests");
    console.log("[SW] Found", pending.length, "pending requests");

    for (const req of pending) {
      try {
        console.log("[SW] Submitting pending request:", req.id);
        await fetch("/api/requests/", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": req.csrf,
          },
          body: JSON.stringify(req.data),
        });

        // Success — remove from queue
        await db.delete("pending-requests", req.id);
        console.log("[SW] Synced request", req.id);
      } catch (e) {
        console.log(
          "[SW] Sync failed for request",
          req.id,
          "— will retry later",
        );
      }
    }

    console.log("[SW] Sync complete");
    return true;
  } catch (e) {
    console.error("[SW] Sync error:", e);
    throw e; // Retry sync later
  }
}

/**
 * INDEXEDDB HELPER
 * Minimal IndexedDB wrapper for queuing requests while offline.
 */

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open("mascot-offline", 1);

    req.onupgradeneeded = (e) => {
      const db = e.target.result;
      if (!db.objectStoreNames.contains("pending-requests")) {
        db.createObjectStore("pending-requests", {
          keyPath: "id",
          autoIncrement: true,
        });
      }
    };

    req.onsuccess = (e) => {
      resolve(wrapDB(e.target.result));
    };

    req.onerror = () => {
      reject(new Error("Failed to open IndexedDB"));
    };
  });
}

function wrapDB(db) {
  return {
    /**
     * Get all records from a store.
     */
    getAll(storeName) {
      return new Promise((resolve, reject) => {
        const tx = db.transaction(storeName, "readonly");
        const store = tx.objectStore(storeName);
        const req = store.getAll();

        req.onsuccess = (e) => resolve(e.target.result);
        req.onerror = reject;
      });
    },

    /**
     * Add a record.
     */
    add(storeName, data) {
      return new Promise((resolve, reject) => {
        const tx = db.transaction(storeName, "readwrite");
        const store = tx.objectStore(storeName);
        const req = store.add(data);

        req.onsuccess = (e) => resolve(e.target.result);
        req.onerror = reject;
      });
    },

    /**
     * Delete a record.
     */
    delete(storeName, id) {
      return new Promise((resolve, reject) => {
        const tx = db.transaction(storeName, "readwrite");
        const store = tx.objectStore(storeName);
        const req = store.delete(id);

        req.onsuccess = resolve;
        req.onerror = reject;
      });
    },

    /**
     * Clear all records.
     */
    clear(storeName) {
      return new Promise((resolve, reject) => {
        const tx = db.transaction(storeName, "readwrite");
        const store = tx.objectStore(storeName);
        const req = store.clear();

        req.onsuccess = resolve;
        req.onerror = reject;
      });
    },
  };
}

/**
 * MESSAGE EVENT (Optional: for debugging/testing)
 * Listen for messages from the app and respond.
 */
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }

  if (event.data && event.data.type === "CLEAR_CACHE") {
    console.log("[SW] Clearing cache...");
    caches.delete(CACHE_NAME).then(() => {
      event.ports[0].postMessage({ success: true });
    });
  }
});
