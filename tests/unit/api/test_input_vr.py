"""Unit tests for :mod:`libretro.api.input.vr`."""

from __future__ import annotations

import copy
import gc
from ctypes import c_float, sizeof

import pytest

from libretro.api.input import (
    RETRO_VR_HAND_COUNT,
    RETRO_VR_HAND_JOINT_COUNT,
    VrHand,
    VrHandFlags,
    VrHandJoint,
    VrHeadPoseFlags,
    VrPoseFlags,
    retro_vr_controller_poses,
    retro_vr_hand_joint_state,
    retro_vr_hand_state,
    retro_vr_head_pose,
    retro_vr_pose,
)

PROFILE = b"/interaction_profiles/oculus/touch_controller"


def test_counts_match_the_enums() -> None:
    assert RETRO_VR_HAND_COUNT == 2
    assert RETRO_VR_HAND_JOINT_COUNT == 26
    assert len(VrHand) == RETRO_VR_HAND_COUNT
    assert len(VrHandJoint) == RETRO_VR_HAND_JOINT_COUNT


def test_vr_hand_values() -> None:
    assert VrHand.LEFT.value == 0
    assert VrHand.RIGHT.value == 1


@pytest.mark.parametrize(
    ("joint", "value"),
    [
        (VrHandJoint.PALM, 0),
        (VrHandJoint.WRIST, 1),
        (VrHandJoint.THUMB_METACARPAL, 2),
        (VrHandJoint.THUMB_TIP, 5),
        (VrHandJoint.INDEX_METACARPAL, 6),
        (VrHandJoint.INDEX_TIP, 10),
        (VrHandJoint.MIDDLE_TIP, 15),
        (VrHandJoint.RING_TIP, 20),
        (VrHandJoint.LITTLE_METACARPAL, 21),
        (VrHandJoint.LITTLE_TIP, 25),
    ],
)
def test_vr_hand_joint_values(joint: VrHandJoint, value: int) -> None:
    assert joint.value == value


def test_vr_hand_joint_values_are_contiguous() -> None:
    assert [joint.value for joint in VrHandJoint] == list(range(RETRO_VR_HAND_JOINT_COUNT))


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        (VrPoseFlags.ORIENTATION_VALID, 1),
        (VrPoseFlags.POSITION_VALID, 2),
        (VrPoseFlags.ORIENTATION_TRACKED, 4),
        (VrPoseFlags.POSITION_TRACKED, 8),
        (VrPoseFlags.LINEAR_VELOCITY_VALID, 16),
        (VrPoseFlags.ANGULAR_VELOCITY_VALID, 32),
        (VrHandFlags.ACTIVE, 1),
        (VrHandFlags.JOINTS, 2),
        (VrHandFlags.JOINTS_OPTICAL, 4),
        (VrHandFlags.JOINTS_CONTROLLER, 8),
        (VrHeadPoseFlags.POSITION_VALID, 1),
        (VrHeadPoseFlags.ORIENTATION_VALID, 2),
        (VrHeadPoseFlags.VELOCITY_VALID, 4),
    ],
)
def test_flag_values(flag: VrPoseFlags | VrHandFlags | VrHeadPoseFlags, value: int) -> None:
    assert flag.value == value


def test_struct_sizes() -> None:
    assert sizeof(retro_vr_pose) == 56
    assert sizeof(retro_vr_hand_joint_state) == 60
    assert sizeof(retro_vr_head_pose) == 56


def test_retro_vr_pose_defaults() -> None:
    pose = retro_vr_pose()
    assert list(pose.position) == [0, 0, 0]
    assert list(pose.orientation) == [0, 0, 0, 0]
    assert list(pose.linear_velocity) == [0, 0, 0]
    assert list(pose.angular_velocity) == [0, 0, 0]
    assert pose.flags == 0


def test_retro_vr_pose_deepcopy_is_independent() -> None:
    pose = retro_vr_pose(
        position=(1.0, 2.0, 3.0),
        orientation=(0.0, 0.0, 0.0, 1.0),
        flags=VrPoseFlags.POSITION_VALID | VrPoseFlags.ORIENTATION_VALID,
    )
    dup = copy.deepcopy(pose)
    dup.position[2] = c_float(7.0)

    assert list(pose.position) == [1.0, 2.0, 3.0]
    assert list(dup.position) == [1.0, 2.0, 7.0]
    assert list(dup.orientation) == [0.0, 0.0, 0.0, 1.0]
    assert dup.flags == 3


def test_retro_vr_hand_joint_state_deepcopy_is_independent() -> None:
    joint = retro_vr_hand_joint_state(pose=retro_vr_pose(position=(1.0, 0.0, 0.0)), radius=0.5)
    dup = copy.deepcopy(joint)
    dup.pose.position[0] = c_float(4.0)

    assert joint.pose.position[0] == 1.0
    assert dup.pose.position[0] == 4.0
    assert dup.radius == 0.5


