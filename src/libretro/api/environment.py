r"""
Types for interfacing between a :class:`.Core`
and libretro.py's :mod:`driver implementations <libretro.drivers>`.

.. seealso::

    :class:`.EnvironmentDriver`
        The :class:`~typing.Protocol` that defines the layer
        between :class:`.Core`\s and libretro.py's drivers.

    :mod:`libretro.drivers.environment`
        libretro.py's included :class:`.EnvironmentDriver` implementations.
"""

from ctypes import c_bool, c_uint
from enum import IntEnum, unique

from libretro.ctypes import CIntArg, TypedFunctionPointer, c_void_ptr

RETRO_ENVIRONMENT_EXPERIMENTAL = 0x10000
RETRO_ENVIRONMENT_PRIVATE = 0x20000
RETRO_ENVIRONMENT_SET_ROTATION = 1
RETRO_ENVIRONMENT_GET_OVERSCAN = 2
RETRO_ENVIRONMENT_GET_CAN_DUPE = 3
RETRO_ENVIRONMENT_SET_MESSAGE = 6
RETRO_ENVIRONMENT_SHUTDOWN = 7
RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL = 8
RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY = 9
RETRO_ENVIRONMENT_SET_PIXEL_FORMAT = 10
RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS = 11
RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK = 12
RETRO_ENVIRONMENT_SET_DISK_CONTROL_INTERFACE = 13
RETRO_ENVIRONMENT_SET_HW_RENDER = 14
RETRO_ENVIRONMENT_GET_VARIABLE = 15
RETRO_ENVIRONMENT_SET_VARIABLES = 16
RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE = 17
RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME = 18
RETRO_ENVIRONMENT_GET_LIBRETRO_PATH = 19
RETRO_ENVIRONMENT_SET_FRAME_TIME_CALLBACK = 21
RETRO_ENVIRONMENT_SET_AUDIO_CALLBACK = 22
RETRO_ENVIRONMENT_GET_RUMBLE_INTERFACE = 23
RETRO_ENVIRONMENT_GET_INPUT_DEVICE_CAPABILITIES = 24
RETRO_ENVIRONMENT_GET_SENSOR_INTERFACE = 25 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_CAMERA_INTERFACE = 26 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_LOG_INTERFACE = 27
RETRO_ENVIRONMENT_GET_PERF_INTERFACE = 28
RETRO_ENVIRONMENT_GET_LOCATION_INTERFACE = 29
RETRO_ENVIRONMENT_GET_CONTENT_DIRECTORY = 30
RETRO_ENVIRONMENT_GET_CORE_ASSETS_DIRECTORY = 30
RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY = 31
RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO = 32
RETRO_ENVIRONMENT_SET_PROC_ADDRESS_CALLBACK = 33
RETRO_ENVIRONMENT_SET_SUBSYSTEM_INFO = 34
RETRO_ENVIRONMENT_SET_CONTROLLER_INFO = 35
RETRO_ENVIRONMENT_SET_MEMORY_MAPS = 36 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_GEOMETRY = 37
RETRO_ENVIRONMENT_GET_USERNAME = 38
RETRO_ENVIRONMENT_GET_LANGUAGE = 39
RETRO_ENVIRONMENT_GET_CURRENT_SOFTWARE_FRAMEBUFFER = 40 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_HW_RENDER_INTERFACE = 41 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_SUPPORT_ACHIEVEMENTS = 42 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE = 43 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS = 44
RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT = 44 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VFS_INTERFACE = 45 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_LED_INTERFACE = 46 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE = 47 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_MIDI_INTERFACE = 48 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_FASTFORWARDING = 49 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_TARGET_REFRESH_RATE = 50 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_INPUT_BITMASKS = 51 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION = 52
RETRO_ENVIRONMENT_SET_CORE_OPTIONS = 53
RETRO_ENVIRONMENT_SET_CORE_OPTIONS_INTL = 54
RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY = 55
RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER = 56
RETRO_ENVIRONMENT_GET_DISK_CONTROL_INTERFACE_VERSION = 57
RETRO_ENVIRONMENT_SET_DISK_CONTROL_EXT_INTERFACE = 58
RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION = 59
RETRO_ENVIRONMENT_SET_MESSAGE_EXT = 60
RETRO_ENVIRONMENT_GET_INPUT_MAX_USERS = 61
RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK = 62
RETRO_ENVIRONMENT_SET_MINIMUM_AUDIO_LATENCY = 63
RETRO_ENVIRONMENT_SET_FASTFORWARDING_OVERRIDE = 64
RETRO_ENVIRONMENT_SET_CONTENT_INFO_OVERRIDE = 65
RETRO_ENVIRONMENT_GET_GAME_INFO_EXT = 66
RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2 = 67
RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2_INTL = 68
RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK = 69
RETRO_ENVIRONMENT_SET_VARIABLE = 70
RETRO_ENVIRONMENT_GET_THROTTLE_STATE = 71 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_SAVESTATE_CONTEXT = 72 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT = (
    73 | RETRO_ENVIRONMENT_EXPERIMENTAL
)
RETRO_ENVIRONMENT_GET_JIT_CAPABLE = 74
RETRO_ENVIRONMENT_GET_MICROPHONE_INTERFACE = 75 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_DEVICE_POWER = 77 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_NETPACKET_INTERFACE = 78
RETRO_ENVIRONMENT_GET_PLAYLIST_DIRECTORY = 79
RETRO_ENVIRONMENT_GET_FILE_BROWSER_START_DIRECTORY = 80
RETRO_ENVIRONMENT_GET_TARGET_SAMPLE_RATE = 81 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_NETPLAY_CLIENT_INDEX = 82 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_EXEC_MEM_ALLOC = 83
RETRO_ENVIRONMENT_EXEC_MEM_FREE = 84
RETRO_ENVIRONMENT_GET_AUDIO_SAMPLE_BATCH_FLOAT = 85 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_MEMORY_STATUS = 86 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS_2 = 87
RETRO_ENVIRONMENT_GET_VFS_AUTHORIZED_LOCATIONS = 93 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_AUDIO_SAMPLE_BATCH_MULTI = 94 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_VIDEO_VIEWS = 95 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VIDEO_VIEWS_STATUS = 96 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VR_FRAME_STATE = 97 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VR_HEAD_POSE = 98 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VIDEO_DECODE_INTERFACE = 99 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VR_CONTROLLER_POSES = 100 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_HDR_METADATA = 101 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_DISPLAY_METADATA = 102 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_HW_RENDER_UPSCALER_INTERFACE = 103 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_HW_SHARED_CONTEXT_INTERFACE = 104 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_SET_SAVESTATE_LIFETIME = 105 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_EXECUTION_PHASE = 106 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE = 107 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_VIDEO_SCREEN_BUFFER = 108 | RETRO_ENVIRONMENT_EXPERIMENTAL
RETRO_ENVIRONMENT_GET_LINK_INTERFACE = 109 | RETRO_ENVIRONMENT_EXPERIMENTAL

