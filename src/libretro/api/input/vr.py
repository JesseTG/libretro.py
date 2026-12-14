"""
Types for tracking a headset and the user's hands.

.. seealso::

    :mod:`libretro.drivers.input`
        libretro.py's input drivers, none of which support VR yet.
"""

from copy import deepcopy
from ctypes import Structure, c_char_p, c_float, c_int, c_uint32
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.api._utils import MemoDict
from libretro.ctypes import TypedArray

retro_vr_hand = c_int
"""Corresponds to :c:type:`retro_vr_hand` in ``libretro.h``."""

RETRO_VR_HAND_LEFT = 0
RETRO_VR_HAND_RIGHT = 1
RETRO_VR_HAND_COUNT = 2
"""The number of hands in :attr:`retro_vr_controller_poses.hands`."""
RETRO_VR_HAND_DUMMY = 0x7FFFFFFF

retro_vr_hand_joint = c_int
"""Corresponds to :c:type:`retro_vr_hand_joint` in ``libretro.h``."""

RETRO_VR_HAND_JOINT_PALM = 0
RETRO_VR_HAND_JOINT_WRIST = 1
RETRO_VR_HAND_JOINT_THUMB_METACARPAL = 2
RETRO_VR_HAND_JOINT_THUMB_PROXIMAL = 3
RETRO_VR_HAND_JOINT_THUMB_DISTAL = 4
RETRO_VR_HAND_JOINT_THUMB_TIP = 5
RETRO_VR_HAND_JOINT_INDEX_METACARPAL = 6
RETRO_VR_HAND_JOINT_INDEX_PROXIMAL = 7
RETRO_VR_HAND_JOINT_INDEX_INTERMEDIATE = 8
RETRO_VR_HAND_JOINT_INDEX_DISTAL = 9
RETRO_VR_HAND_JOINT_INDEX_TIP = 10
RETRO_VR_HAND_JOINT_MIDDLE_METACARPAL = 11
RETRO_VR_HAND_JOINT_MIDDLE_PROXIMAL = 12
RETRO_VR_HAND_JOINT_MIDDLE_INTERMEDIATE = 13
RETRO_VR_HAND_JOINT_MIDDLE_DISTAL = 14
RETRO_VR_HAND_JOINT_MIDDLE_TIP = 15
RETRO_VR_HAND_JOINT_RING_METACARPAL = 16
RETRO_VR_HAND_JOINT_RING_PROXIMAL = 17
RETRO_VR_HAND_JOINT_RING_INTERMEDIATE = 18
RETRO_VR_HAND_JOINT_RING_DISTAL = 19
RETRO_VR_HAND_JOINT_RING_TIP = 20
RETRO_VR_HAND_JOINT_LITTLE_METACARPAL = 21
RETRO_VR_HAND_JOINT_LITTLE_PROXIMAL = 22
RETRO_VR_HAND_JOINT_LITTLE_INTERMEDIATE = 23
RETRO_VR_HAND_JOINT_LITTLE_DISTAL = 24
RETRO_VR_HAND_JOINT_LITTLE_TIP = 25
RETRO_VR_HAND_JOINT_COUNT = 26
"""The number of joints in :attr:`retro_vr_hand_state.joints`."""
RETRO_VR_HAND_JOINT_DUMMY = 0x7FFFFFFF

RETRO_VR_POSE_ORIENTATION_VALID = 1 << 0
RETRO_VR_POSE_POSITION_VALID = 1 << 1
RETRO_VR_POSE_ORIENTATION_TRACKED = 1 << 2
RETRO_VR_POSE_POSITION_TRACKED = 1 << 3
RETRO_VR_POSE_LINEAR_VELOCITY_VALID = 1 << 4
RETRO_VR_POSE_ANGULAR_VELOCITY_VALID = 1 << 5

RETRO_VR_HAND_ACTIVE = 1 << 0
RETRO_VR_HAND_JOINTS = 1 << 1
RETRO_VR_HAND_JOINTS_OPTICAL = 1 << 2
RETRO_VR_HAND_JOINTS_CONTROLLER = 1 << 3