def test_retro_vr_hand_state_defaults() -> None:
    hand = retro_vr_hand_state()
    assert hand.interaction_profile is None
    assert hand.flags == 0
    assert len(hand.joints) == RETRO_VR_HAND_JOINT_COUNT
    assert hand.grip.flags == 0


def test_retro_vr_hand_state_kwarg_init() -> None:
    hand = retro_vr_hand_state(
        interaction_profile=PROFILE,
        flags=VrHandFlags.ACTIVE | VrHandFlags.JOINTS,
        aim=retro_vr_pose(position=(0.0, 1.0, 0.0)),
    )
    assert hand.interaction_profile == PROFILE
    assert hand.flags == 3
    assert hand.aim.position[1] == 1.0


def test_retro_vr_hand_state_deepcopy_is_independent() -> None:
    hand = retro_vr_hand_state(interaction_profile=PROFILE, flags=VrHandFlags.ACTIVE)
    hand.joints[VrHandJoint.INDEX_TIP].radius = 0.25
    dup = copy.deepcopy(hand)
    dup.joints[VrHandJoint.INDEX_TIP].radius = 0.75

    assert dup.interaction_profile == PROFILE
    assert dup.flags == VrHandFlags.ACTIVE
    assert hand.joints[VrHandJoint.INDEX_TIP].radius == 0.25
    assert dup.joints[VrHandJoint.INDEX_TIP].radius == 0.75


def test_retro_vr_hand_state_copy_keeps_its_interaction_profile_alive() -> None:
    dup = copy.deepcopy(retro_vr_hand_state(interaction_profile=bytes(bytearray(PROFILE))))
    gc.collect()
    assert dup.interaction_profile == PROFILE


def test_retro_vr_controller_poses_defaults() -> None:
    poses = retro_vr_controller_poses()
    assert len(poses.hands) == RETRO_VR_HAND_COUNT
    assert poses.hands[VrHand.LEFT].interaction_profile is None
    assert poses.hands[VrHand.RIGHT].flags == 0


def test_retro_vr_controller_poses_kwarg_init() -> None:
    poses = retro_vr_controller_poses(
        hands=(
            retro_vr_hand_state(interaction_profile=PROFILE, flags=VrHandFlags.ACTIVE),
            retro_vr_hand_state(),
        )
    )
    assert poses.hands[VrHand.LEFT].interaction_profile == PROFILE
    assert poses.hands[VrHand.LEFT].flags == VrHandFlags.ACTIVE
    assert poses.hands[VrHand.RIGHT].interaction_profile is None


def test_retro_vr_controller_poses_deepcopy_is_independent() -> None:
    poses = retro_vr_controller_poses(
        hands=(retro_vr_hand_state(interaction_profile=PROFILE), retro_vr_hand_state())
    )
    dup = copy.deepcopy(poses)
    dup.hands[VrHand.RIGHT].flags = VrHandFlags.ACTIVE

    assert poses.hands[VrHand.RIGHT].flags == 0
    assert dup.hands[VrHand.RIGHT].flags == VrHandFlags.ACTIVE
    assert dup.hands[VrHand.LEFT].interaction_profile == PROFILE


def test_retro_vr_controller_poses_copy_keeps_the_interaction_profiles_alive() -> None:
    poses = retro_vr_controller_poses(
        hands=(
            retro_vr_hand_state(interaction_profile=bytes(bytearray(PROFILE))),
            retro_vr_hand_state(interaction_profile=bytes(bytearray(PROFILE))),
        )
    )
    dup = copy.deepcopy(poses)
    del poses
    gc.collect()
    assert dup.hands[VrHand.LEFT].interaction_profile == PROFILE
    assert dup.hands[VrHand.RIGHT].interaction_profile == PROFILE


def test_retro_vr_head_pose_defaults() -> None:
    pose = retro_vr_head_pose()
    assert list(pose.position) == [0, 0, 0]
    assert list(pose.orientation) == [0, 0, 0, 0]
    assert pose.flags == 0


def test_retro_vr_head_pose_deepcopy() -> None:
    pose = retro_vr_head_pose(
        position=(0.0, 1.5, 0.0),
        orientation=(0.0, 0.0, 0.0, 1.0),
        linear_velocity=(0.0, 0.0, 1.0),
        angular_velocity=(0.0, 1.0, 0.0),
        flags=VrHeadPoseFlags.POSITION_VALID | VrHeadPoseFlags.ORIENTATION_VALID,
    )
    dup = copy.deepcopy(pose)

    assert dup is not pose
    assert list(dup.position) == [0.0, 1.5, 0.0]
    assert list(dup.orientation) == [0.0, 0.0, 0.0, 1.0]
    assert list(dup.linear_velocity) == [0.0, 0.0, 1.0]
    assert list(dup.angular_velocity) == [0.0, 1.0, 0.0]
    assert dup.flags == 3
