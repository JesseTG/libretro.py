"""Repo-wide pytest configuration for libretro.py."""

from __future__ import annotations

from functools import cache

import pytest


@cache
def _why_no_vulkan() -> str | None:
    """Return why this machine can't run Vulkan, or :obj:`None` if it can."""
    try:
        from libretro.drivers.video.vulkan._typing import vk
    except ImportError:
        return "the libretro.py[vulkan] extra is not installed"
    except OSError as e:  # The vulkan package loads the Vulkan loader on import
        return str(e)

    try:
        # MoltenVK's devices are only listed with portability enumeration
        portability = vk.VK_KHR_PORTABILITY_ENUMERATION_EXTENSION_NAME
        available = {str(e.extensionName) for e in vk.vkEnumerateInstanceExtensionProperties(None)}
        extensions = [portability] if portability in available else []
        instance = vk.vkCreateInstance(
            vk.VkInstanceCreateInfo(
                flags=vk.VK_INSTANCE_CREATE_ENUMERATE_PORTABILITY_BIT_KHR if extensions else 0,
                enabledExtensionCount=len(extensions),
                ppEnabledExtensionNames=extensions,
            ),
            None,
        )
    except Exception as e:
        return f"Couldn't create a Vulkan instance: {e!r}"

    try:
        if not vk.vkEnumeratePhysicalDevices(instance):
            return "No Vulkan devices found"
    except Exception as e:
        return f"Couldn't list Vulkan devices: {e!r}"
    finally:
        vk.vkDestroyInstance(instance, None)

    return None


def pytest_runtest_setup(item: pytest.Item) -> None:
    """Skip tests marked ``vulkan`` unless this machine has a Vulkan device."""
    if item.get_closest_marker("vulkan") and (reason := _why_no_vulkan()):
        pytest.skip(reason)