RETRO_VR_HEAD_POSE_POSITION_VALID = 1 << 0
RETRO_VR_HEAD_POSE_ORIENTATION_VALID = 1 << 1
RETRO_VR_HEAD_POSE_VELOCITY_VALID = 1 << 2


class VrHand(IntEnum):
    """
    A hand, and its index in :attr:`.retro_vr_controller_poses.hands`.

    Corresponds to :c:type:`retro_vr_hand` in ``libretro.h``.
    """

    LEFT = RETRO_VR_HAND_LEFT
    """The left hand."""

    RIGHT = RETRO_VR_HAND_RIGHT
    """The right hand."""


class VrHandJoint(IntEnum):
    """
    A joint of a hand, and its index in :attr:`.retro_vr_hand_state.joints`.

    Corresponds to :c:type:`retro_vr_hand_joint` in ``libretro.h``.

    The joints are OpenXR's default hand joint set (``XrHandJointEXT``), in its order.
    Each joint's -Z axis points along its bone toward the fingertip,
    and +Y out of the back of the hand.
    """

    PALM = RETRO_VR_HAND_JOINT_PALM
    """The center of the middle finger's metacarpal bone."""

    WRIST = RETRO_VR_HAND_JOINT_WRIST
    """The wrist."""

    THUMB_METACARPAL = RETRO_VR_HAND_JOINT_THUMB_METACARPAL
    """The base of the thumb's metacarpal bone."""

    THUMB_PROXIMAL = RETRO_VR_HAND_JOINT_THUMB_PROXIMAL
    """The base of the thumb's proximal bone."""

    THUMB_DISTAL = RETRO_VR_HAND_JOINT_THUMB_DISTAL
    """The base of the thumb's distal bone."""

    THUMB_TIP = RETRO_VR_HAND_JOINT_THUMB_TIP
    """The tip of the thumb."""

    INDEX_METACARPAL = RETRO_VR_HAND_JOINT_INDEX_METACARPAL
    """The base of the index finger's metacarpal bone."""

    INDEX_PROXIMAL = RETRO_VR_HAND_JOINT_INDEX_PROXIMAL
    """The base of the index finger's proximal bone."""

    INDEX_INTERMEDIATE = RETRO_VR_HAND_JOINT_INDEX_INTERMEDIATE
    """The base of the index finger's intermediate bone."""

    INDEX_DISTAL = RETRO_VR_HAND_JOINT_INDEX_DISTAL
    """The base of the index finger's distal bone."""

    INDEX_TIP = RETRO_VR_HAND_JOINT_INDEX_TIP
    """The tip of the index finger."""

    MIDDLE_METACARPAL = RETRO_VR_HAND_JOINT_MIDDLE_METACARPAL
    """The base of the middle finger's metacarpal bone."""

    MIDDLE_PROXIMAL = RETRO_VR_HAND_JOINT_MIDDLE_PROXIMAL
    """The base of the middle finger's proximal bone."""

    MIDDLE_INTERMEDIATE = RETRO_VR_HAND_JOINT_MIDDLE_INTERMEDIATE
    """The base of the middle finger's intermediate bone."""

    MIDDLE_DISTAL = RETRO_VR_HAND_JOINT_MIDDLE_DISTAL
    """The base of the middle finger's distal bone."""

    MIDDLE_TIP = RETRO_VR_HAND_JOINT_MIDDLE_TIP
    """The tip of the middle finger."""

    RING_METACARPAL = RETRO_VR_HAND_JOINT_RING_METACARPAL
    """The base of the ring finger's metacarpal bone."""

    RING_PROXIMAL = RETRO_VR_HAND_JOINT_RING_PROXIMAL
    """The base of the ring finger's proximal bone."""

    RING_INTERMEDIATE = RETRO_VR_HAND_JOINT_RING_INTERMEDIATE
    """The base of the ring finger's intermediate bone."""

    RING_DISTAL = RETRO_VR_HAND_JOINT_RING_DISTAL
    """The base of the ring finger's distal bone."""

    RING_TIP = RETRO_VR_HAND_JOINT_RING_TIP
    """The tip of the ring finger."""

    LITTLE_METACARPAL = RETRO_VR_HAND_JOINT_LITTLE_METACARPAL
    """The base of the little finger's metacarpal bone."""

    LITTLE_PROXIMAL = RETRO_VR_HAND_JOINT_LITTLE_PROXIMAL
    """The base of the little finger's proximal bone."""

    LITTLE_INTERMEDIATE = RETRO_VR_HAND_JOINT_LITTLE_INTERMEDIATE
    """The base of the little finger's intermediate bone."""

    LITTLE_DISTAL = RETRO_VR_HAND_JOINT_LITTLE_DISTAL
    """The base of the little finger's distal bone."""

    LITTLE_TIP = RETRO_VR_HAND_JOINT_LITTLE_TIP
    """The tip of the little finger."""


