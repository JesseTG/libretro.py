"""Unit tests for :class:`.CompositeEnvironmentDriver`'s ``GET_CAMERA_INTERFACE``."""

from __future__ import annotations

from ctypes import addressof, c_float, c_uint32, c_void_p, cast, memset, pointer, sizeof

import pytest

from libretro.api import (
    CameraCapabilityFlags,
    EnvironmentCall,
    retro_camera_callback,
    retro_camera_frame_opengl_texture_t,
    retro_camera_frame_planar_t,
    retro_camera_frame_raw_framebuffer_t,
    retro_camera_lifetime_status_t,
    retro_camera_planar_frame,
    retro_camera_start_t,
)
from libretro.ctypes import TypedPointer
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CameraDriver,
    CompositeEnvironmentDriver,
    IterableInputDriver,
)

RAW = CameraCapabilityFlags.RAW_FRAMEBUFFER
PLANAR = CameraCapabilityFlags.PLANAR
OPENGL = CameraCapabilityFlags.OPENGL_TEXTURE


class _Camera:
    """What every camera driver has."""

    def __init__(self) -> None:
        self.caps = CameraCapabilityFlags(0)
        self.started = False
        self.width = 0
        self.height = 0
        self.initialized: retro_camera_lifetime_status_t | None = None
        self.deinitialized: retro_camera_lifetime_status_t | None = None

    def start(self) -> bool:
        self.started = True
        return True

    def stop(self) -> None:
        self.started = False

    def poll(self) -> None:
        pass


class RawCamera(_Camera):
    """Implements :class:`.RawFramebufferCameraDriver` only."""

    def __init__(self) -> None:
        super().__init__()
        self.frame_raw_framebuffer: retro_camera_frame_raw_framebuffer_t | None = None


class OpenGlCamera(_Camera):
    """Implements :class:`.OpenGlCameraDriver` only."""

    def __init__(self) -> None:
        super().__init__()
        self.frame_opengl_texture: retro_camera_frame_opengl_texture_t | None = None


class EveryFrameCamera(_Camera):
    """Implements all three frame protocols."""

    def __init__(self) -> None:
        super().__init__()
        self.frame_raw_framebuffer: retro_camera_frame_raw_framebuffer_t | None = None
        self.frame_opengl_texture: retro_camera_frame_opengl_texture_t | None = None
        self.frame_planar: retro_camera_frame_planar_t | None = None


class FakeCore:
    """Stands in for a core's camera callbacks and records which ones run."""

    def __init__(self, name: str = "core") -> None:
        self.name = name
        self.calls: list[str] = []
        self.raw = retro_camera_frame_raw_framebuffer_t(self._on_raw)
        self.opengl = retro_camera_frame_opengl_texture_t(self._on_opengl)
        self.planar = retro_camera_frame_planar_t(self._on_planar)
        self.initialized = retro_camera_lifetime_status_t(self._on_initialized)
        self.deinitialized = retro_camera_lifetime_status_t(self._on_deinitialized)

    def request(self, caps: CameraCapabilityFlags) -> retro_camera_callback:
        """Return this core's camera request, with every callback set."""
        return retro_camera_callback(
            caps=caps,
            width=640,
            height=480,
            frame_raw_framebuffer=self.raw,
            frame_opengl_texture=self.opengl,
            initialized=self.initialized,
            deinitialized=self.deinitialized,
            frame_planar=self.planar,
        )

    def _on_raw(
        self, _buffer: TypedPointer[c_uint32], _width: int, _height: int, _pitch: int
    ) -> None:
        self.calls.append(f"{self.name}.raw")

    def _on_opengl(self, _texture: int, _target: int, _affine: TypedPointer[c_float]) -> None:
        self.calls.append(f"{self.name}.opengl")

    def _on_planar(self, _frame: TypedPointer[retro_camera_planar_frame]) -> None:
        self.calls.append(f"{self.name}.planar")

    def _on_initialized(self) -> None:
        self.calls.append(f"{self.name}.initialized")

    def _on_deinitialized(self) -> None:
        self.calls.append(f"{self.name}.deinitialized")


def _env(camera: CameraDriver | None) -> CompositeEnvironmentDriver:
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=ArrayVideoDriver(),
        camera=camera,
    )


def _register(env: CompositeEnvironmentDriver, request: retro_camera_callback) -> bool:
    return env.environment(EnvironmentCall.GET_CAMERA_INTERFACE, cast(pointer(request), c_void_p))


