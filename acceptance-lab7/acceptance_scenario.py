"""Приймальний сценарій лабораторної 7 (варіант 2 — склад автозапчастин).

Виконується **згенерованим клієнтом** (`generated_client`, openapi-python-client
зі `spec.json` основного проєкту) у чистому проєкті — без коду застосунку.

Сценарій варіанта:
1. вхід комірника (`employee`);
2. пошук деталі за артикулом (SKU) у каталозі v1;
3. оформлення видачі зі складу (списання залишку на 1 одиницю);
4. перевірка списання через v2 (`quantity` зменшився);
5. повернення деталі на склад і відновлення залишку.

Передумови: сервер основного проєкту запущено, базу заповнено seed
(400 деталей / 100 цехів / 1500 видач, демо-акаунти).

Використання:
    python acceptance_scenario.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import sys
import time

from generated_client.api.auth import auth_login
from generated_client.api.issues import issues_create, issues_return
from generated_client.api.parts import parts_get_v2, parts_list_v1
from generated_client.api.workshops import workshops_list
from generated_client.client import AuthenticatedClient, Client
from generated_client.models.issue_create import IssueCreate
from generated_client.models.issue_out import IssueOut
from generated_client.models.issue_return import IssueReturn
from generated_client.models.login_request import LoginRequest
from generated_client.models.problem import Problem
from generated_client.models.token_pair_out import TokenPairOut


def fail(step: str, result: object) -> None:
    detail = (
        f"Problem status={result.status} type={result.type} detail={result.detail}"
        if isinstance(result, Problem)
        else repr(result)
    )
    print(f"FAIL [{step}]: {detail}")
    sys.exit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", default="storekeeper@example.com")
    parser.add_argument("--password", default="store12345")
    args = parser.parse_args()

    # 1. Вхід комірника анонімним клієнтом.
    anon = Client(base_url=args.base_url)
    login = auth_login.sync(
        client=anon,
        body=LoginRequest(email=args.email, password=args.password),
    )
    if not isinstance(login, TokenPairOut):
        fail("логін комірника", login)
    print(f"[1] Вхід комірника ({args.email}): OK, отримано access-токен")

    auth = AuthenticatedClient(base_url=args.base_url, token=login.access_token)

    # 2. Пошук деталі за артикулом: спочатку беремо SKU першої деталі каталогу,
    #    потім шукаємо саме за цим артикулом.
    first_page = parts_list_v1.sync(client=auth, limit=1)
    if not isinstance(first_page, list) or not first_page:
        fail("каталог v1", first_page)
    part_id, sku = first_page[0].id, first_page[0].sku

    found = parts_list_v1.sync(client=auth, search=sku)
    if not isinstance(found, list) or not any(p.sku == sku for p in found):
        fail("пошук за артикулом", found)
    print(f"[2] Пошук деталі за артикулом {sku}: знайдено, id={part_id}")

    # Залишок до видачі — у схемі v2; беремо перший активний цех.
    before = parts_get_v2.sync(part_id, client=auth)
    workshops = workshops_list.sync(client=auth, limit=1)
    if not isinstance(workshops, list) or not workshops:
        fail("довідник цехів", workshops)
    workshop_id = workshops[0].id
    assert not isinstance(before, Problem)

    # 3. Оформлення видачі зі складу на 1 одиницю.
    issue = issues_create.sync(
        client=auth,
        body=IssueCreate(part_id=part_id, workshop_id=workshop_id, quantity=1),
    )
    if not isinstance(issue, IssueOut):
        fail("оформлення видачі", issue)
    print(f"[3] Видачу оформлено: заявка id={issue.id}, цех id={workshop_id}, 1 од.")

    # 4. Списання: залишок у v2 зменшився рівно на 1.
    after_issue = parts_get_v2.sync(part_id, client=auth)
    assert not isinstance(after_issue, Problem)
    assert after_issue.quantity == before.quantity - 1, (
        before.quantity,
        after_issue.quantity,
    )
    print(
        f"[4] Списання підтверджено: quantity {before.quantity} -> "
        f"{after_issue.quantity} (unit={after_issue.unit})"
    )

    # 5. Повернення на склад: заявку завершено, залишок відновлено.
    returned = issues_return.sync(issue.id, client=auth, body=IssueReturn())
    if not isinstance(returned, IssueOut) or returned.returned_at is None:
        fail("повернення на склад", returned)
    # Межа транзакції на сервері комітить після відповіді, тому наступне
    # читання може на мить побачити попереднє значення — опитуємо кілька разів.
    after_return = None
    for _ in range(20):
        candidate = parts_get_v2.sync(part_id, client=auth)
        if not isinstance(candidate, Problem) and candidate.quantity == before.quantity:
            after_return = candidate
            break
        time.sleep(0.25)
    assert after_return is not None, "залишок не відновився після повернення"
    print(f"[5] Повернення виконано: returned_at={returned.returned_at}, "
          f"quantity відновлено до {after_return.quantity}")

    print("\nACCEPTANCE OK: логін комірника, пошук за артикулом, видача зі "
          "списанням і повернення виконані згенерованим клієнтом.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
