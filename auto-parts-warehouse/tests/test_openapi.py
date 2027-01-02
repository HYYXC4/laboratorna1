"""Лабораторна 7: документація OpenAPI як контракт.

Покриття вимог завдання:
* тест на дрейф — фіксований `spec.json` збігається зі згенерованим OpenAPI;
* метадані: версія API та перелік серверів;
* теги з описами на всі групи маршрутів;
* правило назв операцій `<група>_<дія>`: унікальні snake_case operationId,
  префікс збігається з теґом маршруту;
* summary + description + схема відповіді на кожному маршруті;
* усі реальні коди в responses: помилки посилаються на єдину схему Problem;
* приклад на кожну схему входу;
* набори названих прикладів щонайменше на двох маршрутах;
* тест валідності прикладів: усі приклади проходять валідацію відповідних
  Pydantic-схем.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app import schemas as schemas_module
from app.main import app

SPEC_PATH = Path(__file__).resolve().parent.parent / "spec.json"
OPERATION_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")

REQUEST_MODELS = [
    "PartCreate",
    "PartUpdate",
    "WorkshopCreate",
    "IssueCreate",
    "IssueUpdate",
    "IssueReturn",
    "RegisterRequest",
    "LoginRequest",
    "RefreshRequest",
    "LogoutRequest",
    "AccountCreateRequest",
    "AccountUpdateRequest",
]

# Маршрут -> (метод, клас вхідної схеми) для валідації названих прикладів.
NAMED_EXAMPLE_ROUTES = {
    ("/auth/login", "post"): schemas_module.LoginRequest,
    ("/issues", "post"): schemas_module.IssueCreate,
    ("/admin/parts", "post"): schemas_module.PartCreate,
}


@pytest.fixture(scope="module")
def spec() -> dict:
    return app.openapi()


@pytest.fixture(scope="module")
def operations(spec) -> list[tuple[str, str, dict]]:
    return [
        (method, path, operation)
        for path, methods in sorted(spec["paths"].items())
        for method, operation in methods.items()
    ]


def _ref_name(schema: dict) -> str | None:
    ref = schema.get("$ref", "")
    return ref.rsplit("/", 1)[-1] if ref else None


# --- Spec.json як фіксований артефакт: тест на дрейф ---------------------------


def test_spec_json_matches_generated_openapi(spec):
    """Дрейф-тест: spec.json у репозиторії == app.openapi() послідовно."""
    assert SPEC_PATH.exists(), "spec.json відсутній — виконай scripts/export_openapi.py"
    on_disk = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    assert on_disk == spec


def test_live_openapi_endpoint_matches_spec(client, spec):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert resp.json() == spec


def test_swagger_docs_page_available(client):
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert "swagger" in resp.text.lower()


# --- Метадані -------------------------------------------------------------------


def test_info_has_version_and_description(spec):
    assert spec["info"]["title"]
    assert spec["info"]["version"]
    assert len(spec["info"].get("description", "")) > 100


def test_servers_are_listed(spec):
    urls = [server["url"] for server in spec["servers"]]
    assert "http://localhost:8000" in urls
    assert all(url.startswith(("http://", "https://")) for url in urls)
    assert all(server.get("description") for server in spec["servers"])


# --- Теги з описами на всі групи -------------------------------------------------


def test_every_used_tag_has_description(spec, operations):
    descriptions = {tag["name"]: tag.get("description", "") for tag in spec.get("tags", [])}
    used_tags = {tag for _, _, operation in operations for tag in operation.get("tags", [])}
    assert used_tags, "маршрути без теґів?"
    for tag in used_tags:
        assert descriptions.get(tag), f"теґ {tag!r} без опису в tags_metadata"


def test_all_route_groups_are_tagged(spec, operations):
    groups = {operation["tags"][0] for _, _, operation in operations}
    assert {"auth", "parts", "workshops", "issues", "admin", "stats", "health"} <= groups


# --- Назви операцій за правилом <група>_<дія> --------------------------------------


def test_operation_ids_follow_naming_rule(spec, operations):
    ids = []
    for method, path, operation in operations:
        operation_id = operation.get("operationId")
        assert operation_id, f"немає operationId: {method.upper()} {path}"
        assert OPERATION_ID_RE.match(operation_id), operation_id
        assert "_" in operation_id, f"operationId не за правилом група_дія: {operation_id}"
        tag = operation["tags"][0]
        assert operation_id.startswith(tag + "_"), (
            f"operationId {operation_id!r} не починається з теґа {tag!r}"
        )
        ids.append(operation_id)
    assert len(ids) == len(set(ids)), "operationId дублюються"


# --- Summary/description/схема на кожному маршруті ----------------------------------


def test_every_operation_has_summary_description_and_responses(operations):
    for method, path, operation in operations:
        where = f"{method.upper()} {path}"
        assert operation.get("summary"), f"немає summary: {where}"
        assert operation.get("description"), f"немає description: {where}"
        assert operation.get("responses"), f"немає responses: {where}"
        # Схема відповіді: для успішного коду — або content зі схемою, або
        # явний опис для 204 (тіла немає за визначенням).
        success = operation["responses"]
        assert any(code.startswith("2") for code in success), where
        for code, response in success.items():
            if code.startswith("2") and code != "204":
                content = response.get("content", {})
                assert content, f"{where} {code}: немає схеми відповіді"
                assert any("schema" in media for media in content.values()), where


# --- Реальні коди помилок зі схемою Problem ------------------------------------------


def test_problem_schema_is_in_components(spec):
    assert "Problem" in spec["components"]["schemas"]
    problem = spec["components"]["schemas"]["Problem"]
    for field in ("type", "title", "status"):
        assert field in problem["properties"]


def test_error_responses_reference_problem_schema(operations):
    checked = 0
    for method, path, operation in operations:
        for code, response in operation["responses"].items():
            if not code.startswith(("4", "5")):
                continue
            media = response.get("content", {})
            refs = {
                _ref_name(media_schema.get("schema", {}))
                for media_schema in media.values()
            }
            assert "Problem" in refs, f"{method.upper()} {path} {code}: помилка не є Problem"
            checked += 1
    assert checked >= 20, "підозріло мало кодів помилок для перевірки"


def test_specific_real_error_codes_are_documented(spec):
    def codes(path: str, method: str) -> set[str]:
        return set(spec["paths"][path][method]["responses"])

    assert "409" in codes("/issues", "post")        # недостатньо залишку
    assert "409" in codes("/issues/{issue_id}/return", "post")  # заявку завершено
    assert "410" in codes("/parts", "get")          # v1 після Sunset
    assert "403" in codes("/admin/parts", "post")   # лише admin
    assert "401" in codes("/auth/login", "post")
    assert "422" in codes("/auth/register", "post")
    assert "404" in codes("/parts/{part_id}", "get")
    assert "503" in codes("/issues", "post")


# --- Приклад на кожну схему входу ----------------------------------------------------


def test_every_input_schema_has_example(spec):
    components = spec["components"]["schemas"]
    for name in REQUEST_MODELS:
        assert name in components, f"немає схеми {name}"
        assert "example" in components[name], f"схема {name} без прикладу"


def test_input_schema_examples_are_valid(spec):
    """Тест валідності прикладів: кожен приклад проходить свою схему."""
    components = spec["components"]["schemas"]
    for name in REQUEST_MODELS:
        model = getattr(schemas_module, name)
        model.model_validate(components[name]["example"])


# --- Названі приклади щонайменше на двох маршрутах --------------------------------------


def _named_examples(spec) -> dict[tuple[str, str], dict]:
    found = {}
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            body = operation.get("requestBody", {})
            for media in body.get("content", {}).values():
                examples = media.get("examples", {})
                if examples:
                    found[(path, method)] = examples
    return found


def test_named_examples_on_at_least_two_routes(spec):
    found = _named_examples(spec)
    assert len(found) >= 2, "треба набори названих прикладів щонайменше на двох маршрутах"
    for route, examples in found.items():
        assert len(examples) >= 2, f"{route}: треба щонайменше 2 іменовані приклади"
        for name, example in examples.items():
            assert example.get("summary"), f"{route} {name}: немає summary прикладу"
            assert "value" in example, f"{route} {name}: немає value прикладу"


def test_named_examples_are_valid(spec):
    found = _named_examples(spec)
    for route, model in NAMED_EXAMPLE_ROUTES.items():
        assert route in found, f"немає названих прикладів на {route}"
        for name, example in found[route].items():
            model.model_validate(example["value"])


# --- V1/V2 у документації ----------------------------------------------------------------


def test_v1_and_v2_schemas_documented_separately(spec):
    schemas = spec["components"]["schemas"]
    assert "quantity_available" in schemas["PartOut"]["properties"]
    assert "unit" in schemas["PartOut"]["properties"]
    assert "quantity_available" not in schemas["PartV2Out"]["properties"]
    assert {"quantity", "unit"} <= set(schemas["PartV2Out"]["properties"])
    v2 = spec["paths"]["/v2/parts/{part_id}"]["get"]
    assert v2["operationId"] == "parts_get_v2"
