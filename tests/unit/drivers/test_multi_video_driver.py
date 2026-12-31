"""
Unit tests for which driver :class:`.MultiVideoDriver` asks,
hands settings to, and renders with.
"""

from __future__ import annotations

from collections.abc import Callable
from ctypes import c_bool, c_int, c_void_p
from typing import Any, cast, override

import pytest

from libretro.api import (
    ContextNegotiationInterfaceType,
    EnvironmentCall,
    HardwareContext,
    HardwareRenderInterfaceType,
    MemoryAccess,
    PixelFormat,
    Rotation,
    retro_framebuffer,
    retro_game_geometry,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_hw_shared_context,
    retro_proc_address_t,
    retro_system_av_info,
    retro_system_timing,
)
from libretro.drivers import (
    ArrayVideoDriver,
    MultiVideoDriver,
    UnsupportedContextError,
    VideoDriver,
)
from libretro.error import UnsupportedEnvCall

from .video_stand_ins import PlainHardwareVideoDriver, PlainVideoDriver, composite, env_call

NONE = HardwareContext.NONE
OPENGL_CORE = HardwareContext.OPENGL_CORE
VULKAN = HardwareContext.VULKAN

FRAMEBUFFER = 7
"""The framebuffer that :class:`GlVideoDriver` tells the core to render to."""


class LoggingVideoDriver(PlainHardwareVideoDriver):
    """Logs each request, and each time it's initialized."""

    def __init__(self) -> None:
        super().__init__()
        self.log: list[str] = []

    @override
    def reinit(self) -> None:
        super().reinit()
        self.log.append("reinit")

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        super().set_context(callback)
        self.log.append(HardwareContext(callback.context_type).name)


class GlVideoDriver(LoggingVideoDriver):
    """Implements :class:`.OpenGlVideoDriver`."""

    def __init__(self) -> None:
        super().__init__()
        self.current_framebuffer: int | None = FRAMEBUFFER
        self.shared_context: bool = False

    def get_proc_address(self, sym: bytes) -> retro_proc_address_t | None:
        return retro_proc_address_t(1) if sym == b"glClear" else None

    def create_shared_context(self) -> retro_hw_shared_context | None:
        return retro_hw_shared_context(1)

    def make_shared_context_current(self, context: retro_hw_shared_context, current: bool) -> bool:
        self.log.append(f"make shared context {context.id} current")
        return current

    def destroy_shared_context(self, context: retro_hw_shared_context) -> None:
        self.log.append(f"destroy shared context {context.id}")


class VkVideoDriver(LoggingVideoDriver):
    """
    Implements :class:`.SoftwareMappedVideoDriver`, :class:`.RenderInterfaceVideoDriver`,
    and :class:`.ContextNegotiationVideoDriver`.
    """

    CONTEXT = VULKAN

    def __init__(self) -> None:
        super().__init__()
        self._negotiation: retro_hw_render_context_negotiation_interface | None = None

    def get_software_framebuffer(
        self, width: int, height: int, flags: MemoryAccess
    ) -> retro_framebuffer | None:
        return retro_framebuffer(width=width, height=height, access_flags=flags, pitch=width * 4)

    @property
    def hw_render_interface(self) -> retro_hw_render_interface | None:
        return retro_hw_render_interface(HardwareRenderInterfaceType.VULKAN, 5)

    @property
    def context_negotiation_interface(
        self,
    ) -> retro_hw_render_context_negotiation_interface | None:
        return self._negotiation

    @context_negotiation_interface.setter
    def context_negotiation_interface(
        self, interface: retro_hw_render_context_negotiation_interface | None
    ) -> None:
        if interface and interface.interface_type != ContextNegotiationInterfaceType.VULKAN:
            raise UnsupportedEnvCall("Not for Vulkan")

        self._negotiation = interface

    def context_negotiation_version(self, interface_type: int) -> int | None:
        return 2 if interface_type == ContextNegotiationInterfaceType.VULKAN else 0


class Factory[V: VideoDriver]:
    """Builds drivers for a :data:`.DriverMap`, and keeps them."""

    def __init__(self, driver: Callable[[], V]) -> None:
        self._driver = driver
        self.built: list[V] = []

    def __call__(self) -> V:
        self.built.append(self._driver())
        return self.built[-1]


