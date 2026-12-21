"""Types that define serialization quirks, savestate contexts, and savestate lifetimes."""

from ctypes import Structure, c_int, c_size_t, c_uint
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.api._utils import NullPointerToNoneMixin
from libretro.ctypes import CIntArg, TypedFunctionPointer, c_void_ptr

RETRO_SERIALIZATION_QUIRK_INCOMPLETE = 1 << 0
RETRO_SERIALIZATION_QUIRK_MUST_INITIALIZE = 1 << 1
RETRO_SERIALIZATION_QUIRK_CORE_VARIABLE_SIZE = 1 << 2
RETRO_SERIALIZATION_QUIRK_FRONT_VARIABLE_SIZE = 1 << 3
RETRO_SERIALIZATION_QUIRK_SINGLE_SESSION = 1 << 4
RETRO_SERIALIZATION_QUIRK_ENDIAN_DEPENDENT = 1 << 5
RETRO_SERIALIZATION_QUIRK_PLATFORM_DEPENDENT = 1 << 6

retro_savestate_context = c_int
"""Corresponds to :c:type:`retro_savestate_context` in ``libretro.h``."""

RETRO_SAVESTATE_CONTEXT_NORMAL = 0
RETRO_SAVESTATE_CONTEXT_RUNAHEAD_SAME_INSTANCE = 1
RETRO_SAVESTATE_CONTEXT_RUNAHEAD_SAME_BINARY = 2
RETRO_SAVESTATE_CONTEXT_ROLLBACK_NETPLAY = 3
RETRO_SAVESTATE_CONTEXT_SAME_INSTANCE_MANAGED = 4
RETRO_SAVESTATE_CONTEXT_UNKNOWN = 0x7FFFFFFF

retro_execution_phase = c_int
"""Corresponds to :c:type:`retro_execution_phase` in ``libretro.h``."""

RETRO_EXECUTION_PHASE_RETAINED = 0
RETRO_EXECUTION_PHASE_REPLAY = 1
RETRO_EXECUTION_PHASE_SPECULATIVE = 2
RETRO_EXECUTION_PHASE_UNKNOWN = 0x7FFFFFFF

RETRO_SAVESTATE_LIFETIME_VERSION = 1
"""
The newest version of :class:`retro_savestate_lifetime`.

A frontend accepts every version from 1 to the newest it knows;
later versions only append members.
"""


class SerializationQuirks(IntFlag):
    """
    Flags describing quirks of a core's serialization (savestate) support.

    Corresponds to the ``RETRO_SERIALIZATION_QUIRK_*`` constants in ``libretro.h``.
    """

    INCOMPLETE = RETRO_SERIALIZATION_QUIRK_INCOMPLETE
    """
    Set by the :class:`.Core` to indicate that serialized state is incomplete in some way.

    The :class:`.Core` should set this bit if serialization is usable
    for the common case of saving and loading game state,
    but not for frame-sensitive frontend features
    such as netplay or rerecording.
    """

    MUST_INITIALIZE = RETRO_SERIALIZATION_QUIRK_MUST_INITIALIZE
    """
    Set by the :class:`.Core` to indicate that it must perform some initialization
    before :meth:`.Core.serialize` returns non-:obj:`None`.
    """

    CORE_VARIABLE_SIZE = RETRO_SERIALIZATION_QUIRK_CORE_VARIABLE_SIZE
    """
    Set by the :class:`.Core` to indicate that the return value of :meth:`.Core.serialize_size`
    may change within a single session.
    """

    FRONTEND_VARIABLE_SIZE = RETRO_SERIALIZATION_QUIRK_FRONT_VARIABLE_SIZE
    """
    Set by libretro.py to indicate that it supports cores that set :attr:`.CORE_VARIABLE_SIZE`.
    """

    SINGLE_SESSION = RETRO_SERIALIZATION_QUIRK_SINGLE_SESSION
    """
    Set by the :class:`.Core` to indicate that savestates are only valid within a single session.
    """

    ENDIAN_DEPENDENT = RETRO_SERIALIZATION_QUIRK_ENDIAN_DEPENDENT
    """
    Set by the :class:`.Core` to indicate that savestates
    can't be loaded on a platform with a different endianness than the one they were created on.
    """

    PLATFORM_DEPENDENT = RETRO_SERIALIZATION_QUIRK_PLATFORM_DEPENDENT
    """
    Set by the :class:`.Core` to indicate that its savestates
    can't be loaded on a different platform than the one they were created on
    for reasons besides endianness, such as pointer size or structure packing differences.
    """

    ALL = (
        INCOMPLETE
        | MUST_INITIALIZE
        | CORE_VARIABLE_SIZE
        | FRONTEND_VARIABLE_SIZE
        | SINGLE_SESSION
        | ENDIAN_DEPENDENT
        | PLATFORM_DEPENDENT
    )


