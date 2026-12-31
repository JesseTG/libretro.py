# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> [!ATTENTION]
> Until libretro.py reaches version 1.x,
> breaking changes may be introduced
> at any time without warning.

## [0.18.1] - 2026-12-31

### Changed

- The `hw_shared_context_test` sample core now draws with OpenGL,
  and checks that the frontend leaves its context alone.

### Fixed

- `ModernGlVideoDriver` now gives a core that calls
  `RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT`
  a context of its own, which shares objects with the driver's.
  It used to fail with "cannot detect OpenGL context".
- A `ModernGlVideoDriver` with a window now closes its windows.
  A second one used to hang on Windows,
  and could fail to tear down after another driver had run.
- `ModernGlVideoDriver.screenshot` no longer returns black or garbage with a window.
- A `ModernGlVideoDriver` with a window now works on macOS.
  Each frame has raised `GL_INVALID_ENUM` since 0.9.1,
  and Python 3.14 or later printed an exception at exit.

## [0.18.0] - 2026-12-31

### Added

- Added support for `RETRO_ENVIRONMENT_GET_HDR_METADATA`
  and `RETRO_ENVIRONMENT_GET_DISPLAY_METADATA`,
  through `DisplayMetadataVideoDriver`.
- Added `DisplayMetadataMixin` and `default_display_metadata`.
- Added a `display_metadata` argument to `ArrayVideoDriver`,
  `ModernGlVideoDriver`, and `VulkanVideoDriver`,
  to describe the display to the core or refuse both calls.
- Added the `display_metadata_test` sample core.

### Changed

- The built-in video drivers now answer both display metadata calls,
  which libretro.py used to refuse.
  They report SDR output, an unknown display,
  and RetroArch's default paper white and peak brightness.

## [0.17.0] - 2026-12-30

### Added

- Added the `CalendarDriverV1` protocol
  for `RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE`,
  and `OffsetCalendarDriver`,
  whose clock is the system's moved to a starting time of your choosing.
- Added a `calendar` argument to `Session` and `CompositeEnvironmentDriver`.
  `Session` accepts a `datetime` or ISO 8601 string as a starting time,
  and gives cores the system clock and time zone by default.
- Added the `calendar_test` sample core.

## [0.16.1] - 2026-12-30

### Fixed

- `DefaultUserDriver(language=None)` and `driver.language = None`
  no longer raise `ValueError`.
- `DefaultUserDriver` now raises `TypeError`, as documented,
  for a `language` of the wrong type.

## [0.16.0] - 2026-12-27

### Added

- Added `KeyboardState.undo`.

### Changed

- **BREAKING:** `IterableInputDriver` now calls the core's keyboard callback
  when a key in its script goes down or up.
  Scripts that call `InputDriver.keyboard_event` for the same keys should stop,
  or else the core gets each event twice.
- **BREAKING:** `Session.run` now polls the input and sensor drivers once per frame,
  when the core first reads input or after the frame if it never does.
  RetroArch does the same by default.
  Scripts for cores that poll more than once per frame
  now take one step per frame instead of one per poll.
  Calling `Session.core.run` directly takes no steps,
  so the core keeps the last frame's input.
- The `keyboard_test` sample core now reads input,
  polls twice per frame,
  and lists the keyboard events it gets in its system RAM.

### Fixed

- `KeyboardState` no longer raises `AttributeError`
  when indexed with `Key.UNKNOWN`, `Key.SCROLLOCK`, or `Key.UNDO`.

## [0.15.0] - 2026-12-23

### Added

- Added the `log_test` sample core.

### Changed

- **BREAKING:** `CompositeEnvironmentDriver` now applies
  the `printf`-style arguments of a core's log messages,
  so every `LogDriver` receives finished messages instead of format strings.
  - This takes a small C library that comes with the platform-specific wheels.
    With the pure-Python wheel, log drivers still receive format strings.
  - A `%` in a format string now starts a conversion, as in RetroArch.
    Cores that format their own messages should log them with `"%s"`,
    or else a `%` in one can garble it or crash the process.
  - At most 64 environment drivers can use the log interface at once.
- **BREAKING:** Renamed `UnformattedLogDriver` to `LoggerLogDriver`.

### Fixed

- `LoggerLogDriver` no longer adds another handler to the `libretro` logger
  each time one is created,
  which printed messages once per driver and kept every driver alive.
- `LoggerLogDriver.records` now holds only the driver's own messages,
  including with a custom logger, where it used to stay empty.
- `Session` now wraps a `Logger` passed as `log` in a `LoggerLogDriver`, as documented.
  It used to lose the core's messages.

## [0.14.0] - 2026-12-23

It's a Festivus miracle!

### Added

- Added the `vulkan_rendering` and `vulkan_async_compute` sample cores,
  which build against Vulkan-Headers `vulkan-sdk-1.4.370.0` on every platform.
- Added `VulkanVideoDriver`, a headless Vulkan video driver
  implementing the full `retro_hw_render_interface_vulkan` (version 5)
  and the Vulkan context negotiation interface,
  enabling Vulkan-only cores (e.g. Azahar) to run under libretro.py.
  Requires the new `libretro.py[vulkan]` extra
  and a Vulkan loader (MoltenVK on macOS).
  Neither is loaded until Vulkan is first used.
- Added ctypes bindings for the types in `libretro_vulkan.h`
  to `libretro.api.video`.
- `VulkanVideoDriver` uploads software-rendered frames to a `VkImage`
  and reads them back through its capture path,
  mirroring the OpenGL driver's texture upload;
  if Vulkan is unavailable, initialization fails
  rather than silently falling back to CPU-side frames,
  since the driver exists to test cores' Vulkan support.
