"""Unit tests for :mod:`libretro.api.vfs`."""

from __future__ import annotations

import copy
from ctypes import c_uint8, c_void_p, sizeof

import pytest

from libretro.api import (
    RETRO_VFS_VERITY_MAX,
    RETRO_VFS_WRITE_AT_APPEND,
    VfsCopyFlags,
    VfsCopyStatus,
    VfsFileAccess,
    VfsFileAccessHint,
    VfsIdentityFlags,
    VfsIdentityType,
    VfsPathQueryResult,
    VfsSeekPosition,
    VfsStat,
    VfsVerityEnableResult,
    VfsVolumeFlags,
    VfsVolumeKind,
    VfsVolumeWant,
    retro_vfs_copy_handle,
    retro_vfs_dir_handle,
    retro_vfs_file_handle,
    retro_vfs_file_identity,
    retro_vfs_interface,
    retro_vfs_interface_info,
    retro_vfs_volume,
)

VFS_V5_TO_V7_FUNCTIONS = [
    "set_readonly",
    "get_mtime",
    "set_mtime",
    "copy_begin",
    "copy_step",
    "copy_close",
    "dirent_stat",
    "read_at",
    "write_at",
    "view",
    "map",
    "identity",
    "stat_identity",
    "volume",
    "stat_volume",
    "verity_measure",
    "verity_enable",
]


def test_retro_vfs_file_handle_init() -> None:
    handle = retro_vfs_file_handle(
        id=42, path=b"/tmp/x.bin", mode=VfsFileAccess.READ_WRITE, hints=0
    )
    assert handle.id == 42
    assert handle.path == b"/tmp/x.bin"
    assert handle.mode == VfsFileAccess.READ_WRITE
    assert handle.hints == 0


def test_retro_vfs_dir_handle_kwarg_init() -> None:
    handle = retro_vfs_dir_handle(id=1, dir=b"/tmp", include_hidden=True)
    assert handle.id == 1
    assert handle.dir == b"/tmp"
    assert handle.include_hidden is True


def test_retro_vfs_interface_defaults_all_null() -> None:
    iface = retro_vfs_interface()
    assert not iface.open
    assert not iface.close
    assert not iface.read
    assert not iface.write
    assert not iface.opendir
    assert not iface.closedir


def test_retro_vfs_interface_deepcopy() -> None:
    iface = retro_vfs_interface()
    dup = copy.deepcopy(iface)
    assert dup is not iface
    assert not dup.open


def test_retro_vfs_interface_has_a_slot_for_every_function() -> None:
    # 20 functions through version 4, plus the 17 added by versions 5 to 7
    assert sizeof(retro_vfs_interface) == 37 * sizeof(c_void_p)


@pytest.mark.parametrize("name", VFS_V5_TO_V7_FUNCTIONS)
def test_retro_vfs_interface_new_functions_default_to_null(name: str) -> None:
    assert getattr(retro_vfs_interface(), name) is None


def test_retro_vfs_interface_deepcopy_keeps_the_new_slots() -> None:
    dup = copy.deepcopy(retro_vfs_interface())
    for name in VFS_V5_TO_V7_FUNCTIONS:
        assert getattr(dup, name) is None


def test_retro_vfs_interface_info_defaults() -> None:
    info = retro_vfs_interface_info()
    assert info.required_interface_version == 0
    assert not info.iface


def test_retro_vfs_interface_info_kwarg_init() -> None:
    info = retro_vfs_interface_info(required_interface_version=3)
    assert info.required_interface_version == 3


@pytest.mark.parametrize(
    ("access", "open_flag"),
    [
        (VfsFileAccess.READ, "rb"),
        (VfsFileAccess.WRITE, "wb"),
        (VfsFileAccess.READ_WRITE, "w+b"),
        (VfsFileAccess.READ_WRITE_EXISTING, "r+b"),
    ],
)
def test_vfs_file_access_open_flag(access: VfsFileAccess, open_flag: str) -> None:
    assert access.open_flag == open_flag


def test_vfs_file_access_hint_values() -> None:
    assert VfsFileAccessHint.NONE.value == 0
    assert VfsFileAccessHint.FREQUENT_ACCESS.value == 1


def test_vfs_seek_position_enum_values() -> None:
    assert VfsSeekPosition.START.value == 0
    assert VfsSeekPosition.CURRENT.value == 1
    assert VfsSeekPosition.END.value == 2


def test_vfs_stat_is_readonly() -> None:
    assert VfsStat.IS_READONLY.value == 8
    assert (VfsStat.IS_VALID | VfsStat.IS_READONLY).value == 9


def test_vfs_constants() -> None:
    assert RETRO_VFS_WRITE_AT_APPEND == -1
    assert RETRO_VFS_VERITY_MAX == 64


