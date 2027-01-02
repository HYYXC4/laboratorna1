# Звіт. Лабораторна робота 3. Проєктування ресурсів, методів і кодів стану

Виконав: Кравченко Валерій 51-381
Предметна область: склад автозапчастин.

- Гілка: https://github.com/HYYXC4/laboratorna1/tree/lab-03-api-design
- Коміт з узгодженими таблицею та реалізацією: 

# Контракт API: склад автозапчастин

Правило для чужого ресурсу: зміна чужої видачі дає 403 (читання відкрите всім). Застосовано в PATCH /api/v1/issues/{issue_id}.

| Шлях | Метод | Безпечний | Ідемпотентний | Успіх | Відмови | Обґрунтування |
|---|---|---|---|---|---|---|
| /health | GET | так | так | 200 | - | Перевірка живості нічого не змінює. |
| /api/v1/parts | GET | так | так | 200 | 422 | Порожній результат фільтра є успіхом, неправильні параметри дають 422. |
| /api/v1/parts | POST | ні | — | 201 | 401, 409, 422 | Створення з Location; повтор дасть 409, бо артикул унікальний. |
| /api/v1/parts/{part_id} | GET | так | так | 200 | 404, 422 | Відсутній елемент дає 404. |
| /api/v1/parts/{part_id} | PUT | ні | так | 200 | 401, 404, 409, 422 | Повна заміна, повтор дає той самий стан. |
| /api/v1/parts/{part_id} | PATCH | ні | ні | 200 | 401, 404, 409, 422 | Часткова зміна, 409 за зайнятого артикула чи суперечливих залишків. |
| /api/v1/parts/{part_id} | DELETE | ні | так | 204 | 401, 403, 409, 422 | Повтор теж 204; 409, якщо є постачання або видачі. |
| /api/v1/parts/{part_id}/issues | GET | так | так | 200 | 404, 422 | Вкладений перелік видач однієї деталі. |
| /api/v1/workshops | GET | так | так | 200 | 422 | Колекція в спільному конверті. |
| /api/v1/workshops | POST | ні | — | 201 | 401, 409, 422 | Повтор дасть 409, бо назва унікальна. |
| /api/v1/workshops/{workshop_id} | GET | так | так | 200 | 404, 422 | Канонічна адреса майстерні. |
| /api/v1/workshops/{workshop_id} | PATCH | ні | ні | 200 | 401, 404, 409, 422 | 409, якщо нова назва зайнята. |
| /api/v1/workshops/{workshop_id} | DELETE | ні | так | 204 | 401, 403, 409, 422 | Не можна видалити майстерню з видачами. |
| /api/v1/issues | GET | так | так | 200 | 422 | Фільтри за деталлю, майстернею та станом. |
| /api/v1/issues | POST | ні | — | 201 | 401, 404, 409, 422 | Повтор з тим самим Idempotency-Key повертає ту саму видачу; без ключа створить нову. |
| /api/v1/issues/{issue_id} | GET | так | так | 200 | 404, 422 | Адреса видачі не залежить від деталі. |
| /api/v1/issues/{issue_id} | PATCH | ні | ні | 200 | 401, 403, 404, 409, 422 | 403 для чужої видачі, 409 для вже закритої. |
| /api/v1/suppliers | GET | так | так | 200 | 422 | Колекція постачальників. |
| /api/v1/suppliers | POST | ні | — | 201 | 401, 422 | Повтор створить дубль: природного ключа в постачальника поки немає. |
| /api/v1/suppliers/{supplier_id} | GET | так | так | 200 | 404, 422 | Адреса з Location. |
| /api/v1/deliveries | GET | так | так | 200 | 422 | Колекція постачань. |
| /api/v1/deliveries | POST | ні | — | 201 | 401, 404, 409, 422 | Повтор створить друге постачання: захисту від повтору поки немає. |
| /api/v1/deliveries/{delivery_id} | GET | так | так | 200 | 404, 422 | Адреса з Location. |


