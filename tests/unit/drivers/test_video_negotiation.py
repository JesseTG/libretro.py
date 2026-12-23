# These tests intentionally call the composite driver's protected env handlers;
# the TypedPointer casts are runtime-equivalent to the handlers' annotations.
# pyright: reportPrivateUsage=false, reportArgumentType=false

from ctypes import POINTER, addressof, c_void_p, cast, pointer
from typing import override

import pytest

from libretro.api.environment import EnvironmentCall
from libretro.api.video import (
    ContextNegotiationInterfaceType,
    HardwareContext,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_context_negotiation_interface_vulkan,
    retro_hw_render_interface,
)
from libretro.ctypes import c_void_ptr
from libretro.drivers.audio import ArrayAudioDriver
from libretro.drivers.environment.composite import CompositeEnvironmentDriver
from libretro.drivers.input import IterableInputDriver
from libretro.drivers.video import (
    ArrayVideoDriver,
    ContextNegotiationVideoDriver,
    MultiVideoDriver,
    RenderInterfaceVideoDriver,
    VideoDriver,
)

from .video_stand_ins import PlainVideoDriver


def _vulkan_negotiation_iface() -> retro_hw_render_context_negotiation_interface_vulkan:
    return retro_hw_render_context_negotiation_interface_vulkan(
        interface_type=ContextNegotiationInterfaceType.VULKAN,
        interface_version=2,
    )


def _composite(video: VideoDriver) -> CompositeEnvironmentDriver:
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=video,
    )


class _InterfaceVideoDriver(
    PlainVideoDriver, RenderInterfaceVideoDriver[retro_hw_render_interface]
):
    def __init__(self, interface: retro_hw_render_interface) -> None:
        super().__init__()
        self._interface = interface

    @property
    @override
    def hw_render_interface(self) -> retro_hw_render_interface | None:
        return self._interface


def test_software_driver_does_not_negotiate():
    assert not isinstance(ArrayVideoDriver(), ContextNegotiationVideoDriver)


def test_composite_returns_false_when_driver_rejects():
    env = _composite(ArrayVideoDriver())
    iface = _vulkan_negotiation_iface()
    ptr = cast(pointer(iface), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._set_hw_render_context_negotiation_interface(ptr) is False


def test_multi_driver_stores_negotiation_interface():
    driver = MultiVideoDriver({HardwareContext.NONE: ArrayVideoDriver})
    iface = _vulkan_negotiation_iface()

    driver.context_negotiation_interface = iface
    iface.interface_version = 0  # The core reuses the struct's memory

    stored = driver.context_negotiation_interface
    assert stored is not None
    assert stored.interface_version == 2


def test_composite_accepts_interface_with_multi_driver():
    driver = MultiVideoDriver({HardwareContext.NONE: ArrayVideoDriver})
    env = _composite(driver)
    iface = _vulkan_negotiation_iface()
    ptr = cast(pointer(iface), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._set_hw_render_context_negotiation_interface(ptr) is True
    stored = driver.context_negotiation_interface
    assert stored is not None
    assert stored.interface_type == ContextNegotiationInterfaceType.VULKAN
    assert stored.interface_version == 2


@pytest.mark.vulkan
def test_negotiation_support_reports_version_for_vulkan_capable_driver():
    # The version comes from the driver that serves the interface type,
    # even before the core has requested a Vulkan context
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    driver = MultiVideoDriver(
        {HardwareContext.NONE: ArrayVideoDriver, HardwareContext.VULKAN: VulkanVideoDriver}
    )
    env = _composite(driver)
    query = retro_hw_render_context_negotiation_interface(
        interface_type=ContextNegotiationInterfaceType.VULKAN,
        interface_version=0,
    )
    ptr = cast(pointer(query), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._get_hw_render_context_negotiation_interface_support(ptr) is True
    assert query.interface_version == 2


@pytest.mark.vulkan
def test_negotiation_support_reports_configured_driver_version():
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    driver = MultiVideoDriver(
        {
            HardwareContext.NONE: ArrayVideoDriver,
            HardwareContext.VULKAN: lambda: VulkanVideoDriver(negotiation_version=1),
        }
    )
    env = _composite(driver)
    query = retro_hw_render_context_negotiation_interface(
        interface_type=ContextNegotiationInterfaceType.VULKAN,
        interface_version=0,
    )
    ptr = cast(pointer(query), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._get_hw_render_context_negotiation_interface_support(ptr) is True
    assert query.interface_version == 1


@pytest.mark.vulkan
def test_vulkan_driver_registered_when_available():
    from libretro.drivers.video import DEFAULT_DRIVER_MAP
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    assert HardwareContext.VULKAN in DEFAULT_DRIVER_MAP
    assert isinstance(DEFAULT_DRIVER_MAP[HardwareContext.VULKAN](), VulkanVideoDriver)


def test_negotiation_support_false_without_vulkan_driver():
    env = _composite(MultiVideoDriver({HardwareContext.NONE: ArrayVideoDriver}))
    query = retro_hw_render_context_negotiation_interface(
        interface_type=ContextNegotiationInterfaceType.VULKAN,
        interface_version=0,
    )
    ptr = cast(pointer(query), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._get_hw_render_context_negotiation_interface_support(ptr) is False


def test_hw_render_interface_is_given_as_a_pointer():
    iface = retro_hw_render_interface(interface_type=0, interface_version=5)
    env = _composite(_InterfaceVideoDriver(iface))
    out = c_void_p()

    # The core passes a retro_hw_render_interface**
    data = cast(pointer(out), c_void_ptr)
    assert env.environment(EnvironmentCall.GET_HW_RENDER_INTERFACE, data)
    assert out.value == addressof(iface)
