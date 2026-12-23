"""
Mixins for video drivers that let the core render with a graphics API.

.. seealso::

    :mod:`libretro.api.video.context`
        The matching :mod:`ctypes` types and callback definitions.

    :class:`.HardwareRenderVideoDriver`, :class:`.ContextNegotiationVideoDriver`
        The protocols that the mixins implement.
"""

from copy import deepcopy
from typing import override

from libretro.api.video import (
    ContextNegotiationInterfaceType,
    HardwareContext,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
)
from libretro.error import UnsupportedEnvCall

from .driver import (
    ContextNegotiationVideoDriver,
    HardwareRenderVideoDriver,
    UnsupportedContextError,
)


class HardwareRenderMixin(HardwareRenderVideoDriver):
    """
    Implements the parts of :class:`.HardwareRenderVideoDriver` that every graphics API shares:
    it keeps the core's request, and calls the core's callbacks.

    It calls ``context_destroy`` once for each context that it announced with ``context_reset``.
    Both come from the same request,
    even if the core has requested another context in the meantime.

    The driver's :meth:`~.VideoDriver.reinit` must:

    1. Call :meth:`destroy_hw_context` while the old context still exists.
    2. Replace it with the context that ``_callback`` asks for.
    3. Call ``_reset_context()`` once the core can use the new one,
       unless the core asked for :attr:`.HardwareContext.NONE`.

    Override ``_check_context()`` to refuse some requests
    for the driver's :attr:`~.HardwareRenderVideoDriver.supported_contexts`.

    List it before the driver's other base classes,
    and call ``super().__init__()`` from the driver's ``__init__``.
    """

    def __init__(self) -> None:
        """Initialize the mixin with a request for :attr:`.HardwareContext.NONE`."""
        super().__init__()
        self._callback = retro_hw_render_callback(context_type=HardwareContext.NONE)
        """The core's last request, which the next :meth:`~.VideoDriver.reinit` acts on."""

        self._live_callback: retro_hw_render_callback | None = None
        """The request behind the core's current context, or :obj:`None` if it has none."""

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        if not isinstance(callback, retro_hw_render_callback):
            raise TypeError(f"Expected a retro_hw_render_callback, got {type(callback).__name__}")

        if callback.context_type not in self.supported_contexts:
            raise UnsupportedContextError(
                f"{type(self).__name__} doesn't support hardware context {callback.context_type}"
            )

        self._check_context(callback)
        self._callback = deepcopy(callback)

    def _check_context(self, callback: retro_hw_render_callback) -> None:
        """
        Do nothing.

        Override this to refuse a request for one of the :attr:`supported_contexts`.

        :param callback: The core's request.
        :raises UnsupportedContextError: If the driver refuses the request.
        """

    def _reset_context(self) -> None:
        """Tell the core that it can use the context it requested."""
        self._live_callback = self._callback
        if self._live_callback.context_reset:
            self._live_callback.context_reset()

    @override
    def destroy_hw_context(self) -> None:
        live = self._live_callback
        self._live_callback = None  # First, in case the core's callback leads back here
        if live is not None and live.context_destroy:
            live.context_destroy()


class ContextNegotiationMixin[T: retro_hw_render_context_negotiation_interface](
    ContextNegotiationVideoDriver[T]
):
    """
    Implements :class:`.ContextNegotiationVideoDriver`
    by checking and storing what the core registers.

    The driver sets these attributes:

    ``_negotiation_class``
        The struct that it accepts.

    ``_negotiation_type``
        The ``interface_type`` of that struct.

    ``_negotiation_version``
        The newest version of the interface that it supports.

    Creating a context with the interface, which is in ``_negotiation``, is up to the driver.

    List it before the driver's other base classes,
    and call ``super().__init__()`` from the driver's ``__init__``.
    """

    _negotiation_class: type[T]
    _negotiation_type: ContextNegotiationInterfaceType
    _negotiation_version: int

    def __init__(self) -> None:
        """Initialize the mixin without an interface."""
        super().__init__()
        self._negotiation: T | None = None

    @property
    @override
    def context_negotiation_interface(self) -> T | None:
        return self._negotiation

    @context_negotiation_interface.setter
    @override
    def context_negotiation_interface(self, interface: T | None) -> None:
        if interface is not None:
            if (
                isinstance(interface, retro_hw_render_context_negotiation_interface)
                and interface.interface_type != self._negotiation_type
            ):
                raise UnsupportedEnvCall(
                    f"Expected a negotiation interface for {self._negotiation_type!r}, "
                    f"got one for {interface.interface_type}"
                )

            if not isinstance(interface, self._negotiation_class):
                raise TypeError(
                    f"Expected a {self._negotiation_class.__name__} or None, "
                    f"got {type(interface).__name__}"
                )

        # Copied so that the core doesn't have to keep its struct alive
        self._negotiation = deepcopy(interface)

    @override
    def context_negotiation_version(
        self, interface_type: ContextNegotiationInterfaceType | int
    ) -> int:
        return self._negotiation_version if interface_type == self._negotiation_type else 0


__all__ = ["HardwareRenderMixin", "ContextNegotiationMixin"]
