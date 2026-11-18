"""Complete seed script to initialize the database with test data."""

from datetime import timedelta

from app.db.base import Base
from app.db.config import get_database_url
from app.db.session import SessionLocal
from app.domain.common import utcnow
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation, MenuIngredient
from app.domain.inventory.models import Ingredient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session


def seed_database(session: Session) -> None:
    """Create initial test data in the database."""
    now = utcnow()

    print("\n📍 Creating locations...")
    # Create locations
    restaurant = Location(
        id="downtown-restaurant",
        name="Downtown Restaurant",
        type="restaurant",
        service_availability="open",
        latitude=41.8781,
        longitude=-87.6298,
        active=True,
        service_modes=["pickup", "delivery"],
        timezone="America/Chicago",
        delivery_radius_km=5.0,
        capacity_per_slot=20,
        hours={
            "monday": [{"open": "09:00", "close": "22:00"}],
            "tuesday": [{"open": "09:00", "close": "22:00"}],
            "wednesday": [{"open": "09:00", "close": "22:00"}],
            "thursday": [{"open": "09:00", "close": "22:00"}],
            "friday": [{"open": "09:00", "close": "23:00"}],
            "saturday": [{"open": "10:00", "close": "23:00"}],
            "sunday": [{"open": "10:00", "close": "21:00"}],
        },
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
        service_modes=["pickup"],
        timezone="America/Chicago",
        capacity_per_slot=10,
        hours={
            "monday": [{"open": "11:00", "close": "20:00"}],
            "tuesday": [{"open": "11:00", "close": "20:00"}],
            "wednesday": [{"open": "11:00", "close": "20:00"}],
            "thursday": [{"open": "11:00", "close": "20:00"}],
            "friday": [{"open": "11:00", "close": "21:00"}],
            "saturday": [{"open": "12:00", "close": "21:00"}],
            "sunday": [{"open": "12:00", "close": "20:00"}],
        },
    )

    session.add_all([restaurant, food_truck])
    session.flush()
    print(f"  ✓ Created {len([restaurant, food_truck])} locations")

    print("\n🍔 Creating ingredients...")
    # Create ingredients for inventory management
    now = utcnow()
    now_str = now.isoformat() if hasattr(now, 'isoformat') else str(now)
    
    beef_patty = Ingredient(
        id="beef-patty",
        name="Beef Patty (1/4 lb)",
        unit_of_measure="piece",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )
    
    burger_bun = Ingredient(
        id="burger-bun",
        name="Burger Bun",
        unit="piece",
    )
    
    lettuce = Ingredient(
        id="lettuce",
        name="Lettuce",
        unit="leaf",
    )
    
    tomato = Ingredient(
        id="tomato",
        name="Tomato",
        unit="slice",
    )
    
    cheese = Ingredient(
        id="cheese",
        name="Cheese Slice",
        unit="piece",
    )
    
    bacon = Ingredient(
        id="bacon",
        name="Bacon Strip",
        unit="piece",
    )
    
    pizza_dough = Ingredient(
        id="pizza-dough",
        name="Pizza Dough Base",
        unit="piece",
    )
    
    mozzarella = Ingredient(
        id="mozzarella",
        name="Mozzarella Cheese",
        unit="gram",
    )
    
    tomato_sauce = Ingredient(
        id="tomato-sauce",
        name="Pizza Sauce",
        unit="ml",
    )
    
    basil = Ingredient(
        id="basil",
        name="Fresh Basil",
        unit="leaf",
    )
    
    mixed_greens = Ingredient(
        id="mixed-greens",
        name="Mixed Greens",
        unit="gram",
    )
    
    vinaigrette = Ingredient(
        id="vinaigrette",
        name="Balsamic Vinaigrette",
        unit="ml",
    )

    ingredients = [
        beef_patty, burger_bun, lettuce, tomato, cheese, bacon,
        pizza_dough, mozzarella, tomato_sauce, basil,
        mixed_greens, vinaigrette
    ]
    session.add_all(ingredients)
    session.flush()
    print(f"  ✓ Created {len(ingredients)} ingredients")

    print("\n📋 Creating menu items...")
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

    items = [burger, pizza, salad]
    session.add_all(items)
    session.flush()
    print(f"  ✓ Created {len(items)} menu items")

    print("\n🔗 Linking menu items to ingredients...")
    # Link menu items to ingredients
    menu_ingredients = [
        # Burger ingredients
        MenuIngredient(menu_item_id=burger.id, ingredient_id=beef_patty.id),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=burger_bun.id),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=lettuce.id),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=tomato.id),
        
        # Pizza ingredients
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=pizza_dough.id),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=mozzarella.id),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=tomato_sauce.id),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=basil.id),
        
        # Salad ingredients
        MenuIngredient(menu_item_id=salad.id, ingredient_id=mixed_greens.id),
        MenuIngredient(menu_item_id=salad.id, ingredient_id=tomato.id),
    ]
    session.add_all(menu_ingredients)
    session.flush()
    print(f"  ✓ Created {len(menu_ingredients)} menu-ingredient links")

    print("\n📍 Linking menu items to locations...")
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

    menu_location_links = [
        restaurant_burger, restaurant_pizza, restaurant_salad,
        truck_burger, truck_salad,
    ]
    session.add_all(menu_location_links)
    session.flush()
    print(f"  ✓ Created {len(menu_location_links)} menu-location links")

    session.commit()
    print("\n✅ Database seeded successfully!")
    print(f"   • 2 locations created")
    print(f"   • 3 menu items created")
    print(f"   • 12 ingredients created")
    print(f"   • 10 menu-ingredient links created")
    print(f"   • 5 menu-location links created")


if __name__ == "__main__":
    import os
    
    # Initialize database engine
    database_url = get_database_url()
    print(f"\n🗄️  Database URL: {database_url}")
    
    engine = create_engine(database_url, future=True)

    try:
        # Create all tables from Base
        print("\n📊 Creating database tables...")
        Base.metadata.create_all(engine)
        print("✓ Database tables created")

        # Seed data
        print("\n🌱 Seeding database with test data...")
        with SessionLocal(bind=engine) as session:
            seed_database(session)
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
