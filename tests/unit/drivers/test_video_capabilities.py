"""
Unit tests for the protocols that each video driver implements,
and for what :class:`.CompositeEnvironmentDriver` tells the core without them.
"""

from __future__ import annotations

from collections.abc import Callable
from ctypes import Structure, c_int, c_void_p
from typing import TYPE_CHECKING

import pytest

from libretro.api import (
    ContextNegotiationInterfaceType,
    EnvironmentCall,
    HardwareContext,
    retro_framebuffer,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_context_negotiation_interface_vulkan,
    retro_hw_shared_context,
)
from libretro.ctypes import c_void_ptr
from libretro.drivers import (
    ArrayVideoDriver,
    ContextNegotiationVideoDriver,
    DisplayMetadataVideoDriver,
    HardwareRenderVideoDriver,
    MultiVideoDriver,
    OpenGlVideoDriver,
    RenderInterfaceVideoDriver,
    SoftwareMappedVideoDriver,
    VideoDriver,
    VideoViewsDriver,
)
from libretro.error import UnsupportedEnvCall

from .video_stand_ins import (
    PlainHardwareVideoDriver,
    PlainVideoDriver,
    PlainVulkanVideoDriver,
    composite,
    env_call,
)

if TYPE_CHECKING:
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver
    from libretro.drivers.video.vulkan import VulkanVideoDriver

PROTOCOLS = (
    SoftwareMappedVideoDriver,
    RenderInterfaceVideoDriver,
    VideoViewsDriver,
    HardwareRenderVideoDriver,
    OpenGlVideoDriver,
    ContextNegotiationVideoDriver,
    DisplayMetadataVideoDriver,
)

UNTOUCHED = 0xA5A5
"""What the core put in an output before the call."""


def _moderngl() -> ModernGlVideoDriver:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver()


def _vulkan() -> VulkanVideoDriver:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    return VulkanVideoDriver()


@pytest.mark.parametrize(
    ("driver", "protocols"),
    [
        pytest.param(PlainVideoDriver, set[type](), id="plain"),
        pytest.param(PlainHardwareVideoDriver, {HardwareRenderVideoDriver}, id="plain-hardware"),
        pytest.param(ArrayVideoDriver, {VideoViewsDriver, DisplayMetadataVideoDriver}, id="array"),
        pytest.param(
            _moderngl,
            {
                VideoViewsDriver,
                HardwareRenderVideoDriver,
                OpenGlVideoDriver,
                DisplayMetadataVideoDriver,
            },
            id="moderngl",
        ),
        pytest.param(
            _vulkan,
            {
                DisplayMetadataVideoDriver,
                SoftwareMappedVideoDriver,
                RenderInterfaceVideoDriver,
                HardwareRenderVideoDriver,
                ContextNegotiationVideoDriver,
            },
            id="vulkan",
            marks=pytest.mark.vulkan,
        ),
        pytest.param(MultiVideoDriver, set(PROTOCOLS), id="multi"),
    ],
)
def test_protocols(driver: Callable[[], VideoDriver], protocols: set[type]) -> None:
    video = driver()
    assert isinstance(video, VideoDriver)
    assert {p for p in PROTOCOLS if isinstance(video, p)} == protocols


@pytest.mark.parametrize(
    ("call", "data"),
    [
        pytest.param(
            EnvironmentCall.SET_HW_RENDER,
            retro_hw_render_callback(context_type=HardwareContext.OPENGL_CORE),
            id="SET_HW_RENDER",
        ),
        pytest.param(
            EnvironmentCall.SET_HW_RENDER,
            retro_hw_render_callback(context_type=HardwareContext.NONE),
            id="SET_HW_RENDER-NONE",
        ),
        pytest.param(
            EnvironmentCall.GET_CURRENT_SOFTWARE_FRAMEBUFFER,
            retro_framebuffer(width=16, height=16),
            id="GET_CURRENT_SOFTWARE_FRAMEBUFFER",
        ),
        pytest.param(
            EnvironmentCall.GET_HW_RENDER_INTERFACE,
            c_void_p(UNTOUCHED),
            id="GET_HW_RENDER_INTERFACE",
        ),
        pytest.param(
            EnvironmentCall.SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE,
            retro_hw_render_context_negotiation_interface_vulkan(
                interface_type=ContextNegotiationInterfaceType.VULKAN, interface_version=2
            ),
            id="SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE",
        ),
        pytest.param(
            EnvironmentCall.GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT,
            retro_hw_render_context_negotiation_interface(
                ContextNegotiationInterfaceType.VULKAN, UNTOUCHED
            ),
            id="GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT",
        ),
        pytest.param(
            EnvironmentCall.SET_HW_SHARED_CONTEXT, c_void_p(), id="SET_HW_SHARED_CONTEXT"
        ),
    ],
)
def test_a_driver_without_the_protocol_refuses_the_call(
    call: EnvironmentCall, data: Structure | c_void_p
) -> None:
    before = bytes(data)
    assert not env_call(composite(ArrayVideoDriver()), call, data)
    assert bytes(data) == before