class SavestateContext(IntEnum):
    """
    Denotes what a savestate returned by a :class:`.Core` will be used for.

    Corresponds to the ``RETRO_SAVESTATE_CONTEXT_*`` constants in ``libretro.h``.
    """

    NORMAL = RETRO_SAVESTATE_CONTEXT_NORMAL
    """
    Standard savestate written to disk.
    """

    RUNAHEAD_SAME_INSTANCE = RETRO_SAVESTATE_CONTEXT_RUNAHEAD_SAME_INSTANCE
    """
    Denotes a savestate that is suitable for same-instance runahead.
    This means that you should only use the savestate within a single session
    and not send it to disk or across the network.
    """

    RUNAHEAD_SAME_BINARY = RETRO_SAVESTATE_CONTEXT_RUNAHEAD_SAME_BINARY
    """
    Denotes a savestate that is suitable for second-instance runahead.
    This means that it shouldn't contain pointers.
    """

    ROLLBACK_NETPLAY = RETRO_SAVESTATE_CONTEXT_ROLLBACK_NETPLAY
    """
    Denotes a savestate that is suitable for rollback netplay.
    Must not contain pointers, and integers must be in big-endian format.
    """

    SAME_INSTANCE_MANAGED = RETRO_SAVESTATE_CONTEXT_SAME_INSTANCE_MANAGED
    """
    Denotes a state that stays in the same core instance and may reference its resources.

    It is never written to disk or sent over a network.
    Returned only during managed size, save, and load calls,
    and only to a core whose :attr:`.EnvironmentCall.SET_SAVESTATE_LIFETIME` was accepted.
    """


class ExecutionPhase(IntEnum):
    """
    What the frontend does with the state that a :c:func:`retro_run` produces.

    Corresponds to :c:type:`retro_execution_phase` in ``libretro.h``.
    Audio and video output are controlled separately,
    by :attr:`.EnvironmentCall.GET_AUDIO_VIDEO_ENABLE`.

    .. seealso:: :attr:`.EnvironmentCall.GET_EXECUTION_PHASE`
    """

    RETAINED = RETRO_EXECUTION_PHASE_RETAINED
    """
    The frame is kept, and this is the first time it is run.

    The frontend may still run it again as a replay (preemptive frames, netplay),
    so this doesn't say that the frame is final.
    A frontend that never runs a frame twice always reports this.
    """

    REPLAY = RETRO_EXECUTION_PHASE_REPLAY
    """
    A frame already run as :attr:`RETAINED`, run again with corrected input.

    Its state is kept in place of the earlier run's,
    so effects already emitted for this frame shouldn't be emitted again.
    """

    SPECULATIVE = RETRO_EXECUTION_PHASE_SPECULATIVE
    """The state this run produces is always discarded."""


retro_savestate_release_t = TypedFunctionPointer[None, [c_void_ptr, CIntArg[c_size_t]]]
"""
Release a managed savestate.

Registered by the :term:`core` and called by the :term:`frontend`,
once for each successful managed save, after its last use.

:param data: The state's bytes, as the core saved them.
:param size: The size the core was asked to save.

Corresponds to :c:type:`retro_savestate_release_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_savestate_lifetime(Structure, NullPointerToNoneMixin):
    """
    Core-registered callbacks for the states saved in
    :attr:`.SavestateContext.SAME_INSTANCE_MANAGED`.

    Corresponds to :c:type:`retro_savestate_lifetime` in ``libretro.h``.

    The core registers from :c:func:`retro_set_environment` or :c:func:`retro_init`,
    and the frontend copies this struct.
    The frontend keeps at most 16 managed states at a time,
    may load each any number of times until its release,
    and releases them all before ``context_destroy``,
    :c:func:`retro_unload_game`, and :c:func:`retro_deinit`.

    .. seealso:: :attr:`.EnvironmentCall.SET_SAVESTATE_LIFETIME`
    """

    version: int
    """The version the core was built against: :data:`RETRO_SAVESTATE_LIFETIME_VERSION`."""

    release: retro_savestate_release_t | None
    """
    Releases one state.

    Loads don't consume a state, and a failed save is never released.
    A state the core can no longer load is still released.
    """

    _fields_ = (
        ("version", c_uint),
        ("release", retro_savestate_release_t),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.
        Intended for use with :func:`copy.deepcopy`.

        >>> import copy
        >>> from libretro.api import retro_savestate_lifetime
        >>> copy.deepcopy(retro_savestate_lifetime(1)).release is None
        True
        """
        return retro_savestate_lifetime(version=self.version, release=self.release)


__all__ = [
    "SerializationQuirks",
    "SavestateContext",
    "retro_savestate_context",
    "ExecutionPhase",
    "retro_execution_phase",
    "RETRO_SAVESTATE_LIFETIME_VERSION",
    "retro_savestate_release_t",
    "retro_savestate_lifetime",
]
