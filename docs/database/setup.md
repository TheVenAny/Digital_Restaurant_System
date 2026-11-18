# Database Setup & Test Data Population Guide

This guide follows the [Quick Start](../../QUICK_START.md). Apply migrations before seeding; the API does not seed the database on startup.

## Option A: Run the Full Stack in Docker (Recommended)

From the repository root, build and start the API, worker, PostgreSQL, and Redis. Then run migrations and seed the database inside the API container:

```bash
cd deploy/docker
docker compose up -d --build
docker compose exec api sh -c 'cd migrations && alembic upgrade head'
docker compose exec api python -m app.seed_data
```

The seed command creates 2 locations, 3 menu items, 12 ingredients, 10 menu-ingredient links, 5 menu-location links, and 24 inventory balances.

### Start from scratch after editing seed data

The Docker image contains a copy of the backend, so edits to [seed_data.py](../../backend/app/seed_data.py) do not reach the running container until you rebuild the API image. To rebuild without deleting database data, run `docker compose up -d --build api` from `deploy/docker`.

Rebuilding does not update rows already in PostgreSQL. The seed script inserts rows with fixed IDs, so rerunning it against an already-seeded database can fail with duplicate-key errors. If you need to keep existing data, update the affected rows in place instead.

**Warning:** Only reset a disposable local Compose database. `docker compose down -v` deletes the project’s PostgreSQL volume and all its data, including test orders. Do not use this workflow against a shared or external database.

To reset the local database and load the edited seed data, run these commands from `deploy/docker`, proceeding only after each command succeeds:

```bash
docker compose down -v
docker compose up -d --build
docker compose exec api sh -c 'cd migrations && alembic upgrade head'
docker compose exec api python -m app.seed_data
```

