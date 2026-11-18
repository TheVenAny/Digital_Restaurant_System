# Quick Start Guide - Digital Restaurant System

## 🚀 Fast Track: Get the System Running in 5 Minutes

### 1. Build & Start the Docker Containers

All container definitions live in `deploy/docker/compose.yaml` (API, worker, PostgreSQL, Redis).

**Option A — Run the full stack in Docker:**
```bash
cd deploy/docker

# Build the images and start every service (api, worker, postgres, redis)
docker compose up -d --build

# Apply database migrations inside the API container
docker compose exec api sh -c "cd migrations && alembic upgrade head"

# Seed test data inside the API container
docker compose exec api python -m app.seed_data

# Verify the API is up (host port 8000, bound to 127.0.0.1)
curl http://localhost:8000/api/v1/locations
```

Useful commands:
```bash
docker compose logs -f api     # Follow API logs
docker compose ps              # Check container status
docker compose down            # Stop containers (keeps database volume)
docker compose down -v         # Stop containers AND delete database data
```

> Ports can be overridden with env vars: `API_PORT`, `POSTGRES_PORT`, `REDIS_PORT`
> (e.g., `API_PORT=8001 docker compose up -d`).

**Option B — Docker for infrastructure only, backend on your machine:**
```bash
cd deploy/docker
docker compose up -d postgres redis
```

### 2. Start Backend API Locally (only for Option B)
```bash
cd backend/

# Apply migrations:
cd migrations
alembic upgrade head
cd ..

# Seed test data:
python3 -m app.seed_data

# Start the API server:
python3 -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Run the Flutter App

The Flutter app is in `client/flutter/` and reads the API URL from a
`--dart-define=API_BASE_URL=...` flag at build time. If you don't pass it, it
defaults to `http://localhost:8001/api/v1` — so always pass the flag explicitly
to match wherever your API is running (port 8000 in this guide).

```bash
cd client/flutter/
flutter pub get
```

**Web:**
```bash
flutter run -d web-server --dart-define=API_BASE_URL=http://localhost:8000/api/v1

#Chrome
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000/api/v1
```

**iOS Simulator** (macOS only; the simulator shares the host network, so `localhost` works):
```bash
flutter run -d ios --dart-define=API_BASE_URL=http://localhost:8000/api/v1
```

