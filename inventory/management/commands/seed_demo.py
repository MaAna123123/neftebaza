"""Демонстрационные данные: пользователи, номенклатура, резервуары, операции.

AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01 | Команда seed_demo
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile
from inventory.models import Counterparty, Operation, Product, Tank

MONEY = Decimal("0.01")
LITRES = Decimal("0.01")


class Command(BaseCommand):
    help = "Заполняет базу демонстрационными данными нефтебазы"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Удалить существующие операции, резервуары и номенклатуру",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)

        if options["reset"]:
            Operation.objects.all().delete()
            Tank.objects.all().delete()
            Product.objects.all().delete()
            Counterparty.objects.all().delete()
            self.stdout.write("Существующие данные удалены.")

        admin = self._user("admin", "admin12345", "Администратор", "Иванов И.И.",
                           Profile.Role.ADMIN, "Начальник нефтебазы", is_staff=True)
        operator = self._user("operator", "operator12345", "Оператор", "Петров П.П.",
                              Profile.Role.OPERATOR, "Старший оператор")
        self._user("observer", "observer12345", "Наблюдатель", "Сидорова А.А.",
                   Profile.Role.AUDITOR, "Бухгалтер")

        products = self._products()
        suppliers, customers = self._counterparties()
        tanks = self._tanks(products)
        self._operations(tanks, suppliers, customers, admin)

        total_ops = Operation.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Готово: продуктов {Product.objects.count()}, "
            f"резервуаров {Tank.objects.count()}, "
            f"контрагентов {Counterparty.objects.count()}, "
            f"операций {total_ops}."
        ))
        self.stdout.write("Демо-доступ: admin / admin12345, operator / operator12345, "
                          "observer / observer12345")

    # ------------------------------------------------------------------
    def _user(self, username, password, role_label, full_name, role, position,
              is_staff=False):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": full_name.split()[0],
                "last_name": full_name.split()[-1],
                "email": f"{username}@oil-depot.local",
                "is_staff": is_staff,
                "is_superuser": role == Profile.Role.ADMIN,
            },
        )
        if created or not user.check_password(password):
            user.set_password(password)
            user.save()
        profile, _ = Profile.objects.get_or_create(user=user)
        profile.role = role
        profile.position = position
        profile.phone = "+7 (900) 000-00-00"
        profile.save()
        return user

    def _products(self):
        data = [
            ("Бензин АИ-92", "AI92", Product.Category.PETROL, "735.00", "54.90", "8000"),
            ("Бензин АИ-95", "AI95", Product.Category.PETROL, "745.00", "59.40", "6000"),
            ("Бензин АИ-98", "AI98", Product.Category.PETROL, "755.00", "68.10", "2000"),
            ("Дизельное топливо ДТ-Л", "DTL", Product.Category.DIESEL, "840.00", "62.30", "10000"),
            ("Дизельное топливо ДТ-З", "DTZ", Product.Category.DIESEL, "845.00", "64.80", "5000"),
            ("Масло моторное М-10Г2к", "M10G", Product.Category.OIL, "900.00", "185.00", "500"),
            ("СУГ пропан-бутан", "SUG", Product.Category.GAS, "530.00", "28.70", "3000"),
        ]
        products = {}
        for name, code, category, density, price, min_stock in data:
            product, _ = Product.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "category": category,
                    "density": Decimal(density),
                    "price": Decimal(price),
                    "min_stock": Decimal(min_stock),
                    "is_active": True,
                },
            )
            products[code] = product
        return products

    def _counterparties(self):
        suppliers = [
            ("ООО «Нефтесбыт-Регион»", "7701234567", "Кузнецов А.В.", "+7 (495) 120-45-67"),
            ("АО «Волга-Ойл»", "4026001122", "Морозова Е.С.", "+7 (843) 210-11-22"),
            ("ПАО «Сибнефтепродукт»", "5407123456", "Гарин Д.П.", "+7 (383) 300-70-10"),
        ]
        customers = [
            ("ООО «Автоколонна 1122»", "5023456789", "Ефимов С.С.", "+7 (498) 770-12-12"),
            ("ИП Лаврентьев А.Н.", "502912345678", "Лаврентьев А.Н.", "+7 (916) 555-33-22"),
            ("АО «ТрансЛогистик»", "7712345678", "Белова О.И.", "+7 (495) 909-45-00"),
        ]

        def create(items, kind):
            result = []
            for name, inn, person, phone in items:
                obj, _ = Counterparty.objects.update_or_create(
                    name=name,
                    defaults={"kind": kind, "inn": inn, "contact_person": person,
                              "phone": phone, "is_active": True},
                )
                result.append(obj)
            return result

        return (create(suppliers, Counterparty.Kind.SUPPLIER),
                create(customers, Counterparty.Kind.CUSTOMER))

    def _tanks(self, products):
        data = [
            ("1", "РВС-1", "AI92", "40000", "Площадка №1"),
            ("2", "РВС-2", "AI95", "30000", "Площадка №1"),
            ("3", "РВС-3", "AI98", "15000", "Площадка №1"),
            ("4", "РВС-4", "DTL", "50000", "Площадка №2"),
            ("5", "РВС-5", "DTZ", "25000", "Площадка №2"),
            ("6", "РВС-6", "M10G", "5000", "Склад масел"),
            ("7", "РВС-7", "SUG", "20000", "Газовый парк"),
        ]
        tanks = []
        for number, name, code, capacity, location in data:
            tank, _ = Tank.objects.update_or_create(
                number=number,
                defaults={
                    "name": name,
                    "product": products[code],
                    "capacity": Decimal(capacity),
                    "location": location,
                    "status": Tank.Status.ACTIVE,
                },
            )
            tanks.append(tank)
        return tanks

    def _operations(self, tanks, suppliers, customers, admin):
        today = timezone.localdate()
        for tank in tanks:
            product = tank.product
            # Стартовый приход — 55..85 % ёмкости
            start_fill = (tank.capacity * Decimal(random.randint(55, 85)) / Decimal(100))
            Operation.objects.create(
                kind=Operation.Kind.INCOME,
                tank=tank,
                quantity=start_fill.quantize(LITRES),
                price=(product.price * Decimal("0.92")).quantize(MONEY),
                operation_date=today - timedelta(days=32),
                counterparty=random.choice(suppliers),
                comment="Первичное заполнение резервуара",
                created_by=admin,
            )
            stock = start_fill

            for day in range(30, -1, -1):
                if random.random() < 0.30:
                    volume = (stock * Decimal(random.randint(6, 16)) / Decimal(100))
                    volume = volume.quantize(LITRES)
                    if volume < Decimal("50"):
                        continue
                    Operation.objects.create(
                        kind=Operation.Kind.OUTCOME,
                        tank=tank,
                        quantity=volume,
                        price=product.price,
                        operation_date=today - timedelta(days=day),
                        counterparty=random.choice(customers),
                        comment="Отпуск по договору поставки",
                        created_by=admin,
                    )
                    stock -= volume

                if random.random() < 0.10:
                    volume = (stock * Decimal(random.randint(1, 3)) / Decimal(100)).quantize(LITRES)
                    if volume < Decimal("20"):
                        continue
                    Operation.objects.create(
                        kind=Operation.Kind.WRITEOFF,
                        tank=tank,
                        quantity=volume,
                        price=product.price,
                        operation_date=today - timedelta(days=day),
                        comment="Естественная убыль",
                        created_by=admin,
                    )
                    stock -= volume

                if random.random() < 0.08:
                    free = tank.capacity - stock
                    volume = (free * Decimal(random.randint(20, 40)) / Decimal(100)).quantize(LITRES)
                    if volume < Decimal("100"):
                        continue
                    Operation.objects.create(
                        kind=Operation.Kind.INCOME,
                        tank=tank,
                        quantity=volume,
                        price=(product.price * Decimal("0.95")).quantize(MONEY),
                        operation_date=today - timedelta(days=day),
                        counterparty=random.choice(suppliers),
                        comment="Дозаправка резервуара",
                        created_by=admin,
                    )
                    stock += volume
