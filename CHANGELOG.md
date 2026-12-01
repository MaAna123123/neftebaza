# CHANGELOG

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

## 2026-12-01 — DeepSeek V4.1 Flash Free (провайдер: opencode)

**Задача:** редизайн интерфейса под диспетчерскую нефтебазы + учебная
страница «Как заполнять базу» с тестами (TDD) и проверкой в браузере.

### Изменённые файлы

| Файл | Что сделано |
|---|---|
| `static/css/style.css` | тема переписана с нуля: светлая рабочая область, графитовое меню, янтарные действия, плотные таблицы, плоские метки |
| `templates/base.html` | каркас: графитовый сайдбар с группами разделов, компактный топбар, SVG-иконки, favicon, skip-link, ссылка «Как заполнять базу» |
| `templates/base_auth.html`, `templates/accounts/login.html` | двухпанельный экран входа, блок демо-доступа |
| `templates/inventory/dashboard.html` | KPI-полоса, подсказка о порядке ввода, плотный резервуарный парк, две таблицы внизу |
| `templates/inventory/*_list.html`, `*_form.html`, `report_*.html` | плотные таблицы, `min-width` для широких отчётов, единые классы кнопок и полей |
| `templates/403.html`, `templates/404.html`, `confirm_delete.html` | страницы ошибок и подтверждения в новой сетке |
| `static/js/app.js` | мобильное меню: `aria-expanded`, закрытие по Esc и по выбору пункта |
| `inventory/tests.py` | `GuideViewTests` — 6 тестов новой страницы (написаны до реализации) |
| `inventory/views.py`, `inventory/urls.py` | маршрут `/guide/` (`inventory:guide`), доступ для всех ролей |
| `templates/inventory/guide.html` | инструкция: цепочка данных, карта «где видно», три способа ввода, чек-лист, счётчики |

### Ключевые решения

* дизайн-система на CSS-переменных (`--graphite`, `--amber`, `--line`), без внешних CDN;
* янтарный цвет только для главных действий и предупреждений, остальное — нейтральные тона;
* имена классов сохранены, поэтому вьюхи и формы не менялись;
* `.grid > * { min-width: 0 }` — иначе широкие таблицы распирали страницу на мобильных;
* KPI-полоса на `box-shadow` вместо `gap: 1px`, чтобы неполный последний ряд не давал серое пятно;
* страница `/guide/` доступна наблюдателю и не раскрывает ничего, кроме структуры БД.

### Тесты и проверка

* `python manage.py test` — **42 теста, все пройдены** (было 36, добавлено 6);
* `python manage.py check` — ошибок нет;
* браузер (Chromium в OpenCode): вход `operator/operator12345`, дашборд,
  журнал, справочники, отчёты, `/guide/`, профиль, страница 403 под
  наблюдателем — без ошибок консоли и горизонтальной прокрутки;
* адаптивность проверена в iframe-песочнице на 320 / 390 / 768 px:
  переполнения нет ни на одной из 10 страниц, боковое меню уходит за экран
  и открывается по кнопке;
* функциональная проверка формы: приход 100 л в РВС-1 → документ
  `ПРХ-20261201-0001`, остаток и KPI пересчитались; тестовая запись удалена,
  демо-данные восстановлены (94 операции, РВС-1 — 18 945,64 л);
* Lighthouse: accessibility 0.95, best practices 1.0.

### Git

Инициализирован репозиторий: `baseline` (исходное состояние) → `guide`
(страница + тесты) → `redesign` (тема и шаблоны) → `docs`.

## 2026-12-01 — DeepSeek V4.1 Flash Free (провайдер: opencode)

**Задача:** ТЗ `docs/PROJECT_CLARITY_TZ.md` — сделать устройство проекта
понятным: карта проекта, единые заголовки Python-файлов, пояснения связей
моделей и правил остатков.

### Изменённые файлы

| Файл | Что сделано |
|---|---|
| `docs/PROJECT_MAP.md` | новый файл: дерево репозитория, путь к SQLite и блок `DATABASES`, таблицы, схема связей, маршрут данных, инструкции по добавлению записи, поля и модели, команды проверки |
| `docs/PROJECT_CLARITY_TZ.md` | ТЗ добавлено в репозиторий (раньше лежало вне Git) |
| `manage.py`, `config/settings.py`, `config/urls.py`, `inventory/models.py`, `inventory/forms.py`, `inventory/views.py`, `inventory/services.py`, `inventory/admin.py`, `inventory/management/commands/seed_demo.py`, `accounts/models.py`, `accounts/forms.py`, `accounts/views.py`, `accounts/permissions.py` | заголовки приведены к виду «что в файле и когда менять»; строки `AI-EDIT` из заголовков удалены по прямому требованию ТЗ (п. 2), авторство сохранено в этом файле |
| `inventory/models.py` | комментарии у связей `Tank.product`, `Operation.tank`, `Operation.product`, `Operation.counterparty`, `Operation.created_by`: кардинальность и смысл `on_delete`; пояснения к формуле остатка, `current_volume`, проверкам объёма, автонумерации и пересчёту резервуара |
| `accounts/models.py` | комментарий у `Profile.user` (один к одному, `CASCADE`) |
| `README.md` | раздел «Устройство проекта» со ссылкой на `docs/PROJECT_MAP.md`, строка карты в дереве проекта |
| `templates/inventory/guide.html` | текстовая ссылка на `docs/PROJECT_MAP.md` без абсолютного пути |

### Ключевые решения

* стандартные имена Django-файлов не менялись;
* схема БД, миграции, бизнес-логика, CSS и поведение сайта не изменены;
* карта исправлена по факту кода: в `DATABASES` добавлен `OPTIONS.timeout`, в дерево — `accounts/context_processors.py`;
* комментарии объясняют причину и ограничение, а не пересказывают синтаксис.

### Тесты и проверка

* `manage.py check` — ошибок нет;
* `manage.py makemigrations --check --dry-run` — `No changes detected`;
* `manage.py test` — **42 теста, все пройдены**;
* `git diff --check` — замечаний нет;
* `/guide/` под `operator` — ответ 200, ссылка на карту отображается.

### Git

Коммиты: `docs: add project map and database guide` →
`docs: clarify model relations and data flow`.

## 2026-12-01 — DeepSeek V4.1 Flash Free (провайдер: opencode)

**Задача:** переименовать файлы истории по решению владельца проекта.

| Было | Стало |
|---|---|
| `AI_CHANGELOG.md` | `CHANGELOG.md` |
| `AI_HANDOFF.md` | `HANDOFF.md` |

Содержимое записей не менялось, обновлены заголовки и внутренняя ссылка в
`HANDOFF.md`. `.Rhistory` (артефакт R IDE) добавлен в `.gitignore`.

Проверка: `manage.py check` и `manage.py test` не требовались — изменены только
Markdown-файлы; `git diff --check` замечаний не дал.

## 2026-12-01 — DeepSeek V4.1 Flash Free (провайдер: opencode)

**Задача:** положить демонстрационную базу в репозиторий, чтобы после
клонирования сайт запускался с готовыми данными.

* `db.sqlite3` (217 КБ, 3 пользователя, 7 продуктов, 7 резервуаров,
  6 контрагентов, 94 операции) добавлен в Git;
* в `.gitignore` правило `*.sqlite3` дополнено исключением `!db.sqlite3`;
* README: отмечено, что база уже в репозитории и `migrate`/`seed_demo`
  нужны только при пересоздании.

Данные демонстрационные, реальных сведений о контрагентах нет.
