"""
Audio callback and sample rendering types.

Corresponds to :c:type:`retro_audio_callback` and related types in ``libretro.h``.
These types allow cores to push audio samples to the frontend
or to be notified of audio buffer status changes.

.. seealso::

    :class:`.AudioDriver`
        The protocol that uses these types to implement audio output support in libretro.py.

    :mod:`libretro.drivers.audio`
        libretro.py's included :class:`.AudioDriver` implementations.
"""

from ctypes import Structure, c_float, c_int16, c_size_t, c_uint
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.api._utils import NullPointerToNoneMixin
from libretro.ctypes import CBoolArg, CIntArg, TypedFunctionPointer, TypedPointer

retro_audio_sample_t = TypedFunctionPointer[None, [CIntArg[c_int16], CIntArg[c_int16]]]
"""
Render a single stereo audio frame.

Called by the :term:`core` to push one signed 16-bit sample per channel to the frontend.

:param left: Signed 16-bit sample for the left channel.
:param right: Signed 16-bit sample for the right channel.

Corresponds to :c:type:`retro_audio_sample_t` in ``libretro.h``.

.. seealso::

    :meth:`.Core.set_audio_sample`
        The method that exposes this callback to cores.

    :meth:`.AudioDriver.sample`
        The method that implements this callback in libretro.py.
"""

retro_audio_sample_batch_t = TypedFunctionPointer[
    c_size_t, [TypedPointer[c_int16], CIntArg[c_size_t]]
]
"""
Render multiple stereo audio frames at once.

Called by the :term:`core` to push a buffer of interleaved
signed 16-bit left/right samples (i.e. ``[L, R, L, R, ...]``) to the frontend.

:param data: Pointer to a buffer of interleaved signed 16-bit samples.
:param frames: Number of stereo frames in ``data`` (i.e. half the number of samples).
:return: The number of frames that were processed by the frontend.

Corresponds to :c:type:`retro_audio_sample_batch_t` in ``libretro.h``.

.. seealso::

    :meth:`.Core.set_audio_sample_batch`
        The method that exposes this callback to cores.

    :meth:`.AudioDriver.sample_batch`
        The method that implements this callback in libretro.py.
"""

retro_audio_sample_batch_float_t = TypedFunctionPointer[
    c_size_t, [TypedPointer[c_float], CIntArg[c_size_t]]
]
"""
Render multiple stereo audio frames at once, in floating-point format.

The floating-point counterpart of :data:`retro_audio_sample_batch_t`,
for cores whose audio is already float-native
and would otherwise narrow it to 16 bits
only for the frontend to widen it again.

Registered by the :term:`frontend` and called by the :term:`core`,
but only after :attr:`.EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_FLOAT` reports success.
A core must pick one sample format per loaded game
and must not alternate between this callback and the 16-bit ones.

:param data: Pointer to a buffer of interleaved left/right samples
    (i.e. ``[L, R, L, R, ...]``), each normalized to the range ``[-1.0, 1.0]``.
:param frames: Number of stereo frames in ``data`` (i.e. half the number of samples).
:return: The number of frames that were processed by the frontend.

Corresponds to :c:type:`retro_audio_sample_batch_float_t` in ``libretro.h``.

.. seealso::

    :data:`retro_audio_sample_batch_t`
        The 16-bit callback that cores must fall back to
        when the frontend declines to negotiate float output.
"""

retro_audio_callback_t = TypedFunctionPointer[None, []]
"""
Render audio samples on demand.

Registered by the :term:`core` and called by the :term:`frontend`
when it is ready to receive audio output;
the core should respond by pushing samples through
:c:type:`retro_audio_sample_t` or :c:type:`retro_audio_sample_batch_t`.

.. warning::
    The frontend may invoke this callback from any thread,
    so its implementation must be thread-safe.

Corresponds to :c:type:`retro_audio_callback_t` in ``libretro.h``.

.. seealso::

    :meth:`.AudioDriver.callback`
        The suggested entry point for this registered callback in libretro.py.
"""