## Звірка схеми з таблицею
```
GET    /api/v1/deliveries                       200,422
POST   /api/v1/deliveries                       201,401,404,409,422
GET    /api/v1/deliveries/{delivery_id}         200,404,422
GET    /api/v1/issues                           200,422
POST   /api/v1/issues                           201,401,404,409,422
GET    /api/v1/issues/{issue_id}                200,404,422
PATCH  /api/v1/issues/{issue_id}                200,401,403,404,409,422
GET    /api/v1/parts                            200,422
POST   /api/v1/parts                            201,401,409,422
GET    /api/v1/parts/{part_id}                  200,404,422
PUT    /api/v1/parts/{part_id}                  200,401,404,409,422
PATCH  /api/v1/parts/{part_id}                  200,401,404,409,422
DELETE /api/v1/parts/{part_id}                  204,401,403,409,422
GET    /api/v1/parts/{part_id}/issues           200,404,422
GET    /api/v1/suppliers                        200,422
POST   /api/v1/suppliers                        201,401,422
GET    /api/v1/suppliers/{supplier_id}          200,404,422
GET    /api/v1/workshops                        200,422
POST   /api/v1/workshops                        201,401,409,422
GET    /api/v1/workshops/{workshop_id}          200,404,422
PATCH  /api/v1/workshops/{workshop_id}          200,401,404,409,422
DELETE /api/v1/workshops/{workshop_id}          204,401,403,409,422
GET    /health                                  200
```
Розбіжностей із таблицею немає.

Маршрути /sync, /async, /hash з першої роботи вимірювальні, тому приховані зі схеми.

## Протокол перевірок
### Створення
```
> POST /api/v1/parts
> {"sku":"BRK-1042","name":"Гальмівні колодки","price":850,"quantity":4}
HTTP 201 Created
location: /api/v1/parts/1
content-length: 126
{"sku":"BRK-1042","name":"Гальмівні колодки","price":850.0,"min_stock":0,"max_stock":1000,"id":1,"quantity":4}
```
### Дублікат
```
> POST /api/v1/parts
> {"sku":"BRK-1042","name":"Гальмівні колодки","price":850,"quantity":4}
HTTP 409 Conflict
content-length: 68
{"detail":"деталь з таким артикулом уже є"}
```
### limit=0
```
> GET /api/v1/parts?limit=0
HTTP 422 Unprocessable Entity
content-length: 144
{"detail":[{"type":"greater_than_equal","loc":["query","limit"],"msg":"Input should be greater than or equal to 1","input":"0","ctx":{"ge":1}}]}
```
### Чуже значення sort
```
> GET /api/v1/parts?sort=password
HTTP 422 Unprocessable Entity
content-length: 248
{"detail":[{"type":"literal_error","loc":["query","sort"],"msg":"Input should be 'name', '-name', 'price', '-price', 'quantity' or '-quantity'","input":"password","ctx":{"expected":"'name', '-name', 'price', '-price', 'quantity' or '-quantity'"}}]}
```
### Видалення та повторне видалення
```
> DELETE /api/v1/parts/1
HTTP 204 No Content
```
```
> DELETE /api/v1/parts/1
HTTP 204 No Content
```

## Тести
Ідемпотентність:
```
..                                                                       [100%]
2 passed in 0.29s
```
Усі тести:
```
.......................                                                  [100%]
23 passed in 1.14s
```

## Проєктні рішення
**Пагінація: зсув (limit/offset).** Очікуваний розмір складу до кількох тисяч деталей, тому великий OFFSET не є проблемою, а зсув дає total і номери сторінок. Курсор потрібен для значно більших колекцій.

**Повторний POST: заголовок Idempotency-Key.** Ідентифікатор видачі призначає сервер, тому PUT з ідентифікатором клієнта не підійшов. Сховище поки в пам'яті: унікальність ключа забезпечує словник, а між перевіркою і записом немає await. Це працює лише в одному воркері; унікальний індекс з'явиться разом із базою даних.

**Чужий ресурс: 403.** Читання видач відкрите всім, тому приховувати їх існування кодом 404 немає сенсу. Обробник: close_issue.
