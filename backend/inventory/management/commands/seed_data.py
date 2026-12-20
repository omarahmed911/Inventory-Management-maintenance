"""Management command to seed realistic presentation data across all tables."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from inventory.models import (
    Activity,
    Category,
    DamagedStock,
    Party,
    PasswordChangeRequest,
    Payment,
    Permission,
    Product,
    Purchase,
    PurchaseItem,
    PurchaseReturn,
    PurchaseReturnItem,
    Role,
    RolePermission,
    Sale,
    SaleItem,
    SaleReturn,
    SaleReturnItem,
    StockAdjustment,
    Unit,
    UserProfile,
)

User = get_user_model()

ALL_DASHBOARD_FIELDS = [
    "product_list",
    "sale_summary",
    "purchase_summary",
    "profit_loss",
    "customer_outstanding",
    "current_stock",
    "parties",
]

ROLE_USERS = [
    {
        "username": "owner",
        "email": "owner@inventorypro.com",
        "first_name": "Aarav Mehta",
        "role": "Owner",
        "phone": "+91 98765 43210",
        "address": "14 MG Road, Bengaluru, Karnataka 560001",
        "password": "Owner@1234",
        "is_superuser": True,
        "is_staff": True,
        "is_active": True,
    },
    {
        "username": "manager",
        "email": "manager@inventorypro.com",
        "first_name": "Priya Sharma",
        "role": "Manager",
        "phone": "+91 98765 43211",
        "address": "22 Indiranagar 100ft Road, Bengaluru 560038",
        "password": "Manager@1234",
        "is_superuser": False,
        "is_staff": False,
        "is_active": True,
    },
    {
        "username": "supervisor",
        "email": "supervisor@inventorypro.com",
        "first_name": "Rohan Verma",
        "role": "Supervisor",
        "phone": "+91 98765 43212",
        "address": "8 Koramangala 4th Block, Bengaluru 560034",
        "password": "Supervisor@1234",
        "is_superuser": False,
        "is_staff": False,
        "is_active": True,
    },
    {
        "username": "employee",
        "email": "employee@inventorypro.com",
        "first_name": "Ananya Nair",
        "role": "Employee",
        "phone": "+91 98765 43213",
        "address": "45 Jayanagar 3rd Block, Bengaluru 560011",
        "password": "Employee@1234",
        "is_superuser": False,
        "is_staff": False,
        "is_active": True,
    },
    {
        "username": "rahul_hold",
        "email": "rahul.hold@inventorypro.com",
        "first_name": "Rahul Kapoor",
        "role": "Employee",
        "phone": "+91 98765 43214",
        "address": "19 HSR Layout Sector 2, Bengaluru 560102",
        "password": "Employee@1234",
        "is_superuser": False,
        "is_staff": False,
        "is_active": False,
    },
]


class Command(BaseCommand):
    help = "Seed all database tables with realistic presentation data and one account+email per role."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear existing inventory and non-migration data before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self._clear_data()

        if Product.objects.exists() or User.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "Database already contains records. Clearing and re-seeding cleanly..."
                    if options["reset"]
                    else "Existing records detected — clearing transactional/catalog records for a clean presentation seed."
                )
            )
            self._clear_data()

        now = timezone.now()

        # 1. Roles & RolePermissions (ensure dashboard_fields are configured)
        self._configure_role_defaults()

        # 2. Users, UserProfiles & Permissions (including one email per role)
        users_by_username = self._seed_users()

        # 3. Categories
        categories = self._seed_categories()

        # 4. Units
        units = self._seed_units()

        # 5. Parties (Suppliers & Customers)
        suppliers, customers = self._seed_parties()

        # 6. Products (linked to existing media/products/* images)
        products = self._seed_products(categories, units, suppliers)

        # 7. Purchases & PurchaseItems (builds initial stock & Debit payments)
        purchases = self._seed_purchases(suppliers, products, now)

        # 8. Sales & SaleItems (deducts stock & creates Credit payments)
        sales = self._seed_sales(customers, users_by_username, products, now)

        # 9. Additional Settlement Payments (with reference numbers)
        self._seed_extra_payments(customers, suppliers, now)

        # 10. Damaged Stock
        self._seed_damaged_stock(products, now)

        # 11. Stock Adjustments
        self._seed_stock_adjustments(products, now)

        # 12. Sale Returns & Purchase Returns (plus Credit/Debit Note payments)
        self._seed_returns(sales, purchases, now)

        # 13. Activity Logs
        self._seed_activities(users_by_username, now)

        # 14. Password Change & Account Resume Requests
        self._seed_password_requests(users_by_username, now)

        self.stdout.write(self.style.SUCCESS("Successfully seeded all database tables for presentation!"))

    def _clear_data(self):
        SaleReturnItem.objects.all().delete()
        SaleReturn.objects.all().delete()
        PurchaseReturnItem.objects.all().delete()
        PurchaseReturn.objects.all().delete()
        DamagedStock.objects.all().delete()
        StockAdjustment.objects.all().delete()
        SaleItem.objects.all().delete()
        Sale.objects.all().delete()
        PurchaseItem.objects.all().delete()
        Purchase.objects.all().delete()
        Payment.objects.all().delete()
        Activity.objects.all().delete()
        PasswordChangeRequest.objects.all().delete()
        Product.objects.all().delete()
        Party.objects.all().delete()
        Unit.objects.all().delete()
        Category.objects.all().delete()
        Permission.objects.all().delete()
        UserProfile.objects.all().delete()
        User.objects.all().delete()

    def _configure_role_defaults(self):
        role_dash_fields = {
            "Manager": ALL_DASHBOARD_FIELDS,
            "Supervisor": ["product_list", "sale_summary", "current_stock", "parties"],
        }
        for role_name, fields in role_dash_fields.items():
            role = Role.objects.filter(name=role_name).first()
            if role:
                rp, _ = RolePermission.objects.get_or_create(
                    role=role,
                    module="dashboard",
                    defaults={"can_view": True},
                )
                rp.can_view = True
                rp.set_dashboard_fields_list(fields)
                rp.save()

    def _seed_users(self):
        users_by_username = {}
        for spec in ROLE_USERS:
            user = User.objects.create_user(
                username=spec["username"],
                email=spec["email"],
                password=spec["password"],
                first_name=spec["first_name"],
                is_superuser=spec["is_superuser"],
                is_staff=spec["is_staff"],
                is_active=spec["is_active"],
            )
            profile, created = UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    "role": spec["role"],
                    "phone": spec["phone"],
                    "address": spec["address"],
                },
            )
            if not created:
                profile.role = spec["role"]
                profile.phone = spec["phone"]
                profile.address = spec["address"]
                profile.save()

            role_obj = Role.objects.filter(name=spec["role"]).first()
            if role_obj:
                for rp in role_obj.default_permissions.all():
                    perm = Permission.objects.create(
                        user=user,
                        module=rp.module,
                        can_view=rp.can_view,
                        can_create=rp.can_create,
                        can_update=rp.can_update,
                        can_delete=rp.can_delete,
                    )
                    if rp.module == "dashboard":
                        perm.set_dashboard_fields_list(rp.get_dashboard_fields_list())
                        perm.save()

            users_by_username[spec["username"]] = user
        return users_by_username

    def _seed_categories(self):
        names = [
            "Beverages",
            "Dairy & Eggs",
            "Bakery & Grains",
            "Fresh Produce",
            "Pantry & Oils",
            "Snacks & Confectionery",
        ]
        return {name: Category.objects.create(name=name) for name in names}

    def _seed_units(self):
        unit_specs = [
            ("Kilogram", "Kg", "Decimal"),
            ("Gram", "g", "Decimal"),
            ("Liter", "L", "Decimal"),
            ("Milliliter", "ml", "Decimal"),
            ("Bag", "Bag", "Integer"),
            ("Box", "Box", "Integer"),
            ("Piece", "Pcs", "Integer"),
            ("Dozen", "Doz", "Integer"),
            ("Bottle", "Btl", "Integer"),
            ("Pack", "Pck", "Integer"),
        ]
        return {
            short: Unit.objects.create(name=name, short_name=short, unit_type=utype)
            for name, short, utype in unit_specs
        }

    def _seed_parties(self):
        supplier_specs = [
            ("Coorg Estates Coffee Roasters", "+91 80412 10001", "orders@coorgestates.in", "Coffee Valley Estate, Madikeri, Karnataka"),
            ("Deccan Valley Dairy Farms", "+91 80412 10002", "supply@deccandairy.in", "Plot 12 Dairy Park, Tumkur, Karnataka"),
            ("Golden Harvest Agro Mills", "+91 80412 10003", "trade@goldenharvest.in", "APMC Yard Phase 2, Mysuru, Karnataka"),
            ("Malnad Fresh Orchards", "+91 80412 10004", "dispatch@malnadorchards.in", "NH-75 Fruit Hub, Hassan, Karnataka"),
            ("Southern Spice & Oils Co.", "+91 80412 10005", "sales@southernspiceoils.in", "Industrial Estate Peenya, Bengaluru"),
        ]
        customer_specs = [
            ("Artisan Brew Cafe", "+91 98450 20001", "procurement@artisanbrew.in", "Church Street, Bengaluru 560001"),
            ("GreenLeaf Bistro & Bakery", "+91 98450 20002", "kitchen@greenleafbistro.in", "12th Main Indiranagar, Bengaluru 560038"),
            ("Metro Fresh Mart", "+91 98450 20003", "buying@metrofreshmart.in", "Sadashivanagar, Bengaluru 560080"),
            ("Grand Horizon Hotel", "+91 98450 20004", "stores@grandhorizon.in", "Residency Road, Bengaluru 560025"),
            ("Daily Needs Supermarket", "+91 98450 20005", "inventory@dailyneeds.in", "Whitefield Main Road, Bengaluru 560066"),
            ("Nandi Hills Resort Kitchen", "+91 98450 20006", "chef@nandiresort.in", "Chikkaballapur Highway, Karnataka"),
        ]
        suppliers = {
            name: Party.objects.create(
                name=name, party_type="Supplier", phone=phone, email=email, address=addr
            )
            for name, phone, email, addr in supplier_specs
        }
        customers = {
            name: Party.objects.create(
                name=name, party_type="Customer", phone=phone, email=email, address=addr
            )
            for name, phone, email, addr in customer_specs
        }
        return suppliers, customers

    def _seed_products(self, categories, units, suppliers):
        media_root = Path(settings.MEDIA_ROOT)
        product_specs = [
            {
                "name": "Arabica Coffee Beans",
                "supplier": "Coorg Estates Coffee Roasters",
                "category": "Beverages",
                "unit": "Kg",
                "sub_unit": "g",
                "cf": Decimal("1000.00"),
                "cost": Decimal("620.00"),
                "sell": Decimal("850.00"),
                "min": 15,
                "max": 120,
                "img": "products/Arabica_Coffee.jpg",
            },
            {
                "name": "Artisan Cheddar Cheese",
                "supplier": "Deccan Valley Dairy Farms",
                "category": "Dairy & Eggs",
                "unit": "Kg",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("480.00"),
                "sell": Decimal("660.00"),
                "min": 10,
                "max": 80,
                "img": "products/Cheese.jpg",
            },
            {
                "name": "Parmesan Aged Cheese",
                "supplier": "Deccan Valley Dairy Farms",
                "category": "Dairy & Eggs",
                "unit": "Kg",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("820.00"),
                "sell": Decimal("1120.00"),
                "min": 8,
                "max": 50,
                "img": "products/Parmesan_Cheese.jpg",
            },
            {
                "name": "Belgian Dark Chocolate",
                "supplier": "Coorg Estates Coffee Roasters",
                "category": "Snacks & Confectionery",
                "unit": "Box",
                "sub_unit": "Pcs",
                "cf": Decimal("24.00"),
                "cost": Decimal("960.00"),
                "sell": Decimal("1280.00"),
                "min": 10,
                "max": 100,
                "img": "products/Chocolate.jpg",
            },
            {
                "name": "Tender Coconuts",
                "supplier": "Malnad Fresh Orchards",
                "category": "Fresh Produce",
                "unit": "Pcs",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("35.00"),
                "sell": Decimal("55.00"),
                "min": 40,
                "max": 300,
                "img": "products/Coconut.jpg",
            },
            {
                "name": "Farm Fresh Eggs",
                "supplier": "Deccan Valley Dairy Farms",
                "category": "Dairy & Eggs",
                "unit": "Doz",
                "sub_unit": "Pcs",
                "cf": Decimal("12.00"),
                "cost": Decimal("72.00"),
                "sell": Decimal("96.00"),
                "min": 25,
                "max": 200,
                "img": "products/Egg.jpg",
            },
            {
                "name": "Alphonso Mangoes",
                "supplier": "Malnad Fresh Orchards",
                "category": "Fresh Produce",
                "unit": "Kg",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("160.00"),
                "sell": Decimal("240.00"),
                "min": 20,
                "max": 150,
                "img": "products/Mango.png",
            },
            {
                "name": "Whole Grain Noodles",
                "supplier": "Golden Harvest Agro Mills",
                "category": "Pantry & Oils",
                "unit": "Pck",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("42.00"),
                "sell": Decimal("65.00"),
                "min": 30,
                "max": 250,
                "img": "products/Noodles.jpg",
            },
            {
                "name": "Aged Basmati Rice",
                "supplier": "Golden Harvest Agro Mills",
                "category": "Bakery & Grains",
                "unit": "Bag",
                "sub_unit": "Kg",
                "cf": Decimal("25.00"),
                "cost": Decimal("1850.00"),
                "sell": Decimal("2350.00"),
                "min": 12,
                "max": 100,
                "img": "products/Rice.jpg",
            },
            {
                "name": "Sourdough Artisan Loaf",
                "supplier": "Golden Harvest Agro Mills",
                "category": "Bakery & Grains",
                "unit": "Pcs",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("85.00"),
                "sell": Decimal("135.00"),
                "min": 15,
                "max": 90,
                "img": "products/Sourdough_Bread.jpg",
            },
            {
                "name": "Mahabaleshwar Strawberries",
                "supplier": "Malnad Fresh Orchards",
                "category": "Fresh Produce",
                "unit": "Box",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("140.00"),
                "sell": Decimal("210.00"),
                "min": 20,
                "max": 120,
                "img": "products/Strawberries.jpg",
            },
            {
                "name": "Cold-Pressed Vegetable Oil",
                "supplier": "Southern Spice & Oils Co.",
                "category": "Pantry & Oils",
                "unit": "L",
                "sub_unit": "ml",
                "cf": Decimal("1000.00"),
                "cost": Decimal("165.00"),
                "sell": Decimal("225.00"),
                "min": 30,
                "max": 220,
                "img": "products/Vegetable_Oil.jpg",
            },
            {
                "name": "Whole Wheat Flour",
                "supplier": "Golden Harvest Agro Mills",
                "category": "Bakery & Grains",
                "unit": "Bag",
                "sub_unit": "Kg",
                "cf": Decimal("40.00"),
                "cost": Decimal("1420.00"),
                "sell": Decimal("1820.00"),
                "min": 10,
                "max": 80,
                "img": "products/Whole_Wheat_Flour.jpg",
            },
            {
                "name": "Filter Coffee Decoction",
                "supplier": "Coorg Estates Coffee Roasters",
                "category": "Beverages",
                "unit": "Btl",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("130.00"),
                "sell": Decimal("195.00"),
                "min": 20,
                "max": 100,
                "img": None,  # Intentionally low stock after sales
            },
            {
                "name": "Organic Honey Jar",
                "supplier": "Southern Spice & Oils Co.",
                "category": "Pantry & Oils",
                "unit": "Btl",
                "sub_unit": None,
                "cf": Decimal("1.00"),
                "cost": Decimal("260.00"),
                "sell": Decimal("380.00"),
                "min": 12,
                "max": 60,
                "img": None,  # Intentionally sold out for Out-of-Stock report demo
            },
        ]

        products = {}
        for spec in product_specs:
            img_path = spec["img"]
            if img_path and not (media_root / img_path).exists():
                img_path = None
            products[spec["name"]] = Product.objects.create(
                product_name=spec["name"],
                supplier=suppliers[spec["supplier"]],
                category=categories[spec["category"]],
                unit=units[spec["unit"]],
                sub_unit=units[spec["sub_unit"]] if spec["sub_unit"] else None,
                conversion_factor=spec["cf"],
                cost_price=spec["cost"],
                selling_price=spec["sell"],
                minimum_stock=spec["min"],
                maximum_stock=spec["max"],
                stock_quantity=Decimal("0.00"),
                image=img_path,
            )
        return products

    def _seed_purchases(self, suppliers, products, now):
        purchase_specs = [
            {
                "supplier": "Coorg Estates Coffee Roasters",
                "days_ago": 35,
                "payment_type": "Bank",
                "paid_ratio": Decimal("1.00"),
                "items": [
                    ("Arabica Coffee Beans", Decimal("65.00")),
                    ("Belgian Dark Chocolate", Decimal("45")),
                    ("Filter Coffee Decoction", Decimal("22")),
                ],
            },
            {
                "supplier": "Deccan Valley Dairy Farms",
                "days_ago": 28,
                "payment_type": "UPI",
                "paid_ratio": Decimal("1.00"),
                "items": [
                    ("Artisan Cheddar Cheese", Decimal("50.00")),
                    ("Parmesan Aged Cheese", Decimal("32.00")),
                    ("Farm Fresh Eggs", Decimal("120")),
                ],
            },
            {
                "supplier": "Golden Harvest Agro Mills",
                "days_ago": 22,
                "payment_type": "Bank",
                "paid_ratio": Decimal("0.75"),
                "items": [
                    ("Aged Basmati Rice", Decimal("60")),
                    ("Whole Wheat Flour", Decimal("52")),
                    ("Whole Grain Noodles", Decimal("160")),
                    ("Sourdough Artisan Loaf", Decimal("65")),
                ],
            },
            {
                "supplier": "Malnad Fresh Orchards",
                "days_ago": 14,
                "payment_type": "Cash",
                "paid_ratio": Decimal("1.00"),
                "items": [
                    ("Tender Coconuts", Decimal("210")),
                    ("Alphonso Mangoes", Decimal("95.00")),
                    ("Mahabaleshwar Strawberries", Decimal("70")),
                ],
            },
            {
                "supplier": "Southern Spice & Oils Co.",
                "days_ago": 10,
                "payment_type": "Bank",
                "paid_ratio": Decimal("0.80"),
                "items": [
                    ("Cold-Pressed Vegetable Oil", Decimal("140.00")),
                    ("Organic Honey Jar", Decimal("18")),
                ],
            },
            {
                "supplier": "Coorg Estates Coffee Roasters",
                "days_ago": 4,
                "payment_type": "UPI",
                "paid_ratio": Decimal("1.00"),
                "items": [
                    ("Arabica Coffee Beans", Decimal("25.00")),
                    ("Belgian Dark Chocolate", Decimal("20")),
                ],
            },
            {
                "supplier": "Malnad Fresh Orchards",
                "days_ago": 2,
                "payment_type": "Cash",
                "paid_ratio": Decimal("0.50"),
                "items": [
                    ("Alphonso Mangoes", Decimal("30.00")),
                    ("Mahabaleshwar Strawberries", Decimal("25")),
                ],
            },
            {
                "supplier": "Deccan Valley Dairy Farms",
                "days_ago": 0,
                "payment_type": "Bank",
                "paid_ratio": Decimal("1.00"),
                "items": [
                    ("Farm Fresh Eggs", Decimal("40")),
                    ("Artisan Cheddar Cheese", Decimal("15.00")),
                ],
            },
        ]

        purchases = []
        for idx, spec in enumerate(purchase_specs, start=1):
            total = sum(products[name].cost_price * qty for name, qty in spec["items"])
            paid = (total * spec["paid_ratio"]).quantize(Decimal("0.01"))
            purchase = Purchase.objects.create(
                supplier=suppliers[spec["supplier"]],
                total_amount=total,
                paid_amount=paid,
                payment_type=spec["payment_type"],
            )
            for name, qty in spec["items"]:
                p = products[name]
                PurchaseItem.objects.create(
                    purchase=purchase,
                    product=p,
                    quantity=qty,
                    price=p.cost_price,
                )
            purchase.refresh_from_db()
            purchase.paid_amount = paid
            purchase.save()

            target_dt = now - timedelta(days=spec["days_ago"], hours=idx % 6)
            Purchase.objects.filter(pk=purchase.pk).update(created_at=target_dt)
            Payment.objects.filter(
                party=purchase.supplier,
                payment_type="Debit",
                amount=total,
            ).order_by("-id")[:1]
            latest_pay = Payment.objects.filter(
                party=purchase.supplier, payment_type="Debit", amount=total
            ).order_by("-id").first()
            if latest_pay:
                Payment.objects.filter(pk=latest_pay.pk).update(
                    created_at=target_dt,
                    reference_no=purchase.purchase_no,
                )
            purchase.refresh_from_db()
            purchases.append(purchase)
        return purchases

    def _seed_sales(self, customers, users, products, now):
        sale_specs = [
            {
                "customer": "Artisan Brew Cafe",
                "worker": "employee",
                "days_ago": 25,
                "payment_mode": "Bank",
                "items": [("Arabica Coffee Beans", Decimal("12.00")), ("Belgian Dark Chocolate", Decimal("8"))],
            },
            {
                "customer": "GreenLeaf Bistro & Bakery",
                "worker": "supervisor",
                "days_ago": 19,
                "payment_mode": "UPI",
                "items": [("Whole Wheat Flour", Decimal("10")), ("Sourdough Artisan Loaf", Decimal("20")), ("Artisan Cheddar Cheese", Decimal("8.50"))],
            },
            {
                "customer": "Metro Fresh Mart",
                "worker": "employee",
                "days_ago": 15,
                "payment_mode": "Cash",
                "items": [("Aged Basmati Rice", Decimal("15")), ("Cold-Pressed Vegetable Oil", Decimal("28.00")), ("Farm Fresh Eggs", Decimal("35"))],
            },
            {
                "customer": "Grand Horizon Hotel",
                "worker": "manager",
                "days_ago": 11,
                "payment_mode": "Bank",
                "items": [("Parmesan Aged Cheese", Decimal("9.00")), ("Alphonso Mangoes", Decimal("25.00")), ("Organic Honey Jar", Decimal("18"))],
            },
            {
                "customer": "Daily Needs Supermarket",
                "worker": "employee",
                "days_ago": 6,
                "payment_mode": "UPI",
                "items": [("Whole Grain Noodles", Decimal("55")), ("Tender Coconuts", Decimal("60")), ("Filter Coffee Decoction", Decimal("14"))],
            },
            {
                "customer": "Nandi Hills Resort Kitchen",
                "worker": "supervisor",
                "days_ago": 5,
                "payment_mode": "Bank",
                "items": [("Arabica Coffee Beans", Decimal("10.00")), ("Mahabaleshwar Strawberries", Decimal("22")), ("Farm Fresh Eggs", Decimal("25"))],
            },
            {
                "customer": "Artisan Brew Cafe",
                "worker": "employee",
                "days_ago": 4,
                "payment_mode": "UPI",
                "items": [("Belgian Dark Chocolate", Decimal("12")), ("Sourdough Artisan Loaf", Decimal("15"))],
            },
            {
                "customer": "GreenLeaf Bistro & Bakery",
                "worker": "manager",
                "days_ago": 3,
                "payment_mode": "Bank",
                "items": [("Cold-Pressed Vegetable Oil", Decimal("22.00")), ("Whole Wheat Flour", Decimal("8"))],
            },
            {
                "customer": "Metro Fresh Mart",
                "worker": "employee",
                "days_ago": 2,
                "payment_mode": "Cash",
                "items": [("Tender Coconuts", Decimal("45")), ("Alphonso Mangoes", Decimal("20.00"))],
            },
            {
                "customer": "Grand Horizon Hotel",
                "worker": "supervisor",
                "days_ago": 1,
                "payment_mode": "Bank",
                "items": [("Parmesan Aged Cheese", Decimal("6.00")), ("Aged Basmati Rice", Decimal("10"))],
            },
            {
                "customer": "Daily Needs Supermarket",
                "worker": "employee",
                "days_ago": 0,
                "payment_mode": "UPI",
                "items": [("Whole Grain Noodles", Decimal("30")), ("Mahabaleshwar Strawberries", Decimal("18"))],
            },
            {
                "customer": None,  # Walk-in customer
                "worker": "owner",
                "days_ago": 0,
                "payment_mode": "Cash",
                "items": [("Sourdough Artisan Loaf", Decimal("6")), ("Artisan Cheddar Cheese", Decimal("3.00"))],
            },
        ]

        sales = []
        for idx, spec in enumerate(sale_specs, start=1):
            total = sum(products[name].selling_price * qty for name, qty in spec["items"])
            cust = customers[spec["customer"]] if spec["customer"] else None
            sale = Sale.objects.create(
                customer=cust,
                worker=users[spec["worker"]],
                total_amount=total,
                payment_mode=spec["payment_mode"],
            )
            for name, qty in spec["items"]:
                p = products[name]
                SaleItem.objects.create(
                    sale=sale,
                    product=p,
                    quantity=qty,
                    per_item_price=p.selling_price,
                )

            target_dt = now - timedelta(days=spec["days_ago"], hours=idx % 5)
            Sale.objects.filter(pk=sale.pk).update(created_at=target_dt)
            if cust:
                latest_pay = Payment.objects.filter(
                    party=cust, payment_type="Credit", amount=total
                ).order_by("-id").first()
                if latest_pay:
                    Payment.objects.filter(pk=latest_pay.pk).update(
                        created_at=target_dt,
                        reference_no=sale.invoice_no,
                    )
            sale.refresh_from_db()
            sales.append(sale)
        return sales

    def _seed_extra_payments(self, customers, suppliers, now):
        extra = [
            (suppliers["Golden Harvest Agro Mills"], "Debit", Decimal("15000.00"), "Bank", "NEFT-884210", 8),
            (customers["Grand Horizon Hotel"], "Credit", Decimal("5000.00"), "UPI", "UPI-552190", 3),
        ]
        for party, ptype, amt, mode, ref, days_ago in extra:
            pay = Payment.objects.create(
                party=party,
                payment_type=ptype,
                amount=amt,
                payment_mode=mode,
                reference_no=ref,
            )
            Payment.objects.filter(pk=pay.pk).update(created_at=now - timedelta(days=days_ago))

    def _seed_damaged_stock(self, products, now):
        specs = [
            ("Mahabaleshwar Strawberries", Decimal("4"), "Cold chain transit bruising on 4 boxes", 7),
            ("Farm Fresh Eggs", Decimal("3"), "Cracked shells discovered during shelf inspection", 4),
            ("Tender Coconuts", Decimal("8"), "Spoilage from warehouse humidity", 2),
        ]
        for name, qty, reason, days_ago in specs:
            ds = DamagedStock.objects.create(product=products[name], quantity=qty, reason=reason)
            DamagedStock.objects.filter(pk=ds.pk).update(created_at=now - timedelta(days=days_ago))

    def _seed_stock_adjustments(self, products, now):
        specs = [
            ("Arabica Coffee Beans", Decimal("2.50"), "Physical cycle-count surplus reconciled", 9),
            ("Cold-Pressed Vegetable Oil", Decimal("-2.00"), "Sample testing & kitchen demo allocation", 5),
            ("Whole Grain Noodles", Decimal("5"), "Unrecorded promotional bonus packs counted", 1),
        ]
        for name, delta, reason, days_ago in specs:
            p = products[name]
            p.refresh_from_db()
            old_q = p.stock_quantity
            new_q = old_q + delta
            adj = StockAdjustment.objects.create(
                product=p,
                old_quantity=old_q,
                new_quantity=new_q,
                reason=reason,
            )
            dt = now - timedelta(days=days_ago)
            StockAdjustment.objects.filter(pk=adj.pk).update(created_at=dt, adjusted_at=dt)

    def _seed_returns(self, sales, purchases, now):
        # Sale Return #1
        sale1 = sales[2]  # Metro Fresh Mart
        sale_item1 = sale1.items.first()
        if sale_item1:
            refund1 = (sale_item1.per_item_price * Decimal("2")).quantize(Decimal("0.01"))
            sr = SaleReturn.objects.create(
                sale=sale1,
                total_refund_amount=refund1,
                reason="Customer over-ordered 2 units; returned unopened in original packaging",
            )
            SaleReturnItem.objects.create(
                sale_return=sr,
                sale_item=sale_item1,
                product=sale_item1.product,
                quantity=Decimal("2"),
                refund_price=sale_item1.per_item_price,
            )
            dt = now - timedelta(days=6)
            SaleReturn.objects.filter(pk=sr.pk).update(created_at=dt)
            Payment.objects.filter(reference_no=sr.return_no).update(created_at=dt)

        # Sale Return #2
        sale2 = sales[5]  # Nandi Hills Resort Kitchen
        sale_item2 = sale2.items.first()
        if sale_item2:
            refund2 = (sale_item2.per_item_price * Decimal("1.50")).quantize(Decimal("0.01"))
            sr2 = SaleReturn.objects.create(
                sale=sale2,
                total_refund_amount=refund2,
                reason="Minor roast batch variance requested for exchange",
            )
            SaleReturnItem.objects.create(
                sale_return=sr2,
                sale_item=sale_item2,
                product=sale_item2.product,
                quantity=Decimal("1.50"),
                refund_price=sale_item2.per_item_price,
            )
            dt = now - timedelta(days=2)
            SaleReturn.objects.filter(pk=sr2.pk).update(created_at=dt)
            Payment.objects.filter(reference_no=sr2.return_no).update(created_at=dt)

        # Purchase Return #1
        pur1 = purchases[2]  # Golden Harvest Agro Mills
        pur_item1 = pur1.items.first()
        if pur_item1:
            prefund1 = (pur_item1.price * Decimal("2")).quantize(Decimal("0.01"))
            pr = PurchaseReturn.objects.create(
                purchase=pur1,
                total_refund_amount=prefund1,
                reason="Damaged outer sack seal on 2 bags returned to supplier",
            )
            PurchaseReturnItem.objects.create(
                purchase_return=pr,
                purchase_item=pur_item1,
                product=pur_item1.product,
                quantity=Decimal("2"),
                refund_price=pur_item1.price,
            )
            dt = now - timedelta(days=12)
            PurchaseReturn.objects.filter(pk=pr.pk).update(created_at=dt)
            Payment.objects.filter(reference_no=pr.return_no).update(created_at=dt)

    def _seed_activities(self, users, now):
        logs = [
            ("owner", "System Initialized & Role Matrix Configured", 14),
            ("manager", "Create Purchase: PUR-00003", 10),
            ("supervisor", "Create Sale: Invoice Generated", 6),
            ("employee", "Create Sale: POS Checkout", 4),
            ("supervisor", "Stock Adjustment: Physical Audit Verified", 3),
            ("manager", "Create Purchase Return: Debit Note Issued", 2),
            ("employee", "Create Sale: Daily Needs Supermarket", 1),
            ("owner", "Login", 0),
        ]
        for uname, action, days_ago in logs:
            act = Activity.objects.create(user=users[uname], action=action)
            Activity.objects.filter(pk=act.pk).update(created_at=now - timedelta(days=days_ago))

    def _seed_password_requests(self, users, now):
        reqs = [
            ("manager", "Completed", "password_change", "Quarterly credential rotation completed.", 10),
            ("supervisor", "Pending", "password_change", "Requesting permission to update account password.", 1),
            ("rahul_hold", "Pending", "account_resume", "Returning from leave — please reactivate my staff login.", 0),
        ]
        for uname, st, rtype, msg, days_ago in reqs:
            req = PasswordChangeRequest.objects.create(
                user=users[uname],
                status=st,
                request_type=rtype,
                message=msg,
            )
            PasswordChangeRequest.objects.filter(pk=req.pk).update(created_at=now - timedelta(days=days_ago))
