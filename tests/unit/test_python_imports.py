"""Python imports in the structure graph: module names come from the package layout (`__init__.py`), so an edge
exists only where an import names a file of the repository."""

from __future__ import annotations

from seamline.domain.structure import ProjectMaps, build
from seamline.domain.symbols import extract

SERVICE = '''"""Order service.

from shop.secret import nothing   <- inside a docstring, not an import
"""
import os
import shop.billing.invoice as invoice
from shop.orders import model, repository  # noqa: F401
from shop.orders.model import Order
from . import pricing
from .. import billing
from ..billing.tax import (
    vat,
    rounding,
)
# from shop.legacy import old
import requests
'''


def test_imports_are_read_from_import_statements_only() -> None:
    s = extract("src/shop/orders/service.py", SERVICE)
    # `from X import name` is written X:name; resolution decides whether name is a submodule or a member of X.
    assert s.imports == (
        "os",
        "shop.billing.invoice",
        "shop.orders:model",
        "shop.orders:repository",
        "shop.orders.model:Order",
        ".:pricing",
        "..:billing",
        "..billing.tax:vat",
        "..billing.tax:rounding",
        "requests",
    )


def tree(files: dict[str, str]) -> dict[str, set[str]]:
    graph = build({path: extract(path, text) for path, text in files.items()}, ProjectMaps())
    return {source: targets for source, targets in graph.edges.items() if targets}


def test_absolute_relative_and_submodule_imports_resolve_to_files() -> None:
    files = {
        "src/shop/__init__.py": "",
        "src/shop/orders/__init__.py": "",
        "src/shop/orders/service.py": SERVICE,
        "src/shop/orders/model.py": "class Order: ...\n",
        "src/shop/orders/repository.py": "",
        "src/shop/orders/pricing.py": "",
        "src/shop/billing/__init__.py": "",
        "src/shop/billing/invoice.py": "",
        "src/shop/billing/tax.py": "vat = 0.19\n",
        "src/shop/legacy.py": "",
    }
    assert tree(files) == {
        "src/shop/orders/service.py": {
            "src/shop/billing/invoice.py",
            "src/shop/orders/model.py",
            "src/shop/orders/repository.py",
            "src/shop/orders/pricing.py",
            "src/shop/billing/__init__.py",
            "src/shop/billing/tax.py",
        }
    }


def test_a_script_outside_any_package_is_a_top_level_module() -> None:
    files = {
        "scripts/report.py": "from helpers import load\nimport shop\n",
        "scripts/helpers.py": "def load(): ...\n",
        "src/shop/__init__.py": "",
    }
    assert tree(files) == {"scripts/report.py": {"scripts/helpers.py", "src/shop/__init__.py"}}


def test_a_package_name_used_twice_resolves_to_nothing() -> None:
    files = {
        "a/shop/__init__.py": "",
        "b/shop/__init__.py": "",
        "app.py": "import shop\n",
    }
    assert tree(files) == {}
