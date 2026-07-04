"""Auto-discovering demo registry.

Any package directory under ``src/demos/`` whose ``__init__.py`` exposes a
module-level ``DEMO: Demo`` is registered here. Adding demo #3 requires no
edits outside its own package.
"""

from __future__ import annotations

import importlib
import pkgutil

from src.demos.registry import Demo


def _discover() -> dict[str, Demo]:
    registry: dict[str, Demo] = {}
    for info in pkgutil.iter_modules(__path__):
        if not info.ispkg:
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        demo = getattr(module, "DEMO", None)
        if isinstance(demo, Demo):
            registry[demo.name] = demo
    return registry


DEMO_REGISTRY: dict[str, Demo] = _discover()

__all__ = ["DEMO_REGISTRY", "Demo"]
