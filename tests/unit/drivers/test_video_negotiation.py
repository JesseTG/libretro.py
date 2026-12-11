# These tests intentionally call the composite driver's protected env handlers;
# the TypedPointer casts are runtime-equivalent to the handlers' annotations.
# pyright: reportPrivateUsage=false, reportArgumentType=false

from ctypes import POINTER, addressof, c_void_p, cast, pointer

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
from libretro.drivers.video import ArrayVideoDriver, MultiVideoDriver, VideoDriver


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


def test_software_driver_rejects_negotiation_interface():
    driver = ArrayVideoDriver()
    assert driver.context_negotiation_interface is None

    with pytest.raises(NotImplementedError):
        driver.context_negotiation_interface = _vulkan_negotiation_iface()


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
    env = _composite(MultiVideoDriver({HardwareContext.NONE: ArrayVideoDriver}))
    iface = _vulkan_negotiation_iface()
    ptr = cast(pointer(iface), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._set_hw_render_context_negotiation_interface(ptr) is True
    stored = env._video.context_negotiation_interface
    assert stored is not None
    assert stored.interface_type == ContextNegotiationInterfaceType.VULKAN
    assert stored.interface_version == 2


def test_negotiation_support_reports_version_for_vulkan_capable_driver():
    # The version comes from the driver that serves the interface type,
    # even before the core has requested a Vulkan context
    pytest.importorskip("vulkan", reason="the libretro.py[vulkan] extra is not installed")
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


def test_negotiation_support_reports_configured_driver_version():
    pytest.importorskip("vulkan", reason="the libretro.py[vulkan] extra is not installed")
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


def test_vulkan_driver_registered_when_available():
    pytest.importorskip("vulkan", reason="the libretro.py[vulkan] extra is not installed")
    from libretro.drivers.video import DEFAULT_DRIVER_MAP
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    assert HardwareContext.VULKAN in DEFAULT_DRIVER_MAP
    assert DEFAULT_DRIVER_MAP[HardwareContext.VULKAN] is VulkanVideoDriver


def test_negotiation_support_false_without_vulkan_driver():
    env = _composite(MultiVideoDriver({HardwareContext.NONE: ArrayVideoDriver}))
    query = retro_hw_render_context_negotiation_interface(
        interface_type=ContextNegotiationInterfaceType.VULKAN,
        interface_version=0,
    )
    ptr = cast(pointer(query), POINTER(retro_hw_render_context_negotiation_interface))

    assert env._get_hw_render_context_negotiation_interface_support(ptr) is False


def test_hw_render_interface_is_given_as_a_pointer(monkeypatch: pytest.MonkeyPatch):
    iface = retro_hw_render_interface(interface_type=0, interface_version=5)
    monkeypatch.setattr(ArrayVideoDriver, "hw_render_interface", iface)
    env = _composite(ArrayVideoDriver())
    out = c_void_p()

    # The core passes a retro_hw_render_interface**
    data = cast(pointer(out), c_void_ptr)
    assert env.environment(EnvironmentCall.GET_HW_RENDER_INTERFACE, data)
    assert out.value == addressof(iface)
