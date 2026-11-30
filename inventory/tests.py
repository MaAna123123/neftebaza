"""Тесты моделей, форм и представлений учёта нефтепродуктов."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile

from .forms import OperationForm, ProductForm, TankForm
from .models import Counterparty, Operation, Product, Tank


class BaseSetup(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Бензин АИ-92", code="AI92", category=Product.Category.PETROL,
            density=Decimal("735.00"), price=Decimal("55.00"),
            min_stock=Decimal("1000"),
        )
        self.tank = Tank.objects.create(
            number="1", name="РВС-1", product=self.product,
            capacity=Decimal("10000"), location="Площадка №1",
        )
        self.supplier = Counterparty.objects.create(
            name="ООО «Нефтесбыт»", kind=Counterparty.Kind.SUPPLIER,
        )
        self.operator = User.objects.create_user("operator", password="pass12345")
        self.operator.profile.role = Profile.Role.OPERATOR
        self.operator.profile.save()

        self.auditor = User.objects.create_user("auditor", password="pass12345")
        self.auditor.profile.role = Profile.Role.AUDITOR
        self.auditor.profile.save()

        self.admin = User.objects.create_superuser("root", password="pass12345")


class OperationModelTests(BaseSetup):
    def test_income_increases_tank_volume(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("500"), price=Decimal("50"))
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("500.00"))

    def test_outcome_decreases_tank_volume(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("800"), price=Decimal("50"))
        Operation.objects.create(kind=Operation.Kind.OUTCOME, tank=self.tank,
                                 quantity=Decimal("300"), price=Decimal("60"))
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("500.00"))

    def test_writeoff_decreases_tank_volume(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("400"), price=Decimal("50"))
        Operation.objects.create(kind=Operation.Kind.WRITEOFF, tank=self.tank,
                                 quantity=Decimal("100"), price=Decimal("50"))
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("300.00"))

    def test_product_is_taken_from_tank(self):
        operation = Operation.objects.create(
            kind=Operation.Kind.INCOME, tank=self.tank, quantity=Decimal("100"),
            price=Decimal("50"),
        )
        self.assertEqual(operation.product, self.product)

    def test_number_is_generated(self):
        operation = Operation.objects.create(
            kind=Operation.Kind.INCOME, tank=self.tank, quantity=Decimal("10"),
            price=Decimal("50"),
        )
        self.assertTrue(operation.number.startswith("ПРХ-"))
        self.assertEqual(len(operation.number), len("ПРХ-20260101-0001"))

    def test_numbers_are_sequential(self):
        first = Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                         quantity=Decimal("10"), price=Decimal("50"))
        second = Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                          quantity=Decimal("10"), price=Decimal("50"))
        self.assertNotEqual(first.number, second.number)
        self.assertTrue(second.number.endswith("0002"))

    def test_income_over_capacity_is_rejected(self):
        operation = Operation(kind=Operation.Kind.INCOME, tank=self.tank,
                              quantity=Decimal("15000"), price=Decimal("50"))
        with self.assertRaises(ValidationError) as ctx:
            operation.full_clean()
        self.assertIn("quantity", ctx.exception.message_dict)

    def test_outcome_over_stock_is_rejected(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("100"), price=Decimal("50"))
        operation = Operation(kind=Operation.Kind.OUTCOME, tank=self.tank,
                              quantity=Decimal("500"), price=Decimal("50"))
        with self.assertRaises(ValidationError) as ctx:
            operation.full_clean()
        self.assertIn("quantity", ctx.exception.message_dict)

    def test_editing_operation_does_not_double_count(self):
        operation = Operation.objects.create(
            kind=Operation.Kind.INCOME, tank=self.tank, quantity=Decimal("1000"),
            price=Decimal("50"),
        )
        operation.quantity = Decimal("1200")
        operation.full_clean()
        operation.save()
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("1200.00"))

    def test_delete_operation_recalculates_tank(self):
        operation = Operation.objects.create(
            kind=Operation.Kind.INCOME, tank=self.tank, quantity=Decimal("700"),
            price=Decimal("50"),
        )
        operation.delete()
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("0.00"))

    def test_product_stock_aggregates_tanks(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("900"), price=Decimal("50"))
        self.assertEqual(self.product.stock, Decimal("900.00"))
        # неснижаемый запас продукта — 1000 л, значит остаток ниже нормы
        self.assertTrue(self.product.is_below_min)
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("600"), price=Decimal("50"))
        self.assertFalse(self.product.is_below_min)

    def test_fill_percent_and_level(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("9500"), price=Decimal("50"))
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.fill_percent, 95)
        self.assertEqual(self.tank.fill_level, "danger")

    def test_amount_property(self):
        operation = Operation(kind=Operation.Kind.INCOME, tank=self.tank,
                              quantity=Decimal("200"), price=Decimal("55.50"))
        self.assertEqual(operation.amount, Decimal("11100.000"))


class FormTests(BaseSetup):
    def test_product_form_valid(self):
        form = ProductForm(data={
            "name": "ДТ-Л", "code": "DTL", "category": Product.Category.DIESEL,
            "density": "840.00", "price": "62.00", "min_stock": "1000",
            "is_active": True,
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_product_form_rejects_negative_price(self):
        form = ProductForm(data={
            "name": "ДТ-Л", "code": "DTL", "category": Product.Category.DIESEL,
            "density": "840.00", "price": "-1", "min_stock": "0",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("price", form.errors)

    def test_tank_form_rejects_product_change_with_stock(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("500"), price=Decimal("50"))
        other = Product.objects.create(name="ДТ", code="DT", price=Decimal("60"))
        form = TankForm(data={
            "number": "1", "name": "РВС-1", "product": other.pk,
            "capacity": "10000", "location": "", "status": Tank.Status.ACTIVE,
        }, instance=Tank.objects.get(pk=self.tank.pk))
        self.assertFalse(form.is_valid())

    def test_operation_form_derives_product(self):
        form = OperationForm(data={
            "kind": Operation.Kind.INCOME, "tank": self.tank.pk,
            "quantity": "250", "price": "55",
            "operation_date": timezone.localdate().isoformat(), "comment": "ТТН №12",
        })
        self.assertTrue(form.is_valid(), form.errors)
        operation = form.save(commit=False)
        self.assertEqual(operation.product, self.product)

    def test_operation_form_blocks_excess_outcome(self):
        form = OperationForm(data={
            "kind": Operation.Kind.OUTCOME, "tank": self.tank.pk,
            "quantity": "999", "price": "55",
            "operation_date": timezone.localdate().isoformat(),
        })
        self.assertFalse(form.is_valid())
        self.assertIn("quantity", form.errors)


class ViewTests(BaseSetup):
    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_dashboard_ok(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Обзор нефтебазы")

    def test_auditor_cannot_create_operation(self):
        self.client.force_login(self.auditor)
        response = self.client.get(reverse("inventory:operation_create"))
        self.assertEqual(response.status_code, 403)

    def test_operator_can_create_operation(self):
        self.client.force_login(self.operator)
        response = self.client.post(reverse("inventory:operation_create"), {
            "kind": Operation.Kind.INCOME,
            "tank": self.tank.pk,
            "counterparty": self.supplier.pk,
            "quantity": "1500",
            "price": "54.90",
            "operation_date": timezone.localdate().isoformat(),
            "comment": "Тестовая поставка",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Operation.objects.count(), 1)
        self.tank.refresh_from_db()
        self.assertEqual(self.tank.current_volume, Decimal("1500.00"))

    def test_only_admin_can_delete(self):
        operation = Operation.objects.create(
            kind=Operation.Kind.INCOME, tank=self.tank, quantity=Decimal("100"),
            price=Decimal("50"),
        )
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:operation_delete", args=[operation.pk]))
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.admin)
        response = self.client.post(reverse("inventory:operation_delete", args=[operation.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Operation.objects.count(), 0)

    def test_operation_list_filters_by_kind(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("100"), price=Decimal("50"))
        Operation.objects.create(kind=Operation.Kind.OUTCOME, tank=self.tank,
                                 quantity=Decimal("10"), price=Decimal("60"))
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:operation_list"),
                                   {"kind": Operation.Kind.OUTCOME})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["page_obj"].object_list), 1)

    def test_reports_are_available(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("inventory:report_stock")).status_code, 200)
        self.assertEqual(self.client.get(reverse("inventory:report_movement")).status_code, 200)

    def test_operation_export_csv(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("100"), price=Decimal("50"))
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:operation_export"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])

    def test_tank_with_operations_is_protected(self):
        Operation.objects.create(kind=Operation.Kind.INCOME, tank=self.tank,
                                 quantity=Decimal("100"), price=Decimal("50"))
        self.client.force_login(self.admin)
        response = self.client.post(reverse("inventory:tank_delete", args=[self.tank.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Tank.objects.filter(pk=self.tank.pk).exists())


class GuideViewTests(BaseSetup):
    """Учебная страница «Как заполнять базу»."""

    def test_guide_requires_login(self):
        response = self.client.get(reverse("inventory:guide"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_guide_available_to_auditor(self):
        self.client.force_login(self.auditor)
        response = self.client.get(reverse("inventory:guide"))
        self.assertEqual(response.status_code, 200)

    def test_guide_describes_three_ways_to_add_data(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:guide"))
        self.assertContains(response, "Формы приложения")
        self.assertContains(response, "Django Admin")
        self.assertContains(response, "seed_demo")

    def test_guide_explains_entity_chain(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:guide"))
        for term in ("Product", "Tank", "Operation",
                     "Журнал операций", "Отчёт по остаткам"):
            self.assertContains(response, term)

    def test_guide_links_to_create_forms(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:guide"))
        for url_name in ("inventory:product_create", "inventory:tank_create",
                         "inventory:operation_create", "admin:index"):
            self.assertContains(response, reverse(url_name))

    def test_sidebar_links_to_guide(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, reverse("inventory:guide"))