class VrPoseFlags(IntFlag):
    """
    What is known about a :class:`retro_vr_pose`.

    Corresponds to the ``RETRO_VR_POSE_*`` constants in ``libretro.h``,
    which mirror OpenXR's ``XrSpaceLocationFlags`` and ``XrSpaceVelocityFlags``.
    A *valid* value may be used.
    A *tracked* value is measured now rather than estimated,
    as a controller out of the headset's cameras' view keeps an estimated position for a while.
    """

    ORIENTATION_VALID = RETRO_VR_POSE_ORIENTATION_VALID
    """The orientation may be used."""

    POSITION_VALID = RETRO_VR_POSE_POSITION_VALID
    """The position may be used."""

    ORIENTATION_TRACKED = RETRO_VR_POSE_ORIENTATION_TRACKED
    """The orientation is measured now."""

    POSITION_TRACKED = RETRO_VR_POSE_POSITION_TRACKED
    """The position is measured now."""

    LINEAR_VELOCITY_VALID = RETRO_VR_POSE_LINEAR_VELOCITY_VALID
    """The linear velocity may be used."""

    ANGULAR_VELOCITY_VALID = RETRO_VR_POSE_ANGULAR_VELOCITY_VALID
    """The angular velocity may be used."""


class VrHandFlags(IntFlag):
    """
    What is known about a :class:`retro_vr_hand_state`.

    Corresponds to the ``RETRO_VR_HAND_*`` flags in ``libretro.h``.
    """

    ACTIVE = RETRO_VR_HAND_ACTIVE
    """
    Something is in the hand: a controller or a tracked hand.

    Without this flag, the rest of the hand's state is cleared.
    """

    JOINTS = RETRO_VR_HAND_JOINTS
    """The joints are filled: the frontend tracks this hand's joints now."""

    JOINTS_OPTICAL = RETRO_VR_HAND_JOINTS_OPTICAL
    """The headset sees the joints of the bare hand."""

    JOINTS_CONTROLLER = RETRO_VR_HAND_JOINTS_CONTROLLER
    """
    The joints are estimated from a held controller's grip and touch sensors.

    With neither this flag nor :attr:`JOINTS_OPTICAL`, their source is unknown.
    """


class VrHeadPoseFlags(IntFlag):
    """
    Which fields of a :class:`retro_vr_head_pose` hold usable values.

    Corresponds to the ``RETRO_VR_HEAD_POSE_*`` constants in ``libretro.h``.
    """

    POSITION_VALID = RETRO_VR_HEAD_POSE_POSITION_VALID
    """The position is valid."""

    ORIENTATION_VALID = RETRO_VR_HEAD_POSE_ORIENTATION_VALID
    """The orientation is valid."""

    VELOCITY_VALID = RETRO_VR_HEAD_POSE_VELOCITY_VALID
    """The linear and angular velocities are valid."""