@pytest.mark.parametrize(
    ("driver", "context", "others"),
    [
        pytest.param(ArrayVideoDriver, HardwareContext.NONE, False, id="array"),
        pytest.param(_moderngl, HardwareContext.OPENGL_CORE, True, id="moderngl"),
        pytest.param(
            _vulkan, HardwareContext.VULKAN, False, id="vulkan", marks=pytest.mark.vulkan
        ),
        pytest.param(MultiVideoDriver, UNTOUCHED, False, id="multi"),
    ],
)
def test_preferred_context(driver: Callable[[], VideoDriver], context: int, others: bool) -> None:
    """The core gets the driver's preferred API, and whether it may request any other."""
    preferred = c_int(UNTOUCHED)

    result = env_call(composite(driver()), EnvironmentCall.GET_PREFERRED_HW_RENDER, preferred)

    assert result == others
    assert preferred.value == context


@pytest.mark.parametrize("driver", [ArrayVideoDriver, PlainHardwareVideoDriver])
def test_preferred_context_needs_somewhere_to_go(driver: Callable[[], VideoDriver]) -> None:
    env = composite(driver())
    with pytest.raises(ValueError, match="NULL"):
        env.environment(EnvironmentCall.GET_PREFERRED_HW_RENDER, c_void_ptr(None))


def test_shared_context_is_off_without_opengl() -> None:
    assert not composite(ArrayVideoDriver()).hw_shared_context


def test_opengl_callbacks_return_nothing_without_opengl() -> None:
    """RetroArch gives every core both callbacks, whatever the graphics API."""
    callback = retro_hw_render_callback(context_type=HardwareContext.VULKAN)
    env = composite(PlainVulkanVideoDriver())
    assert env_call(env, EnvironmentCall.SET_HW_RENDER, callback)

    assert callback.get_current_framebuffer is not None
    assert callback.get_current_framebuffer() == 0
    assert callback.get_proc_address is not None
    assert not callback.get_proc_address(b"glClear")


def test_moderngl_refuses_to_create_shared_contexts() -> None:
    video = _moderngl()

    with pytest.raises(UnsupportedEnvCall):
        video.create_shared_context()
    with pytest.raises(UnsupportedEnvCall):
        video.make_shared_context_current(retro_hw_shared_context(), True)
    with pytest.raises(UnsupportedEnvCall):
        video.destroy_shared_context(retro_hw_shared_context())


@pytest.mark.vulkan
@pytest.mark.parametrize(
    ("interface_type", "version"),
    [
        pytest.param(ContextNegotiationInterfaceType.VULKAN, 2, id="VULKAN"),
        pytest.param(ContextNegotiationInterfaceType.D3D12, 0, id="D3D12"),
        pytest.param(ContextNegotiationInterfaceType.D3D11, 0, id="D3D11"),
        pytest.param(99, 0, id="unknown"),
    ],
)
def test_negotiation_support_is_version_0_for_other_apis(
    interface_type: int, version: int
) -> None:
    query = retro_hw_render_context_negotiation_interface(interface_type, UNTOUCHED)

    assert env_call(
        composite(_vulkan()),
        EnvironmentCall.GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT,
        query,
    )
    assert query.interface_version == version


@pytest.mark.vulkan
def test_vulkan_refuses_a_negotiation_interface_for_another_api() -> None:
    video = _vulkan()

    assert not env_call(
        composite(video),
        EnvironmentCall.SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE,
        retro_hw_render_context_negotiation_interface(ContextNegotiationInterfaceType.D3D11, 1),
    )
    assert video.context_negotiation_interface is None