def _av_info(width: int = 256, height: int = 192, fps: float = 60.0) -> retro_system_av_info:
    return retro_system_av_info(
        retro_game_geometry(width, height, width, height), retro_system_timing(fps, 44100.0)
    )


def _request(context: HardwareContext) -> retro_hw_render_callback:
    return retro_hw_render_callback(context_type=context)


def _negotiation(
    interface_type: int = ContextNegotiationInterfaceType.VULKAN,
) -> retro_hw_render_context_negotiation_interface:
    return retro_hw_render_context_negotiation_interface(interface_type, 2)


# Requests


def test_needs_a_driver_for_none() -> None:
    with pytest.raises(ValueError):
        MultiVideoDriver({OPENGL_CORE: GlVideoDriver}, OPENGL_CORE)


@pytest.mark.parametrize("context", [NONE, OPENGL_CORE])
def test_needs_factories_that_return_drivers(context: HardwareContext) -> None:
    wrong = cast(Any, object)
    with pytest.raises(TypeError):
        MultiVideoDriver({NONE: ArrayVideoDriver, context: wrong}).set_context(_request(context))


def test_refuses_what_its_driver_refuses() -> None:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    array = ArrayVideoDriver()
    multi = MultiVideoDriver(
        {NONE: lambda: array, OPENGL_CORE: lambda: ModernGlVideoDriver(max_gl_version=(3, 3))}
    )
    multi.system_av_info = _av_info()

    request = retro_hw_render_callback(context_type=OPENGL_CORE, version_major=4, version_minor=6)
    assert not env_call(composite(multi), EnvironmentCall.SET_HW_RENDER, request)

    assert not multi.needs_reinit
    multi.pixel_format = PixelFormat.RGB565
    assert array.pixel_format == PixelFormat.RGB565


def test_refuses_unknown_contexts() -> None:
    env = composite(MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: GlVideoDriver}))
    request = _request(cast(Any, 99))
    assert not env_call(env, EnvironmentCall.SET_HW_RENDER, request)


def test_refuses_contexts_outside_its_map() -> None:
    """Even if the driver for another context could provide it."""
    gl = GlVideoDriver()
    env = composite(MultiVideoDriver({NONE: lambda: gl}))

    assert not env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))
    assert gl.log == []


def test_refuses_a_context_whose_driver_cant_render() -> None:
    env = composite(MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: PlainVideoDriver}))
    assert not env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))


def test_accepts_none_without_hardware_drivers() -> None:
    env = composite(MultiVideoDriver({NONE: ArrayVideoDriver}))
    assert env_call(env, EnvironmentCall.SET_HW_RENDER, _request(NONE))


@pytest.mark.parametrize("callback", [None, "callback"])
def test_checks_the_type_of_the_request(callback: Any) -> None:
    with pytest.raises(TypeError):
        MultiVideoDriver().set_context(callback)


# Initialization


def test_new_av_info_reaches_its_driver() -> None:
    array = ArrayVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: array})
    multi.system_av_info = _av_info(256, 192, 60.0)

    env = composite(multi)
    assert env_call(env, EnvironmentCall.SET_SYSTEM_AV_INFO, _av_info(512, 384, 50.0))

    for av_info in (array.system_av_info, multi.system_av_info):
        assert av_info is not None
        assert av_info.geometry.max_width == 512
        assert av_info.timing.fps == 50.0


def test_reinit_reaches_its_driver() -> None:
    driver = LoggingVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: driver})
    multi.system_av_info = _av_info()
    assert driver.log == ["reinit"]

    multi.reinit()
    assert driver.log == ["reinit", "reinit"]


def test_has_no_av_info_until_its_set() -> None:
    multi = MultiVideoDriver()
    assert multi.system_av_info is None
    assert multi.needs_reinit

    with pytest.raises(RuntimeError):
        multi.reinit()

    assert multi.needs_reinit


# Switching


def test_switches_when_its_reinitialized() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl})
    multi.system_av_info = _av_info()
    assert not multi.needs_reinit

    multi.set_context(_request(OPENGL_CORE))
    assert multi.needs_reinit
    assert multi.active_context == NONE
    assert gl.log == ["OPENGL_CORE"]

    multi.reinit()
    assert not multi.needs_reinit
    assert multi.active_context == OPENGL_CORE
    assert gl.log == ["OPENGL_CORE", "reinit"]
    assert gl.system_av_info is not None


