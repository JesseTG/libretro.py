"""
OpenGL-backed :class:`.VideoDriver` implementations.

Imports :mod:`moderngl` and PyOpenGL on first access to a driver,
so programs that never use OpenGL never load them,
and the rest of :mod:`libretro.drivers.video`
remains usable when they're not installed.

.. seealso::

    :mod:`libretro.api.video.render`
        The hardware-render callback types these drivers implement.
"""

# Underscored so star imports skip it; pyright still reads _typing.TYPE_CHECKING
import typing as _typing

if _typing.TYPE_CHECKING:
    from .moderngl import ModernGlVideoDriver as ModernGlVideoDriver
else:
    # Hidden from type checkers so they still flag unknown names

    def __getattr__(name: str):
        """Import :class:`.ModernGlVideoDriver` on first access."""
        if name == "ModernGlVideoDriver":
            try:
                from .moderngl import ModernGlVideoDriver
            except ImportError as e:  # moderngl or PyOpenGL is missing
                raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from e

            return ModernGlVideoDriver

        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