Verify the changes using the [API checks below](#verify-setup).

## Option B: Run PostgreSQL and Redis in Docker, API Locally

From the repository root:

```bash
cd deploy/docker
docker compose up -d postgres redis
```

In a terminal at the repository root, set up the backend environment if needed:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
python3 -m pip install -e .
```

Then, from `backend`:

```bash
(cd migrations && alembic upgrade head)
python3 -m app.seed_data
python3 -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

If you change the default database connection settings, set `DATABASE_URL` for the local backend before running migrations, seeding, and starting the API.

### Alternative: Use a native PostgreSQL installation

If you already have PostgreSQL 16+ installed locally, create the development database and user in `psql` instead of starting the Compose `postgres` service. Keep Redis running, and use the same local backend commands as in Option B.

```bash
sudo -u postgres psql
```

```sql
CREATE USER restaurant WITH PASSWORD 'restaurant';
CREATE DATABASE restaurant OWNER restaurant;
GRANT ALL PRIVILEGES ON DATABASE restaurant TO restaurant;
\q
```

## Troubleshooting

### "unexpected null value" Error
This typically means:
1. Database is empty (no locations/menu items)
2. The API is trying to load data that doesn't exist

**Solution**: Check the locations and menu endpoints below. If the database is empty, run the seed command for your setup option.

### PostgreSQL Connection Error
```
Error: could not translate host name "localhost" to address
```

**Solution**: 
- Check if PostgreSQL is running: `sudo systemctl status postgresql`
- Start it if needed: `sudo systemctl start postgresql`
- Or use Docker Compose for automatic setup

### Migration Error
```
NoReferencedTableError: Foreign key could not find table
```

**Solution**: Apply migrations using the command for your setup option before seeding. Do not use `Base.metadata.create_all()` as a substitute for migrations.

## Verify Setup

Check locations and the location-specific menu separately. The locations endpoint does not show changes to menu items, prices, or options.

```bash
curl http://localhost:8000/api/v1/locations
curl http://localhost:8000/api/v1/locations/downtown-restaurant/menu
```

To check the applied and latest migration revisions, use the commands for your setup:

**Option A** (from `deploy/docker`):

```bash
docker compose exec api sh -c 'cd migrations && alembic current && alembic heads'
```

**Option B** (from `backend`):

```bash
(cd migrations && alembic current && alembic heads)
```

## Test Data Included

After seeding, you'll have:

### Locations (2)
1. **Downtown Restaurant** (restaurant type)
   - Pickup and delivery within a 5 km radius, with capacity for 20 orders per slot
   - Has all 3 menu items available

2. **Main Street Food Truck** (food_truck type)
   - Pickup only, with capacity for 10 orders per slot
   - Has burger (available) and salad (unavailable/out of stock)

Both locations have weekly business hours in the `America/Chicago` time zone. On an already-seeded Docker database, you can apply these fulfillment settings without a reset by running `docker compose exec api python -m app.update_locations` from `deploy/docker`. That command overwrites the existing fulfillment settings for the two locations.

### Menu Items (3)
1. **Classic Burger** - $10.99
   - Options: Size (single/double), Toppings, and Extras (bacon/cheese/avocado)
   - Has 4 ingredients

2. **Margherita Pizza** - $13.99
   - Options: Size (small/large) and Toppings
   - Has 4 ingredients

3. **Garden Salad** - $7.99
   - Options: Dressing (vinaigrette/ranch/Thai)
   - Has 2 ingredients

### Ingredients (12)
- Beef Patty
- Burger Bun
- Lettuce
- Tomato
- Cheese Slice
- Bacon Strip
- Pizza Dough Base
- Mozzarella Cheese
- Pizza Sauce
- Fresh Basil
- Mixed Greens
- Balsamic Vinaigrette

Each ingredient has an initial inventory balance at both locations.

## Test the System

### Using Flutter App
1. Start the API using Option A or Option B above
2. Run the Flutter app pointing to localhost:8000
3. Navigate to "Customer"
4. Select "Downtown Restaurant"
5. Browse menu - should show 3 items
6. Add items to cart
7. Checkout and place an order

### Using curl
```bash
# Place an order
curl -X POST http://localhost:8000/api/v1/orders \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-$(date +%s)" \
  -d '{
    "locationId": "downtown-restaurant",
    "fulfillmentMethod": "pickup",
    "items": [
      {"menuItemId": "burger-01", "quantity": 1, "optionIds": ["size:single"]}
    ]
  }'
```

## Common Issues & Solutions

### Issue: Flutter shows "No locations available"
**Cause**: Database is empty or API not connected
**Solution**:
1. Check `curl http://localhost:8000/api/v1/locations`. If it returns an empty list on a fresh database, run the seed command for your setup option.
2. Check the API is running: `curl http://localhost:8000/api/v1/health`.
3. Check that the API, migrations, and seed script use the same `DATABASE_URL`.

### Issue: Menu items have null values
**Cause**: MenuItemLocation not created properly
**Solution**: Ensure seed script ran completely and check for SQL errors

### Issue: Migration conflicts
**Cause**: Multiple migration files or partial migrations applied
**Solution**: Check migration status before attempting a reset. If you can discard the local Compose database, follow the [start-from-scratch instructions](#start-from-scratch-after-editing-seed-data).

## Running Tests

After seeding, you can run integration tests:

```bash
cd backend
python3 -m pytest tests/ -v
```

## Development Workflow

- **First-time setup:** Follow Option A or Option B above.
- **Daily development:** Start your services without removing volumes or rerunning the seed script.
- **Schema changes:** From `backend/migrations`, create a migration with `alembic revision --autogenerate -m "description"`. Apply it using your setup option's migration command.
- **Seed changes:** Follow the [start-from-scratch instructions](#start-from-scratch-after-editing-seed-data) for a disposable database, or update existing rows in place to preserve data.

## Next Steps

After database is seeded:
1. Run the Flutter app
2. Test order placement and tracking
3. Check API responses
4. Verify WebSocket connections
5. Test with payment sandbox

---

For issues or questions, check the error message carefully - it usually indicates what's missing or what failed.