def _send_every_frame(camera: EveryFrameCamera | RawCamera) -> None:
    """Call each frame callback that ``camera`` holds."""
    pixels = (c_uint32 * 1)()
    if camera.frame_raw_framebuffer:
        camera.frame_raw_framebuffer(cast(pixels, TypedPointer[c_uint32]), 1, 1, 4)

    if isinstance(camera, EveryFrameCamera):
        if camera.frame_opengl_texture:
            affine = (c_float * 9)()
            camera.frame_opengl_texture(1, 0x0DE1, cast(affine, TypedPointer[c_float]))

        if camera.frame_planar:
            frame = retro_camera_planar_frame()
            camera.frame_planar(cast(pointer(frame), TypedPointer[retro_camera_planar_frame]))


def _address(function: retro_camera_start_t) -> int | None:
    return cast(function, c_void_p).value


def test_no_camera_driver_means_no_camera() -> None:
    assert not _register(_env(None), FakeCore().request(RAW))


def test_null_is_rejected() -> None:
    env = _env(RawCamera())
    with pytest.raises(ValueError):
        env.environment(EnvironmentCall.GET_CAMERA_INTERFACE, c_void_p(None))


def test_core_can_start_and_stop_the_camera() -> None:
    camera = RawCamera()
    request = FakeCore().request(RAW)
    assert _register(_env(camera), request)

    assert request.start is not None
    assert request.stop is not None
    assert request.start()
    assert camera.started

    request.stop()
    assert not camera.started


def test_driver_gets_the_core_s_request() -> None:
    camera = EveryFrameCamera()
    core = FakeCore()
    assert _register(_env(camera), core.request(RAW | PLANAR))

    assert camera.caps == RAW | PLANAR
    assert isinstance(camera.caps, CameraCapabilityFlags)
    assert (camera.width, camera.height) == (640, 480)
    assert camera.initialized and camera.deinitialized
    camera.initialized()
    camera.deinitialized()
    assert core.calls == ["core.initialized", "core.deinitialized"]


def test_callbacks_outlive_the_core_s_copy_of_its_request() -> None:
    camera = EveryFrameCamera()
    core = FakeCore()
    request = core.request(RAW | PLANAR | OPENGL)
    assert _register(_env(camera), request)

    # The core reuses the memory it passed, e.g. because it was on the stack
    memset(addressof(request), 0, sizeof(request))

    _send_every_frame(camera)
    assert core.calls == ["core.raw", "core.opengl", "core.planar"]


@pytest.mark.parametrize(
    ("caps", "expected"),
    [
        (CameraCapabilityFlags(0), []),
        (RAW, ["core.raw"]),
        (OPENGL, ["core.opengl"]),
        (PLANAR, ["core.planar"]),
        (RAW | PLANAR, ["core.raw", "core.planar"]),
    ],
    ids=["none", "raw", "opengl", "planar", "raw and planar"],
)
def test_driver_gets_only_the_callbacks_the_core_asked_for(
    caps: CameraCapabilityFlags, expected: list[str]
) -> None:
    camera = EveryFrameCamera()
    core = FakeCore()
    assert _register(_env(camera), core.request(caps))

    _send_every_frame(camera)
    assert core.calls == expected


def test_planar_callback_is_ignored_without_the_planar_bit() -> None:
    # A core built against an older libretro.h has no frame_planar field,
    # so whatever follows its struct in memory must not be read as one
    camera = EveryFrameCamera()
    request = FakeCore().request(RAW)
    # getattr, since static analysis sees the field's annotated value type instead of ctypes' CField
    offset: int = getattr(retro_camera_callback, "frame_planar").offset
    memset(addressof(request) + offset, 0xAB, sizeof(c_void_p))
    assert _register(_env(camera), request)

    assert camera.frame_planar is None


def test_driver_gets_only_the_callbacks_it_can_deliver() -> None:
    raw = RawCamera()
    opengl = OpenGlCamera()
    assert _register(_env(raw), FakeCore().request(RAW | PLANAR | OPENGL))
    assert _register(_env(opengl), FakeCore().request(RAW | PLANAR | OPENGL))

    assert raw.frame_raw_framebuffer is not None
    assert not hasattr(raw, "frame_planar")
    assert not hasattr(raw, "frame_opengl_texture")
    assert opengl.frame_opengl_texture is not None
    assert not hasattr(opengl, "frame_raw_framebuffer")


def test_registering_again_replaces_the_callbacks_and_keeps_the_camera_on() -> None:
    camera = EveryFrameCamera()
    env = _env(camera)
    first, second = FakeCore("first"), FakeCore("second")
    first_request = first.request(RAW)
    assert _register(env, first_request)
    assert first_request.start and first_request.start()

    second_request = second.request(PLANAR)
    assert _register(env, second_request)

    assert camera.started
    _send_every_frame(camera)
    assert first.calls == []
    assert second.calls == ["second.planar"]
    assert first_request.start and second_request.start
    assert _address(first_request.start) == _address(second_request.start)
