"""Integration tests for the Vulkan driver against the Vulkan sample cores."""

# Some tests assert on the driver's private state.
# pyright: reportPrivateUsage=false

from __future__ import annotations

import pytest

from libretro.api.video import HardwareContext
from libretro.session import Session

from .conftest import SampleCoreLoader

pytestmark = pytest.mark.vulkan

# The sample core clears its framebuffer to (0.8, 0.6, 0.2, 1.0)
# before drawing a triangle over it
CLEAR_COLOR = (204, 153, 51, 255)


def test_software_core_through_vulkan_driver(load_core: SampleCoreLoader) -> None:
    """Software-rendered frames are uploaded to a VkImage, like the GL driver's textures."""
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    core = load_core("video", "software_rendering")

    driver = VulkanVideoDriver()
    with Session(core, None, video={HardwareContext.NONE: lambda: driver}) as session:
        for _ in range(3):
            session.run()

        # The frame must have gone through the Vulkan upload path
        assert driver._hw_frame is not None  # noqa: SLF001

        shot = session.video.screenshot()
        assert shot is not None
        data = bytes(shot.data)
        # The sample core renders a moving checkerboard: never a flat frame
        assert any(data[i : i + 4] != data[:4] for i in range(0, len(data), 4))


def test_vulkan_core_renders_and_screenshots(load_core: SampleCoreLoader) -> None:
    core = load_core("video", "vulkan_rendering")

    with Session(core, None) as session:
        for _ in range(3):
            session.run()

        video = session.video
        assert video.active_context == HardwareContext.VULKAN

        shot = video.screenshot()
        assert shot is not None
        assert (shot.width, shot.height) == (320, 240)

        # The top-left corner is outside the triangle, so it must be the clear color
        corner = tuple(shot.data[:4])
        assert all(abs(a - b) <= 2 for a, b in zip(corner, CLEAR_COLOR)), corner

        # The frame must not be a single flat color:
        # the triangle covers a significant part of it
        data = bytes(shot.data)
        differing = sum(1 for i in range(0, len(data), 4) if data[i : i + 4] != bytes(corner))
        assert differing > 1000, differing


def test_vulkan_core_negotiates_its_own_device(load_core: SampleCoreLoader) -> None:
    """The core's create_device is called, and the frame renders whether or not it succeeds."""
    from libretro.drivers.video import DEFAULT_DRIVER_MAP
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    core = load_core("video", "vulkan_async_compute")

    driver = VulkanVideoDriver()
    video = {**DEFAULT_DRIVER_MAP, HardwareContext.VULKAN: lambda: driver}
    with Session(core, None, video=video) as session:
        for _ in range(3):
            session.run()

        # The core's create_device returns false unless the GPU has a second queue that can compute;
        # the driver then makes the device itself
        assert driver._negotiation_used  # noqa: SLF001

        shot = session.video.screenshot()
        assert shot is not None
        assert (shot.width, shot.height) == (640, 360)

        # Its compute shader writes red and green stripes over every pixel,
        # with blue at 0.2 and alpha at 1.0
        data = bytes(shot.data)
        assert len(set(data[0::4])) > 1
        assert all(abs(b - 51) <= 1 for b in data[2::4])
        assert all(a == 255 for a in data[3::4])