def test_new_av_info_switches_too() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl})
    multi.system_av_info = _av_info()

    multi.set_context(_request(OPENGL_CORE))
    multi.system_av_info = _av_info(512, 384)
    assert not multi.needs_reinit
    assert multi.active_context == OPENGL_CORE
    assert gl.log == ["OPENGL_CORE", "reinit"]


def test_keeps_its_driver_for_the_same_context() -> None:
    factory = Factory(GlVideoDriver)
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: factory})
    for _ in range(2):
        multi.set_context(_request(OPENGL_CORE))
        multi.system_av_info = _av_info()

    (gl,) = factory.built
    assert gl.log == ["OPENGL_CORE", "reinit", "OPENGL_CORE", "reinit"]


def test_keeps_its_driver_if_the_core_changes_its_mind() -> None:
    factory = Factory(LoggingVideoDriver)
    multi = MultiVideoDriver({NONE: factory, OPENGL_CORE: GlVideoDriver})
    multi.system_av_info = _av_info()

    multi.set_context(_request(OPENGL_CORE))
    multi.set_context(_request(NONE))
    multi.reinit()

    (driver,) = factory.built
    assert driver.log == ["reinit", "NONE", "reinit"]


def test_shuts_down_the_outgoing_driver_first() -> None:
    log: list[str] = []

    class Outgoing(GlVideoDriver):
        @override
        def reinit(self) -> None:
            super().reinit()
            # A core's context_destroy can still use its context
            log.append(f"{self.log[-2:]} with framebuffer {multi.current_framebuffer}")

    class Incoming(VkVideoDriver):
        @override
        def reinit(self) -> None:
            super().reinit()
            log.append("incoming")

    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: Outgoing, VULKAN: Incoming})
    multi.set_context(_request(OPENGL_CORE))
    multi.system_av_info = _av_info()
    log.clear()

    multi.set_context(_request(VULKAN))
    multi.reinit()
    assert log == [f"['NONE', 'reinit'] with framebuffer {FRAMEBUFFER}", "incoming"]


def test_switches_even_if_the_outgoing_driver_fails() -> None:
    class Failing(GlVideoDriver):
        @override
        def reinit(self) -> None:
            super().reinit()
            if self.active_context == NONE:
                raise RuntimeError("Out of luck")

    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: Failing, VULKAN: VkVideoDriver})
    multi.set_context(_request(OPENGL_CORE))
    multi.system_av_info = _av_info()

    multi.set_context(_request(VULKAN))
    with pytest.warns(UserWarning, match="Out of luck"):
        multi.reinit()

    assert multi.active_context == VULKAN


# Settings


def test_new_driver_gets_the_settings_when_its_requested() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl})
    multi.pixel_format = PixelFormat.XRGB8888
    multi.rotation = Rotation.NINETY

    multi.set_context(_request(OPENGL_CORE))
    assert gl.pixel_format == PixelFormat.XRGB8888
    assert gl.rotation == Rotation.NINETY


def test_current_driver_gets_the_settings_until_the_switch() -> None:
    array, gl = ArrayVideoDriver(), GlVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: array, OPENGL_CORE: lambda: gl})
    multi.system_av_info = _av_info()
    multi.set_context(_request(OPENGL_CORE))

    multi.pixel_format = PixelFormat.XRGB8888
    multi.rotation = Rotation.NINETY
    for driver in (array, gl):
        assert driver.pixel_format == PixelFormat.XRGB8888
        assert driver.rotation == Rotation.NINETY


def test_rotation_is_what_its_driver_can_do() -> None:
    class Upright(GlVideoDriver):
        @property
        @override
        def rotation(self) -> Rotation:
            return Rotation.NONE

        @rotation.setter
        @override
        def rotation(self, rotation: Rotation) -> None:
            raise UnsupportedEnvCall("Can't rotate")

    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: Upright})
    multi.rotation = Rotation.NINETY
    assert multi.rotation == Rotation.NINETY

    multi.set_context(_request(OPENGL_CORE))
    assert multi.rotation == Rotation.NONE
    with pytest.raises(UnsupportedEnvCall):
        multi.rotation = Rotation.ONE_EIGHTY