- `VulkanVideoDriver` implements `RETRO_ENVIRONMENT_GET_CURRENT_SOFTWARE_FRAMEBUFFER`
  by handing the core a pointer to persistently-mapped host-visible Vulkan memory.
- Implemented `RETRO_ENVIRONMENT_SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE`
  and `RETRO_ENVIRONMENT_GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT`
  through the new `ContextNegotiationVideoDriver` protocol.
  `VulkanVideoDriver` accepts a `negotiation_version` argument
  so cores can be tested against the version 1 negotiation interface.
- Added protocols for what only some video drivers can do:
  `SoftwareMappedVideoDriver`, `RenderInterfaceVideoDriver`,
  `HardwareRenderVideoDriver`, `OpenGlVideoDriver` and `ContextNegotiationVideoDriver`.
  `CompositeEnvironmentDriver` refuses the environment calls
  of the protocols that a driver doesn't implement.
- Added `HardwareRenderMixin` and `ContextNegotiationMixin`,
  which implement what every graphics API has in common
  for `HardwareRenderVideoDriver` and `ContextNegotiationVideoDriver`.
- Added the `DisplayMetadataVideoDriver`, `UpscalerVideoDriver`,
  `VideoScreenBufferDriver` and `VrVideoDriver` protocols.
  No built-in driver implements them yet,
  and `CompositeEnvironmentDriver` still refuses their environment calls.
- Added `AvDriver`, the protocol for drivers with a `system_av_info` property.
- Added `create_shared_context`, `make_shared_context_current`
  and `destroy_shared_context` to `OpenGlVideoDriver`.
  `ModernGlVideoDriver` refuses all three for now.
- Added a `pixel_formats` parameter
  to `ArrayVideoDriver`, `ModernGlVideoDriver` and `VulkanVideoDriver`,
  so that cores can be tested without some of them.
- Every built-in video driver can now draw `XRGB2101010` frames.

### Changed

- **BREAKING:** Added `supported_pixel_formats` to `VideoDriver`.
  Custom video drivers must implement it.
- **BREAKING:** Moved these members of `VideoDriver` to the new protocols:
  - `get_software_framebuffer` to `SoftwareMappedVideoDriver`.
  - `hw_render_interface` to `RenderInterfaceVideoDriver`.
  - `supported_contexts`, `active_context`, `preferred_context`
    and `set_context` to `HardwareRenderVideoDriver`.
  - `current_framebuffer`, `get_proc_address`
    and `shared_context` to `OpenGlVideoDriver`.
- **BREAKING:** Video drivers that can't rotate frames
  must raise `UnsupportedEnvCall` instead of `NotImplementedError`.
- **BREAKING:** `MultiVideoDriver` now refuses
  whatever the driver for the last requested context can't do.
  This includes views, which it used to accept for any driver.
- `MultiVideoDriver` now creates its driver for `HardwareContext.NONE` in its constructor,
  and each of the others when the core requests its context.
- `RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER` now reports
  the video driver's `preferred_context`,
  and returns `true` if the driver supports another graphics API.
- `MultiVideoDriver`'s `preferred` parameter, which had no effect,
  now sets what the call reports.
  It defaults to `None`, which refuses the call.
- `MultiVideoDriver.system_av_info` is now `None` until it's set,
  rather than raising `RuntimeError`.
- `ModernGlVideoDriver.set_context` and `MultiVideoDriver.set_context`
  now raise `TypeError` for `None`, as documented, rather than ignoring it.
- Moved `VideoViewsDriver` to `libretro.drivers.video.driver`.

### Removed

- **BREAKING:** Removed `SoftwareVideoDriver`.
  Implement `VideoDriver` instead.
- **BREAKING:** Removed the `preferred_hw` and `driver_switch_enable` parameters
  of `Session` and `CompositeEnvironmentDriver`,
  and the latter's `preferred_hw_render`.
  Pass `preferred` to `MultiVideoDriver` instead.

### Fixed

- Fixed `RETRO_ENVIRONMENT_GET_HW_RENDER_INTERFACE` writing the interface struct
  by value instead of writing a pointer to it.
- Fixed VFS file opens failing for the `WRITE | UPDATE_EXISTING` access mode
  (affected e.g. Flycast).
- The VFS `seek` handler now returns 0 on success instead of the new position.
  libretro.h documents returning the position,
  but RetroArch returns 0 for ordinary buffered files
  and cores are written against that behavior
  (PPSSPP treats any non-zero return as an error,
  making every file appear empty under a spec-conforming frontend).
- Fixed core options without an explicit default value tripping an assertion;
  libretro.h treats the first value as the default (affected e.g. Mupen64Plus-Next).
