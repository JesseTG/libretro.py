"""
:class:`~typing.Protocol` definition for the :c:type:`retro_environment_t` dispatcher.

.. seealso::

    :mod:`libretro.api.environment`
        The matching :mod:`ctypes` types and callback definitions.
"""

import functools
from abc import abstractmethod
from collections.abc import Callable
from ctypes import c_bool, c_char_p, c_float, c_int16, c_uint, c_uint64
from typing import Protocol, Self, runtime_checkable

from libretro.api import (
    retro_audio_buffer_status_callback,
    retro_audio_callback,
    retro_audio_sample_float_callback,
    retro_av_enable_flags,
    retro_calendar_time_interface,
    retro_camera_callback,
    retro_controller_info,
    retro_core_option_definition,
    retro_core_option_display,
    retro_core_options_intl,
    retro_core_options_update_display_callback,
    retro_core_options_v2,
    retro_core_options_v2_intl,
    retro_device_power,
    retro_disk_control_callback,
    retro_disk_control_ext_callback,
    retro_display_metadata,
    retro_exec_mem_alloc,
    retro_exec_mem_free,
    retro_fastforwarding_override,
    retro_frame_time_callback,
    retro_framebuffer,
    retro_game_geometry,
    retro_game_info_ext,
    retro_get_proc_address_interface,
    retro_hdr_metadata,
    retro_hw_context_type,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_input_descriptor,
    retro_keyboard_callback,
    retro_language,
    retro_led_interface,
    retro_location_callback,
    retro_log_callback,
    retro_memory_map,
    retro_memory_status,
    retro_message,
    retro_message_ext,
    retro_microphone_interface,
    retro_midi_interface,
    retro_netpacket_callback,
    retro_perf_callback,
    retro_pixel_format,
    retro_rumble_interface,
    retro_savestate_context,
    retro_sensor_interface,
    retro_subsystem_info,
    retro_system_av_info,
    retro_system_content_info_override,
    retro_throttle_state,
    retro_variable,
    retro_vfs_authorized_locations,
    retro_vfs_interface_info,
    retro_video_views,
)
from libretro.api.input import Port
from libretro.ctypes import TypedPointer, c_void_ptr


