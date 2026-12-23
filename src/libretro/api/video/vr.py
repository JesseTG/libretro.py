"""
Types for rendering to a head-mounted display.

.. seealso::

    :class:`.VrVideoDriver`
        The protocol for video drivers that support VR.
        None of libretro.py's do yet.
"""

from ctypes import Structure, c_float, c_int, c_uint32
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.ctypes import TypedArray

retro_vr_reference_space = c_int
"""Corresponds to :c:type:`retro_vr_reference_space` in ``libretro.h``."""

RETRO_VR_REFERENCE_SPACE_LOCAL = 0
RETRO_VR_REFERENCE_SPACE_STAGE = 1
RETRO_VR_REFERENCE_SPACE_DUMMY = 0x7FFFFFFF

retro_vr_eye = c_int
"""Corresponds to :c:type:`retro_vr_eye` in ``libretro.h``."""

RETRO_VR_EYE_LEFT = 0
RETRO_VR_EYE_RIGHT = 1
RETRO_VR_EYE_DUMMY = 0x7FFFFFFF

RETRO_VR_FRAME_RECENTERED = 1 << 0
RETRO_VR_FRAME_TARGET_RESIZED = 1 << 1


class VrReferenceSpace(IntEnum):
    """
    The tracking space that a head-tracked map's poses are in.

    Corresponds to :c:type:`retro_vr_reference_space` in ``libretro.h``.
    """

    LOCAL = RETRO_VR_REFERENCE_SPACE_LOCAL
    """Seated: the origin is the head at session start or recenter."""

    STAGE = RETRO_VR_REFERENCE_SPACE_STAGE
    """Standing: the origin is the floor."""


class VrEye(IntEnum):
    """
    An eye, and its index in :attr:`.retro_vr_frame_state.eyes`.

    Corresponds to :c:type:`retro_vr_eye` in ``libretro.h``.
    """

    LEFT = RETRO_VR_EYE_LEFT
    """The left eye."""

    RIGHT = RETRO_VR_EYE_RIGHT
    """The right eye."""


class VrFrameFlags(IntFlag):
    """
    Events of the current frame.

    Corresponds to the ``RETRO_VR_FRAME_*`` constants in ``libretro.h``.
    """

    RECENTERED = RETRO_VR_FRAME_RECENTERED
    """
    The user or the runtime recentered, the runtime moved the stage,
    or a new headset session started (as after a video driver restart).

    :attr:`~.VrReferenceSpace.LOCAL` poses have a new origin;
    :attr:`~.VrReferenceSpace.STAGE` poses keep the room's through a recenter.
    A core that was paused hears of it at its next frame.
    A core that keeps a reference pose takes it again.
    """

    TARGET_RESIZED = RETRO_VR_FRAME_TARGET_RESIZED
    """The eye size changed: send :attr:`.EnvironmentCall.SET_VIDEO_VIEWS` again."""


@dataclass(init=False, slots=True)
class retro_vr_eye_state(Structure):
    """
    One eye's head-tracked pose and field of view for the current frame,
    in the frontend's tracking space (meters, right-handed, Y up).

    Corresponds to :c:type:`retro_vr_eye_state` in ``libretro.h``.

    :attr:`position` and :attr:`orientation` are the eye-to-tracking-space transform,
    not its inverse.

    Each vector unpacks into its components:

    >>> from libretro.api import retro_vr_eye_state
    >>> eye = retro_vr_eye_state(
    ...     position=(-0.03125, 1.5, 0.0),
    ...     orientation=(0.0, 0.0, 0.0, 1.0),
    ...     fov_tan=(1.25, 1.0, 1.125, 1.5),
    ... )
    >>> x, y, z = eye.position
    >>> x, y, z
    (-0.03125, 1.5, 0.0)
    >>> x, y, z, w = eye.orientation
    >>> x, y, z, w
    (0.0, 0.0, 0.0, 1.0)
    >>> left, right, up, down = eye.fov_tan
    >>> left, right, up, down
    (1.25, 1.0, 1.125, 1.5)
    """

    position: TypedArray[c_float]
    """Eye position in tracking space, in meters."""

    orientation: TypedArray[c_float]
    """
    Eye orientation relative to tracking space, as a quaternion in ``(x, y, z, w)`` order.

    GLM's ``quat`` constructor takes ``(w, x, y, z)``.
    """

    fov_tan: TypedArray[c_float]
    """
    Tangents of the angles from the forward axis to the left, right, up, and down frustum edges.

    All four are positive magnitudes, not OpenXR's signed angles,
    and are independent because headset frustums are usually asymmetric.
    For values ``l``, ``r``, ``u``, and ``d``,
    the projection spans ``-l`` to ``r`` and ``-d`` to ``u``.
    """

    _fields_ = (
        ("position", c_float * 3),
        ("orientation", c_float * 4),
        ("fov_tan", c_float * 4),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vr_eye_state(self.position, self.orientation, self.fov_tan)


@dataclass(init=False, slots=True)
class retro_vr_frame_state(Structure):
    """
    Both eyes' state and the events of the current frame.

    Corresponds to :c:type:`retro_vr_frame_state` in ``libretro.h``.

    The frontend samples the eyes once per frame, immediately before :c:func:`retro_run`,
    and returns that sample for the whole of it.
    The field of view is the one the frontend submits for that frame.

    .. seealso:: :attr:`.EnvironmentCall.GET_VR_FRAME_STATE`
    """

    eyes: TypedArray[retro_vr_eye_state]
    """The eyes, indexed by :class:`VrEye`."""

    flags: VrFrameFlags
    """What happened since the previous frame."""

    _fields_ = (
        ("eyes", retro_vr_eye_state * 2),
        ("flags", c_uint32),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct, including both eyes.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vr_frame_state(self.eyes, self.flags)


__all__ = [
    "retro_vr_reference_space",
    "VrReferenceSpace",
    "retro_vr_eye",
    "VrEye",
    "VrFrameFlags",
    "retro_vr_eye_state",
    "retro_vr_frame_state",
]