RETRO_API_VERSION = 1

API_VERSION = RETRO_API_VERSION
"""The version of the libretro API that this library implements."""


@unique
class EnvironmentCall(IntEnum):
    """
    Enumeration of all :c:macro:`RETRO_ENVIRONMENT` callback identifiers.

    Each member corresponds to a ``RETRO_ENVIRONMENT_*`` constant in ``libretro.h``.
    Passed as the ``cmd`` argument to :func:`retro_environment_t`.

    >>> from libretro.api import EnvironmentCall
    >>> EnvironmentCall.SHUTDOWN
    <EnvironmentCall.SHUTDOWN: 7>
    """

    SET_ROTATION = RETRO_ENVIRONMENT_SET_ROTATION
    """
    .. seealso:: :attr:`.VideoDriver.rotation`
    """
    GET_OVERSCAN = RETRO_ENVIRONMENT_GET_OVERSCAN
    GET_CAN_DUPE = RETRO_ENVIRONMENT_GET_CAN_DUPE
    """
    .. seealso:: :attr:`.VideoDriver.can_dupe`
    """

    SET_MESSAGE = RETRO_ENVIRONMENT_SET_MESSAGE
    """
    .. seealso:: :meth:`.MessageDriver.set_message`
    """

    SHUTDOWN = RETRO_ENVIRONMENT_SHUTDOWN
    SET_PERFORMANCE_LEVEL = RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL
    GET_SYSTEM_DIRECTORY = RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY
    """
    .. seealso:: :meth:`.PathDriver.system_dir`
    """

    SET_PIXEL_FORMAT = RETRO_ENVIRONMENT_SET_PIXEL_FORMAT
    """
    .. seealso:: :attr:`.VideoDriver.pixel_format`
    """

    SET_INPUT_DESCRIPTORS = RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS
    """
    .. seealso:: :attr:`.InputDriver.descriptors`
    """

    SET_KEYBOARD_CALLBACK = RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK
    """
    .. seealso:: :attr:`.InputDriver.keyboard_callback`
    """

    SET_DISK_CONTROL_INTERFACE = RETRO_ENVIRONMENT_SET_DISK_CONTROL_INTERFACE
    """
    .. seealso:: :class:`.DiskDriver`
    """

    SET_HW_RENDER = RETRO_ENVIRONMENT_SET_HW_RENDER
    """
    .. seealso:: :meth:`.HardwareRenderVideoDriver.set_context`
    """

    SET_HW_RENDER_EXPERIMENTAL = RETRO_ENVIRONMENT_SET_HW_RENDER | RETRO_ENVIRONMENT_EXPERIMENTAL
    """
    The identifier that :attr:`SET_HW_RENDER` carried
    while it was still an experimental part of the ABI.

    Not a distinct environment call:
    RetroArch handles this and :attr:`SET_HW_RENDER` in the same branch,
    and libretro.py routes both to the same handler
    so that cores built against the older ABI still work.

    .. seealso:: :meth:`.HardwareRenderVideoDriver.set_context`
    """

    GET_VARIABLE = RETRO_ENVIRONMENT_GET_VARIABLE
    """
    .. seealso:: :attr:`.OptionDriver.variables`
    """

    SET_VARIABLES = RETRO_ENVIRONMENT_SET_VARIABLES
    """
    .. seealso:: :attr:`.OptionDriver.set_variables`
    """

    GET_VARIABLE_UPDATE = RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE
    """
    .. seealso:: :attr:`.OptionDriver.variable_updated`
    """
    SET_SUPPORT_NO_GAME = RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME
    GET_LIBRETRO_PATH = RETRO_ENVIRONMENT_GET_LIBRETRO_PATH
    """
    .. seealso:: :meth:`.PathDriver.libretro_path`
    """

    SET_FRAME_TIME_CALLBACK = RETRO_ENVIRONMENT_SET_FRAME_TIME_CALLBACK
    """
    .. seealso:: :attr:`.TimingDriver.frame_time_callback`
    """

    SET_AUDIO_CALLBACK = RETRO_ENVIRONMENT_SET_AUDIO_CALLBACK
    """
    .. seealso:: :attr:`.AudioDriver.callbacks`
    """

    GET_RUMBLE_INTERFACE = RETRO_ENVIRONMENT_GET_RUMBLE_INTERFACE
    """
    .. seealso:: :class:`.RumbleDriver`
    """

    GET_INPUT_DEVICE_CAPABILITIES = RETRO_ENVIRONMENT_GET_INPUT_DEVICE_CAPABILITIES
    """
    .. seealso:: :attr:`.InputDriver.device_capabilities`
    """

    GET_SENSOR_INTERFACE = RETRO_ENVIRONMENT_GET_SENSOR_INTERFACE
    """
    .. seealso:: :class:`.SensorDriver`
    """

    GET_CAMERA_INTERFACE = RETRO_ENVIRONMENT_GET_CAMERA_INTERFACE
    """
    .. seealso:: :class:`.CameraDriver`
    """

    GET_LOG_INTERFACE = RETRO_ENVIRONMENT_GET_LOG_INTERFACE
    """
    .. seealso:: :class:`.LogDriver`
    """

    GET_PERF_INTERFACE = RETRO_ENVIRONMENT_GET_PERF_INTERFACE
    """
    .. seealso:: :class:`.PerfDriver`
    """

    GET_LOCATION_INTERFACE = RETRO_ENVIRONMENT_GET_LOCATION_INTERFACE
    """
    .. seealso:: :class:`.LocationDriver`
    """

    GET_CORE_ASSETS_DIRECTORY = RETRO_ENVIRONMENT_GET_CORE_ASSETS_DIRECTORY
    """
    .. seealso:: :attr:`.PathDriver.core_assets_dir`
    """

    GET_SAVE_DIRECTORY = RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY
    """
    .. seealso:: :attr:`.PathDriver.save_dir`
    """

    SET_SYSTEM_AV_INFO = RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO
    """
    .. seealso:: :attr:`.AudioDriver.system_av_info`
    """

    SET_PROC_ADDRESS_CALLBACK = RETRO_ENVIRONMENT_SET_PROC_ADDRESS_CALLBACK
    """
    .. seealso:: :class:`.retro_get_proc_address_interface`
    """

    SET_SUBSYSTEM_INFO = RETRO_ENVIRONMENT_SET_SUBSYSTEM_INFO
    """
    .. seealso:: :attr:`.ContentDriver.subsystem_info`
    """

    SET_CONTROLLER_INFO = RETRO_ENVIRONMENT_SET_CONTROLLER_INFO
    """
    .. seealso:: :attr:`.InputDriver.controller_info`
    """

    SET_MEMORY_MAPS = RETRO_ENVIRONMENT_SET_MEMORY_MAPS
    """
    .. seealso:: :class:`.retro_memory_map`
    """

    SET_GEOMETRY = RETRO_ENVIRONMENT_SET_GEOMETRY
    """
    .. seealso:: :attr:`.VideoDriver.geometry`
    """

    GET_USERNAME = RETRO_ENVIRONMENT_GET_USERNAME
    """
    .. seealso:: :attr:`.UserDriver.username`
    """

    GET_LANGUAGE = RETRO_ENVIRONMENT_GET_LANGUAGE
    """
    .. seealso:: :attr:`.UserDriver.language`
    """

    GET_CURRENT_SOFTWARE_FRAMEBUFFER = RETRO_ENVIRONMENT_GET_CURRENT_SOFTWARE_FRAMEBUFFER
    """
    .. seealso:: :meth:`.SoftwareMappedVideoDriver.get_software_framebuffer`
    """

    GET_HW_RENDER_INTERFACE = RETRO_ENVIRONMENT_GET_HW_RENDER_INTERFACE
    """
    .. seealso:: :attr:`.RenderInterfaceVideoDriver.hw_render_interface`
    """

    SET_SUPPORT_ACHIEVEMENTS = RETRO_ENVIRONMENT_SET_SUPPORT_ACHIEVEMENTS
    SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE = (
        RETRO_ENVIRONMENT_SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE
    )
    """
    .. seealso:: :class:`.retro_hw_render_context_negotiation_interface`
    """

    SET_SERIALIZATION_QUIRKS = RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS
    """
    .. seealso:: :class:`.SerializationQuirks`
    """

    SET_SERIALIZATION_QUIRKS_2 = RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS_2
    """
    A compatibility shim for :attr:`SET_SERIALIZATION_QUIRKS`.

    Cores should avoid it, as frontends support it less well.
    libretro.py handles both the same way.

    .. seealso:: :class:`.SerializationQuirks`
    """

    SET_HW_SHARED_CONTEXT = RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT
    """
    .. seealso:: :attr:`.OpenGlVideoDriver.shared_context`
    """

    GET_VFS_INTERFACE = RETRO_ENVIRONMENT_GET_VFS_INTERFACE
    """
    .. seealso:: :class:`.FileSystemDriver`
    """

    GET_LED_INTERFACE = RETRO_ENVIRONMENT_GET_LED_INTERFACE
    """
    .. seealso:: :class:`.LedDriver`
    """

    GET_AUDIO_VIDEO_ENABLE = RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE
    """
    .. seealso:: :class:`.AvEnableFlags`
    """

    GET_MIDI_INTERFACE = RETRO_ENVIRONMENT_GET_MIDI_INTERFACE
    """
    .. seealso:: :class:`.MidiDriver`
    """

    GET_FASTFORWARDING = RETRO_ENVIRONMENT_GET_FASTFORWARDING
    """
    .. seealso:: :attr:`.TimingDriver.throttle_state`
    """

    GET_TARGET_REFRESH_RATE = RETRO_ENVIRONMENT_GET_TARGET_REFRESH_RATE
    """
    .. seealso:: :attr:`.TimingDriver.target_refresh_rate`
    """

    GET_INPUT_BITMASKS = RETRO_ENVIRONMENT_GET_INPUT_BITMASKS
    """
    .. seealso:: :attr:`.InputDriver.bitmasks_supported`
    """

    GET_CORE_OPTIONS_VERSION = RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION
    """
    .. seealso:: :attr:`.OptionDriver.version`
    """

    SET_CORE_OPTIONS = RETRO_ENVIRONMENT_SET_CORE_OPTIONS
    """
    .. seealso:: :attr:`.OptionDriver.set_options`
    """

    SET_CORE_OPTIONS_INTL = RETRO_ENVIRONMENT_SET_CORE_OPTIONS_INTL
    """
    .. seealso:: :attr:`.OptionDriver.set_options_intl`
    """

    SET_CORE_OPTIONS_DISPLAY = RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY
    """
    .. seealso:: :attr:`.OptionDriver.set_display`
    """

    GET_PREFERRED_HW_RENDER = RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER
    """
    .. seealso:: :attr:`.HardwareRenderVideoDriver.preferred_context`
    """

    GET_DISK_CONTROL_INTERFACE_VERSION = RETRO_ENVIRONMENT_GET_DISK_CONTROL_INTERFACE_VERSION
    SET_DISK_CONTROL_EXT_INTERFACE = RETRO_ENVIRONMENT_SET_DISK_CONTROL_EXT_INTERFACE

    GET_MESSAGE_INTERFACE_VERSION = RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION
    """
    .. seealso:: :attr:`.MessageDriver.version`
    """

    SET_MESSAGE_EXT = RETRO_ENVIRONMENT_SET_MESSAGE_EXT
    """
    .. seealso:: :meth:`.MessageDriver.set_message`
    """

    GET_INPUT_MAX_USERS = RETRO_ENVIRONMENT_GET_INPUT_MAX_USERS
    """
    .. seealso:: :attr:`.InputDriver.max_users`
    """

    SET_AUDIO_BUFFER_STATUS_CALLBACK = RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK
    """
    .. seealso:: :attr:`.AudioDriver.buffer_status`
    """

    SET_MINIMUM_AUDIO_LATENCY = RETRO_ENVIRONMENT_SET_MINIMUM_AUDIO_LATENCY
    """
    .. seealso:: :attr:`.AudioDriver.minimum_latency`
    """

    SET_FASTFORWARDING_OVERRIDE = RETRO_ENVIRONMENT_SET_FASTFORWARDING_OVERRIDE
    """
    .. seealso:: :attr:`.TimingDriver.fastforwarding_override`
    """

    SET_CONTENT_INFO_OVERRIDE = RETRO_ENVIRONMENT_SET_CONTENT_INFO_OVERRIDE
    """
    .. seealso:: :attr:`.ContentDriver.overrides`
    """

    GET_GAME_INFO_EXT = RETRO_ENVIRONMENT_GET_GAME_INFO_EXT
    """
    .. seealso:: :attr:`.ContentDriver.game_info_ext`
    """

    SET_CORE_OPTIONS_V2 = RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2
    """
    .. seealso:: :attr:`.OptionDriver.set_options_v2`
    """

    SET_CORE_OPTIONS_V2_INTL = RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2_INTL
    """
    .. seealso:: :attr:`.OptionDriver.set_options_v2_intl`
    """

    SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK = (
        RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK
    )
    """
    .. seealso:: :attr:`.OptionDriver.update_display_callback`
    """

    SET_VARIABLE = RETRO_ENVIRONMENT_SET_VARIABLE
    """
    .. seealso:: :attr:`.OptionDriver.set_variable`
    """

    GET_THROTTLE_STATE = RETRO_ENVIRONMENT_GET_THROTTLE_STATE
    """
    .. seealso:: :attr:`.TimingDriver.throttle_state`
    """

    GET_SAVESTATE_CONTEXT = RETRO_ENVIRONMENT_GET_SAVESTATE_CONTEXT
    """
    .. seealso:: :class:`.SavestateContext`
    """

    GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT = (
        RETRO_ENVIRONMENT_GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT
    )

    GET_JIT_CAPABLE = RETRO_ENVIRONMENT_GET_JIT_CAPABLE
    GET_MICROPHONE_INTERFACE = RETRO_ENVIRONMENT_GET_MICROPHONE_INTERFACE
    """
    .. seealso:: :class:`.MicrophoneDriver`
    """

    GET_DEVICE_POWER = RETRO_ENVIRONMENT_GET_DEVICE_POWER
    """
    .. seealso:: :class:`.PowerDriver`
    """

    SET_NETPACKET_INTERFACE = RETRO_ENVIRONMENT_SET_NETPACKET_INTERFACE
    GET_PLAYLIST_DIRECTORY = RETRO_ENVIRONMENT_GET_PLAYLIST_DIRECTORY
    """
    .. seealso:: :attr:`.PathDriver.playlist_dir`
    """

    GET_FILE_BROWSER_START_DIRECTORY = RETRO_ENVIRONMENT_GET_FILE_BROWSER_START_DIRECTORY
    """
    .. seealso:: :attr:`.PathDriver.file_browser_start_dir`
    """

    GET_TARGET_SAMPLE_RATE = RETRO_ENVIRONMENT_GET_TARGET_SAMPLE_RATE
    GET_NETPLAY_CLIENT_INDEX = RETRO_ENVIRONMENT_GET_NETPLAY_CLIENT_INDEX

    EXEC_MEM_ALLOC = RETRO_ENVIRONMENT_EXEC_MEM_ALLOC
    """
    .. seealso:: :class:`.retro_exec_mem_alloc`
    """

    EXEC_MEM_FREE = RETRO_ENVIRONMENT_EXEC_MEM_FREE
    """
    .. seealso:: :class:`.retro_exec_mem_free`
    """

    GET_AUDIO_SAMPLE_BATCH_FLOAT = RETRO_ENVIRONMENT_GET_AUDIO_SAMPLE_BATCH_FLOAT
    """
    .. seealso:: :class:`.retro_audio_sample_float_callback`
    """

    GET_MEMORY_STATUS = RETRO_ENVIRONMENT_GET_MEMORY_STATUS
    """
    .. seealso:: :class:`.retro_memory_status`
    """

    GET_VFS_AUTHORIZED_LOCATIONS = RETRO_ENVIRONMENT_GET_VFS_AUTHORIZED_LOCATIONS
    """
    .. seealso:: :class:`.retro_vfs_authorized_locations`
    """

    GET_AUDIO_SAMPLE_BATCH_MULTI = RETRO_ENVIRONMENT_GET_AUDIO_SAMPLE_BATCH_MULTI
    """
    Get callbacks that take multi-channel audio.

    .. seealso:: :class:`.retro_audio_sample_multi_callback`
    """

    SET_VIDEO_VIEWS = RETRO_ENVIRONMENT_SET_VIDEO_VIEWS
    """
    Describe how the core's frame divides into screens and eyes.

    .. seealso:: :class:`.retro_video_views`
    """

    GET_VIDEO_VIEWS_STATUS = RETRO_ENVIRONMENT_GET_VIDEO_VIEWS_STATUS
    """
    Ask whether the frontend presents views, and whether it shows both eyes.

    .. seealso:: :class:`.VideoViewsStatus`
    """

    GET_VR_FRAME_STATE = RETRO_ENVIRONMENT_GET_VR_FRAME_STATE
    """
    Get each eye's pose and field of view for the current frame.

    .. seealso:: :class:`.retro_vr_frame_state`
    """

    GET_VR_HEAD_POSE = RETRO_ENVIRONMENT_GET_VR_HEAD_POSE
    """
    Get the headset's current pose and motion.

    .. seealso:: :class:`.retro_vr_head_pose`
    """

    GET_VIDEO_DECODE_INTERFACE = RETRO_ENVIRONMENT_GET_VIDEO_DECODE_INTERFACE
    """
    Get the frontend's H.264 decoder.

    .. seealso:: :class:`.retro_video_decode_interface`
    """

    GET_VR_CONTROLLER_POSES = RETRO_ENVIRONMENT_GET_VR_CONTROLLER_POSES
    """
    Get the poses of the user's motion controllers and hands.

    .. seealso:: :class:`.retro_vr_controller_poses`
    """

    GET_HDR_METADATA = RETRO_ENVIRONMENT_GET_HDR_METADATA
    """
    Get the frontend's HDR presentation settings.

    .. seealso:: :class:`.retro_hdr_metadata`
    """

    GET_DISPLAY_METADATA = RETRO_ENVIRONMENT_GET_DISPLAY_METADATA
    """
    Get the display's geometry and color capabilities, plus the HDR settings.

    .. seealso:: :class:`.retro_display_metadata`
    """

    GET_HW_RENDER_UPSCALER_INTERFACE = RETRO_ENVIRONMENT_GET_HW_RENDER_UPSCALER_INTERFACE
    """
    Get the frontend's temporal upscaler.

    .. seealso:: :class:`.retro_hw_render_upscaler_interface`
    """

    GET_HW_SHARED_CONTEXT_INTERFACE = RETRO_ENVIRONMENT_GET_HW_SHARED_CONTEXT_INTERFACE
    """
    Get functions that create GPU contexts for the core's own threads.

    .. seealso:: :class:`.retro_hw_shared_context_interface`
    """

    SET_SAVESTATE_LIFETIME = RETRO_ENVIRONMENT_SET_SAVESTATE_LIFETIME
    """
    Register callbacks for the lifetime of same-instance savestates.

    .. seealso:: :class:`.retro_savestate_lifetime`
    """

    GET_EXECUTION_PHASE = RETRO_ENVIRONMENT_GET_EXECUTION_PHASE
    """
    Ask what the frontend will do with this frame's state.

    .. seealso:: :class:`.ExecutionPhase`
    """

    GET_CALENDAR_TIME_INTERFACE = RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE
    """
    Get functions that read calendar time and the time zone.

    .. seealso:: :class:`.retro_calendar_time_interface`, :class:`.CalendarDriverV1`
    """

    GET_VIDEO_SCREEN_BUFFER = RETRO_ENVIRONMENT_GET_VIDEO_SCREEN_BUFFER
    """
    Borrow a buffer from the frontend for an image screen's pixels.

    .. seealso:: :class:`.retro_video_screen_buffer`
    """

    GET_LINK_INTERFACE = RETRO_ENVIRONMENT_GET_LINK_INTERFACE
    """
    Get functions that exchange messages with other emulated consoles.

    .. seealso:: :class:`.retro_link_interface`
    """


retro_environment_t = TypedFunctionPointer[c_bool, [CIntArg[c_uint], c_void_ptr]]
"""
Dispatch an environment call from the core to the frontend.

Registered by the :term:`frontend` and called by the :term:`core`
to perform tasks that don't have a dedicated entry point in libretro,
such as querying frontend capabilities or registering structured data.

:param cmd: One of the :class:`.EnvironmentCall` constants (possibly OR'd
    with :data:`~libretro.api.environment.RETRO_ENVIRONMENT_EXPERIMENTAL`
    or :data:`~libretro.api.environment.RETRO_ENVIRONMENT_PRIVATE`).
:param data: A :class:`~libretro.ctypes.c_void_ptr` to the environment-call-specific input or output buffer,
    or :obj:`None` if the call doesn't take any data.
:return: :obj:`True` if the environment call was recognized and (where applicable) succeeded,
    :obj:`False` if the frontend doesn't recognize ``cmd`` or rejected the request.

Corresponds to :c:type:`retro_environment_t` in ``libretro.h``.
"""


__all__ = [
    "EnvironmentCall",
    "retro_environment_t",
    "API_VERSION",
]