**Android Emulator** (use `10.0.2.2`, the emulator's alias for the host machine):
```bash
flutter run -d android --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

**Physical device (iOS or Android):** the device must reach your machine over
the LAN — replace `<YOUR_LAN_IP>` with your computer's IP (e.g., `192.168.1.50`):
```bash
flutter run --dart-define=API_BASE_URL=http://<YOUR_LAN_IP>:8000/api/v1
```
> Note: the Docker compose file binds the API to `127.0.0.1` only. For physical
> devices, either run the backend locally with `--host 0.0.0.0` (Option B) or
> change the `api` port mapping in `deploy/docker/compose.yaml` from
> `127.0.0.1:8000:8000` to `8000:8000`.

Tips:
```bash
flutter devices        # List available devices/emulators
flutter emulators      # List and launch Android emulators
open -a Simulator      # Launch the iOS Simulator (macOS)
```

---

## 🧪 Quick Testing Checklist

### Browser/CURL Tests
```bash
# 1. Test locations endpoint
curl http://localhost:8000/api/v1/locations
# Expected: 2 locations (Downtown Restaurant, Main Street Food Truck)

# 2. Test menu endpoint  
curl "http://localhost:8000/api/v1/locations/downtown-restaurant/menu"
# Expected: 3 items (Burger, Pizza, Salad) with options

# 3. Test another location's menu
curl "http://localhost:8000/api/v1/locations/main-truck/menu"
# Expected: 2 items (Burger available, Salad unavailable)
```

### Flutter App Tests
1. **Launch**: App shows "Downtown Restaurant" and "Main Street Food Truck" ✓
2. **Select Location**: Tap a location, menu loads below ✓
3. **Browse Menu**: See 3 items with descriptions and prices ✓
4. **Customize Item**: Tap **Customize** on the burger, choose a size and any optional toppings, then check the updated price before adding it. Add a burger with different toppings and check that each version has its own checkout line with its choices listed.
5. **Checkout**: Review order, tap "Place Order" ✓
6. **Payment**: Complete simulated payment ✓
7. **Tracking**: View order status (Preparing → Ready → Fulfilled) plus per-meal prep steps (Gathering ingredients → Preparing meal → Finishing up → Packaging meal) with each meal's own estimated times ✓
   On smaller screens, scroll down to **Meal preparation**. Use **Refresh order status** in the top bar to get the latest update.

---

## 📊 Database Status

**21 Tables Created:**
- ✅ Locations (2 records)
- ✅ Menu Items (3 records)
- ✅ Ingredients (12 records)
- ✅ Menu-Item Locations (5 relationships)
- ✅ Menu-Ingredients (10 relationships)
- ✅ Orders (ready to receive)
- ✅ Order Items (ready to receive)
- ✅ Payments (ready to receive)
- ✅ Customers (ready for registration)
- ✅ Rewards (ready for loyalty)
- ✅ Inventory Balances (ready for tracking)
- Plus 10+ infrastructure/audit tables

**To inspect the database:**
```bash
psql postgresql://restaurant:restaurant@localhost:5432/restaurant
\dt  # List all tables
SELECT * FROM locations;  # View locations
SELECT * FROM menu_items;  # View menu
SELECT * FROM ingredients;  # View ingredients
```

---

## 🔧 Troubleshooting

### Placing an order fails with a CORS or API transport error
An unhandled API error can appear as a CORS error in the browser. Check
`docker compose logs --tail=100 api` from `deploy/docker/` for the underlying
error. After updating the backend, rebuild the API image and apply migrations:
```bash
docker compose build api
docker compose run --rm --no-deps api sh -c "cd migrations && alembic upgrade head"
docker compose up -d --no-deps api
```
These commands preserve the database volume; reseeding is not required.

### "Connection refused" on API
**Solution**: Start the API server
```bash
cd backend
python3 -m uvicorn app.main:app --reload
```

### "No locations found" in app
**Solution**: Verify test data was seeded
```bash
cd backend
python3 -m app.seed_data
```

### "Database connection error"
**Solution**: Ensure PostgreSQL is running
```bash
cd deploy/docker
docker compose up -d postgres redis
# Wait 5 seconds for database to start
```

### Flutter app can't reach the API
**Solution**: The app's API URL is baked in at build time via
`--dart-define=API_BASE_URL=...` (default: `http://localhost:8001/api/v1`).
1. Verify the API is reachable from a terminal: `curl http://localhost:8000/api/v1/locations`
2. Re-run the app with the correct URL for your platform (see "Run the Flutter App" above — Android emulators need `10.0.2.2`, physical devices need your LAN IP)
3. A hot reload is NOT enough after changing `--dart-define` — do a full restart

### Flutter app shows "null"
**Solution**: This was the original issue - now fixed! If still occurring:
1. Verify API is returning data: `curl http://localhost:8000/api/v1/locations`
2. Check database has data: `psql ... -c "SELECT COUNT(*) FROM locations;"`
3. Restart Flutter app with hot reload

---

## 📁 Important Files for Quick Reference

### Frontend
- **app.dart** - Main Flutter app with 4 order stages (1248 lines)
  - Implements: Menu browsing → Checkout → Payment → Tracking
  - Location: `client/flutter/lib/app.dart`
- **api_config.dart** - API URL configuration (`API_BASE_URL` dart-define)
  - Location: `client/flutter/lib/shared/data/api_config.dart`

### Backend
- **seed_data.py** - Populates test data
  - Location: `backend/app/seed_data.py`
  - Run: `python3 -m app.seed_data`

- **main.py** - FastAPI application
  - Location: `backend/app/main.py`
  - Run: `python3 -m uvicorn app.main:app --reload`

### Database
- **20261108_01_orders_domain.py** - Orders migration (NEW)
  - Location: `backend/migrations/versions/20261108_01_orders_domain.py`

- **alembic.ini** - Migration configuration
  - Location: `backend/migrations/alembic.ini`

---

## 🎯 Order Flow in App.dart

```
START
  ↓
[Menu Browsing]
  • Load locations
  • Select location → Load its menu
  • Display items with prices & options
  ↓
[Checkout]
  • Add items (Burger, Pizza, Salad)
  • Customize with options (Size, Toppings, Dressing)
  • Real-time price calculation
  • Review cart
  ↓
[Payment Processing]
  • Enter payment details (simulated)
  • Generate idempotency key
  • Submit order with X-Order-Access-Token
  ↓
[Order Tracking]
  • View order status
  • Track each meal through its prep steps
    (Gathering ingredients → Preparing meal → Finishing up → Packaging meal)
  • Each meal has unique estimated times per step
  • Poll for updates
  • Show estimated time
  ↓
END (Order Fulfilled)
```

---

## 📈 What Works Now

✅ Flutter app loads without crashes  
✅ Locations display correctly  
✅ Menu items load with real options  
✅ Customizations calculate prices correctly  
✅ Orders can be submitted  
✅ Order tracking shows status  
✅ Every meal purchase is tracked through four prep steps with per-meal estimated times  
✅ No null value errors  
✅ API serves real test data  
✅ Database properly structured  

---

## 🚫 Known Limitations (Intentional)

- Payment processing is simulated (not real credit cards)
- Order status updates are fixed sequences (not real-time from backend)
- Inventory management UI not yet implemented
- Customer authentication is basic/simulated
- Rewards system exists in DB but not integrated to UI

These are features for phase 3+ development.

---

## 📞 Support

If the system isn't working:

1. **Check API is running**: `curl http://localhost:8000/api/v1/locations`
2. **Check database has data**: 
   ```bash
   psql postgresql://restaurant:restaurant@localhost:5432/restaurant
   SELECT COUNT(*) FROM locations;  -- Should be 2
   ```
3. **Check Flutter can connect**: Look at debug output for HTTP errors
4. **Re-seed if needed**: `python3 -m app.seed_data`

**All errors should be resolved now. System is ready to use! ✅**