@pytest.mark.parametrize(
    ("member", "value"),
    [
        (VfsCopyFlags.OVERWRITE, 1),
        (VfsCopyStatus.RUNNING, 0),
        (VfsCopyStatus.DONE, 1),
        (VfsCopyStatus.FAILED, -1),
        (VfsIdentityType.REGULAR, 1),
        (VfsIdentityType.DIRECTORY, 2),
        (VfsIdentityType.OTHER, 3),
        (VfsIdentityFlags.HAS_OWNER, 1),
        (VfsVolumeFlags.READ_ONLY, 1),
        (VfsVolumeFlags.CTIME_KEPT, 2),
        (VfsVolumeFlags.MOUNT, 4),
        (VfsVolumeKind.UNKNOWN, 0),
        (VfsVolumeKind.FIXED, 1),
        (VfsVolumeKind.REMOVABLE, 2),
        (VfsVolumeKind.REMOTE, 3),
        (VfsVolumeKind.RAM, 4),
        (VfsVolumeWant.FLAGS, 1),
        (VfsVolumeWant.MOUNT, 2),
        (VfsVolumeWant.KIND, 4),
    ],
)
def test_vfs_v5_to_v7_enum_values(
    member: VfsCopyFlags
    | VfsCopyStatus
    | VfsIdentityType
    | VfsIdentityFlags
    | VfsVolumeFlags
    | VfsVolumeKind
    | VfsVolumeWant,
    value: int,
) -> None:
    assert member.value == value


@pytest.mark.parametrize(
    ("result", "value"),
    [
        (VfsPathQueryResult.FILLED, 1),
        (VfsPathQueryResult.MISSING, 0),
        (VfsPathQueryResult.UNKNOWN, -1),
        (VfsVerityEnableResult.SEALED, 1),
        (VfsVerityEnableResult.UNSUPPORTED, 0),
        (VfsVerityEnableResult.ERROR, -1),
    ],
)
def test_vfs_result_enum_values(
    result: VfsPathQueryResult | VfsVerityEnableResult, value: int
) -> None:
    assert result.value == value


def test_retro_vfs_copy_handle_init() -> None:
    assert retro_vfs_copy_handle().id == 0
    assert retro_vfs_copy_handle(id=7).id == 7


def test_retro_vfs_file_identity_defaults() -> None:
    identity = retro_vfs_file_identity()
    assert identity.dev == 0
    assert identity.size == 0
    assert identity.mtime == 0
    assert identity.ctime == 0
    assert identity.mtime_nsec == 0
    assert identity.ctime_nsec == 0
    assert bytes(identity.id) == bytes(16)
    assert identity.uid == 0
    assert identity.gid == 0
    assert identity.perm == 0
    assert identity.type == 0
    assert identity.flags == 0


def test_retro_vfs_file_identity_kwarg_init() -> None:
    identity = retro_vfs_file_identity(
        dev=2049,
        size=1 << 40,
        mtime=-1,
        mtime_nsec=999_999_999,
        id=tuple(range(16)),
        uid=1000,
        gid=100,
        perm=0o644,
        type=VfsIdentityType.REGULAR,
        flags=VfsIdentityFlags.HAS_OWNER,
    )
    assert identity.dev == 2049
    assert identity.size == 1 << 40
    assert identity.mtime == -1
    assert identity.mtime_nsec == 999_999_999
    assert bytes(identity.id) == bytes(range(16))
    assert identity.uid == 1000
    assert identity.gid == 100
    assert identity.perm == 0o644
    assert identity.type == VfsIdentityType.REGULAR
    assert identity.flags == VfsIdentityFlags.HAS_OWNER


def test_retro_vfs_file_identity_deepcopy_is_independent() -> None:
    identity = retro_vfs_file_identity(id=tuple(range(16)), size=10)
    dup = copy.deepcopy(identity)
    dup.id[0] = c_uint8(255)

    assert bytes(identity.id) == bytes(range(16))
    assert dup.id[0] == 255
    assert dup.size == 10


def test_retro_vfs_volume_init_and_deepcopy() -> None:
    volume = retro_vfs_volume(
        mount=0x1234,
        kind=VfsVolumeKind.REMOVABLE,
        flags=VfsVolumeFlags.READ_ONLY | VfsVolumeFlags.MOUNT,
    )
    dup = copy.deepcopy(volume)

    assert dup is not volume
    assert dup.mount == 0x1234
    assert dup.kind == VfsVolumeKind.REMOVABLE
    assert dup.flags == 5


def test_struct_sizes() -> None:
    assert sizeof(retro_vfs_file_identity) == 72
    assert sizeof(retro_vfs_volume) == 16
