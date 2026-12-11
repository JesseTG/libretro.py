# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> [!ATTENTION]
> Until libretro.py reaches version 1.x,
> breaking changes may be introduced
> at any time without warning.

## [Unreleased]

### Added

- Added `VulkanVideoDriver`, a headless Vulkan video driver
  implementing the full `retro_hw_render_interface_vulkan` (version 5)
  and the Vulkan context negotiation interface,
  enabling Vulkan-only cores (e.g. Azahar) to run under libretro.py.
  Requires the new `libretro.py[vulkan]` extra
  and a Vulkan loader (MoltenVK on macOS).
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
  and `RETRO_ENVIRONMENT_GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT`,
  and added a `context_negotiation_interface` property to `VideoDriver`.
- Added `VideoDriver.context_negotiation_version`,
  which lets each driver report the negotiation interface version it supports;
  `VulkanVideoDriver` accepts a `negotiation_version` argument
  so cores can be tested against the version 1 negotiation interface.

### Fixed

- Fixed `CompositeEnvironmentDriver.video_refresh` raising `TypeError`
  when a core duped a frame by passing `NULL` to `retro_video_refresh_t`.
  `ctypes` reports a NULL `c_void_p`'s `value` as `None` rather than `0`,
  so the frame-dupe branch was unreachable
  and every dupe fell through to the error case.
- Fixed `ArrayVideoDriver` taking a third of a second
  to allocate a frame buffer for a 1920 x 1080 XRGB8888 frame.
  It filled the buffer one byte at a time in Python,
  on every call to `reinit` and when a larger frame arrived;
  it now copies from a zero-filled `bytes` object.
- Fixed `ArrayVideoDriver` discarding the first frame
  passed to `refresh` before any call to `reinit`;
  it allocated the frame buffer without copying the frame into it.
- Fixed `RETRO_ENVIRONMENT_GET_HW_RENDER_INTERFACE` writing the interface struct
  by value instead of writing a pointer to it.
- Fixed `RETRO_ENVIRONMENT_GET_PERF_INTERFACE` crashing
  by passing bound methods instead of function-pointer instances
  to the `retro_perf_callback` struct (affected e.g. Beetle PSX HW).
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
- Sample cores now build with the `.dylib` suffix on macOS,
  matching what `libretro.samples` expects to load.
- Added `VideoDriver.destroy_hw_context()`,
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
- `VulkanVideoDriver` now permanently retains retired render-interface structs
  with their callbacks replaced by a native no-op,
  because some cores keep the interface pointer
  in objects destroyed at process exit.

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
