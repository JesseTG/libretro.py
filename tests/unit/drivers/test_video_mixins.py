"""Unit tests for :mod:`libretro.drivers.video.mixins`, and for the drivers that use it."""

from __future__ import annotations

from collections.abc import Callable, Set
from ctypes import c_int
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast, override

import pytest

from libretro.api import (
    ContextNegotiationInterfaceType,
    EnvironmentCall,
    HardwareContext,
    retro_game_geometry,
    retro_hw_context_reset_t,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_system_av_info,
    retro_system_timing,
)
from libretro.drivers import (
    ContextNegotiationMixin,
    FrameBufferSpecial,
    HardwareRenderMixin,
    HardwareRenderVideoDriver,
    UnsupportedContextError,
)
from libretro.error import UnsupportedEnvCall

from .video_stand_ins import PlainVideoDriver, composite, env_call

if TYPE_CHECKING:
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver
    from libretro.drivers.video.vulkan import VulkanVideoDriver

NONE = HardwareContext.NONE
OPENGL_CORE = HardwareContext.OPENGL_CORE
VULKAN = HardwareContext.VULKAN

SIZE = 16
AV_INFO = retro_system_av_info(
    retro_game_geometry(SIZE, SIZE, SIZE, SIZE), retro_system_timing(60, 44100)
)

VERSIONS = {NONE: (0, 0), OPENGL_CORE: (3, 3), VULKAN: (1, 1)}


class MixinVideoDriver(HardwareRenderMixin, PlainVideoDriver):
    """Follows the steps in :class:`.HardwareRenderMixin`'s docs, and does nothing else."""

    @override
    def reinit(self) -> None:
        self.destroy_hw_context()
        if self.active_context != NONE:
            self._reset_context()

    @property
    @override
    def supported_contexts(self) -> Set[HardwareContext]:
        return {NONE, OPENGL_CORE}

    @property
    @override
    def active_context(self) -> HardwareContext:
        return HardwareContext(self._callback.context_type)

    @property
    @override
    def preferred_context(self) -> HardwareContext | None:
        return None


def _moderngl() -> ModernGlVideoDriver:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver()


def _vulkan() -> VulkanVideoDriver:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    return VulkanVideoDriver()


class Core:
    """Requests contexts, and logs the calls to their callbacks."""

    def __init__(self) -> None:
        self.log: list[str] = []
        self._functions: list[object] = []  # A core's functions outlive its structs

    def _function(self, name: str) -> retro_hw_context_reset_t:
        function = retro_hw_context_reset_t(lambda: self.log.append(name))
        self._functions.append(function)
        return function

    def request(self, context: HardwareContext, name: str = "") -> retro_hw_render_callback:
        major, minor = VERSIONS[context]
        return retro_hw_render_callback(
            context_type=context,
            context_reset=self._function(f"{name}reset"),
            context_destroy=self._function(f"{name}destroy"),
            version_major=major,
            version_minor=minor,
        )


each_driver = pytest.mark.parametrize(
    ("make", "context"),
    [
        pytest.param(MixinVideoDriver, OPENGL_CORE, id="mixin"),
        pytest.param(
            _moderngl,
            OPENGL_CORE,
            id="moderngl",
            marks=[pytest.mark.opengl, pytest.mark.isolated(group="mixins-moderngl")],
        ),
        pytest.param(
            _vulkan,
            VULKAN,
            id="vulkan",
            marks=[pytest.mark.vulkan, pytest.mark.isolated(group="mixins-vulkan")],
        ),
    ],
)

type Make = Callable[[], HardwareRenderVideoDriver]


@each_driver
def test_each_context_is_reset_then_destroyed(make: Make, context: HardwareContext) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context))
    assert core.log == []

    driver.system_av_info = AV_INFO
    assert core.log == ["reset"]

    driver.reinit()
    assert core.log == ["reset", "destroy", "reset"]


@each_driver
def test_reinit_doesnt_repeat_destroy_hw_context(make: Make, context: HardwareContext) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context))
    driver.system_av_info = AV_INFO
    core.log.clear()

    driver.destroy_hw_context()
    driver.destroy_hw_context()
    assert core.log == ["destroy"]

    driver.reinit()
    assert core.log == ["destroy", "reset"]

    driver.reinit()  # The new context needs its own
    assert core.log == ["destroy", "reset", "destroy", "reset"]