@pytest.mark.parametrize(
    ("contexts", "preferred", "others"),
    [
        pytest.param([NONE], NONE, False, id="software"),
        pytest.param([NONE, OPENGL_CORE], NONE, True, id="software-of-2"),
        pytest.param([NONE, OPENGL_CORE], OPENGL_CORE, False, id="opengl-of-2"),
        pytest.param([NONE, OPENGL_CORE, VULKAN], OPENGL_CORE, True, id="opengl-of-3"),
    ],
)
def test_tells_the_core_which_context_to_use(
    contexts: list[HardwareContext], preferred: HardwareContext, others: bool
) -> None:
    """The call returns whether the core may use another graphics API instead."""
    env = composite(MultiVideoDriver(dict.fromkeys(contexts, ArrayVideoDriver), preferred))
    context = c_int(-1)

    assert env_call(env, EnvironmentCall.GET_PREFERRED_HW_RENDER, context) == others
    assert context.value == preferred


def test_prefers_no_context_unless_told_to() -> None:
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: GlVideoDriver})
    env = composite(multi)
    context = c_int(-1)
    assert multi.preferred_context is None
    assert not env_call(env, EnvironmentCall.GET_PREFERRED_HW_RENDER, context)
    assert context.value == -1

    multi.preferred_context = NONE
    assert env_call(env, EnvironmentCall.GET_PREFERRED_HW_RENDER, context)
    assert context.value == NONE

    del multi.preferred_context
    assert not env_call(env, EnvironmentCall.GET_PREFERRED_HW_RENDER, context)


def test_prefers_only_contexts_in_its_map() -> None:
    drivers = {NONE: ArrayVideoDriver, OPENGL_CORE: GlVideoDriver}
    with pytest.raises(ValueError, match="VULKAN"):
        MultiVideoDriver(drivers, VULKAN)
    with pytest.raises(TypeError):
        MultiVideoDriver(drivers, cast(Any, "OPENGL_CORE"))

    multi = MultiVideoDriver(drivers, OPENGL_CORE)
    with pytest.raises(ValueError, match="VULKAN"):
        multi.preferred_context = VULKAN
    with pytest.raises(TypeError):
        multi.preferred_context = cast(Any, "OPENGL_CORE")
    assert multi.preferred_context == OPENGL_CORE


def test_can_dupe_before_its_initialized() -> None:
    can_dupe = c_bool(False)
    env = composite(MultiVideoDriver({NONE: ArrayVideoDriver}))
    assert env_call(env, EnvironmentCall.GET_CAN_DUPE, can_dupe)
    assert can_dupe.value


# Calls that a core can make before it asks for a context


def test_shared_context_waits_for_an_opengl_driver() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl})
    env = composite(multi)

    assert env_call(env, EnvironmentCall.SET_HW_SHARED_CONTEXT, c_void_p())
    assert multi.shared_context

    assert env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))
    assert gl.shared_context


def test_shared_context_needs_an_opengl_driver() -> None:
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, VULKAN: VkVideoDriver})
    env = composite(multi)
    multi.set_context(_request(VULKAN))

    assert not env_call(env, EnvironmentCall.SET_HW_SHARED_CONTEXT, c_void_p())
    assert not multi.shared_context


def test_shared_context_goes_to_a_requested_opengl_driver() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl})
    multi.set_context(_request(OPENGL_CORE))

    assert env_call(composite(multi), EnvironmentCall.SET_HW_SHARED_CONTEXT, c_void_p())
    assert gl.shared_context


def test_negotiation_waits_for_a_driver_that_negotiates() -> None:
    vulkan = VkVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, VULKAN: lambda: vulkan})
    multi.context_negotiation_interface = _negotiation()

    multi.set_context(_request(VULKAN))
    assert vulkan.context_negotiation_interface is not None
    assert vulkan.context_negotiation_interface.interface_version == 2


def test_negotiation_needs_a_driver_that_negotiates() -> None:
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: GlVideoDriver})
    multi.set_context(_request(OPENGL_CORE))

    with pytest.raises(UnsupportedEnvCall):
        multi.context_negotiation_interface = _negotiation()

    assert multi.context_negotiation_interface is None