- Added `HardwareRenderVideoDriver.destroy_hw_context()`,
  which calls the core's `context_destroy` without releasing
  the driver's own graphics resources.
  `Session` now calls it immediately before `retro_unload_game`
  (matching RetroArch's `core_unload_game`),
  then releases the video driver's GPU resources after `retro_deinit`,
  because cores may have background threads submitting GPU work
  until unload stops them.
  Fixes crashes on session teardown with SwanStation, PPSSPP,
  mupen64plus-next (paraLLEl-RDP), and Azahar.
- `MultiVideoDriver` now shuts down the outgoing video driver
  (including its hardware context) when switching drivers at runtime.
- `RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT` now returns `false`
  with a driver that doesn't use OpenGL,
  rather than raising `NotImplementedError`.
- `RETRO_ENVIRONMENT_SET_HW_RENDER` now returns `false`
  for a context type that libretro.py doesn't know,
  rather than raising `ValueError`.
- With a `MultiVideoDriver`, `RETRO_ENVIRONMENT_SET_HW_RENDER` now returns `false`
  if the driver for the requested context refuses the request.
  It used to return `true`, and then `reinit` raised `UnsupportedContextError`.
- `ModernGlVideoDriver` now calls the `context_destroy`
  of the request that created the context,
  even after the core requests another one.
  It never called it for a core that switched to software rendering.
- `ModernGlVideoDriver` no longer flips the frames of the current context
  if the core requests one with another `bottom_left_origin`.
- `MultiVideoDriver` now passes every `RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO`
  and `reinit` on to its driver, not just the first.
- `RETRO_ENVIRONMENT_GET_CAN_DUPE` now works with a `MultiVideoDriver`
  before the core loads its content.
- `RETRO_ENVIRONMENT_SET_PIXEL_FORMAT` now returns `false`
  for a format that the video driver can't draw,
  such as `HDR10_2101010` and `SCRGB_RGBA16F`.
  It used to return `true`, and then drawing failed.
  It also raised `ValueError` for formats that libretro.py doesn't know.
- Fixed `ModernGlVideoDriver` raising an error for every software-rendered frame
  in `RGB1555` or `RGB565`, and for those with padding between their rows.
- Fixed `ArrayVideoDriver`'s screenshots when the core rotates the screen by 90 degrees.
  Their pixels were out of place, with 4 bytes too many.
- Fixed `ArrayVideoDriver`'s screenshots being garbled
  after the core repeats a frame without giving its pitch,
  or passes a hardware-rendered one.
- `ArrayVideoDriver.screenshot` now raises `ValueError`
  if the frame's rows are too short for its pixel format,
  rather than returning a truncated image.
- Fixed the `pixel_format_test` sample core sending 16-bit frames
  after switching to `XRGB8888`.
  It now sends frames in the last format that the frontend accepted,
  with four colored quadrants instead of a black screen.

## [0.13.0] - 2026-12-17

### Added

- Added bindings for everything `libretro.h` gained
  up to RetroArch commit `0260cee82e` (2026-12-15).
- Added `EnvironmentCall`s 94 to 109
  (`GET_AUDIO_SAMPLE_BATCH_MULTI` through `GET_LINK_INTERFACE`)
  and `SET_SERIALIZATION_QUIRKS_2`.
- Added `libretro.api.link` for link cables, infrared and radio between consoles.
- Added `libretro.api.decode` for video decoding.
- Added `libretro.api.calendar` for the calendar time interface.
  `retro_calendar_zone` is a `datetime.tzinfo`,
  and `retro_calendar_time.datetime` converts a reading to an aware `datetime`.
- Added `libretro.api.video.upscaler` for hardware upscalers.
- Added `libretro.api.video.vr` and `libretro.api.input.vr`
  for VR frame state, head poses, controller poses and hand tracking.
- Added `libretro.api.video.views` for per-view rendering,
  and for naming, arranging and layering a core's screens.
- Added `retro_audio_sample_multi_callback`, `AudioLayout` and `AudioSpeaker`
  for multichannel audio.
- Added `retro_savestate_lifetime`, `ExecutionPhase`
  and `SavestateContext.SAME_INSTANCE_MANAGED`.
- Added `RETRO_SENSOR_INDEX`, `RETRO_SENSOR_BASE` and `RETRO_SENSOR_SUBDEVICE`
  for sensor sub-device IDs.
- Added planar camera frames:
  `retro_camera_planar_frame`, `CameraCapabilities.PLANAR`,
  `CameraPlanarFlags` and `retro_camera_callback.frame_planar`.
- Added the 17 functions of VFS versions 5 to 7 to `retro_vfs_interface`,
  and the types they use.
- Added `PixelFormat.SCRGB_RGBA16F`, `retro_hdr_metadata` and `retro_display_metadata`.
- Added `retro_hw_shared_context_interface`,
  `HardwareContext.RSX`, `HardwareContext.DEKO3D`,
  `HardwareRenderInterfaceType.RSX`, `HardwareRenderInterfaceType.DEKO3D`,
  `ContextNegotiationInterfaceType.D3D11` and `ContextNegotiationInterfaceType.D3D12`.
- Added `InputDevice.TOUCHPAD` and `InputDeviceFlag.TOUCHPAD`.
- Added `RawFramebufferCameraDriver`, `OpenGlCameraDriver` and `PlanarCameraDriver`,
  one protocol for each way a camera driver can deliver frames.
- Added `CameraDriver.started`.
- Added `VideoViewsDriver`, a protocol for video drivers
  that answer `SET_VIDEO_VIEWS` and `GET_VIDEO_VIEWS_STATUS`
  through its `views` and `view_status` properties.
  `view_status` is `None` by default, which refuses both calls.
- Added `VideoViewsMixin`, which implements `VideoViewsDriver`
  and refuses maps that break the rules in `libretro.h`.
  `ArrayVideoDriver`, `ModernGlVideoDriver` and `MultiVideoDriver` now use it.
  They keep the map but still show the packed frame.
- Added `PillowCameraDriver`,
  which shows a core an iterable of `PillowCameraFrame`s:
  Pillow images, raw XRGB8888 buffers or planar frames.
  It needs the new `pillow` extra.
- Added the `camera_test` and `video_views_test` sample cores.
- Added Python 3.15 and its free-threaded build to the CI pipeline.
  _All future pull requests must pass type-checking and tests on 3.15._
- Added Windows ARM64 wheels.
  ([#26](https://github.com/JesseTG/libretro.py/issues/26), [#27](https://github.com/JesseTG/libretro.py/issues/27))
  Thanks to [@henryiii](https://github.com/henryiii) for reporting these!

### Changed

- `EnvironmentCall.SET_SERIALIZATION_QUIRKS` is now 44, as in `libretro.h`.
  The legacy ID 87 is `SET_SERIALIZATION_QUIRKS_2`.
- `InputDeviceFlag.ALL` now includes `InputDeviceFlag.TOUCHPAD`.
  `PortState[InputDevice.TOUCHPAD]` is `None`,
  so `IterableInputDriver` reads 0 for touchpads.
- `HdrExpandGamut` and `HdrOutputMode` now type
  `retro_hdr_metadata.expand_gamut` and `retro_hdr_metadata.output_mode`.
- `retro_vfs_interface` and `retro_camera_callback` have new trailing fields,
  so their sizes changed.
- Moved `CameraDriver.frame_raw_framebuffer` to `RawFramebufferCameraDriver`
  and `CameraDriver.frame_opengl_texture` to `OpenGlCameraDriver`.
- `CompositeEnvironmentDriver` now gives a camera driver
  only the frame callbacks that the core asked for in `retro_camera_callback.caps`.
- `Session` now polls the camera before each frame while the core has it on,
  and calls the core's `initialized` and `deinitialized` camera callbacks.
  If the core leaves its camera on, `Session` stops it and issues a warning.
- The sample cores now build against libretro-common `0dba360487`.
- `import libretro` no longer imports `moderngl`, PyOpenGL or `moderngl_window`,
  which roughly halves its import time.
  `ModernGlVideoDriver` imports `moderngl` and PyOpenGL on first access,
  and `moderngl_window` only when given a `window`.
  `DEFAULT_DRIVER_MAP` now maps OpenGL contexts to a function
  that imports `ModernGlVideoDriver` and returns a new one.
- `ModernGlVideoDriver.context` no longer has `gc_mode` set to `"auto"`.
  Objects created through it now last until they or the context are released,
  instead of being released from whichever context is current when they're collected.

### Removed

- Removed `EnvironmentCall.SET_SERIALIZATION_QUIRKS_V1`,
  `GET_SCREEN_10BPC_CAPABLE`, `GET_HDR_PAPER_WHITE_NITS`,
  `GET_HDR_EXPAND_GAMUT`, `GET_HDR_OUTPUT_MODE` and `GET_HDR_MAX_NITS`,
  along with `retro_hdr_expand_gamut`, `retro_hdr_output_mode`
  and the environment drivers' handlers for these calls.
  `libretro.h` no longer has them
  (the first is now the same call as `SET_SERIALIZATION_QUIRKS`).

### Fixed

- Fixed `EnvironmentCall.SET_NETPACKET_INTERFACE` being 76 instead of 78.
- Fixed `EnvironmentCall.GET_CAMERA_INTERFACE` raising `TypeError`
  with any camera driver.
- Fixed camera callbacks changing
  when the core reused the memory of the `retro_camera_callback` it registered.
- Fixed `CameraDriver.caps` never being set.
- Fixed `CompositeEnvironmentDriver.video_refresh` raising `TypeError`
  when a core duped a frame by passing `NULL` to `retro_video_refresh_t`.
  `ctypes` reports a NULL `c_void_p`'s `value` as `None` rather than `0`,
  so the frame-dupe branch was unreachable
  and every dupe fell through to the error case.
- Fixed `StandardContentDriver` rejecting content
  whose extension differs in case from the core's `valid_extensions`,
  such as `GAME.SFC` for a core that lists `sfc`.
  RetroArch matches extensions without regard to case,
  and so do `StandardContentDriver`, `ContentInfoOverrides`,
  and `retro_subsystem_info.by_extension` now.
- Fixed `ArrayVideoDriver` taking a third of a second
  to allocate a frame buffer for a 1920 x 1080 XRGB8888 frame.
  It filled the buffer one byte at a time in Python,
  on every call to `reinit` and when a larger frame arrived;
  it now copies from a zero-filled `bytes` object.
- Fixed `ArrayVideoDriver` discarding the first frame
  passed to `refresh` before any call to `reinit`;
  it allocated the frame buffer without copying the frame into it.
- Fixed `copy.deepcopy` raising `TypeError`
  for a `retro_game_info`, `retro_game_info_ext` or `retro_framebuffer`
  whose `data` isn't `NULL`.
- Fixed building libretro.py with MSVC producing no sample cores at all.
  The OpenGL cores need `GL/glext.h`, which the Windows SDK lacks,
  so they failed the CMake build and the wheel fell back to having no cores;
  MSVC builds now skip just the OpenGL cores.
  ([#26](https://github.com/JesseTG/libretro.py/issues/26))
- Fixed `libretro.samples` not finding any sample core on macOS.
  The macOS wheels named them `*_libretro.so`
  instead of the `*_libretro.dylib` that libretro frontends expect.
- Fixed `TypedArray` typing elements as `ctypes` objects
  when they're Python values at runtime;
  `arr[0]` on a `TypedArray[c_uint32]` is now an `int`, not a `c_uint32`.
  This applies to integer, floating-point,
  `c_bool`, `c_char`, `c_char_p` and `c_void_p` arrays.
  `c_char_p` and `c_void_p` elements are `bytes | None` and `int | None`,
  since `NULL` reads as `None`.
  Code that called `.value` on any of these elements
  now fails type-checking, as it always failed at runtime.
- Fixed type errors when slicing or slice-assigning
  a `TypedArray` of pointers and some other types,
  and when assigning plain Python values, as in `arr[0] = 5`.
- Fixed `TypedPointer` item assignment type-checking values that `ctypes` rejects,
  such as `p[0] = 1.5` on an integer pointer.
  It now also accepts `None` for string and pointer elements.
- Fixed `TypedPointer[c_char_p]` typing its elements as `bytes`;
  they're `bytes | None`, since `NULL` reads as `None`.
  A `TypedPointer` to `c_char`, `c_void_p` or any other type
  can now be indexed and assigned to without a type error.
- Fixed `CIntArg`, `CFloatArg` and `CStringArg` type-checking arguments that `ctypes` rejects,
  such as a `float` for an integer parameter,
  a `c_float` for a `c_double` parameter,
  or a `c_char` for a `char *` parameter.
  `CIntArg` and `CFloatArg` now also accept any object with `__index__`, as `ctypes` does.
  `CStringArg` now also accepts a `c_char` array or pointer,
  such as a `create_string_buffer` result.
- Fixed `TypedArray` and `TypedPointer` item assignment,
  and the constructors of `retro_memory_map` and other structs,
  type-checking objects with `_as_parameter_`.
  `ctypes` only reads `_as_parameter_` for function arguments;
  elsewhere it raises `TypeError`, or for `c_bool` stores the object's truthiness.
- Fixed `EnvironmentCall.GET_PERF_INTERFACE` raising `TypeError`
  with any performance driver.
- Fixed a location driver's `initialized` and `deinitialized` callbacks changing
  when the core reused the memory of the `retro_location_callback` it registered.
- Fixed garbage-collecting a `ModernGlVideoDriver`
  deleting OpenGL objects from whichever context was current
  and then leaving no context current,
  which broke or hung any other `ModernGlVideoDriver` in the same process.
- Fixed `ModernGlVideoDriver.__del__` raising `AttributeError`
  for a driver whose `__init__` raised.

## [0.12.0] - 2026-09-22

### Added

- Added `retro_memory_descriptor.view`,
  a `memoryview` over the region that a memory descriptor covers.
- Added `retro_memory_map.find` to resolve an emulated address
  to the descriptor that covers it and the offset within it.

### Changed

- Unmark `ModernGlVideoDriver` as `@final`.
- Unmark `ArrayVideoDriver` as `@final`.

## [0.11.1] - 2026-09-18

### Fixed

- Fixed `PortInput` not accepting `accelerometer` or `gyroscope` readings;
  they were declared as class attributes instead of dataclass fields,
  so `IterableSensorDriver` reported 0 for every accelerometer and gyroscope axis
  given by a `PortInput`.
  As a result, `PortInput`'s first positional argument is now `accelerometer`
  instead of `illuminance`.

## [0.11.0] - 2026-09-07

### Added

- Added a `max_gl_version` parameter to `ModernGlVideoDriver`,
  to allow writing tests for cores that exercise the case
  where the requested OpenGL version is too new.
- Added a `gl_version` parameter to `ModernGlVideoDriver`
  that creates an OpenGL core context of that version
  regardless of what the core asked for,
  the way some frontends do.
- Added `ModernGlVideoDriver.context` to expose the underlying `moderngl.Context`.

### Fixed

- Fixed `MultiVideoDriver` not passing a core's new `retro_hw_render_callback`
  to the underlying driver when the graphics API didn't change.
- Fixed `ModernGlVideoDriver` raising `AttributeError`
  the second time it replaces its OpenGL context.

## [0.10.0] - 2026-09-02

### Added

- Added `RecordingRumbleDriver` that logs every `set_rumble_state` call it receives.
  Use it to assert on how a core drives the motors over time,
  not just on the state it leaves them in.

### Fixed

- Fixed `DictRumbleDriver.set_rumble_state` storing the `RumbleEffect`
  in the `strong` field and the strength in the `weak` field,
  and resetting the motor that wasn't addressed.

## [0.9.1] - 2026-08-30

### Fixed

- Fixed `ModernGlVideoDriver` unnecessarily copying a hardware-rendered frame
  into the "present" framebuffer used to simulate the final screen.
- Fixed `ModernGlVideoDriver` allocating an excessively large presentation framebuffer.
- Fixed `ModernGlVideoDriver` not restoring a core's UBO binding after calling `swap_buffers`,
  which resulted in a Pyglet-private UBO interfering with the core's rendering.

## [0.9.0] - 2026-08-30

### Added

- Added `libretro.api.memory.RETRO_MEMORY_ROM`.
- Added `libretro.api.user.Language.THAI`.
- Added `retro_audio_sample_batch_float_t` and `retro_audio_sample_float_callback`.
- Added `libretro.api.alloc` and `libretro.h`'s new types for allocating executable memory.
- Added new environment calls to `EnvironmentCall`.
- Added new entries to `libretro.api.perf.CpuFeatures`.
- Added docstrings to all `CpuFeatures` members, including the new ones.
- Added HDR-related types and constants to `libretro.api.video.frame`.
- Added extra flags and types to `libretro.api.vfs`.

### Changed

- Add support for resolving the old `SET_HW_RENDER` envcall value.

### Fixed

- Fix `RETRO_ENVIRONMENT_GET_FILE_BROWSER_START_DIRECTORY`
  not being resolved by `DefaultEnvironmentDriver`
  despite it being supported.
- Fix `CompositeEnvironmentDriver._open_mic` not making a copy of the provided mic params,
  resulting in a crash if the params object was short-lived
  (e.g. pointer to the stack).

### Removed

- **BREAKING:** Remove `libretro.api.video.frame.PixelFormat.pillow_mode`.
  PIL doesn't support HDR image modes,
  and this property wouldn't be generally useful.

## [0.8.5] - 2026-08-26

### Added

- Added a new `hw_geometry_test` sample core
  for testing libretro.py's handling of `RETRO_ENVIRONMENT_SET_GEOMETRY`.

### Fixed

- Fix `ModernGlVideoDriver` unconditionally sampling from the full texture allocated for `retro_set_system_av_info`.
  OpenGL-rendered cores that set the base size with `RETRO_ENVIRONMENT_SET_GEOMETRY`
  were rendering their output to a small corner.
- Fix `ModernGlVideoDriver` not rendering portions of a frame
  after a call to `RETRO_ENVIRONMENT_SET_GEOMETRY` that enlarged the visible area.

## [0.8.4] - 2026-08-22

### Fixed

- Stop leaking a `bytes` object (and emitting `RuntimeWarning: memory leak in callback function`)
  every time a core calls the VFS `get_path` or `dirent_get_name` callbacks.
  ([#30](https://github.com/JesseTG/libretro.py/issues/30))
  Thanks to [@yuckyman](https://github.com/yuckyman) for reporting this!

## [0.8.3] - 2026-08-18

### Fixed

- Keep the `retro_vfs_dir_handle` associated with a `StandardDirectoryHandle` alive,
  to prevent hard-to-find undefined behavior when iterating over a directory.

## [0.8.2] - 2026-07-14

### Fixed

- Remove stray references to `SessionBuilder` from the documentation.
- Fix a `TypeError` raised by `IterableInputDriver.state` on Python 3.13,
  where the `DeviceState` `type` alias made the `InputPollResult` union
  unusable with `isinstance`.
  ([#28](https://github.com/JesseTG/libretro.py/issues/28))
  Thanks to [@jonko0493](https://github.com/jonko0493) for reporting this!

## [0.8.1] - 2026-06-22

### Fixed

- Reupload to address an issue with the wrong wheels being uploaded.

## [0.8.0] - 2026-06-22

### Added

- Added a test suite for libretro.py.
  _All future pull requests must pass the test suite, and preferably provide new tests._
- Build sample cores to use for the test suite,
  including both built-in cores and samples from [libretro-samples](https://github.com/libretro/libretro-samples).
- Expose all sample cores through the new `libretro.samples` package.
  They can be imported as `Core` objects
  (but won't be loaded before you do so).
- Implement `Sequence` in `retro_memory_map`, `retro_controller_info`,
  `retro_subsystem_rom_info`, and `retro_subsystem_info`.

### Changed

- Removed `boundary=EJECT` from `Key` and `AvEnableFlags`
  for consistency with other `IntFlag`s.
- Make `CompositeEnvironmentDriver` non-generic.
- Give `ConstantPowerDriver.__init__` a default argument
  representing a plugged-in host.
- Refactor `Session.__init__` to accept arguments
  matching the `with_` methods of `SessionBuilder`.

### Fixed

- Fixed an error that would be raised when printing a null `c_void_ptr`.
- Fixed all `Structure` subclasses with pointers
  not converting between null pointers and `None`.

### Removed

- **BREAKING:** Remove `SessionBuilder` and `libretro.session`.
  Use `Session.__init__` instead, as type checkers can preserve the driver type
  instead of having to rely on the generic driver `Protocol`s.

## [0.7.2] - 2026-05-20

### Added

- Added docstrings for most public symbols.
- Add documentation for the utility modules in `libretro.py`.
- Add a glossary page for common terms.
- Add a table of supported environment calls.

### Changed

- Removed `bandit`, `black`, and `isort` in favor of `ruff`.
- Simplify `justfile` recipes to `ruff`'s consolidated features.
- **BREAKING:** Moved scripts in `libretro.py.test` to `libretro.py`.
- **BREAKING:** Changed `Screenshot` and `SubsystemContent` to a `dataclass`.

### Fixed

- `retro_framebuffer.__deepcopy__` now copies the entire frame buffer.
- Fix `retro_microphone_interface.__init__` raising an error.

### Removed

- **BREAKING:** Remove `SocketNetpacketDriver`.
  The interface isn't finalized,
  and the driver wasn't even implemented.
  It will be readded later.
- Remove two placeholder guides. Their only content was "TODO".

## [0.7.1] - 2026-04-12

### Changed

- **BREAKING:** `SessionBuilder.with_mic` no longer accepts
  a generator function that yields microphone samples.
  Since the method accepts a `Callable` that returns a `MicrophoneDriver`,
  this complicated handling arguments.
  Use `with_mic(GeneratorMicrophoneDriver(your_function))` instead.

### Fixed

- Change `libretro.api._utils.memoryview_at`'s type hints to match
  those of Python 3.14's `memoryview_at`,
  and fix behavior to be similarly forgiving with its input.
- Fix exceptions raised in the initializers for
  `retro_hw_render_callback` and `retro_microphone_interface`.
- Fix `GeneratorMicrophone.read` on Python 3.12,
  as `array.clear` wasn't added until Python 3.13.

## [0.7.0] - 2026-04-10

I'm still here! I've had many "I'll-get-around-to-it-someday" tasks
on my to-do list for libretro.py. Well, _someday has come_.
This release primarily addresses stability and API consistency;
the most notable change is full type coverage.

### Added

- Type annotations to all public-facing types and functions in libretro.py.
  Too many to list here, but the library has 100% coverage.
- Type checking with Pyright to the CI pipeline.
  _All future pull requests must pass type-checking._
- Additional symbols to `libretro.api` to match [`libretro.h`][libretro.h]
- The `libretro.ctypes` module for type declarations
  that describe the behavior documented by [`ctypes`][ctypes]
- Added `PathDriver.file_browser_start_dir`,
  and implement it in `ExplicitPathDriver` and `TempDirPathDriver`.
- Added `libretro.typing`, which contains types that enforce `ctypes`'s
  documented rules statically while falling back to it at runtme.
- Added linting pipelines to GitHub Actions for Python 3.12, 3.13, and 3.14.
  _All future pull requests must pass linting checks for these versions._
- Added types for each VFS operation in `libretro.drivers.vfs.history`.
- Fields to `retro_vfs_file_handle` and `retro_vfs_dir_handle`
  that are helpful for `FileSystemDriver` implementations.
- Add `SessionBuilder.with_rumble`.
- Add `AnySession` as a type alias of `Session` with
  just the base driver protocols as its type parameters.

### Fixed

- Fix a compatibility issue with Python 3.14 due to `FieldsFromTypeHints`
  relying on behavior that was changed since Python 3.12.

### Changed

- **BREAKING:** Raise minimum required Python version to 3.12.
- **BREAKING:** Separate `RumbleDriver` from `InputDriver`.
- **BREAKING:** Make `Session` a subclass of `CompositeEnvironmentDriver`.
- **BREAKING:** Move all libretro callback struct creation
  into `CompositeEnvironmentDriver`.
- **BREAKING:** Move compatibility shims into `libretro.compat`.
- **BREAKING:** Move memory-related constants (e.g. `RETRO_MEMORY_SAVE_RAM`)
  into `libretro.api.memory`.
- **BREAKING:** Change the values of some names in `SensorType`.
- **BREAKING:** Rename `MessageInterface` to `MessageDriver`.
- **BREAKING:** Rename `LoggerMessageInterface` to `LoggerMessageDriver`.
- **BREAKING:** Move `ConstantPowerDriver` into `libretro.drivers.power.constant`.
- **BREAKING:** Remove validation logic from `SensorDriver`.
- **BREAKING:** Rename `FileSystemInterface` to `FileSystemDriver`.
- **BREAKING:** Rename `StandardFileSystemInterface` to `DefaultFileSystemDriver`.
- **BREAKING:** Rename `HistoryFileSystemInterface` to `HistoryFileSystemDriver`.
- Refactor `FileSystemInterface` to primarily expose its VFS methods on itself,
  rather than through `FileHandle` or `DirectoryHandle`
  (although they're still available).
- Make `justfile` recipes operate in the current environment
  instead of forcibly creating a virtual environment.
- Add type parameters to `CompositeEnvironmentDriver` for each driver
  so that test script authors don't have to check classes
  before accessing installed drivers.
- Catch exceptions raised in `EnvironmentDriver`'s callbacks
  (including those returned to the core),
  and allow subclasses to handle those exceptions
  once control returns from the core.
- `Session` re-raises exceptions that occur during callbacks
  once control returns from the core.
- Change all uses of `c_void_p` to `c_void_ptr`,
  to avoid implicit conversions to `int`.
- Allow `TempDirPathDriver` to ignore exceptions that are raised
  while deleting the temporary directories.
- Update required `moderngl-window` version for the `opengl` extra to `3.*`.
- Redefine all function pointer types to use `TypedFunctionPointer`,
  and their arguments to use various helper types like `CIntArg`.
- `PointerState.pointers` is now a `tuple` instead of a `Sequence`.
- Allow `CoreInterface` and `Core`'s `set_...` methods to accept
  Python `Callable`s as well as corresponding function pointers.

### Deprecated

- Deprecate `SessionBuilder` in favor of creating `Session` directly.

### Removed

- **BREAKING:** Remove `GeneratorLocationDriver`.
- **BREAKING:** Remove `retro_log_callback.__call__`.
  It served no purpose as a helper method,
  since the callback is meant for cores.
- Removed `flake8` from the repo's linters.
- Removed the `_type_` field from all `IntEnum` subclasses.

## [0.6.0] - 2025-01-27

### Added

- Added `MicrophoneDriver.microphones` to list all allocated `Microphone`s.
- Added `Session.mic`.

### Changed

- **BREAKING:** Rename `GeneratorCameraDriver` to `IterableCameraDriver`.

## [0.5.0] - 2024-11-30

Thanks to @JSensebe for his contributions!

### Changed

- **BREAKING:** Rename `SensorInterface` to `SensorDriver`.
- **BREAKING:** Rename `GeneratorSensorInterface` to `IterableSensorDriver`
  and some accompanying type aliases.
- **BREAKING:** Decouple `SensorDriver` and `InputDriver` so that
  the former is no longer part of the latter.
- Use `InputDriver.max_users` to filter sensor input
  regardless of the underlying sensor driver.

### Added

- Add `SensorDriver.poll`.
- Add `SessionBuilder.with_sensor`.
- Add `Session.set_controller_port_device`.

### Fixed

- Improved documentation for `IterableSensorDriver`.
- Fix a `GET_VARIABLE` dereference error.

## [0.4.0] - 2024-10-23

### Changed

- **BREAKING:** Rename `RumbleInterface` to `RumbleDriver`.
- **BREAKING:** Rename `DefaultRumbleDriver` to `DictRumbleDriver`.
- **BREAKING:** Rename `GeneratorInputDriver` to `IterableInputDriver`.

### Fixed

- Fix the rumble driver raising an exception when setting the rumble state.

## [0.3.1] - 2024-10-17

### Changed

- Updated moderngl to 5.12.

### Fixed

- Prevented unhandled OpenGL errors in cores from
  cascading into the frontend as exceptions
  raised from `moderngl` or PyOpenGL.

## [0.3.0] - 2024-09-25

### Added

- Add `TempDirPathDriver`.
- Added various runnable scripts for test purposes.
- Add a new guide for taking a capture with RenderDoc.
- Add labels to OpenGL objects created by `ModernGlVideoDriver`.
- Add debug groups to important methods within `ModernGlVideoDriver`.

### Changed

- **BREAKING:** Rename `DefaultPathDriver` to `ExplicitPathDriver`.
- Make `TempDirPathDriver` the default path driver used by `SessionBuilder`.

### Fixed

- Improved documentation for parts of `SessionBuilder` and `VideoDriver`
- Removed a `glClear` call in `ModernGlVideoDriver` that was left in by accident.
- Clear the `glGetError` queue at various places in `ModernGlVideoDriver`
  to prevent PyOpenGL from misreporting errors that came from moderngl or the loaded core.

### Removed

- **BREAKING:** Remove `VideoDriverInitArgs`.

## [0.2.0] - 2024-09-12

Thanks to @JSensebe for his contributions!

### Added

- Add `Language.GALICIAN` and `Language.NORWEGIAN`
  to correspond with additions to `libretro.h`.
- Add a live documentation website [here](https://libretropy.readthedocs.io/en/latest).
  ([#11](https://github.com/JesseTG/libretro.py/issues/11))
- Allow `ArrayVideoDriver.screenshot()` to rotate the returned frame
  ([#3](https://github.com/JesseTG/libretro.py/issues/3))
- Add 16-bit pixel format support to `ArrayVideoDriver.screenshot()`.
  ([#5](https://github.com/JesseTG/libretro.py/issues/5))

### Changed

- **BREAKING:** Rename `KeyboardState.return_` to `KeyboardState.return_key`
- **BREAKING:** Rename `KeyboardState.break_` to `KeyboardState.break_key`

### Fixed

- Fix `Core.unserialize` being unable to accept `bytes` objects.
  ([#4](https://github.com/JesseTG/libretro.py/issues/4))
- Fix an exception when a core sets its geometry before its initial AV info is fetched.
  ([#6](https://github.com/JesseTG/libretro.py/issues/6))
- Fix a crash when a core uses `retro_led_interface`.
  ([#7](https://github.com/JesseTG/libretro.py/issues/7))
- Fix an exception when passing a frame pitch inconsistent with the configured video format.
  ([#8](https://github.com/JesseTG/libretro.py/issues/8))

## [0.1.11] - 2024-06-10

### Changed

- Raise a warning when the core's requested maximum framebuffer size
  is larger than what the OpenGL implementation can provide.

## [0.1.10] - 2024-06-07

### Fixed

- Fix `ModernGlVideoDriver.geometry` having an incorrect return type.
- Fix `ModernGlVideoDriver` failing to import in Python 3.11.

## [0.1.9] - 2024-06-07

### Fixed

- Remove some methods or other constructs that were added in Python 3.12,
  to ensure compatibility with Python 3.11.

## [0.1.8] - 2024-06-05

### Fixed

- Fixed an incorrect `import` shim in `_typing.py`,
  resulting in the library failing to import on Python 3.12.

## [0.1.7] - 2024-06-05

### Changed

- **BREAKING**: Raise the minimum required Python version to 3.11.

### Fixed

- Remove syntax that prevented compatibility with Python 3.10 and 3.11.
- Added aliases to `typing` symbols as needed if using a Python version older than 3.12.
- Added `typing_extensions` as a dependency if using a Python version older than 3.12.

## [0.1.6] - 2024-06-03

### Changed

- Don't catch a failure to import `OpenGL` in `moderngl.py`.

## [0.1.5] - 2024-06-03

### Fixed

- Allow `ModernGlVideoDriver`'s import of PyOpenGL
  to fail with an `AttributeError`.

## [0.1.4] - 2024-06-03

### Fixed

- Prevent a failure to import PyOpenGL from stopping `ModernGlVideoDriver`
  from being imported.

## [0.1.3] - 2024-06-02

### Fixed

- Fixed a bug where logging invalid UTF-8 characters in `UnformattedLogDriver` would raise an exception.
- Fixed a bug where fetching an unset option from a `DictOptionDriver` wouldn't register the default value for next time.
- Fixed a bug where `ModernGlVideoDriver` would try to use OpenGL debugging features even if they weren't available.

## [0.1.2] - 2024-05-31

### Fixed

- Fixed the GLSL shaders used by `ModernGlVideoDriver` not being included in distributions.

## [0.1.1] - 2024-05-31

### Changed

- Added `moderngl`'s `headless` extra when installing this package's `opengl` extra.

### Fixed

- Fixed a bug where `ModernGlVideoDriver` couldn't be used
  without the `moderngl_window` package installed.

## [0.1.0] - 2024-05-31

### Added

- Added OpenGL support via `ModernGlVideoDriver`.
- Added support for switching video drivers at runtime
  using `MultiVideoDriver`.
- Added `pre-commit` hooks to enforce code style.

### Changed

- Added API documentation for `VideoDriver`.
- Allow `VideoDriver.can_dupe` to be settable and deletable.
- Don't allow `VideoDriver.get_system_av_info` to return `None`.
- **BREAKING**: Rename `AbstractSoftwareVideoDriver` to `SoftwareVideoDriver`.

### Fixed

- Swap the red and blue channels in `ArrayVideoDriver`.
- Immediately reinitialize the video driver when a core calls
  `RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO`, as the docs specify.

### Removed

- **BREAKING:** Removed `PillowVideoDriver`; use `ArrayVideoDriver` instead.

## [0.0.1] - 2024-04-22

### Changed

- Allow the callbacks in `Core` to accept `Callable`s with equivalent signatures,
  rather than strictly enforcing the use of the `retro_*` `CFUNCTYPE`s.
- Allow `Core.cheat_set` to accept a `str` as the cheat code.
- **BREAKING**: Don't allow the cheat code passed to `Core.cheat_set`
  to be a `memoryview` or `Buffer`,
  as these don't typically represent strings.

## [0.0.0] - 2024-04-11

### Added

- Everything.

[libretro.h]: https://github.com/libretro/RetroArch/blob/master/libretro-common/include/libretro.h
[ctypes]: https://docs.python.org/3/library/ctypes.html