@each_driver
def test_switching_to_software_destroys_the_context(make: Make, context: HardwareContext) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context))
    driver.system_av_info = AV_INFO

    driver.set_context(retro_hw_render_callback(context_type=NONE))
    driver.reinit()
    assert core.log == ["reset", "destroy"]

    driver.reinit()
    driver.destroy_hw_context()
    assert core.log == ["reset", "destroy"]


@each_driver
def test_a_context_is_destroyed_by_the_request_that_created_it(
    make: Make, context: HardwareContext
) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context, "first "))
    driver.system_av_info = AV_INFO

    driver.set_context(core.request(context, "skipped "))
    driver.set_context(core.request(context, "last "))
    driver.reinit()
    driver.destroy_hw_context()
    assert core.log == ["first reset", "first destroy", "last reset", "last destroy"]


@each_driver
def test_a_context_without_a_reset_callback_is_destroyed(
    make: Make, context: HardwareContext
) -> None:
    core, driver = Core(), make()
    request = core.request(context)
    request.context_reset = None
    driver.set_context(request)
    driver.system_av_info = AV_INFO

    driver.set_context(retro_hw_render_callback(context_type=NONE))
    driver.reinit()
    assert core.log == ["destroy"]


@each_driver
def test_destroy_hw_context_needs_a_context(make: Make, context: HardwareContext) -> None:
    core, driver = Core(), make()
    driver.destroy_hw_context()

    driver.set_context(core.request(context))
    driver.destroy_hw_context()  # Requested, but not created
    assert core.log == []


@each_driver
def test_unknown_contexts_are_refused(make: Make, context: HardwareContext) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context))

    unknown = retro_hw_render_callback(context_type=cast(Any, 99))
    assert not env_call(composite(driver), EnvironmentCall.SET_HW_RENDER, unknown)

    driver.system_av_info = AV_INFO
    assert driver.active_context == context
    assert core.log == ["reset"]


@each_driver
@pytest.mark.parametrize("callback", [None, "callback"])
def test_requests_must_be_callback_structs(
    make: Make, context: HardwareContext, callback: Any
) -> None:
    core, driver = Core(), make()
    driver.set_context(core.request(context))
    with pytest.raises(TypeError):
        driver.set_context(callback)

    driver.system_av_info = AV_INFO
    assert core.log == ["reset"]


def test_unsupported_contexts_are_refused() -> None:
    with pytest.raises(UnsupportedContextError):
        MixinVideoDriver().set_context(Core().request(VULKAN))


def test_drivers_can_refuse_more() -> None:
    class Picky(MixinVideoDriver):
        @override
        def _check_context(self, callback: retro_hw_render_callback) -> None:
            if callback.depth:
                raise UnsupportedContextError("No depth buffer")

    core, driver = Core(), Picky()
    driver.set_context(core.request(OPENGL_CORE))

    refused = core.request(OPENGL_CORE, "refused ")
    refused.depth = True
    with pytest.raises(UnsupportedContextError):
        driver.set_context(refused)

    driver.system_av_info = AV_INFO
    assert core.log == ["reset"]


def test_the_core_may_reuse_its_struct() -> None:
    core, driver = Core(), MixinVideoDriver()
    request = core.request(OPENGL_CORE)
    driver.set_context(request)

    request.context_type = NONE
    request.context_reset = None
    driver.system_av_info = AV_INFO
    assert driver.active_context == OPENGL_CORE
    assert core.log == ["reset"]


def test_context_destroy_may_lead_back_to_the_driver() -> None:
    log: list[str] = []
    driver = MixinVideoDriver()

    def destroy() -> None:
        log.append("destroy")
        driver.destroy_hw_context()

    driver.set_context(
        retro_hw_render_callback(
            context_type=OPENGL_CORE, context_destroy=retro_hw_context_reset_t(destroy)
        )
    )
    driver.system_av_info = AV_INFO
    driver.destroy_hw_context()
    assert log == ["destroy"]