@dataclass(init=False, slots=True)
class retro_vr_pose(Structure):
    """
    A pose and its motion in the tracking space (meters, right-handed, Y up).

    Corresponds to :c:type:`retro_vr_pose` in ``libretro.h``.

    :attr:`position` and :attr:`orientation` are the pose-to-tracking-space transform.

    Each vector unpacks into its components:

    >>> from libretro.api import retro_vr_pose
    >>> pose = retro_vr_pose(
    ...     position=(0.25, 1.5, -0.5),
    ...     orientation=(0.0, 0.0, 0.0, 1.0),
    ...     linear_velocity=(0.0, 0.0, -2.0),
    ...     angular_velocity=(0.0, 3.0, 0.0),
    ... )
    >>> x, y, z = pose.position
    >>> x, y, z
    (0.25, 1.5, -0.5)
    >>> x, y, z, w = pose.orientation
    >>> x, y, z, w
    (0.0, 0.0, 0.0, 1.0)
    >>> x, y, z = pose.linear_velocity
    >>> x, y, z
    (0.0, 0.0, -2.0)
    >>> x, y, z = pose.angular_velocity
    >>> x, y, z
    (0.0, 3.0, 0.0)
    """

    position: TypedArray[c_float]
    """Position, in meters."""

    orientation: TypedArray[c_float]
    """Orientation, as a quaternion in ``(x, y, z, w)`` order."""

    linear_velocity: TypedArray[c_float]
    """The origin's velocity in tracking-space coordinates, in meters per second."""

    angular_velocity: TypedArray[c_float]
    """The rotation axis scaled by radians per second, in tracking-space coordinates."""

    flags: VrPoseFlags
    """What is known about the pose; 0 when nothing is."""

    _fields_ = (
        ("position", c_float * 3),
        ("orientation", c_float * 4),
        ("linear_velocity", c_float * 3),
        ("angular_velocity", c_float * 3),
        ("flags", c_uint32),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vr_pose(
            self.position,
            self.orientation,
            self.linear_velocity,
            self.angular_velocity,
            self.flags,
        )


@dataclass(init=False, slots=True)
class retro_vr_hand_joint_state(Structure):
    """
    One joint of a hand.

    Corresponds to :c:type:`retro_vr_hand_joint_state` in ``libretro.h``.
    """

    pose: retro_vr_pose
    """The joint's pose."""

    radius: float
    """Distance from the joint to the skin in meters; 0 when unknown."""

    _fields_ = (
        ("pose", retro_vr_pose),
        ("radius", c_float),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vr_hand_joint_state(self.pose, self.radius)


@dataclass(init=False, slots=True)
class retro_vr_hand_state(Structure):
    """
    One hand's controller poses and joints.

    Corresponds to :c:type:`retro_vr_hand_state` in ``libretro.h``.

    A core reads a pose, a joint, or a field only when its flag says so.
    """

    interaction_profile: bytes | None
    """
    The OpenXR interaction profile path the hand is used through,
    such as ``/interaction_profiles/oculus/touch_controller``,
    or :obj:`None` if none is known.

    The string is the frontend's, valid until the next
    :attr:`.EnvironmentCall.GET_VR_CONTROLLER_POSES` call
    or until :c:func:`retro_run` returns, whichever comes first.
    :func:`copy.deepcopy` copies it.
    """

    flags: VrHandFlags
    """What is known about the hand."""

    grip: retro_vr_pose
    """
    ``/input/grip/pose``: at the palm's center when the hand closes on the controller.

    -Z runs through the tube the closed fingers make, from the little finger toward the thumb;
    +X is normal to the flat palm, away from it on the left hand and into it on the right.
    """

    aim: retro_vr_pose
    """
    ``/input/aim/pose``: the pointing ray, -Z forward from the controller's tip.

    A laser or a shot starts here.
    """

    palm: retro_vr_pose
    """
    The center of the palm's surface, where a hand model goes.

    -Z is the way a straightened index finger points, and +X is as for :attr:`grip`.
    """

    joints: TypedArray[retro_vr_hand_joint_state]
    """
    The joints, indexed by :class:`VrHandJoint`.

    Valid while :attr:`~.VrHandFlags.JOINTS` is set, each by its own pose flags.
    """

    _fields_ = (
        ("interaction_profile", c_char_p),
        ("flags", c_uint32),
        ("grip", retro_vr_pose),
        ("aim", retro_vr_pose),
        ("palm", retro_vr_pose),
        ("joints", retro_vr_hand_joint_state * RETRO_VR_HAND_JOINT_COUNT),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this hand, including its interaction profile.

        >>> import copy
        >>> from libretro.api import retro_vr_hand_state
        >>> hand = retro_vr_hand_state(b"/interaction_profiles/khr/simple_controller")
        >>> copy.deepcopy(hand).interaction_profile
        b'/interaction_profiles/khr/simple_controller'
        """
        return retro_vr_hand_state(
            self.interaction_profile,
            self.flags,
            self.grip,
            self.aim,
            self.palm,
            self.joints,
        )


@dataclass(init=False, slots=True)
class retro_vr_controller_poses(Structure):
    """
    Where the user's hands are, as :attr:`.EnvironmentCall.GET_VR_CONTROLLER_POSES` reports.

    Corresponds to :c:type:`retro_vr_controller_poses` in ``libretro.h``.

    The frontend samples the hands before :c:func:`retro_run`.
    The call succeeds with neither hand :attr:`~.VrHandFlags.ACTIVE`
    when the session sees no hands.
    """

    hands: TypedArray[retro_vr_hand_state]
    """The hands, indexed by :class:`VrHand`."""

    _fields_ = (("hands", retro_vr_hand_state * RETRO_VR_HAND_COUNT),)

    def __deepcopy__(self, memo: MemoDict = None):
        """
        Return a deep copy of both hands.

        Intended for use with :func:`copy.deepcopy`.
        """
        left, right = self.hands
        return retro_vr_controller_poses((deepcopy(left, memo), deepcopy(right, memo)))


@dataclass(init=False, slots=True)
class retro_vr_head_pose(Structure):
    """
    The head's pose and motion in the tracking space (meters, right-handed, Y up).

    Corresponds to :c:type:`retro_vr_head_pose` in ``libretro.h``.

    :attr:`position` and :attr:`orientation` are the head-to-tracking-space transform,
    not its inverse.

    Each vector unpacks into its components:

    >>> from libretro.api import retro_vr_head_pose
    >>> pose = retro_vr_head_pose(
    ...     position=(0.25, 1.5, -0.5),
    ...     orientation=(0.0, 0.0, 0.0, 1.0),
    ...     linear_velocity=(0.0, 0.0, -2.0),
    ...     angular_velocity=(0.0, 3.0, 0.0),
    ... )
    >>> x, y, z = pose.position
    >>> x, y, z
    (0.25, 1.5, -0.5)
    >>> x, y, z, w = pose.orientation
    >>> x, y, z, w
    (0.0, 0.0, 0.0, 1.0)
    >>> x, y, z = pose.linear_velocity
    >>> x, y, z
    (0.0, 0.0, -2.0)
    >>> x, y, z = pose.angular_velocity
    >>> x, y, z
    (0.0, 3.0, 0.0)

    .. seealso:: :attr:`.EnvironmentCall.GET_VR_HEAD_POSE`
    """

    position: TypedArray[c_float]
    """Head position, in meters."""

    orientation: TypedArray[c_float]
    """
    Head orientation as a quaternion in ``(x, y, z, w)`` order,
    rotating vectors from head space into tracking space.
    """

    linear_velocity: TypedArray[c_float]
    """Velocity of the head-space origin in tracking-space coordinates, in meters per second."""

    angular_velocity: TypedArray[c_float]
    """Angular velocity in tracking-space coordinates, in radians per second."""

    flags: VrHeadPoseFlags
    """Which of the fields are valid."""

    _fields_ = (
        ("position", c_float * 3),
        ("orientation", c_float * 4),
        ("linear_velocity", c_float * 3),
        ("angular_velocity", c_float * 3),
        ("flags", c_uint32),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vr_head_pose(
            self.position,
            self.orientation,
            self.linear_velocity,
            self.angular_velocity,
            self.flags,
        )


__all__ = [
    "RETRO_VR_HAND_COUNT",
    "RETRO_VR_HAND_JOINT_COUNT",
    "VrHand",
    "VrHandFlags",
    "VrHandJoint",
    "VrHeadPoseFlags",
    "VrPoseFlags",
    "retro_vr_controller_poses",
    "retro_vr_hand",
    "retro_vr_hand_joint",
    "retro_vr_hand_joint_state",
    "retro_vr_hand_state",
    "retro_vr_head_pose",
    "retro_vr_pose",
]
