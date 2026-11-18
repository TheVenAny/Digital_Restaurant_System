"""Update locations with required fulfillment configuration."""

from app.db.config import get_database_url
from app.db.session import SessionLocal
from app.domain.locations import Location
from sqlalchemy import create_engine


def update_locations() -> None:
    """Update existing locations with fulfillment configuration."""
    database_url = get_database_url()
    engine = create_engine(database_url, future=True)

    with SessionLocal(bind=engine) as session:
        print("\n📍 Updating locations with fulfillment configuration...")
        
        # Update restaurant
        restaurant = session.get(Location, "downtown-restaurant")
        if restaurant:
            restaurant.service_modes = ["pickup", "delivery"]
            restaurant.timezone = "America/Chicago"
            restaurant.delivery_radius_km = 5.0
            restaurant.capacity_per_slot = 20
            restaurant.hours = {
                "monday": [{"open": "09:00", "close": "22:00"}],
                "tuesday": [{"open": "09:00", "close": "22:00"}],
                "wednesday": [{"open": "09:00", "close": "22:00"}],
                "thursday": [{"open": "09:00", "close": "22:00"}],
                "friday": [{"open": "09:00", "close": "23:00"}],
                "saturday": [{"open": "10:00", "close": "23:00"}],
                "sunday": [{"open": "10:00", "close": "21:00"}],
            }
            print("  ✓ Updated Downtown Restaurant")
        
        # Update food truck
        truck = session.get(Location, "main-truck")
        if truck:
            truck.service_modes = ["pickup"]
            truck.timezone = "America/Chicago"
            truck.capacity_per_slot = 10
            truck.hours = {
                "monday": [{"open": "11:00", "close": "20:00"}],
                "tuesday": [{"open": "11:00", "close": "20:00"}],
                "wednesday": [{"open": "11:00", "close": "20:00"}],
                "thursday": [{"open": "11:00", "close": "20:00"}],
                "friday": [{"open": "11:00", "close": "21:00"}],
                "saturday": [{"open": "12:00", "close": "21:00"}],
                "sunday": [{"open": "12:00", "close": "20:00"}],
            }
            print("  ✓ Updated Main Street Food Truck")
        
        session.commit()
        print("\n✅ Locations updated successfully!")


if __name__ == "__main__":
    try:
        update_locations()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
