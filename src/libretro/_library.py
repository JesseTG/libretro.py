"""Finds the shared libraries that are built along with libretro.py."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path


def shared_library_name(stem: str) -> str:
    """
    Return the file name of a shared library on the current platform.

    :param stem: The name of the library, without an extension.
    :return: ``stem`` plus ``".dll"`` on Windows, ``".dylib"`` on macOS, ``".so"`` elsewhere.
    """
    if sys.platform == "win32":
        return f"{stem}.dll"
    if sys.platform == "darwin":
        return f"{stem}.dylib"
    return f"{stem}.so"


def find_shared_library(package: str, stem: str) -> Path | None:
    """
    Search the :obj:`__path__` of ``package`` for a shared library.

    :param package: The full name of the package that the library was installed into.
    :param stem: The name of the library, without an extension.
    :return: The first matching path, or :obj:`None` if no candidate exists.
    """
    filename = shared_library_name(stem)
    # Editable installs of scikit-build-core projects extend ``__path__`` with
    # both the source tree and the install directory containing the compiled
    # artifacts; ``importlib.resources.files`` only returns the first entry,
    # so we look at the package's own ``__path__`` to multiplex across both.
    for root in importlib.import_module(package).__path__:
        candidate = Path(root) / filename
        if candidate.is_file():
            return candidate
    return None
