# AI_CHANGELOG

## 2026-12-01 — DeepSeek V4.1 Flash Free (провайдер: opencode)

**Задача:** учебное приложение «Предприятие для учёта и автоматизации запасов
нефтепродуктов» (Django + СУБД, авторизация, формы).

### Созданные файлы

| Файл | Назначение |
|---|---|
| `manage.py`, `config/settings.py`, `config/urls.py`, `config/wsgi.py`, `config/asgi.py` | каркас Django-проекта, SQLite, ru-RU, `Europe/Moscow` |
| `accounts/models.py` | `Profile` — роль пользователя (admin/operator/auditor), сигнал автосоздания |
| `accounts/forms.py` | `LoginForm`, `RegisterForm`, `ProfileForm`, `StyledFormMixin` |
| `accounts/views.py`, `accounts/urls.py` | вход, выход (POST), регистрация, профиль, смена пароля |
| `accounts/permissions.py` | `role_required`, `editor_required`, `admin_required` |
| `accounts/context_processors.py` | роль текущего пользователя в шаблонах |
| `accounts/admin.py`, `accounts/tests.py` | админка профилей, 9 тестов авторизации |
| `inventory/models.py` | `Product`, `Tank`, `Counterparty`, `Operation` + бизнес-логика остатков |
| `inventory/forms.py` | `ProductForm`, `TankForm`, `CounterpartyForm`, `OperationForm`, `OperationFilterForm`, `PeriodForm` |
| `inventory/services.py` | агрегаты: остатки, KPI, движение за период, диаграмма |
| `inventory/views.py`, `inventory/urls.py` | дашборд, CRUD справочников, журнал, CSV-экспорт, отчёты |
| `inventory/templatetags/formatting.py` | фильтры `num`, `litres`, `plain` (русское форматирование чисел) |
| `inventory/management/commands/seed_demo.py` | демо-данные: 3 пользователя, 7 продуктов, 7 резервуаров, 6 контрагентов, ~95 операций |
| `inventory/tests.py` | 27 тестов моделей, форм, прав и отчётов |
| `templates/**` | 18 шаблонов: base, base_auth, дашборд, справочники, журнал, отчёты, ошибки 403/404 |
| `static/css/style.css`, `static/js/app.js` | оформление без внешних CDN, скрипты UI |
| `README.md`, `requirements.txt`, `.gitignore`, `start.bat` | документация и запуск |

### Ключевые решения

* `Tank.current_volume` — производное поле, пересчитывается `Tank.recalculate()`
  при каждом сохранении/удалении операции;
* нефтепродукт операции наследуется от резервуара, чтобы не было расхождений;
* проверки: приход ≤ свободного объёма, отпуск/списание ≤ остатка
  (`Operation.clean()`), смена продукта заполненного резервуара запрещена;
* автонумерация документов `ПРХ/ОТП/СПС-ГГГГММДД-NNNN`;
* разграничение прав: администратор / оператор / наблюдатель.

### Тесты

* `python manage.py test` — **36 тестов, все пройдены** (accounts 9, inventory 27);
* `python manage.py check` — ошибок нет;
* ручная проверка в браузере: вход, регистрация, дашборд, справочники, журнал,
  оформление отпуска 500 л (документ `ОТП-20261130-0003`, остаток пересчитан),
  отчёты, страница 403 для наблюдателя.

### Исправленные по ходу дефекты

1. `TruncDate` по `DateField` в SQLite 6.1 → `OperationalError`; группировка
   заменена на прямое `values("operation_date")`.
2. `|default:obj.attr` при `None` в Django 6.1 не глушит `VariableDoesNotExist` →
   заменено на явные `{% if %}`.
3. `data-price` рендерился с запятой (`54,90`) и ломал `<input type="number">` →
   добавлен фильтр `plain`.
4. Числа выводились с 4 знаками (`4 973 194,9750 ₽`) → фильтры `num`/`litres`.