retro_audio_set_state_callback_t = TypedFunctionPointer[None, [CBoolArg]]
"""
Notify the core that audio rendering should start or stop.

Registered by the :term:`core` and called by the :term:`frontend`
to indicate whether the audio driver is currently active.

:param enabled: :obj:`True` if the frontend's audio driver is active and ready to receive samples,
    :obj:`False` if it is paused.

Corresponds to :c:type:`retro_audio_set_state_callback_t` in ``libretro.h``.

.. seealso::

    :meth:`.AudioDriver.set_state`
        The suggested entry point for this registered callback in libretro.py.
"""

retro_audio_buffer_status_callback_t = TypedFunctionPointer[
    None, [CBoolArg, CIntArg[c_uint], CBoolArg]
]
"""
Report the frontend's audio buffer occupancy to the core.

Registered by the :term:`core` and called by the :term:`frontend`
right before each frame so the core can react to impending buffer underruns
(for example, by skipping a frame).

:param active: :obj:`True` if the frontend's audio buffer is currently in use,
    :obj:`False` if audio is disabled.
:param occupancy: Audio buffer occupancy as a percentage in the range ``[0, 100]``.
:param underrun_likely: :obj:`True` if the frontend expects an audio buffer
    underrun on the next frame.

Corresponds to :c:type:`retro_audio_buffer_status_callback_t` in ``libretro.h``.

.. seealso::

    :meth:`.AudioDriver.report_buffer_status`
        The suggested entry point for this registered callback in libretro.py.
"""


