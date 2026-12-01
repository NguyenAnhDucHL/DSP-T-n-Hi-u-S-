"""Kiểm tra tính toàn vẹn đóng gói & ranh giới phụ thuộc 1 chiều (theo chuẩn `test_packaging.py` của `django-crm`)."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

REQUIRED_DOMAIN_PACKAGES = ("config", "common", "discovery", "studio", "streaming", "tests")


def test_pyproject_declares_aec_dsp_backend_package() -> None:
    pyproject_path = BACKEND_DIR / "pyproject.toml"
    assert pyproject_path.is_file()
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    wheel_pkgs = data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert "aec_dsp_backend" in wheel_pkgs


def test_domain_packages_and_entrypoint_exist() -> None:
    for pkg in REQUIRED_DOMAIN_PACKAGES:
        pkg_dir = BACKEND_DIR / pkg
        assert pkg_dir.is_dir(), f"Missing domain package {pkg}"
        assert (pkg_dir / "__init__.py").is_file(), f"Missing __init__.py in {pkg}"

    for domain in ("discovery", "studio", "streaming"):
        assert (BACKEND_DIR / domain / "views.py").is_file()
        assert (BACKEND_DIR / domain / "urls.py").is_file()

    assert (BACKEND_DIR / "docker" / "entrypoint.sh").is_file()


def test_one_directional_common_and_zero_gui_dependency() -> None:
    """Ràng buộc kiến trúc chuẩn `django-crm`:
    1. Không file nào trong `aec_dsp_backend` được import `PyQt5` hay `aec_desktop_app`.
    2. Gói `common/` chỉ được phép được các domain khác gọi vào, tuyệt đối không import ngược `config`, `discovery`, `studio`, `streaming`.
    """
    forbidden_gui_roots = {"PyQt5", "aec_desktop_app"}
    forbidden_from_common = (
        "aec_dsp_backend.config",
        "aec_dsp_backend.discovery",
        "aec_dsp_backend.studio",
        "aec_dsp_backend.streaming",
    )

    for py_file in BACKEND_DIR.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        in_common = "common" in py_file.parts

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in forbidden_gui_roots, (
                        f"{py_file} imports forbidden GUI module {alias.name}"
                    )
                    if in_common:
                        assert not alias.name.startswith(forbidden_from_common), (
                            f"common module {py_file} must not import domain {alias.name}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root not in forbidden_gui_roots, (
                    f"{py_file} imports forbidden GUI module {node.module}"
                )
                if in_common:
                    assert not node.module.startswith(forbidden_from_common), (
                        f"common module {py_file} must not import domain {node.module}"
                    )