@pytest.mark.parametrize(
    "interface_type",
    [ContextNegotiationInterfaceType.D3D11, ContextNegotiationInterfaceType.D3D12],
)
def test_waiting_negotiation_for_another_api_is_ignored(
    interface_type: ContextNegotiationInterfaceType,
) -> None:
    vulkan = VkVideoDriver()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, VULKAN: lambda: vulkan})

    call = EnvironmentCall.SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE
    assert env_call(composite(multi), call, _negotiation(interface_type))

    multi.set_context(_request(VULKAN))
    assert vulkan.context_negotiation_interface is None


@pytest.mark.parametrize(
    ("interface_type", "version"),
    [
        pytest.param(ContextNegotiationInterfaceType.VULKAN, 2, id="VULKAN"),
        pytest.param(ContextNegotiationInterfaceType.D3D11, 0, id="D3D11"),
        pytest.param(99, 0, id="unknown"),
    ],
)
@pytest.mark.parametrize("requested", [NONE, VULKAN])
def test_negotiation_support(
    interface_type: int, version: int, requested: HardwareContext
) -> None:
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, VULKAN: VkVideoDriver})
    multi.set_context(_request(requested))

    query = _negotiation(interface_type)
    query.interface_version = 99
    call = EnvironmentCall.GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT
    assert env_call(composite(multi), call, query)
    assert query.interface_version == version


def test_negotiation_support_needs_a_driver_that_negotiates() -> None:
    multi = MultiVideoDriver(
        {NONE: ArrayVideoDriver, OPENGL_CORE: GlVideoDriver, VULKAN: VkVideoDriver}
    )
    multi.set_context(_request(OPENGL_CORE))

    call = EnvironmentCall.GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT
    assert not env_call(composite(multi), call, _negotiation())


# Calls about a context that exists


def test_live_members_are_empty_without_the_protocol() -> None:
    multi = MultiVideoDriver({NONE: ArrayVideoDriver})
    for _ in range(2):  # Before and after it's initialized
        assert not multi.current_framebuffer
        assert multi.get_proc_address(b"glClear") is None
        assert multi.hw_render_interface is None
        assert multi.get_software_framebuffer(16, 16, MemoryAccess.WRITE) is None
        with pytest.raises(UnsupportedEnvCall):
            multi.create_shared_context()
        with pytest.raises(UnsupportedEnvCall):
            multi.make_shared_context_current(retro_hw_shared_context(1), True)
        with pytest.raises(UnsupportedEnvCall):
            multi.destroy_shared_context(retro_hw_shared_context(1))

        multi.destroy_hw_context()  # Does nothing
        multi.system_av_info = _av_info()


def test_live_members_come_from_the_current_driver() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver(
        {NONE: ArrayVideoDriver, OPENGL_CORE: lambda: gl, VULKAN: VkVideoDriver}
    )
    multi.set_context(_request(OPENGL_CORE))
    assert not multi.current_framebuffer

    multi.system_av_info = _av_info()
    multi.set_context(_request(VULKAN))
    assert multi.current_framebuffer == FRAMEBUFFER
    assert multi.get_proc_address(b"glClear") is not None
    assert multi.hw_render_interface is None

    context = multi.create_shared_context()
    assert context is not None
    assert multi.make_shared_context_current(context, True)
    multi.destroy_shared_context(context)
    assert gl.log[-2:] == ["make shared context 1 current", "destroy shared context 1"]

    multi.reinit()
    assert not multi.current_framebuffer
    assert multi.get_proc_address(b"glClear") is None
    assert multi.hw_render_interface is not None
    assert multi.get_software_framebuffer(16, 16, MemoryAccess.WRITE) is not None


# A hardware driver for HardwareContext.NONE


def test_hardware_driver_for_none_gets_no_request() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: gl})
    multi.system_av_info = _av_info()

    assert gl.log == ["reinit"]
    assert multi.active_context == NONE


def test_hardware_driver_for_none_gets_requests_for_none() -> None:
    gl = GlVideoDriver()
    env = composite(MultiVideoDriver({NONE: lambda: gl}))

    assert env_call(env, EnvironmentCall.SET_HW_RENDER, _request(NONE))
    assert gl.log == ["NONE"]


def test_hardware_driver_for_none_can_lend_a_framebuffer() -> None:
    multi = MultiVideoDriver({NONE: VkVideoDriver})
    multi.system_av_info = _av_info()

    framebuffer = retro_framebuffer(width=16, height=16)
    call = EnvironmentCall.GET_CURRENT_SOFTWARE_FRAMEBUFFER
    assert env_call(composite(multi), call, framebuffer)
    assert framebuffer.pitch == 16 * 4