@dataclass(init=False, slots=True)
class retro_audio_callback(Structure, NullPointerToNoneMixin):
    """
    Core-registered callbacks for asynchronous audio rendering.

    Corresponds to :c:type:`retro_audio_callback` in ``libretro.h``.
    """

    callback: retro_audio_callback_t | None
    """Called by the frontend to request audio samples from the core."""
    set_state: retro_audio_set_state_callback_t | None
    """Called by the frontend to notify the core whether audio output is active."""

    _fields_ = (
        ("callback", retro_audio_callback_t),
        ("set_state", retro_audio_set_state_callback_t),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.
        Intended for use with :func:`copy.deepcopy`.

        >>> from copy import deepcopy
        >>> from ctypes import addressof
        >>> from libretro.api import retro_audio_callback
        >>> cb = retro_audio_callback()
        >>> cb_copy = deepcopy(cb)
        >>> cb is cb_copy
        False
        >>> addressof(cb) == addressof(cb_copy)
        False
        """
        return retro_audio_callback(callback=self.callback, set_state=self.set_state)


@dataclass(init=False, slots=True)
class retro_audio_sample_float_callback(Structure, NullPointerToNoneMixin):
    """
    Frontend-provided callback for pushing audio to the frontend in floating-point format.

    Corresponds to :c:type:`retro_audio_sample_float_callback` in ``libretro.h``.

    Unlike :class:`retro_audio_callback`, which the core fills in and hands to the frontend,
    the frontend populates this struct in response to
    :attr:`.EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_FLOAT`.
    The core should negotiate once during :meth:`.Core.load_game`,
    and the returned pointer stays valid until :meth:`.Core.unload_game`.
    """

    batch: retro_audio_sample_batch_float_t | None
    """Called by the core to push a batch of floating-point audio frames to the frontend."""

    _fields_ = (("batch", retro_audio_sample_batch_float_t),)

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.
        Intended for use with :func:`copy.deepcopy`.

        >>> import copy
        >>> from libretro.api import retro_audio_sample_float_callback
        >>> copy.deepcopy(retro_audio_sample_float_callback()).batch is None
        True
        """
        return retro_audio_sample_float_callback(batch=self.batch)


@dataclass(init=False, slots=True)
class retro_audio_buffer_status_callback(Structure, NullPointerToNoneMixin):
    """
    Core-registered callback for audio buffer status reporting.

    Corresponds to :c:type:`retro_audio_buffer_status_callback` in ``libretro.h``.
    """

    callback: retro_audio_buffer_status_callback_t | None
    """Called to inform the core of the audio buffer's occupancy."""

    _fields_ = (("callback", retro_audio_buffer_status_callback_t),)

    def __call__(self, active: bool, occupancy: int, underrun_likely: bool) -> None:
        """
        Call :attr:`callback` with the given parameters if non-:obj:`None`,
        otherwise does nothing.

        :param active: Whether audio is active.
        :param occupancy: The current audio buffer occupancy.
        :param underrun_likely: Whether an underrun is likely.

        >>> from libretro.api import retro_audio_buffer_status_callback
        >>> cb = retro_audio_buffer_status_callback()
        >>> cb(True, 50, False) # No-op since callback is None
        >>> cb.callback(True, 50, False) # But when calling the function pointer directly...
        Traceback (most recent call last):
        TypeError: 'NoneType' object is not callable
        """
        if self.callback:
            self.callback(active, occupancy, underrun_likely)

    def __deepcopy__(self, _):
        """
        Return a copy of this struct with the same callback.
        Intended for use with :func:`copy.deepcopy`.

        >>> from copy import deepcopy
        >>> from ctypes import addressof
        >>> from libretro.api import retro_audio_buffer_status_callback
        >>> cb = retro_audio_buffer_status_callback()
        >>> cb_copy = deepcopy(cb)
        >>> cb is cb_copy # They're different Python objects
        False
        >>> addressof(cb) == addressof(cb_copy) # And they contain different C buffers
        False
        """
        return retro_audio_buffer_status_callback(callback=self.callback)


RETRO_AUDIO_SPEAKER_FRONT_LEFT = 0x001
RETRO_AUDIO_SPEAKER_FRONT_RIGHT = 0x002
RETRO_AUDIO_SPEAKER_FRONT_CENTER = 0x004
RETRO_AUDIO_SPEAKER_LOW_FREQUENCY = 0x008
RETRO_AUDIO_SPEAKER_BACK_LEFT = 0x010
RETRO_AUDIO_SPEAKER_BACK_RIGHT = 0x020
RETRO_AUDIO_SPEAKER_FRONT_LEFT_OF_CENTER = 0x040
RETRO_AUDIO_SPEAKER_FRONT_RIGHT_OF_CENTER = 0x080
RETRO_AUDIO_SPEAKER_BACK_CENTER = 0x100
RETRO_AUDIO_SPEAKER_SIDE_LEFT = 0x200
RETRO_AUDIO_SPEAKER_SIDE_RIGHT = 0x400

RETRO_AUDIO_LAYOUT_MONO = RETRO_AUDIO_SPEAKER_FRONT_CENTER
RETRO_AUDIO_LAYOUT_STEREO = RETRO_AUDIO_SPEAKER_FRONT_LEFT | RETRO_AUDIO_SPEAKER_FRONT_RIGHT
RETRO_AUDIO_LAYOUT_2_1 = RETRO_AUDIO_LAYOUT_STEREO | RETRO_AUDIO_SPEAKER_LOW_FREQUENCY
RETRO_AUDIO_LAYOUT_QUAD = (
    RETRO_AUDIO_LAYOUT_STEREO | RETRO_AUDIO_SPEAKER_BACK_LEFT | RETRO_AUDIO_SPEAKER_BACK_RIGHT
)
RETRO_AUDIO_LAYOUT_5_1 = (
    RETRO_AUDIO_LAYOUT_QUAD | RETRO_AUDIO_SPEAKER_FRONT_CENTER | RETRO_AUDIO_SPEAKER_LOW_FREQUENCY
)
RETRO_AUDIO_LAYOUT_5_1_SIDE = (
    RETRO_AUDIO_LAYOUT_STEREO
    | RETRO_AUDIO_SPEAKER_FRONT_CENTER
    | RETRO_AUDIO_SPEAKER_LOW_FREQUENCY
    | RETRO_AUDIO_SPEAKER_SIDE_LEFT
    | RETRO_AUDIO_SPEAKER_SIDE_RIGHT
)
RETRO_AUDIO_LAYOUT_7_1 = (
    RETRO_AUDIO_LAYOUT_5_1 | RETRO_AUDIO_SPEAKER_SIDE_LEFT | RETRO_AUDIO_SPEAKER_SIDE_RIGHT
)


class AudioSpeaker(IntFlag):
    """
    Speaker positions.

    A set of these is a channel layout.

    Corresponds to the ``RETRO_AUDIO_SPEAKER_*`` constants in ``libretro.h``,
    which have the values of the ``WAVEFORMATEXTENSIBLE`` channel mask.
    """

    FRONT_LEFT = RETRO_AUDIO_SPEAKER_FRONT_LEFT
    """Front left."""

    FRONT_RIGHT = RETRO_AUDIO_SPEAKER_FRONT_RIGHT
    """Front right."""

    FRONT_CENTER = RETRO_AUDIO_SPEAKER_FRONT_CENTER
    """Front center."""

    LOW_FREQUENCY = RETRO_AUDIO_SPEAKER_LOW_FREQUENCY
    """Low-frequency effects (the subwoofer)."""

    BACK_LEFT = RETRO_AUDIO_SPEAKER_BACK_LEFT
    """Back left."""

    BACK_RIGHT = RETRO_AUDIO_SPEAKER_BACK_RIGHT
    """Back right."""

    FRONT_LEFT_OF_CENTER = RETRO_AUDIO_SPEAKER_FRONT_LEFT_OF_CENTER
    """Between front left and front center."""

    FRONT_RIGHT_OF_CENTER = RETRO_AUDIO_SPEAKER_FRONT_RIGHT_OF_CENTER
    """Between front center and front right."""

    BACK_CENTER = RETRO_AUDIO_SPEAKER_BACK_CENTER
    """Back center."""

    SIDE_LEFT = RETRO_AUDIO_SPEAKER_SIDE_LEFT
    """Side left."""

    SIDE_RIGHT = RETRO_AUDIO_SPEAKER_SIDE_RIGHT
    """Side right."""


class AudioLayout(IntEnum):
    """
    The common channel layouts, as :class:`AudioSpeaker` masks.

    Corresponds to the ``RETRO_AUDIO_LAYOUT_*`` constants in ``libretro.h``.
    Samples are interleaved in ascending order of their speakers' bits.
    """

    MONO = RETRO_AUDIO_LAYOUT_MONO
    """One front center speaker."""

    STEREO = RETRO_AUDIO_LAYOUT_STEREO
    """Front left and right."""

    TWO_POINT_ONE = RETRO_AUDIO_LAYOUT_2_1
    """Stereo plus low-frequency effects."""

    QUAD = RETRO_AUDIO_LAYOUT_QUAD
    """Stereo plus back left and right."""

    FIVE_POINT_ONE = RETRO_AUDIO_LAYOUT_5_1
    """5.1 with back speakers."""

    FIVE_POINT_ONE_SIDE = RETRO_AUDIO_LAYOUT_5_1_SIDE
    """5.1 with side speakers."""

    SEVEN_POINT_ONE = RETRO_AUDIO_LAYOUT_7_1
    """5.1 plus side left and right."""

    @property
    def channels(self) -> int:
        """
        The number of samples in each frame of this layout.

        >>> from libretro.api import AudioLayout
        >>> AudioLayout.FIVE_POINT_ONE.channels
        6
        """
        return self.value.bit_count()

    @property
    def speakers(self) -> AudioSpeaker:
        """
        The speakers of this layout.

        >>> from libretro.api import AudioLayout, AudioSpeaker
        >>> AudioSpeaker.LOW_FREQUENCY in AudioLayout.STEREO.speakers
        False
        """
        return AudioSpeaker(self.value)


retro_audio_sample_batch_multi_int16_t = TypedFunctionPointer[
    c_size_t,
    [TypedPointer[c_int16], CIntArg[c_size_t], CIntArg[c_uint], CIntArg[c_uint]],
]
"""
Render multiple audio frames of a multi-channel layout.

Registered by the :term:`frontend` and called by the :term:`core`,
but only after :attr:`.EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_MULTI` reports success.

:param data: Interleaved signed 16-bit frames,
    one sample per speaker in ascending order of the speakers' bits.
:param frames: Number of frames in ``data``.
:param channels: Samples per frame; the number of bits set in ``layout``.
:param layout: :class:`AudioSpeaker` mask, usually an :class:`AudioLayout`.
:return: The number of frames processed;
    0 for a layout the frontend doesn't take (an unknown bit, or more than 8 channels).

Corresponds to :c:type:`retro_audio_sample_batch_multi_int16_t` in ``libretro.h``.
"""

retro_audio_sample_batch_multi_float_t = TypedFunctionPointer[
    c_size_t,
    [TypedPointer[c_float], CIntArg[c_size_t], CIntArg[c_uint], CIntArg[c_uint]],
]
"""
The floating-point counterpart of :data:`retro_audio_sample_batch_multi_int16_t`.

Registered by the :term:`frontend` and called by the :term:`core`,
but only when :attr:`.EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_FLOAT` also reports success.

:param data: Interleaved frames, each sample in the range ``[-1.0, 1.0]``.
:param frames: Number of frames in ``data``.
:param channels: Samples per frame; the number of bits set in ``layout``.
:param layout: :class:`AudioSpeaker` mask.
:return: The number of frames processed; 0 for a layout the frontend doesn't take.

Corresponds to :c:type:`retro_audio_sample_batch_multi_float_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_audio_sample_multi_callback(Structure, NullPointerToNoneMixin):
    """
    Frontend-provided callbacks for pushing multi-channel audio.

    Corresponds to :c:type:`retro_audio_sample_multi_callback` in ``libretro.h``.

    The core negotiates once, during :meth:`.Core.load_game`,
    and the callbacks stay valid until :meth:`.Core.unload_game`.
    The layout may change from call to call,
    but the core commits to one sample format for the loaded game
    and doesn't mix these callbacks with the stereo ones.

    .. seealso:: :attr:`.EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_MULTI`
    """

    batch_int16: retro_audio_sample_batch_multi_int16_t | None
    """Pushes 16-bit frames."""

    batch_float: retro_audio_sample_batch_multi_float_t | None
    """
    Pushes floating-point frames.

    :obj:`None` unless float output was negotiated too.
    """

    _fields_ = (
        ("batch_int16", retro_audio_sample_batch_multi_int16_t),
        ("batch_float", retro_audio_sample_batch_multi_float_t),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.
        Intended for use with :func:`copy.deepcopy`.

        >>> import copy
        >>> from libretro.api import retro_audio_sample_multi_callback
        >>> copy.deepcopy(retro_audio_sample_multi_callback()).batch_float is None
        True
        """
        return retro_audio_sample_multi_callback(
            batch_int16=self.batch_int16, batch_float=self.batch_float
        )


__all__ = [
    "retro_audio_sample_t",
    "retro_audio_sample_batch_t",
    "retro_audio_sample_batch_float_t",
    "retro_audio_callback_t",
    "retro_audio_set_state_callback_t",
    "retro_audio_buffer_status_callback_t",
    "retro_audio_callback",
    "retro_audio_sample_float_callback",
    "retro_audio_buffer_status_callback",
    "AudioSpeaker",
    "AudioLayout",
    "retro_audio_sample_batch_multi_int16_t",
    "retro_audio_sample_batch_multi_float_t",
    "retro_audio_sample_multi_callback",
]