@runtime_checkable
class EnvironmentDriver(Protocol):
    """
    Protocol for the dispatcher that handles libretro environment calls and AV callbacks.

    Acts as the single entry point libretro.py registers with the core
    via :meth:`.Core.set_environment`, :meth:`.Core.set_video_refresh`, etc.

    .. seealso::

        :mod:`libretro.api.environment`
            The matching :mod:`ctypes` types and callback definitions.
    """

    @abstractmethod
    def environment(self, cmd: int, data: c_void_ptr) -> bool:
        """
        Dispatch an environment call from the core.

        Implementations route ``cmd`` to the appropriate ``_<env_call_name>``
        helper (e.g. ``_get_variable`` for ``RETRO_ENVIRONMENT_GET_VARIABLE``)
        and return :obj:`True` if the call was handled successfully.

        :param cmd: The ``RETRO_ENVIRONMENT_*`` command identifier.
        :param data: Pointer to the command-specific data buffer,
            interpreted according to ``cmd``.
        :return: :obj:`True` if the call was handled,
            :obj:`False` if the command is unsupported or failed.

        .. seealso::

            :data:`~libretro.api.environment.retro_environment_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    @abstractmethod
    def video_refresh(self, data: c_void_ptr, width: int, height: int, pitch: int) -> None:
        """
        Receive one frame of video output from the core.

        :param data: Pointer to the frame buffer in the core's current pixel format,
            or :obj:`None` if the core asked the frontend to duplicate the previous frame.
        :param width: Width of the frame in pixels.
        :param height: Height of the frame in pixels.
        :param pitch: Number of bytes per scanline in ``data``.

        .. seealso::

            :data:`~libretro.api.video.frame.retro_video_refresh_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    @abstractmethod
    def audio_sample(self, left: int, right: int) -> None:
        """
        Receive a single stereo audio sample from the core.

        :param left: The left-channel sample as a signed 16-bit integer.
        :param right: The right-channel sample as a signed 16-bit integer.

        .. seealso::

            :data:`~libretro.api.audio.retro_audio_sample_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    @abstractmethod
    def audio_sample_batch(self, data: TypedPointer[c_int16], frames: int) -> int:
        """
        Receive a batch of interleaved stereo audio frames from the core.

        :param data: Pointer to interleaved signed 16-bit stereo samples.
        :param frames: Number of stereo frames available in ``data``.
        :return: The number of frames consumed.

        .. seealso::

            :data:`~libretro.api.audio.retro_audio_sample_batch_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    @abstractmethod
    def input_poll(self) -> None:
        """
        Poll input devices for new input state.

        Called by the core once per frame before any :meth:`input_state` queries.

        .. seealso::

            :data:`~libretro.api.input.device.retro_input_poll_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    @abstractmethod
    def input_state(self, port: Port, device: int, index: int, id: int) -> int:
        """
        Return the current input state for a given device control.

        :param port: The input port being queried.
        :param device: The ``RETRO_DEVICE_*`` device class.
        :param index: The sub-device index (e.g. analog stick number).
        :param id: The button or axis identifier within the device class.
        :return: The control's current state, encoded per libretro's input conventions.

        .. seealso::

            :data:`~libretro.api.input.device.retro_input_state_t`
                The C function pointer type whose signature this method implements.
        """
        ...

    # ruff: disable[ARG002]
    # Disable unused argument warnings for all of these methods,
    # since subclasses aren't required to implement all of them
    def _set_rotation(self, rotation: TypedPointer[c_uint]) -> bool:
        return False

    def _get_overscan(self, overscan: TypedPointer[c_bool]) -> bool:
        return False

    def _get_can_dupe(self, can_dupe: TypedPointer[c_bool]) -> bool:
        return False

    def _set_message(self, message: TypedPointer[retro_message]) -> bool:
        return False

    def _shutdown(self) -> bool:
        return False

    def _set_performance_level(self, level: TypedPointer[c_uint]) -> bool:
        return False

    def _get_system_directory(self, dir: TypedPointer[c_char_p]) -> bool:
        return False

    def _set_pixel_format(self, fmt: TypedPointer[retro_pixel_format]) -> bool:
        return False

    def _set_input_descriptors(self, descriptors: TypedPointer[retro_input_descriptor]) -> bool:
        return False

    def _set_keyboard_callback(self, callback: TypedPointer[retro_keyboard_callback]) -> bool:
        return False

    def _set_disk_control_interface(
        self, callback: TypedPointer[retro_disk_control_callback]
    ) -> bool:
        return False

    def _set_hw_render(self, callback: TypedPointer[retro_hw_render_callback]) -> bool:
        return False

    def _get_variable(self, variable: TypedPointer[retro_variable]) -> bool:
        return False

    def _set_variables(self, variables: TypedPointer[retro_variable]) -> bool:
        return False

    def _get_variable_update(self, updated: TypedPointer[c_bool]) -> bool:
        return False

    def _set_support_no_game(self, support: TypedPointer[c_bool]) -> bool:
        return False

    def _get_libretro_path(self, path: TypedPointer[c_char_p]) -> bool:
        return False

    def _set_frame_time_callback(self, callback: TypedPointer[retro_frame_time_callback]) -> bool:
        return False

    def _set_audio_callback(self, callback: TypedPointer[retro_audio_callback]) -> bool:
        return False

    def _get_rumble_interface(self, rumble: TypedPointer[retro_rumble_interface]) -> bool:
        return False

    def _get_input_device_capabilities(self, capabilities: TypedPointer[c_uint64]) -> bool:
        return False

    def _get_sensor_interface(self, interface: TypedPointer[retro_sensor_interface]) -> bool:
        return False

    def _get_camera_interface(self, interface: TypedPointer[retro_camera_callback]) -> bool:
        return False

    def _get_log_interface(self, interface: TypedPointer[retro_log_callback]) -> bool:
        return False

    def _get_perf_interface(self, interface: TypedPointer[retro_perf_callback]) -> bool:
        return False

    def _get_location_interface(self, interface: TypedPointer[retro_location_callback]) -> bool:
        return False

    def _get_core_assets_directory(self, dir: TypedPointer[c_char_p]) -> bool:
        return False

    def _get_save_directory(self, dir: TypedPointer[c_char_p]) -> bool:
        return False

    def _set_system_av_info(self, info: TypedPointer[retro_system_av_info]) -> bool:
        return False

    def _set_proc_address_callback(
        self, callback: TypedPointer[retro_get_proc_address_interface]
    ) -> bool:
        return False

    def _set_subsystem_info(self, info: TypedPointer[retro_subsystem_info]) -> bool:
        return False

    def _set_controller_info(self, info: TypedPointer[retro_controller_info]) -> bool:
        return False

    def _set_memory_maps(self, maps: TypedPointer[retro_memory_map]) -> bool:
        return False

    def _set_geometry(self, geometry: TypedPointer[retro_game_geometry]) -> bool:
        return False

    def _get_username(self, username: TypedPointer[c_char_p]) -> bool:
        return False

    def _get_language(self, language: TypedPointer[retro_language]) -> bool:
        return False

    def _get_current_software_framebuffer(
        self, framebuffer: TypedPointer[retro_framebuffer]
    ) -> bool:
        return False

    def _get_hw_render_interface(
        self, interface: TypedPointer[TypedPointer[retro_hw_render_interface]]
    ) -> bool:
        return False

    def _set_support_achievements(self, support: TypedPointer[c_bool]) -> bool:
        return False

    def _set_hw_render_context_negotiation_interface(
        self, interface: TypedPointer[retro_hw_render_context_negotiation_interface]
    ) -> bool:
        return False

    def _set_serialization_quirks(self, quirks: TypedPointer[c_uint64]) -> bool:
        return False

    def _set_hw_shared_context(self) -> bool:
        return False

    def _get_vfs_interface(self, vfs: TypedPointer[retro_vfs_interface_info]) -> bool:
        return False

    def _get_led_interface(self, led: TypedPointer[retro_led_interface]) -> bool:
        return False

    def _get_audio_video_enable(self, enable: TypedPointer[retro_av_enable_flags]) -> bool:
        return False

    def _get_midi_interface(self, midi: TypedPointer[retro_midi_interface]) -> bool:
        return False

    def _get_fastforwarding(self, is_fastforwarding: TypedPointer[c_bool]) -> bool:
        return False

    def _get_target_refresh_rate(self, rate: TypedPointer[c_float]) -> bool:
        return False

    def _get_input_bitmasks(self) -> bool:
        return False

    def _get_core_options_version(self, version: TypedPointer[c_uint]) -> bool:
        return False

    def _set_core_options(self, options: TypedPointer[retro_core_option_definition]) -> bool:
        return False

    def _set_core_options_intl(self, options: TypedPointer[retro_core_options_intl]) -> bool:
        return False

    def _set_core_options_display(self, options: TypedPointer[retro_core_option_display]) -> bool:
        return False

    def _get_preferred_hw_render(self, preferred: TypedPointer[retro_hw_context_type]) -> bool:
        return False

    def _get_disk_control_interface_version(self, version: TypedPointer[c_uint]) -> bool:
        return False

    def _set_disk_control_ext_interface(
        self, interface: TypedPointer[retro_disk_control_ext_callback]
    ) -> bool:
        return False

    def _get_message_interface_version(self, version: TypedPointer[c_uint]) -> bool:
        return False

    def _set_message_ext(self, message_ext: TypedPointer[retro_message_ext]) -> bool:
        return False

    def _get_input_max_users(self, max_users: TypedPointer[c_uint]) -> bool:
        return False

    def _set_audio_buffer_status_callback(
        self, callback: TypedPointer[retro_audio_buffer_status_callback]
    ) -> bool:
        return False

    def _set_minimum_audio_latency(self, latency: TypedPointer[c_uint]) -> bool:
        return False

    def _set_fastforwarding_override(
        self, override: TypedPointer[retro_fastforwarding_override]
    ) -> bool:
        return False

    def _set_content_info_override(
        self, override: TypedPointer[retro_system_content_info_override]
    ) -> bool:
        return False

    def _get_game_info_ext(self, info: TypedPointer[TypedPointer[retro_game_info_ext]]) -> bool:
        return False

    def _set_core_options_v2(self, options: TypedPointer[retro_core_options_v2]) -> bool:
        return False

    def _set_core_options_v2_intl(self, options: TypedPointer[retro_core_options_v2_intl]) -> bool:
        return False

    def _set_core_options_update_display_callback(
        self, callback: TypedPointer[retro_core_options_update_display_callback]
    ) -> bool:
        return False

    def _set_variable(self, variable: TypedPointer[retro_variable]) -> bool:
        return False

    def _get_throttle_state(self, state: TypedPointer[retro_throttle_state]) -> bool:
        return False

    def _get_savestate_context(self, context: TypedPointer[retro_savestate_context]) -> bool:
        return False

    def _get_hw_render_context_negotiation_interface_support(
        self, support: TypedPointer[retro_hw_render_context_negotiation_interface]
    ) -> bool:
        return False

    def _get_jit_capable(self, capable: TypedPointer[c_bool]) -> bool:
        return False

    def _get_microphone_interface(
        self, interface: TypedPointer[retro_microphone_interface]
    ) -> bool:
        return False

    def _get_device_power(self, power: TypedPointer[retro_device_power]) -> bool:
        return False

    def _set_netpacket_interface(self, interface: TypedPointer[retro_netpacket_callback]) -> bool:
        return False

    def _get_playlist_directory(self, dir: TypedPointer[c_char_p]) -> bool:
        return False

    def _get_file_browser_start_directory(self, dir: TypedPointer[c_char_p]) -> bool:
        return False

    def _get_target_sample_rate(self, rate: TypedPointer[c_uint]) -> bool:
        return False

    def _get_netplay_client_index(self, index: TypedPointer[c_uint]) -> bool:
        return False

    def _exec_mem_alloc(self, alloc: TypedPointer[retro_exec_mem_alloc]) -> bool:
        return False

    def _exec_mem_free(self, mem: TypedPointer[retro_exec_mem_free]) -> bool:
        return False

    def _get_audio_sample_batch_float(
        self, callback: TypedPointer[retro_audio_sample_float_callback]
    ) -> bool:
        return False

    def _get_memory_status(self, status: TypedPointer[retro_memory_status]) -> bool:
        return False

    def _get_vfs_authorized_locations(
        self, locations: TypedPointer[retro_vfs_authorized_locations]
    ) -> bool:
        return False

    def _get_hdr_metadata(self, metadata: TypedPointer[retro_hdr_metadata]) -> bool:
        return False

    def _get_display_metadata(self, metadata: TypedPointer[retro_display_metadata]) -> bool:
        return False

    def _set_video_views(self, views: TypedPointer[retro_video_views]) -> bool:
        return False

    def _get_video_views_status(self, status: TypedPointer[c_uint]) -> bool:
        return False

    def _get_calendar_time_interface(
        self, interface: TypedPointer[retro_calendar_time_interface]
    ) -> bool:
        return False

    # ruff: enable[ARG002]

    @staticmethod
    def return_on_raise[T, **P](default: T) -> Callable[[Callable[P, T]], Callable[P, T]]:
        """
        Ctypes doesn't propagate exceptions out of callbacks,
        so this is necessary to detect an error in a driver
        instead of just swallowing it with a warning.
        """

        def decorator(fn: Callable[P, T]) -> Callable[P, T]:
            @functools.wraps(fn)
            def wrapper(self: Self, *args: P.args, **kwargs: P.kwargs) -> T:
                try:
                    return fn(self, *args, **kwargs)  # type: ignore
                    # "fn" is the original method, including the "self" parameter
                except Exception as e:
                    self._handle_callback_exception(e)
                    return default

            return wrapper  # pyright: ignore[reportReturnType]

        return decorator

    def _handle_callback_exception(self, exception: Exception) -> None:
        """
        Handle an exception thrown from a callback.
        By default, this just re-raises the exception, but it can be overridden
        to log the error instead or something like that.
        """
        raise exception


__all__ = [
    "EnvironmentDriver",
]