def test_hardware_driver_for_none_gets_no_hardware_settings() -> None:
    gl, vulkan = GlVideoDriver(), VkVideoDriver()

    multi = MultiVideoDriver({NONE: lambda: gl})
    multi.shared_context = True
    assert multi.shared_context
    assert not gl.shared_context

    multi = MultiVideoDriver({NONE: lambda: vulkan})
    multi.context_negotiation_interface = _negotiation(ContextNegotiationInterfaceType.D3D11)
    assert multi.context_negotiation_interface is not None
    assert vulkan.context_negotiation_interface is None


def test_same_factory_for_two_contexts_builds_two_drivers() -> None:
    factory = Factory(GlVideoDriver)
    multi = MultiVideoDriver({NONE: factory, OPENGL_CORE: factory})
    multi.system_av_info = _av_info()
    multi.set_context(_request(OPENGL_CORE))
    multi.reinit()

    software, hardware = factory.built
    assert software.log == ["reinit"]  # The core never had a context to destroy
    assert hardware.log == ["OPENGL_CORE", "reinit"]


def test_same_driver_for_two_contexts_is_never_shut_down() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: gl, OPENGL_CORE: lambda: gl})
    multi.shared_context = True
    multi.system_av_info = _av_info()
    assert not gl.shared_context

    multi.set_context(_request(OPENGL_CORE))
    multi.reinit()
    assert gl.shared_context
    assert multi.active_context == OPENGL_CORE

    multi.set_context(_request(NONE))
    multi.reinit()
    assert gl.log == ["reinit", "OPENGL_CORE", "reinit", "NONE", "reinit"]


def test_pixel_formats_are_what_the_requested_driver_supports() -> None:
    class Picky(GlVideoDriver):
        PIXEL_FORMATS = frozenset((PixelFormat.XRGB8888,))

    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: Picky})
    multi.pixel_format = PixelFormat.XRGB8888
    multi.system_av_info = _av_info()
    multi.set_context(_request(OPENGL_CORE))
    assert multi.supported_pixel_formats == {PixelFormat.XRGB8888}

    env = composite(multi)
    assert not env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.RGB565))
    assert multi.pixel_format == PixelFormat.XRGB8888


def test_refuses_a_driver_without_the_current_pixel_format() -> None:
    class Picky(GlVideoDriver):
        PIXEL_FORMATS = frozenset((PixelFormat.XRGB8888,))

    picky = Picky()
    multi = MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: lambda: picky})
    env = composite(multi)
    assert env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.RGB565))

    assert not env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))
    assert picky.log == []
    assert multi.supported_pixel_formats == ArrayVideoDriver().supported_pixel_formats

    assert env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.XRGB8888))
    assert env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))


def test_every_driver_takes_the_default_pixel_format() -> None:
    """The core never asked for it, so there's nothing to refuse."""

    class Picky(GlVideoDriver):
        PIXEL_FORMATS = frozenset((PixelFormat.XRGB8888,))

    env = composite(MultiVideoDriver({NONE: ArrayVideoDriver, OPENGL_CORE: Picky}))
    assert env_call(env, EnvironmentCall.SET_HW_RENDER, _request(OPENGL_CORE))


def test_display_metadata_is_the_requested_drivers() -> None:
    array = ArrayVideoDriver()
    multi = MultiVideoDriver({NONE: lambda: array, OPENGL_CORE: GlVideoDriver})
    multi.system_av_info = _av_info()
    display = multi.display_metadata
    assert display is not None and multi.hdr_metadata is not None
    assert display.hdr.max_nits == 1000

    # GlVideoDriver doesn't describe a display
    multi.set_context(_request(OPENGL_CORE))
    assert multi.display_metadata is None
    assert multi.hdr_metadata is None

    multi.set_context(_request(NONE))
    array.display_metadata = None
    assert multi.display_metadata is None


def test_unsupported_context_error_is_what_direct_callers_get() -> None:
    with pytest.raises(UnsupportedContextError):
        MultiVideoDriver({NONE: ArrayVideoDriver}).set_context(_request(OPENGL_CORE))
