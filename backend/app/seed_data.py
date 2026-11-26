"""Complete seed script to initialize the database with test data."""

from datetime import timedelta

from sqlalchemy import create_engine

from app.acceptance_customer import provision_acceptance_customer
from app.db.config import get_database_url
from app.db.session import SessionLocal
from app.domain.common import utc_isoformat, utcnow
from app.domain.inventory.models import Ingredient, InventoryBalance
from app.domain.locations import Location
from app.domain.menu import MenuIngredient, MenuItem, MenuItemLocation
from app.domain.staff import Permission, Role, StaffAccount, StaffLocation


def seed_database(session) -> None:
    """Create initial test data in the database."""
    now = utcnow()
    now_str = utc_isoformat()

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
        delivery_radius_km=25.0,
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

    main_truck = Location(
        id="main-truck",
        name="Main Street Food Truck",
        type="food_truck",
        service_availability="open",
        latitude=41.8835,
        longitude=-87.6200,
        location_updated_at=now - timedelta(minutes=5),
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

    riverfront_truck = Location(
        id="riverfront-truck",
        name="Riverfront Food Truck",
        type="food_truck",
        service_availability="open",
        latitude=41.8892,
        longitude=-87.6168,
        location_updated_at=now - timedelta(minutes=3),
        active=True,
        service_modes=["pickup"],
        timezone="America/Chicago",
        capacity_per_slot=8,
        hours={
            "monday": [{"open": "10:30", "close": "19:30"}],
            "tuesday": [{"open": "10:30", "close": "19:30"}],
            "wednesday": [{"open": "10:30", "close": "19:30"}],
            "thursday": [{"open": "10:30", "close": "19:30"}],
            "friday": [{"open": "10:30", "close": "20:30"}],
            "saturday": [{"open": "11:00", "close": "20:30"}],
            "sunday": [{"open": "11:00", "close": "19:00"}],
        },
    )

    locations = [restaurant, main_truck, riverfront_truck]
    session.add_all(locations)
    session.flush()
    print(f"  ✓ Created {len(locations)} locations")

    print("\n🍔 Creating ingredients...")
    # Create ingredients for inventory management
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
        unit_of_measure="piece",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    lettuce = Ingredient(
        id="lettuce",
        name="Lettuce",
        unit_of_measure="leaf",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    tomato = Ingredient(
        id="tomato",
        name="Tomato",
        unit_of_measure="slice",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    cheese = Ingredient(
        id="cheese",
        name="Cheese Slice",
        unit_of_measure="piece",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    bacon = Ingredient(
        id="bacon",
        name="Bacon Strip",
        unit_of_measure="piece",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    pizza_dough = Ingredient(
        id="pizza-dough",
        name="Pizza Dough Base",
        unit_of_measure="piece",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    mozzarella = Ingredient(
        id="mozzarella",
        name="Mozzarella Cheese",
        unit_of_measure="gram",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    tomato_sauce = Ingredient(
        id="tomato-sauce",
        name="Pizza Sauce",
        unit_of_measure="ml",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    basil = Ingredient(
        id="basil",
        name="Fresh Basil",
        unit_of_measure="leaf",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    mixed_greens = Ingredient(
        id="mixed-greens",
        name="Mixed Greens",
        unit_of_measure="gram",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    vinaigrette = Ingredient(
        id="vinaigrette",
        name="Balsamic Vinaigrette",
        unit_of_measure="ml",
        active=True,
        created_at=now_str,
        updated_at=now_str,
    )

    ingredients = [
        beef_patty,
        burger_bun,
        lettuce,
        tomato,
        cheese,
        bacon,
        pizza_dough,
        mozzarella,
        tomato_sauce,
        basil,
        mixed_greens,
        vinaigrette,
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
        active=True,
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
                "name": "Build Your Burger",
                "required": False,
                "maxSelections": 4,
                "selections": [
                    {"id": "lettuce", "name": "Lettuce", "price_delta_minor": 0},
                    {"id": "tomato", "name": "Tomato", "price_delta_minor": 0},
                    {
                        "id": "onions",
                        "name": "Onions",
                        "price_delta_minor": 0,
                    },
                    {
                        "id": "pickles",
                        "name": "Pickles",
                        "price_delta_minor": 0,
                    },
                ],
            },
            {
                "id": "extras",
                "name": "Extras",
                "required": False,
                "maxSelections": 3,
                "selections": [
                    {"id": "bacon", "name": "Bacon", "price_delta_minor": 150},
                    {"id": "cheese", "name": "Extra Cheese", "price_delta_minor": 100},
                    {
                        "id": "avocado",
                        "name": "Avocado",
                        "price_delta_minor": 200,
                    },
                    {
                        "id": "grilled_onions",
                        "name": "Grilled Onions",
                        "price_delta_minor": 50,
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
        active=True,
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
            },
            {
                "id": "toppings",
                "name": "Toppings",
                "required": False,
                "maxSelections": 3,
                "selections": [
                    {"id": "bacon", "name": "Bacon", "price_delta_minor": 150},
                    {"id": "cheese", "name": "Extra Cheese", "price_delta_minor": 100},
                    {"id": "pepperoni", "name": "Pepperoni", "price_delta_minor": 100},
                    {"id": "sausage", "name": "Sausage", "price_delta_minor": 100},
                    {"id": "mushrooms", "name": "Mushrooms", "price_delta_minor": 100},
                    {"id": "olives", "name": "Olives", "price_delta_minor": 100},
                    {"id": "peppers", "name": "Peppers", "price_delta_minor": 100},
                    {"id": "pineapple", "name": "Pineapple", "price_delta_minor": 100},
                    {"id": "ground_beef", "name": "Ground Beef", "price_delta_minor": 100},
                ],
            },
        ],
    )

    salad = MenuItem(
        id="salad-01",
        name="Garden Salad",
        description="Mixed greens with seasonal vegetables and vinaigrette",
        price_minor=799,
        currency="USD",
        active=True,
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
    # Link menu items to ingredients with quantities
    menu_ingredients = [
        # Burger ingredients
        MenuIngredient(menu_item_id=burger.id, ingredient_id=beef_patty.id, quantity=1),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=burger_bun.id, quantity=1),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=lettuce.id, quantity=2),
        MenuIngredient(menu_item_id=burger.id, ingredient_id=tomato.id, quantity=2),
        # Pizza ingredients
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=pizza_dough.id, quantity=1),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=mozzarella.id, quantity=200),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=tomato_sauce.id, quantity=100),
        MenuIngredient(menu_item_id=pizza.id, ingredient_id=basil.id, quantity=3),
        # Salad ingredients
        MenuIngredient(menu_item_id=salad.id, ingredient_id=mixed_greens.id, quantity=150),
        MenuIngredient(menu_item_id=salad.id, ingredient_id=tomato.id, quantity=2),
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

    # Main Street truck has burger and an intentionally unavailable salad.
    main_truck_burger = MenuItemLocation(
        menu_item_id=burger.id,
        location_id=main_truck.id,
        available=True,
        price_minor=1199,  # Higher price at truck
        currency="USD",
    )
    main_truck_salad = MenuItemLocation(
        menu_item_id=salad.id,
        location_id=main_truck.id,
        available=False,  # Out of stock
        price_minor=899,
        currency="USD",
    )

    # Riverfront has its own prices and availability, independent of Main Street.
    riverfront_truck_pizza = MenuItemLocation(
        menu_item_id=pizza.id,
        location_id=riverfront_truck.id,
        available=True,
        price_minor=1499,
        currency="USD",
    )
    riverfront_truck_salad = MenuItemLocation(
        menu_item_id=salad.id,
        location_id=riverfront_truck.id,
        available=False,
        price_minor=849,
        currency="USD",
    )

    menu_location_links = [
        restaurant_burger,
        restaurant_pizza,
        restaurant_salad,
        main_truck_burger,
        main_truck_salad,
        riverfront_truck_pizza,
        riverfront_truck_salad,
    ]
    session.add_all(menu_location_links)
    session.flush()
    print(f"  ✓ Created {len(menu_location_links)} menu-location links")

    print("\n📦 Stocking ingredient inventory at each location...")
    # Stock every ingredient independently at every location. Riverfront mixed
    # greens are deliberately below threshold so SC-006 has a visible low-stock
    # condition without affecting restaurant or Main Street inventory.
    seeded_at = utc_isoformat(now)
    inventory_balances = [
        InventoryBalance(
            ingredient_id=ingredient.id,
            location_id=location.id,
            quantity=(
                50
                if location.id == riverfront_truck.id and ingredient.id == mixed_greens.id
                else 10000
            ),
            low_stock_threshold=100,
            updated_at=seeded_at,
        )
        for ingredient in ingredients
        for location in locations
    ]
    session.add_all(inventory_balances)
    session.flush()
    print(f"  ✓ Created {len(inventory_balances)} inventory balances")

    print("\n🔐 Creating local acceptance manager...")
    manager_permissions = [
        Permission(
            id=f"permission-{name}",
            name=name,
            description=f"Local acceptance permission for {name}.",
        )
        for name in ("inventory.manage", "location.manage", "menu.manage", "staff.manage")
    ]
    manager_role = Role(
        id="role-acceptance-manager",
        name="manager",
        description="Manager role used by the local acceptance fixture.",
        permissions=manager_permissions,
    )
    manager = StaffAccount(
        id="acceptance-manager",
        login_identifier="acceptance-manager@local.test",
        display_name="Acceptance Manager",
        credential_reference="local-acceptance-token",
    )
    session.add_all([*manager_permissions, manager_role, manager])
    session.flush()
    manager_grants = [
        StaffLocation(
            id=f"acceptance-manager-{location.id}",
            staff_account_id=manager.id,
            location_id=location.id,
            role_id=manager_role.id,
        )
        for location in locations
    ]
    session.add_all(manager_grants)
    session.flush()
    print(f"  ✓ Granted the acceptance manager access to {len(manager_grants)} locations")

    acceptance_customer = provision_acceptance_customer(session)
    print(f"  ✓ Created local acceptance customer {acceptance_customer.id}")

    session.commit()
    print("\n✅ Database seeded successfully!")
    print(f"   • {len(locations)} locations created")
    print("   • 3 menu items created")
    print("   • 12 ingredients created")
    print("   • 10 menu-ingredient links created")
    print(f"   • {len(menu_location_links)} menu-location links created")
    print(f"   • {len(inventory_balances)} inventory balances created")
    print(f"   • {len(manager_grants)} manager location grants created")


if __name__ == "__main__":
    database_url = get_database_url()
    print(f"\n🗄️  Database URL: {database_url}")

    engine = create_engine(database_url, future=True)
    print("\n🌱 Seeding database with test data...")
    with SessionLocal(bind=engine) as session:
        seed_database(session)
