"""Kiểm tra tính toàn vẹn đóng gói & chiều phụ thuộc 1 chiều (theo chuẩn `test_packaging.py` của `django-crm`)."""

from __future__ import annotations

import ast
from pathlib import Path
import tomllib

CORE_DIR = Path(__file__).resolve().parent.parent


def test_pyproject_declares_aec_dsp_core_package() -> None:
    pyproject_path = CORE_DIR / "pyproject.toml"
    assert pyproject_path.is_file()
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    wheel_pkgs = data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert "aec_dsp_core" in wheel_pkgs


def test_subpackages_exist_and_have_init() -> None:
    for sub in ("filters", "processors", "services", "tests"):
        sub_dir = CORE_DIR / sub
        assert sub_dir.is_dir(), f"Missing subpackage {sub}"
        assert (sub_dir / "__init__.py").is_file(), f"Missing __init__.py in {sub}"


def test_one_directional_dependency_boundary() -> None:
    """`constants`, `base`, `models`, `processors`, `filters` không được import ngược lên `services`, `PyQt5` hay `fastapi`."""
    forbidden_roots = {"PyQt5", "fastapi", "aec_dsp_backend", "aec_desktop_app"}

    for py_file in CORE_DIR.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        is_lower_layer = "services" not in py_file.parts and py_file.name not in {
            "__init__.py",
            "aec_service.py",
            "demo_service.py",
            "realtime_aec_service.py",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in forbidden_roots, f"{py_file} imports forbidden {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root not in forbidden_roots, f"{py_file} imports forbidden {node.module}"
                if is_lower_layer:
                    assert not node.module.startswith("aec_dsp_core.services"), (
                        f"Lower layer {py_file} must not import {node.module}"
                    )
