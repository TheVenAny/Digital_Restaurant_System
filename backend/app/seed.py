"""Seed script to initialize the database with test locations and menu items."""

from datetime import timedelta

from app.db.base import Base
from app.db.config import get_database_url
from app.db.session import SessionLocal
from app.domain.common import utcnow
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def seed_database(session: Session) -> None:
    """Create initial test data in the database."""
    now = utcnow()

    # Create locations
    restaurant = Location(
        id="downtown-restaurant",
        name="Downtown Restaurant",
        type="restaurant",
        service_availability="open",
        latitude=41.8781,
        longitude=-87.6298,
        active=True,
    )

    food_truck = Location(
        id="main-truck",
        name="Main Street Food Truck",
        type="food_truck",
        service_availability="open",
        latitude=41.8835,
        longitude=-87.6200,
        location_updated_at=now - timedelta(minutes=25),
        active=True,
    )

    session.add_all([restaurant, food_truck])
    session.flush()

    # Create menu items
    burger = MenuItem(
        id="burger-01",
        name="Classic Burger",
        description="Juicy beef burger with lettuce, tomato, and special sauce",
        price_minor=1099,
        currency="USD",
        available=True,
        dietary_attributes=["contains_gluten", "contains_sesame"],
        nutrition={"calories": 450, "protein_g": 25, "carbs_g": 45},
        allergen_information="Contains: Gluten, Sesame, Soy",
        options=[
            {
                "id": "size",
                "name": "Size",
                "required": True,
                "selections": [
                    {"id": "single", "name": "Single", "price_delta_minor": 0},
                    {"id": "double", "name": "Double", "price_delta_minor": 350},
                ],
            },
            {
                "id": "toppings",
                "name": "Toppings",
                "required": False,
                "selections": [
                    {"id": "bacon", "name": "Bacon", "price_delta_minor": 150},
                    {"id": "cheese", "name": "Extra Cheese", "price_delta_minor": 100},
                    {
                        "id": "avocado",
                        "name": "Avocado",
                        "price_delta_minor": 200,
                    },
                ],
            },
        ],
    )

    pizza = MenuItem(
        id="pizza-01",
        name="Margherita Pizza",
        description="Fresh tomato, mozzarella, and basil on wood-fired crust",
        price_minor=1399,
        currency="USD",
        available=True,
        dietary_attributes=["contains_gluten"],
        nutrition={"calories": 320, "protein_g": 12, "carbs_g": 48},
        allergen_information="Contains: Gluten, Dairy, Sesame",
        options=[
            {
                "id": "size",
                "name": "Size",
                "required": True,
                "selections": [
                    {"id": "small", "name": "Small (10in)", "price_delta_minor": 0},
                    {"id": "large", "name": "Large (14in)", "price_delta_minor": 500},
                ],
            }
        ],
    )

    salad = MenuItem(
        id="salad-01",
        name="Garden Salad",
        description="Mixed greens with seasonal vegetables and vinaigrette",
        price_minor=799,
        currency="USD",
        available=True,
        dietary_attributes=["vegan", "gluten_free"],
        nutrition={"calories": 150, "protein_g": 8, "carbs_g": 20},
        allergen_information="None",
        options=[
            {
                "id": "dressing",
                "name": "Dressing",
                "required": True,
                "selections": [
                    {"id": "vinaigrette", "name": "Balsamic Vinaigrette", "price_delta_minor": 0},
                    {"id": "ranch", "name": "Ranch", "price_delta_minor": 0},
                    {"id": "thai", "name": "Spicy Thai", "price_delta_minor": 0},
                ],
            }
        ],
    )

    session.add_all([burger, pizza, salad])
    session.flush()

    # Link menu items to locations
    # Restaurant has all items
    restaurant_burger = MenuItemLocation(
        menu_item_id=burger.id,
        location_id=restaurant.id,
        available=True,
        price_minor=1099,
        currency="USD",
    )
    restaurant_pizza = MenuItemLocation(
        menu_item_id=pizza.id,
        location_id=restaurant.id,
        available=True,
        price_minor=1399,
        currency="USD",
    )
    restaurant_salad = MenuItemLocation(
        menu_item_id=salad.id,
        location_id=restaurant.id,
        available=True,
        price_minor=799,
        currency="USD",
    )

    # Food truck has burger and salad
    truck_burger = MenuItemLocation(
        menu_item_id=burger.id,
        location_id=food_truck.id,
        available=True,
        price_minor=1199,  # Higher price at truck
        currency="USD",
    )
    truck_salad = MenuItemLocation(
        menu_item_id=salad.id,
        location_id=food_truck.id,
        available=False,  # Out of stock
        price_minor=899,
        currency="USD",
    )

    session.add_all(
        [
            restaurant_burger,
            restaurant_pizza,
            restaurant_salad,
            truck_burger,
            truck_salad,
        ]
    )
    session.commit()
    print("✓ Database seeded successfully!")
    print(f"  - 2 locations created")
    print(f"  - 3 menu items created")


if __name__ == "__main__":
    # Initialize database engine
    database_url = get_database_url()
    engine = create_engine(database_url, future=True)

    # Create all tables
    Base.metadata.create_all(engine)
    print(f"Database: {database_url}")

    # Seed data
    with SessionLocal(bind=engine) as session:
        seed_database(session)