@pytest.mark.opengl
@pytest.mark.isolated(group="mixins-moderngl")
@pytest.mark.parametrize("bottom_left_origin", [False, True])
def test_a_new_request_doesnt_flip_the_old_contexts_frames(bottom_left_origin: bool) -> None:
    driver = _moderngl()
    request = Core().request(OPENGL_CORE)
    request.bottom_left_origin = bottom_left_origin
    driver.set_context(request)
    driver.system_av_info = AV_INFO

    assert driver.context is not None
    framebuffer = driver.context.detect_framebuffer(driver.current_framebuffer)
    framebuffer.clear(1.0, 0.0, 0.0, 1.0)
    framebuffer.clear(0.0, 0.0, 1.0, 1.0, viewport=(0, 0, SIZE, SIZE // 2))  # OpenGL's bottom

    request.bottom_left_origin = not bottom_left_origin
    driver.set_context(request)
    driver.refresh(FrameBufferSpecial.HARDWARE, SIZE, SIZE, 0)

    shot = driver.screenshot()
    assert shot is not None
    top_row = bytes(shot.data[: SIZE * 4])
    assert top_row == (b"\xff\x00\x00\xff" if bottom_left_origin else b"\x00\x00\xff\xff") * SIZE


# Context negotiation


@dataclass(init=False, slots=True)
class d3d12_negotiation_interface(retro_hw_render_context_negotiation_interface):
    """Made up, so that these tests cover more than Vulkan."""

    adapter: int

    _fields_ = (("adapter", c_int),)

    @override
    def __deepcopy__(self, _: Any) -> d3d12_negotiation_interface:
        return d3d12_negotiation_interface(
            self.interface_type, self.interface_version, self.adapter
        )


class NegotiatingVideoDriver(
    ContextNegotiationMixin[d3d12_negotiation_interface], MixinVideoDriver
):
    _negotiation_class = d3d12_negotiation_interface
    _negotiation_type = ContextNegotiationInterfaceType.D3D12
    _negotiation_version = 3


def _interface() -> d3d12_negotiation_interface:
    return d3d12_negotiation_interface(ContextNegotiationInterfaceType.D3D12, 1, 7)


def test_negotiation_interface_is_copied() -> None:
    driver = NegotiatingVideoDriver()
    assert driver.context_negotiation_interface is None

    interface = _interface()
    driver.context_negotiation_interface = interface
    interface.adapter = 0  # The core reuses the struct's memory

    stored = driver.context_negotiation_interface
    assert isinstance(stored, d3d12_negotiation_interface)
    assert stored.adapter == 7


def test_negotiation_interface_can_be_cleared() -> None:
    driver = NegotiatingVideoDriver()
    driver.context_negotiation_interface = _interface()
    driver.context_negotiation_interface = None
    assert driver.context_negotiation_interface is None


@pytest.mark.parametrize(
    ("interface", "error"),
    [
        pytest.param(
            retro_hw_render_context_negotiation_interface(
                ContextNegotiationInterfaceType.VULKAN, 2
            ),
            UnsupportedEnvCall,
            id="another-api",
        ),
        pytest.param(
            retro_hw_render_context_negotiation_interface(
                ContextNegotiationInterfaceType.D3D12, 1
            ),
            TypeError,
            id="base-struct",
        ),
        pytest.param("interface", TypeError, id="not-a-struct"),
    ],
)
def test_wrong_negotiation_interfaces_are_refused(interface: Any, error: type[Exception]) -> None:
    driver = NegotiatingVideoDriver()
    driver.context_negotiation_interface = _interface()

    with pytest.raises(error):
        driver.context_negotiation_interface = interface

    stored = driver.context_negotiation_interface
    assert stored is not None
    assert stored.adapter == 7


@pytest.mark.parametrize(
    ("interface_type", "version"),
    [
        pytest.param(ContextNegotiationInterfaceType.D3D12, 3, id="D3D12"),
        pytest.param(ContextNegotiationInterfaceType.VULKAN, 0, id="VULKAN"),
        pytest.param(99, 0, id="unknown"),
    ],
)
def test_negotiation_version_is_for_the_drivers_own_api(interface_type: int, version: int) -> None:
    assert NegotiatingVideoDriver().context_negotiation_version(interface_type) == version
