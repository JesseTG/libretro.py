"""
Virtual filesystem (VFS) interface types and callbacks.

.. seealso::

    :class:`.FileSystemDriver`
        The :class:`~typing.Protocol` that uses these types to implement VFS support in libretro.py.

    :mod:`libretro.drivers.vfs`
        libretro.py's included :class:`.FileSystemDriver` implementations.
"""

from collections.abc import Iterator, Sequence
from copy import deepcopy
from ctypes import (
    POINTER,
    Array,
    Structure,
    c_bool,
    c_char_p,
    c_int,
    c_int32,
    c_int64,
    c_size_t,
    c_uint,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    pointer,
)
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from os import PathLike
from typing import Literal, SupportsIndex, overload

from libretro.ctypes import (
    CBoolArg,
    CIntArg,
    CStringArg,
    Pointer,
    TypedArray,
    TypedFunctionPointer,
    TypedPointer,
    c_void_ptr,
)

from ._utils import MemoDict, NullPointerToNoneMixin, deepcopy_array

RETRO_VFS_FILE_ACCESS_READ = 1 << 0
RETRO_VFS_FILE_ACCESS_WRITE = 1 << 1
RETRO_VFS_FILE_ACCESS_READ_WRITE = RETRO_VFS_FILE_ACCESS_READ | RETRO_VFS_FILE_ACCESS_WRITE
RETRO_VFS_FILE_ACCESS_UPDATE_EXISTING = 1 << 2

RETRO_VFS_FILE_ACCESS_HINT_NONE = 0
RETRO_VFS_FILE_ACCESS_HINT_FREQUENT_ACCESS = 1 << 0
RETRO_VFS_FILE_ACCESS_HINT_SEQUENTIAL_BULK = 1 << 1

RETRO_VFS_SEEK_POSITION_START = 0
RETRO_VFS_SEEK_POSITION_CURRENT = 1
RETRO_VFS_SEEK_POSITION_END = 2

RETRO_VFS_STAT_IS_VALID = 1 << 0
RETRO_VFS_STAT_IS_DIRECTORY = 1 << 1
RETRO_VFS_STAT_IS_CHARACTER_SPECIAL = 1 << 2
RETRO_VFS_STAT_IS_READONLY = 1 << 3

RETRO_VFS_COPY_OVERWRITE = 1 << 0
RETRO_VFS_COPY_RUNNING = 0
RETRO_VFS_COPY_DONE = 1
RETRO_VFS_COPY_FAILED = -1

RETRO_VFS_WRITE_AT_APPEND = -1
"""The ``offset`` of :data:`retro_vfs_write_at_t` for an append."""

RETRO_VFS_IDENTITY_REGULAR = 1
RETRO_VFS_IDENTITY_DIRECTORY = 2
RETRO_VFS_IDENTITY_OTHER = 3
RETRO_VFS_IDENTITY_HAS_OWNER = 1 << 0

RETRO_VFS_VOLUME_READ_ONLY = 1 << 0
RETRO_VFS_VOLUME_CTIME_KEPT = 1 << 1
RETRO_VFS_VOLUME_MOUNT = 1 << 2
RETRO_VFS_VOLUME_FIXED = 1
RETRO_VFS_VOLUME_REMOVABLE = 2
RETRO_VFS_VOLUME_REMOTE = 3
RETRO_VFS_VOLUME_RAM = 4
RETRO_VFS_VOLUME_WANT_FLAGS = 1 << 0
RETRO_VFS_VOLUME_WANT_MOUNT = 1 << 1
RETRO_VFS_VOLUME_WANT_KIND = 1 << 2

RETRO_VFS_VERITY_MAX = 64
"""The longest fs-verity digest that :data:`retro_vfs_verity_measure_t` gives, in bytes."""


@dataclass(slots=True)
class retro_vfs_file_handle(Structure):
    r"""
    Opaque handle for an open VFS file.

    Corresponds to :c:type:`retro_vfs_file_handle` in ``libretro.h``.

    .. note::

        Unlike most other :mod:`ctypes`-wrapped ``struct``\s in libretro.py,
        the fields in this class are not part of libretro.h.
        They are provided as a convenience for :class:`.FileSystemDriver` implementations.

        :term:`Core <core>`\s should treat instances of this class as opaque handles
        and _not_ access or modify its fields directly.


    .. seealso::
        :meth:`.FileSystemDriver.open`
            The suggested method for creating instances of this class.
    """

    id: int
    """
    Opaque identifier for this file handle.
    The :class:`.FileSystemDriver` that creates this handle can assign any value,
    but it should be unique among opened files.
    """

    path: bytes | None
    """Path that was used to open this file."""

    mode: int
    """
    File access mode flags.

    .. seealso::
        :class:`.VfsFileAccess`
            The flags that can be set in this field.
    """

    hints: int
    """
    File access hint flags.

    .. seealso::
        :class:`.VfsFileAccessHint`
            The flags that can be set in this field.
    """

    _fields_ = (
        ("id", c_uint64),
        ("path", c_char_p),
        ("mode", c_uint),
        ("hints", c_uint),
    )

    def __init__(self, id: int, path: bytes | None, mode: int, hints: int):
        """
        Initialize a new file handle with the given values.

        ..seealso::
            :class:`retro_vfs_open_t`
        """
        self.id = id
        self.path = path
        self.mode = mode
        self.hints = hints


@dataclass(init=False, slots=True)
class retro_vfs_dir_handle(Structure):
    r"""
    Opaque handle for an open VFS directory.

    Corresponds to :c:type:`retro_vfs_dir_handle` in ``libretro.h``.

    .. note::
        Unlike most other :mod:`ctypes`-wrapped ``struct``\s in libretro.py,
        the fields in this class are not part of libretro.h.
        They are provided as a convenience for :class:`.FileSystemDriver` implementations.

        :term:`Core <core>`\s should treat instances of this class as opaque handles
        and _not_ access or modify its fields directly.

    .. seealso::
        :meth:`.FileSystemDriver.opendir`
            The method that creates instances of this class.
    """

    id: int
    """
    Opaque identifier for this directory handle.
    The :class:`.FileSystemDriver` that creates this handle can assign any value,
    but it should be unique among opened directories.
    """

    dir: bytes | None
    """Path to the open directory."""

    include_hidden: bool
    """
    Whether hidden entries are included when enumerating the directory's contents.
    """

    _fields_ = (
        ("id", c_uint64),
        ("dir", c_char_p),
        ("include_hidden", c_bool),
    )


@dataclass(init=False, slots=True)
class retro_vfs_copy_handle(Structure):
    r"""
    Opaque handle to an in-progress file copy.

    Corresponds to :c:type:`retro_vfs_copy_handle` in ``libretro.h``.

    .. note::
        Unlike most other :mod:`ctypes`-wrapped ``struct``\s in libretro.py,
        the fields in this class are not part of libretro.h.
        They are provided as a convenience for :class:`.FileSystemDriver` implementations.

        :term:`Core <core>`\s should treat instances of this class as opaque handles
        and _not_ access or modify its fields directly.
    """

    id: int
    """Opaque identifier for this copy."""

    _fields_ = (("id", c_uint64),)


class VfsIdentityType(IntEnum):
    """
    The kind of file that a :class:`retro_vfs_file_identity` describes.

    Corresponds to the ``RETRO_VFS_IDENTITY_*`` type constants in ``libretro.h``.
    """

    REGULAR = RETRO_VFS_IDENTITY_REGULAR
    """A regular file."""

    DIRECTORY = RETRO_VFS_IDENTITY_DIRECTORY
    """A directory."""

    OTHER = RETRO_VFS_IDENTITY_OTHER
    """A FIFO, device, socket, or another special file."""


class VfsIdentityFlags(IntFlag):
    """
    Which optional fields of a :class:`retro_vfs_file_identity` are filled.

    Corresponds to ``RETRO_VFS_IDENTITY_HAS_OWNER`` in ``libretro.h``.
    """

    HAS_OWNER = RETRO_VFS_IDENTITY_HAS_OWNER
    """
    :attr:`~.retro_vfs_file_identity.uid`, :attr:`~.retro_vfs_file_identity.gid`,
    and :attr:`~.retro_vfs_file_identity.perm` are filled (POSIX).
    """


class VfsVolumeFlags(IntFlag):
    """
    How a volume is mounted.

    Corresponds to the ``RETRO_VFS_VOLUME_*`` flags in ``libretro.h``.
    """

    READ_ONLY = RETRO_VFS_VOLUME_READ_ONLY
    """Mounted read-only."""

    CTIME_KEPT = RETRO_VFS_VOLUME_CTIME_KEPT
    """
    A file system whose kernel alone sets change times and isn't stacked on another,
    so no user can forge a file's ``ctime``.
    """

    MOUNT = RETRO_VFS_VOLUME_MOUNT
    """:attr:`~.retro_vfs_volume.mount` holds the mount's ID."""


class VfsVolumeKind(IntEnum):
    """
    The type of drive that a volume is on.

    Corresponds to the ``RETRO_VFS_VOLUME_*`` kind constants in ``libretro.h``.
    Only Windows reports a drive type; elsewhere the kind is :attr:`UNKNOWN`.
    """

    UNKNOWN = 0
    """
    The kind isn't known.

    ``libretro.h`` doesn't name this value; the name is libretro.py's.
    """

    FIXED = RETRO_VFS_VOLUME_FIXED
    """A fixed drive."""

    REMOVABLE = RETRO_VFS_VOLUME_REMOVABLE
    """A removable or optical drive."""

    REMOTE = RETRO_VFS_VOLUME_REMOTE
    """A remote (network) drive."""

    RAM = RETRO_VFS_VOLUME_RAM
    """A RAM disk."""


class VfsVolumeWant(IntFlag):
    """
    The parts of a :class:`retro_vfs_volume` to ask for.

    Corresponds to the ``RETRO_VFS_VOLUME_WANT_*`` constants in ``libretro.h``.
    Each part costs a query of its own on some platforms.
    """

    FLAGS = RETRO_VFS_VOLUME_WANT_FLAGS
    """:attr:`.VfsVolumeFlags.READ_ONLY` and :attr:`.VfsVolumeFlags.CTIME_KEPT`."""

    MOUNT = RETRO_VFS_VOLUME_WANT_MOUNT
    """The mount's ID."""

    KIND = RETRO_VFS_VOLUME_WANT_KIND
    """The drive type."""


@dataclass(init=False, slots=True)
class retro_vfs_file_identity(Structure):
    """
    Which file an open handle or a path names.

    Corresponds to :c:type:`retro_vfs_file_identity` in ``libretro.h``.

    A core compares :attr:`dev` and :attr:`id`
    to tell whether two handles or paths are one file,
    and :attr:`size`, :attr:`mtime`, and :attr:`ctime`
    to tell whether it changed since.
    """

    dev: int
    """The volume."""

    size: int
    """The file's size, in bytes."""

    mtime: int
    """Time of the last write, in seconds since 1970."""

    ctime: int
    """
    Time of the last status change (``ChangeTime`` on Windows), in seconds since 1970.

    0 where the platform has none.
    """

    mtime_nsec: int
    """The sub-second part of :attr:`mtime`, in nanoseconds."""

    ctime_nsec: int
    """The sub-second part of :attr:`ctime`, in nanoseconds."""

    id: TypedArray[c_uint8]
    """
    The file on the volume: Windows' 128-bit ID,
    else the inode, big-endian, in the last 8 bytes.

    Arrays compare by identity, so compare ``bytes(a.id)`` with ``bytes(b.id)``.
    """

    uid: int
    """The owning user, if :attr:`flags` has :attr:`~.VfsIdentityFlags.HAS_OWNER`."""

    gid: int
    """The owning group, if :attr:`flags` has :attr:`~.VfsIdentityFlags.HAS_OWNER`."""

    perm: int
    """POSIX permission bits (``0o7777``), filled with the owner."""

    type: VfsIdentityType
    """The kind of file."""

    flags: VfsIdentityFlags
    """Which optional fields are filled."""

    _fields_ = (
        ("dev", c_uint64),
        ("size", c_uint64),
        ("mtime", c_int64),
        ("ctime", c_int64),
        ("mtime_nsec", c_uint32),
        ("ctime_nsec", c_uint32),
        ("id", c_uint8 * 16),
        ("uid", c_uint32),
        ("gid", c_uint32),
        ("perm", c_uint16),
        ("type", c_uint8),
        ("flags", c_uint8),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vfs_file_identity(
            self.dev,
            self.size,
            self.mtime,
            self.ctime,
            self.mtime_nsec,
            self.ctime_nsec,
            self.id,
            self.uid,
            self.gid,
            self.perm,
            self.type,
            self.flags,
        )


@dataclass(init=False, slots=True)
class retro_vfs_volume(Structure):
    """
    What a file's volume is: how it is mounted and what kind of drive it is.

    Corresponds to :c:type:`retro_vfs_volume` in ``libretro.h``.
    """

    mount: int
    """The mount's ID, if :attr:`flags` has :attr:`~.VfsVolumeFlags.MOUNT` (Linux)."""

    kind: VfsVolumeKind
    """The drive type."""

    flags: VfsVolumeFlags
    """How the volume is mounted; a flag that isn't set is a no."""

    _fields_ = (
        ("mount", c_uint64),
        ("kind", c_uint8),
        ("flags", c_uint8),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vfs_volume(self.mount, self.kind, self.flags)


class VfsFileAccess(IntFlag):
    """
    File access mode flags for VFS operations.

    Corresponds to the ``RETRO_VFS_FILE_ACCESS_*`` constants in ``libretro.h``.

    >>> from libretro.api import VfsFileAccess
    >>> VfsFileAccess.READ
    <VfsFileAccess.READ: 1>
    """

    READ = RETRO_VFS_FILE_ACCESS_READ
    WRITE = RETRO_VFS_FILE_ACCESS_WRITE
    READ_WRITE = RETRO_VFS_FILE_ACCESS_READ_WRITE
    UPDATE_EXISTING = RETRO_VFS_FILE_ACCESS_UPDATE_EXISTING

    READ_WRITE_EXISTING = READ_WRITE | UPDATE_EXISTING
    WRITE_EXISTING = WRITE | UPDATE_EXISTING

    @property
    def open_flag(self) -> Literal["rb", "wb", "w+b", "r+b"]:
        """
        Returns the Python :func:`open` mode string for this access mode.

        >>> from libretro.api import VfsFileAccess
        >>> VfsFileAccess.READ.open_flag
        'rb'
        """
        match self:
            case VfsFileAccess.READ:
                return "rb"
            case VfsFileAccess.WRITE:
                return "wb"
            case VfsFileAccess.READ_WRITE:
                return "w+b"
            case VfsFileAccess.READ_WRITE_EXISTING:
                return "r+b"
            case VfsFileAccess.WRITE_EXISTING:
                # Write-only without truncation; Python has no such mode,
                # so the closest match is read-write without truncation
                return "r+b"
            case _:
                raise ValueError(f"Invalid VfsFileAccess: {self}")


retro_vfs_get_path_t = TypedFunctionPointer[c_char_p, [TypedPointer[retro_vfs_file_handle]]]
"""
Return the path that was used to open a VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to an open :class:`retro_vfs_file_handle`.
:return: The path that was used to open ``stream``, as a :obj:`bytes` string.
    The string is owned by the frontend and must not be modified.

Corresponds to :c:type:`retro_vfs_get_path_t` in ``libretro.h``.
"""

retro_vfs_open_t = TypedFunctionPointer[
    TypedPointer[retro_vfs_file_handle], [CStringArg, CIntArg[c_uint], CIntArg[c_uint]]
]
"""
Open a file for reading, writing, or both.

Registered by the :term:`frontend` and called by the :term:`core`.

:param path: The path of the file to open.
:param mode: A bitmask of :class:`VfsFileAccess` flags;
    at least one of :attr:`.VfsFileAccess.READ` or :attr:`.VfsFileAccess.WRITE` must be set.

    When nothing exists at ``path``,
    the flags decide whether a file is created:
    :attr:`~.VfsFileAccess.WRITE` without :attr:`~.VfsFileAccess.UPDATE_EXISTING`
    creates an empty file there,
    while any other combination fails without creating anything.
:param hints: A bitmask of :class:`VfsFileAccessHint` flags.
:return: A :class:`~libretro.ctypes.c_void_ptr` to a new :class:`retro_vfs_file_handle` on success,
    or :obj:`None` on failure (including when ``path`` names a directory).

Corresponds to :c:type:`retro_vfs_open_t` in ``libretro.h``.
"""

retro_vfs_close_t = TypedFunctionPointer[c_int, [TypedPointer[retro_vfs_file_handle]]]
"""
Close an open VFS file and release its resources.

Registered by the :term:`frontend` and called by the :term:`core`.
After this returns the handle is no longer valid.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to close.
:return: ``0`` on success, ``-1`` on failure or if ``stream`` is :obj:`None`.

Corresponds to :c:type:`retro_vfs_close_t` in ``libretro.h``.
"""

retro_vfs_size_t = TypedFunctionPointer[c_int64, [TypedPointer[retro_vfs_file_handle]]]
"""
Return the size of an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to query.
:return: The size of the file in bytes, or ``-1`` on error.

Corresponds to :c:type:`retro_vfs_size_t` in ``libretro.h``.
"""

retro_vfs_truncate_t = TypedFunctionPointer[
    c_int64, [TypedPointer[retro_vfs_file_handle], CIntArg[c_int64]]
]
"""
Set the length of an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.
Shorter ``length`` values discard the trailing bytes;
longer values pad with platform-defined contents.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to truncate.
:param length: New length of the file, in bytes.
:return: ``0`` on success, ``-1`` on failure.

Corresponds to :c:type:`retro_vfs_truncate_t` in ``libretro.h``.
"""

retro_vfs_tell_t = TypedFunctionPointer[c_int64, [TypedPointer[retro_vfs_file_handle]]]
"""
Return the current read/write position of an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to query.
:return: The current stream position in bytes, or ``-1`` on error.

Corresponds to :c:type:`retro_vfs_tell_t` in ``libretro.h``.
"""

retro_vfs_seek_t = TypedFunctionPointer[
    c_int64, [TypedPointer[retro_vfs_file_handle], CIntArg[c_int64], CIntArg[c_int]]
]
"""
Set the read/write position of an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to seek.
:param offset: New offset in bytes, relative to ``seek_position``.
:param seek_position: A :class:`VfsSeekPosition` indicating the seek origin.
:return: ``0`` on success, ``-1`` on failure.
    Use :data:`retro_vfs_tell_t` to read back the resulting position.

Corresponds to :c:type:`retro_vfs_seek_t` in ``libretro.h``.
"""

retro_vfs_read_t = TypedFunctionPointer[
    c_int64, [TypedPointer[retro_vfs_file_handle], c_void_ptr, CIntArg[c_uint64]]
]
"""
Read data from an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to read from.
:param s: A :class:`~libretro.ctypes.c_void_ptr` to the buffer that will receive the data.
:param len: Maximum number of bytes to read.
:return: The number of bytes actually read, or ``-1`` on error.

Corresponds to :c:type:`retro_vfs_read_t` in ``libretro.h``.
"""

retro_vfs_write_t = TypedFunctionPointer[
    c_int64, [TypedPointer[retro_vfs_file_handle], c_void_ptr, CIntArg[c_uint64]]
]
"""
Write data to an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to write to.
:param s: A :class:`~libretro.ctypes.c_void_ptr` to the buffer of bytes to write.
:param len: Number of bytes to write from ``s``.
:return: The number of bytes actually written, or ``-1`` on error.

Corresponds to :c:type:`retro_vfs_write_t` in ``libretro.h``.
"""

retro_vfs_flush_t = TypedFunctionPointer[c_int, [TypedPointer[retro_vfs_file_handle]]]
"""
Flush pending writes for an open VFS file.

Registered by the :term:`frontend` and called by the :term:`core`.

:param stream: Pointer to the :class:`retro_vfs_file_handle` to flush.
:return: ``0`` on success, ``-1`` on failure.

Corresponds to :c:type:`retro_vfs_flush_t` in ``libretro.h``.
"""

retro_vfs_remove_t = TypedFunctionPointer[c_int, [CStringArg]]
"""
Delete the file at the given path.

Registered by the :term:`frontend` and called by the :term:`core`.

:param path: Path of the file to delete.
:return: ``0`` on success, ``-1`` on failure.

Corresponds to :c:type:`retro_vfs_remove_t` in ``libretro.h``.
"""

retro_vfs_rename_t = TypedFunctionPointer[c_int, [CStringArg, CStringArg]]
"""
Rename a file from one path to another.

Registered by the :term:`frontend` and called by the :term:`core`.

:param old_path: Path to an existing file.
:param new_path: Destination path; must not refer to an existing file.
:return: ``0`` on success, ``-1`` on failure.

Corresponds to :c:type:`retro_vfs_rename_t` in ``libretro.h``.
"""

retro_vfs_stat_t = TypedFunctionPointer[c_int, [CStringArg, TypedPointer[c_int32]]]
"""
Get information about a file at the given path.

Registered by the :term:`frontend` and called by the :term:`core`.

:param path: Path of the file to query.
:param size: Pointer to an :class:`~ctypes.c_int32` that receives the file's size in bytes,
    or :obj:`None` to ignore the size.
:return: A bitmask of :class:`VfsStat` flags,
    or ``0`` if ``path`` does not refer to a valid file.

Corresponds to :c:type:`retro_vfs_stat_t` in ``libretro.h``.
"""

retro_vfs_stat_64_t = TypedFunctionPointer[c_int, [CStringArg, TypedPointer[c_int64]]]
"""
Get information about a file at the given path, with a 64-bit size.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 4 because :data:`retro_vfs_stat_t` reports the size
through a signed 32-bit integer and so cannot describe files larger than 2 GiB.
Changing the older callback would have broken every core already using it,
so this one was appended instead.

:param path: Path of the file to query.
:param size: Pointer to an :class:`~ctypes.c_int64` that receives the file's size in bytes,
    or :obj:`None` to ignore the size.
:return: A bitmask of :class:`VfsStat` flags,
    or ``0`` if ``path`` does not refer to a valid file.

Corresponds to :c:type:`retro_vfs_stat_64_t` in ``libretro.h``.

.. seealso::

    :data:`retro_vfs_stat_t`
        The 32-bit equivalent, available since VFS API version 1.
"""

retro_vfs_mkdir_t = TypedFunctionPointer[c_int, [CStringArg]]
"""
Create a directory at the given path.

Registered by the :term:`frontend` and called by the :term:`core`.

:param dir: Path of the directory to create.
:return: A :class:`VfsMkdirResult` value;
    ``0`` if the directory was created,
    ``-2`` if it already exists,
    or ``-1`` for any other error.

Corresponds to :c:type:`retro_vfs_mkdir_t` in ``libretro.h``.
"""

retro_vfs_opendir_t = TypedFunctionPointer[
    TypedPointer[retro_vfs_dir_handle], [CStringArg, CBoolArg]
]
"""
Open a directory so its contents can be enumerated.

Registered by the :term:`frontend` and called by the :term:`core`.

:param dir: Path to an existing directory.
:param include_hidden: :obj:`True` to include hidden files in the listing.
    The exact semantics depend on the platform.
:return: A :class:`~libretro.ctypes.c_void_ptr` to a new :class:`retro_vfs_dir_handle` on success,
    or :obj:`None` on failure.

Corresponds to :c:type:`retro_vfs_opendir_t` in ``libretro.h``.
"""

retro_vfs_readdir_t = TypedFunctionPointer[c_bool, [TypedPointer[retro_vfs_dir_handle]]]
"""
Advance to the next directory entry.

Registered by the :term:`frontend` and called by the :term:`core`.

:param dirstream: Pointer to the :class:`retro_vfs_dir_handle` to advance.
:return: :obj:`True` if a new entry is available,
    :obj:`False` if no more entries remain.

Corresponds to :c:type:`retro_vfs_readdir_t` in ``libretro.h``.
"""

retro_vfs_dirent_get_name_t = TypedFunctionPointer[c_char_p, [TypedPointer[retro_vfs_dir_handle]]]
"""
Return the filename of the current directory entry.

Registered by the :term:`frontend` and called by the :term:`core`.
The returned pointer is valid until the next call to :c:type:`retro_vfs_readdir_t`
or :c:type:`retro_vfs_closedir_t` on this handle.

:param dirstream: Pointer to the :class:`retro_vfs_dir_handle` to query.
:return: The current entry's filename as a :obj:`bytes` string,
    or :obj:`None` on error.

Corresponds to :c:type:`retro_vfs_dirent_get_name_t` in ``libretro.h``.
"""

retro_vfs_dirent_is_dir_t = TypedFunctionPointer[c_bool, [TypedPointer[retro_vfs_dir_handle]]]
"""
Return whether the current directory entry is itself a directory.

Registered by the :term:`frontend` and called by the :term:`core`.

:param dirstream: Pointer to the :class:`retro_vfs_dir_handle` to query.
:return: :obj:`True` if the current entry names a subdirectory,
    :obj:`False` otherwise or on error.

Corresponds to :c:type:`retro_vfs_dirent_is_dir_t` in ``libretro.h``.
"""

retro_vfs_closedir_t = TypedFunctionPointer[c_int, [TypedPointer[retro_vfs_dir_handle]]]
"""
Close an open VFS directory handle.

Registered by the :term:`frontend` and called by the :term:`core`.
After this returns the handle is no longer valid.

:param dirstream: Pointer to the :class:`retro_vfs_dir_handle` to close.
:return: ``0`` on success, ``-1`` on failure.

Corresponds to :c:type:`retro_vfs_closedir_t` in ``libretro.h``.
"""

retro_vfs_set_readonly_t = TypedFunctionPointer[c_int, [CStringArg, CIntArg[c_int]]]
"""
Make a file or directory read-only, or writable.

Registered by the :term:`frontend` and called by the :term:`core`.
POSIX sets or clears the write bits of the mode;
Windows and UWP set or clear ``FILE_ATTRIBUTE_READONLY``.

Added in VFS API version 5.

:param path: Path to the file or directory.
:param readonly: Non-zero to make the path read-only, zero to make it writable.
:return: ``0`` on success,
    or ``-1`` if ``path`` doesn't exist or the platform can't store a read-only state.

Corresponds to :c:type:`retro_vfs_set_readonly_t` in ``libretro.h``.
"""

retro_vfs_get_mtime_t = TypedFunctionPointer[c_int, [CStringArg, TypedPointer[c_int64]]]
"""
Get the last modification time of a file or directory.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 5.

:param path: Path to the file or directory.
:param mtime: Set to the modification time, in seconds since 1970-01-01T00:00:00Z.
    It may be negative.
:return: ``0`` on success,
    or ``-1`` if ``path`` doesn't exist or the platform can't report a modification time.

Corresponds to :c:type:`retro_vfs_get_mtime_t` in ``libretro.h``.
"""

retro_vfs_set_mtime_t = TypedFunctionPointer[c_int, [CStringArg, CIntArg[c_int64]]]
"""
Set the last modification time of a file or directory.

Registered by the :term:`frontend` and called by the :term:`core`.
The frontend rounds to the file system's resolution,
so :data:`retro_vfs_get_mtime_t` may report a different value.

Added in VFS API version 5.

:param path: Path to the file or directory.
:param mtime: The modification time, in seconds since 1970-01-01T00:00:00Z.
:return: ``0`` on success,
    or ``-1`` if ``path`` doesn't exist or the modification time can't be set.

Corresponds to :c:type:`retro_vfs_set_mtime_t` in ``libretro.h``.
"""

retro_vfs_copy_begin_t = TypedFunctionPointer[
    TypedPointer[retro_vfs_copy_handle], [CStringArg, CStringArg, CIntArg[c_uint]]
]
"""
Start copying a regular file, without moving any of it.

Registered by the :term:`frontend` and called by the :term:`core`.
The core advances the copy with :data:`retro_vfs_copy_step_t`.
``dst`` is the full path of the new file, and its missing parent directories are created.

Added in VFS API version 5.

:param src: Path of the file to copy.
:param dst: Full path of the destination file; must differ from ``src``.
:param flags: :class:`VfsCopyFlags`.
:return: A :class:`~libretro.ctypes.c_void_ptr` to a :class:`retro_vfs_copy_handle`,
    or :obj:`None` if the copy couldn't start:
    ``src`` is missing or not a regular file,
    ``dst`` is a directory or exists without :attr:`~.VfsCopyFlags.OVERWRITE`,
    or ``src`` equals ``dst``.

Corresponds to :c:type:`retro_vfs_copy_begin_t` in ``libretro.h``.
"""

retro_vfs_copy_step_t = TypedFunctionPointer[
    c_int,
    [
        TypedPointer[retro_vfs_copy_handle],
        CIntArg[c_int64],
        TypedPointer[c_int64],
        TypedPointer[c_int64],
    ],
]
"""
Advance a copy by at most a given number of bytes.

Registered by the :term:`frontend` and called by the :term:`core`.
A step may move fewer bytes than asked,
and may report that the copy is done without moving any (as after a file system clone).

Added in VFS API version 5.

:param handle: The copy.
:param max_bytes: Upper bound on the bytes moved by this call;
    0 selects a frontend default sized for a frame loop (a few MiB).
:param bytes_done: Set to the bytes written to the destination so far; may be :obj:`None`.
:param bytes_total: Set to the size of the source; may be :obj:`None`.
:return: A :class:`VfsCopyStatus`.

Corresponds to :c:type:`retro_vfs_copy_step_t` in ``libretro.h``.
"""

retro_vfs_copy_close_t = TypedFunctionPointer[c_int, [TypedPointer[retro_vfs_copy_handle]]]
"""
Release a copy handle.

Registered by the :term:`frontend` and called by the :term:`core`.
A copy that is still running is cancelled and its partial destination removed.
Call it exactly once for every handle from :data:`retro_vfs_copy_begin_t`.

Added in VFS API version 5.

:param handle: The copy.
:return: ``0`` if the copy had completed,
    or ``-1`` if it failed, was cancelled, or was still running.

Corresponds to :c:type:`retro_vfs_copy_close_t` in ``libretro.h``.
"""

retro_vfs_dirent_stat_t = TypedFunctionPointer[
    c_int,
    [TypedPointer[retro_vfs_dir_handle], TypedPointer[c_int64], TypedPointer[c_int64]],
]
"""
Get information about the current directory entry, without opening it or building its path.

Registered by the :term:`frontend` and called by the :term:`core`,
after :data:`retro_vfs_readdir_t` returned :obj:`True`.

Added in VFS API version 5.

:param dirstream: The directory being enumerated.
:param size: Set to the entry's size in bytes (0 for directories); may be :obj:`None`.
:param mtime: Set to the entry's modification time,
    in seconds since 1970-01-01T00:00:00Z; may be :obj:`None`.
:return: :class:`VfsStat` flags of the entry,
    or ``0`` if the frontend can't tell.

Corresponds to :c:type:`retro_vfs_dirent_stat_t` in ``libretro.h``.
"""

retro_vfs_read_at_t = TypedFunctionPointer[
    c_int64,
    [TypedPointer[retro_vfs_file_handle], c_void_ptr, CIntArg[c_uint64], CIntArg[c_int64]],
]
"""
Read from a file at an offset, without moving the position that reads and seeks share.

Registered by the :term:`frontend` and called by the :term:`core`.
Any number of threads may call it on one handle at once.
It reads the file as it is on disk,
so bytes written with :data:`retro_vfs_write_t` and not flushed may not be seen.

Added in VFS API version 6.

:param stream: The file.
:param s: The buffer that receives the bytes.
:param len: How many bytes to read.
:param offset: Where to read, from the start of the file; not negative.
:return: The number of bytes read, ``0`` at or past the end of the file,
    or ``-1`` on error or if the frontend has no positional I/O for this file.

Corresponds to :c:type:`retro_vfs_read_at_t` in ``libretro.h``.
"""

retro_vfs_write_at_t = TypedFunctionPointer[
    c_int64,
    [TypedPointer[retro_vfs_file_handle], c_void_ptr, CIntArg[c_uint64], CIntArg[c_int64]],
]
"""
Write to a file at an offset, without moving the handle's position.

Registered by the :term:`frontend` and called by the :term:`core`.
Any number of threads may call it on one handle at once.
With :data:`RETRO_VFS_WRITE_AT_APPEND`, each append goes in whole after the one before it,
and a handle that is appended to is written with this call only.

Added in VFS API version 6.

:param stream: The file.
:param s: The bytes to write.
:param len: How many bytes.
:param offset: Where in the file, or :data:`RETRO_VFS_WRITE_AT_APPEND`.
:return: The number of bytes written,
    or ``-1`` on error or if the frontend has no positional I/O for this file.

Corresponds to :c:type:`retro_vfs_write_at_t` in ``libretro.h``.
"""

retro_vfs_view_t = TypedFunctionPointer[
    c_int64,
    [TypedPointer[retro_vfs_file_handle], CIntArg[c_uint64], TypedPointer[TypedPointer[c_uint8]]],
]
"""
Lend the next bytes of a file instead of copying them, and move the position past them.

Registered by the :term:`frontend` and called by the :term:`core`.
The bytes are the frontend's and valid until the next call on ``stream``;
the core reads them and never writes or frees them.

Added in VFS API version 7.

:param stream: The file.
:param len: The most bytes wanted.
:param ptr: Set to the lent bytes.
:return: How many bytes were lent, ``0`` at the end of the file,
    or ``-1`` if nothing can be lent; read with :data:`retro_vfs_read_t` then.

Corresponds to :c:type:`retro_vfs_view_t` in ``libretro.h``.
"""

retro_vfs_map_t = TypedFunctionPointer[
    c_void_ptr, [TypedPointer[retro_vfs_file_handle], TypedPointer[c_int64]]
]
"""
Map the whole of a file read-only.

Registered by the :term:`frontend` and called by the :term:`core`.
The handle owns the mapping until it is closed, and a second call returns the same one.
A read past the new end of a file that something else shortened faults,
so a core maps only files nothing else changes.

Added in VFS API version 7.

:param stream: A file opened for reading.
:param len: Set to the mapping's size, or 0 if there is none.
:return: A :class:`~libretro.ctypes.c_void_ptr` to the mapping,
    or :obj:`None` if the file can't be mapped.

Corresponds to :c:type:`retro_vfs_map_t` in ``libretro.h``.
"""

retro_vfs_identity_t = TypedFunctionPointer[
    c_bool, [TypedPointer[retro_vfs_file_handle], TypedPointer[retro_vfs_file_identity]]
]
"""
Get the identity of an open file, read from the handle rather than by path.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 7.

:param stream: The file.
:param id: Filled with the file's identity.
:return: :obj:`True` if ``id`` was filled.

Corresponds to :c:type:`retro_vfs_identity_t` in ``libretro.h``.
"""

retro_vfs_stat_identity_t = TypedFunctionPointer[
    c_int, [CStringArg, TypedPointer[retro_vfs_file_identity]]
]
"""
Get the identity of what a path names, following links, without opening it.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 7.

:param path: The file or folder.
:param id: Filled with its identity; zeroed unless the result is
    :attr:`~.VfsPathQueryResult.FILLED`.
:return: A :class:`VfsPathQueryResult`.

Corresponds to :c:type:`retro_vfs_stat_identity_t` in ``libretro.h``.
"""

retro_vfs_volume_t = TypedFunctionPointer[
    c_bool,
    [TypedPointer[retro_vfs_file_handle], CIntArg[c_uint], TypedPointer[retro_vfs_volume]],
]
"""
Get the volume of an open file.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 7.

:param stream: The file.
:param want: The :class:`VfsVolumeWant` parts to ask for.
:param vol: Filled with the volume; zeroed if the result is :obj:`False`.
:return: :obj:`True` if every part in ``want`` was told.
    A kind that is never told is 0 and doesn't make this :obj:`False`.

Corresponds to :c:type:`retro_vfs_volume_t` in ``libretro.h``.
"""

retro_vfs_stat_volume_t = TypedFunctionPointer[
    c_int, [CStringArg, CIntArg[c_uint], TypedPointer[retro_vfs_volume]]
]
"""
Get the volume of what a path names, following links.

Registered by the :term:`frontend` and called by the :term:`core`.

Added in VFS API version 7.

:param path: The file or folder.
:param want: The :class:`VfsVolumeWant` parts to ask for.
:param vol: Filled with the volume.
:return: A :class:`VfsPathQueryResult`.

Corresponds to :c:type:`retro_vfs_stat_volume_t` in ``libretro.h``.
"""

retro_vfs_verity_measure_t = TypedFunctionPointer[
    c_size_t,
    [TypedPointer[retro_vfs_file_handle], TypedPointer[c_uint8], CIntArg[c_size_t]],
]
"""
Get the digest that fs-verity keeps for a sealed file (Linux 5.4 and Android 11 onward).

Registered by the :term:`frontend` and called by the :term:`core`.
The kernel checks every read of the file against the digest.

Added in VFS API version 7.

:param stream: The file.
:param digest: Where the digest goes.
:param cap: The room in ``digest``, in bytes; see :data:`RETRO_VFS_VERITY_MAX`.
:return: The digest's length,
    or ``0`` if the file isn't sealed, ``cap`` is too small, or it can't be told.

Corresponds to :c:type:`retro_vfs_verity_measure_t` in ``libretro.h``.
"""

retro_vfs_verity_enable_t = TypedFunctionPointer[c_int, [TypedPointer[retro_vfs_file_handle]]]
"""
Seal a file with fs-verity (SHA-256, 4 KiB blocks).

Registered by the :term:`frontend` and called by the :term:`core`.
A sealed file can't be written again, only removed.

Added in VFS API version 7.

:param stream: The file, opened for reading; nothing may have it open for writing.
:return: A :class:`VfsVerityEnableResult`.

Corresponds to :c:type:`retro_vfs_verity_enable_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_vfs_interface(Structure, NullPointerToNoneMixin):
    """
    Corresponds to :c:type:`retro_vfs_interface` in ``libretro.h``.

    A complete set of callbacks for virtual filesystem operations.

    >>> from libretro.api import retro_vfs_interface
    >>> vfs = retro_vfs_interface()
    >>> vfs.open is None
    True
    """

    get_path: retro_vfs_get_path_t | None
    """Returns the path of an open file handle."""
    open: retro_vfs_open_t | None
    """Opens a file with the given path, mode, and hints."""
    close: retro_vfs_close_t | None
    """Closes an open file handle."""
    size: retro_vfs_size_t | None
    """Returns the size of an open file in bytes."""
    tell: retro_vfs_tell_t | None
    """Returns the current read/write position."""
    seek: retro_vfs_seek_t | None
    """Sets the current read/write position."""
    read: retro_vfs_read_t | None
    """Reads data from an open file."""
    write: retro_vfs_write_t | None
    """Writes data to an open file."""
    flush: retro_vfs_flush_t | None
    """Flushes pending writes to an open file."""
    remove: retro_vfs_remove_t | None
    """Deletes a file at the given path."""
    rename: retro_vfs_rename_t | None
    """Renames a file from one path to another."""
    truncate: retro_vfs_truncate_t | None
    """Sets an open file's length."""
    stat: retro_vfs_stat_t | None
    """Gets status flags and size of a file."""
    mkdir: retro_vfs_mkdir_t | None
    """Creates a directory at the given path."""
    opendir: retro_vfs_opendir_t | None
    """Opens a directory for iteration."""
    readdir: retro_vfs_readdir_t | None
    """Advances to the next directory entry."""
    dirent_get_name: retro_vfs_dirent_get_name_t | None
    """Returns the name of the current directory entry."""
    dirent_is_dir: retro_vfs_dirent_is_dir_t | None
    """Returns whether the current directory entry is a subdirectory."""
    closedir: retro_vfs_closedir_t | None
    """Closes an open directory handle."""
    stat_64: retro_vfs_stat_64_t | None
    """
    Gets status flags and 64-bit size of a file.
    Only set by frontends that implement VFS API version 4 or newer.
    """
    set_readonly: retro_vfs_set_readonly_t | None
    """Makes a path read-only or writable. Version 5."""
    get_mtime: retro_vfs_get_mtime_t | None
    """Gets a path's modification time. Version 5."""
    set_mtime: retro_vfs_set_mtime_t | None
    """Sets a path's modification time. Version 5."""
    copy_begin: retro_vfs_copy_begin_t | None
    """Starts a file copy. Version 5."""
    copy_step: retro_vfs_copy_step_t | None
    """Advances a file copy. Version 5."""
    copy_close: retro_vfs_copy_close_t | None
    """Releases a file copy. Version 5."""
    dirent_stat: retro_vfs_dirent_stat_t | None
    """Gets information about the current directory entry. Version 5."""
    read_at: retro_vfs_read_at_t | None
    """Reads at an offset. Version 6."""
    write_at: retro_vfs_write_at_t | None
    """Writes at an offset. Version 6."""
    view: retro_vfs_view_t | None
    """Lends the next bytes of a file. Version 7."""
    map: retro_vfs_map_t | None
    """Maps a whole file. Version 7."""
    identity: retro_vfs_identity_t | None
    """Gets the identity of an open file. Version 7."""
    stat_identity: retro_vfs_stat_identity_t | None
    """Gets the identity of a path. Version 7."""
    volume: retro_vfs_volume_t | None
    """Gets the volume of an open file. Version 7."""
    stat_volume: retro_vfs_stat_volume_t | None
    """Gets the volume of a path. Version 7."""
    verity_measure: retro_vfs_verity_measure_t | None
    """Gets a file's fs-verity digest. Version 7."""
    verity_enable: retro_vfs_verity_enable_t | None
    """Seals a file with fs-verity. Version 7."""

    _fields_ = (
        ("get_path", retro_vfs_get_path_t),
        ("open", retro_vfs_open_t),
        ("close", retro_vfs_close_t),
        ("size", retro_vfs_size_t),
        ("tell", retro_vfs_tell_t),
        ("seek", retro_vfs_seek_t),
        ("read", retro_vfs_read_t),
        ("write", retro_vfs_write_t),
        ("flush", retro_vfs_flush_t),
        ("remove", retro_vfs_remove_t),
        ("rename", retro_vfs_rename_t),
        ("truncate", retro_vfs_truncate_t),
        ("stat", retro_vfs_stat_t),
        ("mkdir", retro_vfs_mkdir_t),
        ("opendir", retro_vfs_opendir_t),
        ("readdir", retro_vfs_readdir_t),
        ("dirent_get_name", retro_vfs_dirent_get_name_t),
        ("dirent_is_dir", retro_vfs_dirent_is_dir_t),
        ("closedir", retro_vfs_closedir_t),
        # VFS API v4; new fields must be appended so the struct stays ABI-compatible
        ("stat_64", retro_vfs_stat_64_t),
        # v5
        ("set_readonly", retro_vfs_set_readonly_t),
        ("get_mtime", retro_vfs_get_mtime_t),
        ("set_mtime", retro_vfs_set_mtime_t),
        ("copy_begin", retro_vfs_copy_begin_t),
        ("copy_step", retro_vfs_copy_step_t),
        ("copy_close", retro_vfs_copy_close_t),
        ("dirent_stat", retro_vfs_dirent_stat_t),
        # v6
        ("read_at", retro_vfs_read_at_t),
        ("write_at", retro_vfs_write_at_t),
        # v7
        ("view", retro_vfs_view_t),
        ("map", retro_vfs_map_t),
        ("identity", retro_vfs_identity_t),
        ("stat_identity", retro_vfs_stat_identity_t),
        ("volume", retro_vfs_volume_t),
        ("stat_volume", retro_vfs_stat_volume_t),
        ("verity_measure", retro_vfs_verity_measure_t),
        ("verity_enable", retro_vfs_verity_enable_t),
    )

    def __deepcopy__(self, _):
        """Return a shallow copy."""
        return retro_vfs_interface(
            self.get_path,
            self.open,
            self.close,
            self.size,
            self.tell,
            self.seek,
            self.read,
            self.write,
            self.flush,
            self.remove,
            self.rename,
            self.truncate,
            self.stat,
            self.mkdir,
            self.opendir,
            self.readdir,
            self.dirent_get_name,
            self.dirent_is_dir,
            self.closedir,
            self.stat_64,
            self.set_readonly,
            self.get_mtime,
            self.set_mtime,
            self.copy_begin,
            self.copy_step,
            self.copy_close,
            self.dirent_stat,
            self.read_at,
            self.write_at,
            self.view,
            self.map,
            self.identity,
            self.stat_identity,
            self.volume,
            self.stat_volume,
            self.verity_measure,
            self.verity_enable,
        )


@dataclass(init=False, slots=True)
class retro_vfs_interface_info(Structure, NullPointerToNoneMixin):
    """
    Corresponds to :c:type:`retro_vfs_interface_info` in ``libretro.h``.

    Wraps a :class:`retro_vfs_interface` pointer with a version number.

    >>> from libretro.api import retro_vfs_interface_info
    >>> info = retro_vfs_interface_info()
    >>> info.required_interface_version
    0
    """

    required_interface_version: int
    """Minimum VFS API version required by the core."""
    iface: TypedPointer[retro_vfs_interface] | Pointer[retro_vfs_interface] | None
    """VFS interface provided by the frontend."""

    _fields_ = (
        ("required_interface_version", c_uint32),
        ("iface", POINTER(retro_vfs_interface)),
    )

    def __deepcopy__(self, memo: MemoDict = None):
        """
        Return a deep copy of this object, including all subobjects.
        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_vfs_interface_info(
            self.required_interface_version,
            pointer(deepcopy(self.iface[0], memo)) if self.iface else None,
        )


@dataclass(init=False, slots=True)
class retro_vfs_authorized_location(Structure):
    """
    A single filesystem location that the frontend has granted permission to access.

    Corresponds to :c:type:`retro_vfs_authorized_location` in ``libretro.h``.

    Useful on platforms where an application may only touch directories
    the user has explicitly granted, such as Android's Storage Access Framework.

    .. note::
        The frontend owns both strings.
        Cores that need them after the environment call returns must copy them.
    """

    path: bytes | None
    """
    Path to the authorized location,
    in a form that can be passed directly to the callbacks in :class:`retro_vfs_interface`
    (for example ``saf://...`` on Android).
    """

    label: bytes | None
    """Human-readable name for this location, suitable for display to the user."""

    flags: int
    """
    Reserved for future use.

    ``libretro.h`` does not currently define any flags for this field.
    """

    _fields_ = (
        ("path", c_char_p),
        ("label", c_char_p),
        ("flags", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this object, including all strings.
        Intended for use with :func:`copy.deepcopy`.

        >>> import copy
        >>> from libretro.api import retro_vfs_authorized_location
        >>> loc = retro_vfs_authorized_location(path=b"saf://downloads", label=b"Downloads")
        >>> copy.deepcopy(loc).label
        b'Downloads'
        """
        return retro_vfs_authorized_location(
            path=self.path,
            label=self.label,
            flags=self.flags,
        )


@dataclass(init=False, slots=True)
class retro_vfs_authorized_locations(Structure, NullPointerToNoneMixin):
    r"""
    The set of :class:`retro_vfs_authorized_location`\s that the frontend exposes to a core.

    Corresponds to :c:type:`retro_vfs_authorized_locations` in ``libretro.h``.

    Empty sets have length ``0``;
    populating :attr:`locations` lets the set be iterated like a sequence:

    >>> from libretro.api import retro_vfs_authorized_location, retro_vfs_authorized_locations
    >>> locs = (retro_vfs_authorized_location * 2)(
    ...     retro_vfs_authorized_location(path=b"saf://roms", label=b"ROMs"),
    ...     retro_vfs_authorized_location(path=b"saf://saves", label=b"Saves"),
    ... )
    >>> group = retro_vfs_authorized_locations(locs, 2)
    >>> [loc.label for loc in group]
    [b'ROMs', b'Saves']

    .. note::
        ``libretro.h`` names the length field ``count``,
        but libretro.py calls it :attr:`num_locations`
        so that :meth:`count` complies with :class:`~collections.abc.Sequence`.
        Field names don't participate in the C ABI,
        so the rename is invisible to :term:`core`\s.

    .. seealso::

        :attr:`.EnvironmentCall.GET_VFS_AUTHORIZED_LOCATIONS`
            The environment call that fills in this struct.
    """

    locations: TypedPointer[retro_vfs_authorized_location] | None
    """Array of authorized locations."""
    num_locations: int
    """
    Number of entries in :attr:`locations`.

    Named ``count`` in ``libretro.h``;
    see the note in this class's summary for why libretro.py differs.
    """

    _fields_ = (
        ("locations", POINTER(retro_vfs_authorized_location)),
        ("num_locations", c_size_t),
    )

    def __init__(
        self,
        locations: TypedPointer[retro_vfs_authorized_location]
        | TypedArray[retro_vfs_authorized_location]
        | Array[retro_vfs_authorized_location]
        | Sequence[retro_vfs_authorized_location]
        | None = None,
        num_locations: c_size_t | SupportsIndex | None = None,
    ):
        """
        Initialize a :class:`retro_vfs_authorized_locations`.

        When *locations* is a :class:`~collections.abc.Sequence` (but not a pointer or array),
        it is converted to a :class:`~ctypes.Array`
        and *num_locations* defaults to its length:

        >>> from libretro.api import retro_vfs_authorized_location, retro_vfs_authorized_locations
        >>> group = retro_vfs_authorized_locations(
        ...     [retro_vfs_authorized_location(path=b"saf://roms")]
        ... )
        >>> len(group)
        1

        :param locations: Array of authorized locations as a pointer, array, or iterable.
        :param num_locations: Number of locations;
            inferred from *locations* when it is an array or iterable,
            and ``0`` when it is a pointer.
        """
        if locations is not None and not isinstance(locations, (TypedPointer, Array)):
            items = list(locations)
            locations = (retro_vfs_authorized_location * len(items))(*items)
        if num_locations is None:
            num_locations = len(locations) if isinstance(locations, Array) else 0

        super(retro_vfs_authorized_locations, self).__init__(locations, num_locations)

    def __len__(self):
        """
        Return the number of authorized locations.

        >>> from libretro.api import retro_vfs_authorized_locations
        >>> len(retro_vfs_authorized_locations())
        0
        """
        return self.num_locations

    @overload
    def __getitem__(self, item: int) -> retro_vfs_authorized_location: ...
    @overload
    def __getitem__(
        self, item: "slice[retro_vfs_authorized_location]"
    ) -> list[retro_vfs_authorized_location]: ...
    def __getitem__(
        self, item: "int | slice[retro_vfs_authorized_location]"
    ) -> retro_vfs_authorized_location | list[retro_vfs_authorized_location]:
        """
        Return a location by index or a list of locations by slice.

        Supports negative indexes in the usual Python fashion:

        >>> from libretro.api import retro_vfs_authorized_location, retro_vfs_authorized_locations
        >>> locs = (retro_vfs_authorized_location * 2)(
        ...     retro_vfs_authorized_location(path=b"saf://roms"),
        ...     retro_vfs_authorized_location(path=b"saf://saves"),
        ... )
        >>> retro_vfs_authorized_locations(locs, 2)[-1].path
        b'saf://saves'

        :param item: An integer index or slice.
        :return: A single :class:`retro_vfs_authorized_location` or a list of them.
        :raises RuntimeError: If :attr:`locations` is :obj:`None`.
        :raises IndexError: If ``item`` is an integer outside ``[-len, len)``.
        :raises TypeError: If ``item`` is neither an :class:`int` nor a :class:`slice`.
        """
        if not self.locations:
            raise RuntimeError("No authorized locations")

        match item:
            case int(i):
                n = len(self)
                if not (-n <= i < n):
                    raise IndexError(f"Expected {-n} <= index < {n}, got {i}")
                if i < 0:
                    i += n
                return self.locations[i]
            case slice() as s:
                return self.locations[s]
            case _:
                raise TypeError(f"Expected an int or slice, got {type(item).__name__}")

    def __iter__(self) -> Iterator[retro_vfs_authorized_location]:
        """
        Iterate over the authorized locations.

        Returns no elements when :attr:`locations` is :obj:`None`:

        >>> from libretro.api import retro_vfs_authorized_locations
        >>> list(retro_vfs_authorized_locations())
        []
        """
        if not self.locations:
            return
        for i in range(self.num_locations):
            yield self.locations[i]

    def __contains__(self, item: object) -> bool:
        """
        Test whether ``item`` appears in this sequence.

        :param item: The element to search for.
        :return: :obj:`True` if found, :obj:`False` otherwise.
        """
        return any(v is item or v == item for v in self)

    def __reversed__(self) -> Iterator[retro_vfs_authorized_location]:
        """
        Iterate over the authorized locations in reverse order.

        Returns no elements when :attr:`locations` is :obj:`None`.

        :return: An iterator over the locations in reverse order.
        """
        if not self.locations:
            return
        for i in range(self.num_locations - 1, -1, -1):
            yield self.locations[i]

    def count(self, value: object) -> int:
        """
        Count occurrences of ``value`` in this sequence.

        :param value: The element to count.
        :return: The number of times ``value`` appears.
        """
        return sum(1 for v in self if v is value or v == value)

    def index(self, value: object, start: int = 0, stop: int | None = None) -> int:
        """
        Return the index of the first occurrence of ``value``.

        :param value: The element to search for.
        :param start: Optional start index (inclusive).
        :param stop: Optional stop index (exclusive).
        :return: The index of the first match within ``[start, stop)``.
        :raises ValueError: If ``value`` is not found within the given range.
        """
        n = len(self)
        if start < 0:
            start = max(n + start, 0)
        if stop is None:
            stop = n
        elif stop < 0:
            stop = max(n + stop, 0)
        for i in range(start, min(stop, n)):
            v = self[i]
            if v is value or v == value:
                return i
        raise ValueError(f"{value!r} is not in sequence")

    def __deepcopy__(self, memodict: MemoDict = None):
        """
        Return a deep copy of this object,
        including all subobjects and strings.
        Intended for use with :func:`copy.deepcopy`.

        >>> import copy
        >>> from libretro.api import retro_vfs_authorized_locations
        >>> copy.deepcopy(retro_vfs_authorized_locations()).num_locations
        0
        """
        return retro_vfs_authorized_locations(
            locations=deepcopy_array(self.locations, self.num_locations, memodict),
            num_locations=self.num_locations,
        )


Sequence.register(retro_vfs_authorized_locations)  # type: ignore
# Sequence.register isn't part of the type stubs


class VfsFileAccessHint(IntFlag):
    """
    Hints for file access patterns.

    >>> from libretro.api import VfsFileAccessHint
    >>> VfsFileAccessHint.FREQUENT_ACCESS
    <VfsFileAccessHint.FREQUENT_ACCESS: 1>
    """

    NONE = RETRO_VFS_FILE_ACCESS_HINT_NONE
    """No hint; the frontend should use its default access strategy."""

    FREQUENT_ACCESS = RETRO_VFS_FILE_ACCESS_HINT_FREQUENT_ACCESS
    """The file will be accessed often, so the frontend may keep it cached or mapped."""

    SEQUENTIAL_BULK = RETRO_VFS_FILE_ACCESS_HINT_SEQUENTIAL_BULK
    """
    The file will be read once from start to finish and then closed.

    Only meaningful in combination with :attr:`.VfsFileAccess.READ`.
    The caller keeps whatever bytes it asks for,
    so anything the frontend retains past the call is wasted;
    a frontend that buffers its reads may skip doing so for such a stream.
    """


class VfsSeekPosition(IntEnum):
    """
    Seek origin for VFS seek operations.

    >>> from libretro.api import VfsSeekPosition
    >>> VfsSeekPosition.START
    <VfsSeekPosition.START: 0>
    """

    START = RETRO_VFS_SEEK_POSITION_START
    CURRENT = RETRO_VFS_SEEK_POSITION_CURRENT
    END = RETRO_VFS_SEEK_POSITION_END


class VfsStat(IntFlag):
    """
    Flags returned by VFS stat operations.

    >>> from libretro.api import VfsStat
    >>> VfsStat.IS_DIRECTORY
    <VfsStat.IS_DIRECTORY: 2>
    """

    IS_VALID = RETRO_VFS_STAT_IS_VALID
    IS_DIRECTORY = RETRO_VFS_STAT_IS_DIRECTORY
    IS_CHARACTER_SPECIAL = RETRO_VFS_STAT_IS_CHARACTER_SPECIAL
    IS_READONLY = RETRO_VFS_STAT_IS_READONLY
    """
    The current user can't write to the path.

    On POSIX the owner write bit is clear;
    on Windows and UWP ``FILE_ATTRIBUTE_READONLY`` is set.
    Frontends that can't tell never set it.
    Added in VFS API version 5.
    """


class VfsMkdirResult(IntEnum):
    """
    Return codes for VFS mkdir operations.

    >>> from libretro.api import VfsMkdirResult
    >>> VfsMkdirResult.SUCCESS
    <VfsMkdirResult.SUCCESS: 0>
    """

    SUCCESS = 0
    ERROR = -1
    ALREADY_EXISTS = -2


class VfsCopyFlags(IntFlag):
    """
    Options of :data:`retro_vfs_copy_begin_t`.

    Corresponds to ``RETRO_VFS_COPY_OVERWRITE`` in ``libretro.h``.
    """

    OVERWRITE = RETRO_VFS_COPY_OVERWRITE
    """Replace an existing destination; without this flag, an existing one is an error."""


class VfsCopyStatus(IntEnum):
    """
    Return codes of :data:`retro_vfs_copy_step_t`.

    Corresponds to the ``RETRO_VFS_COPY_*`` status constants in ``libretro.h``.
    """

    RUNNING = RETRO_VFS_COPY_RUNNING
    """The copy is still in progress."""

    DONE = RETRO_VFS_COPY_DONE
    """The copy completed, and the destination is complete and closed."""

    FAILED = RETRO_VFS_COPY_FAILED
    """The copy failed or was cancelled, and no partial destination remains."""


class VfsPathQueryResult(IntEnum):
    """
    Return codes of :data:`retro_vfs_stat_identity_t` and :data:`retro_vfs_stat_volume_t`.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.
    """

    FILLED = 1
    """The output struct was filled."""

    MISSING = 0
    """Nothing is at the path."""

    UNKNOWN = -1
    """
    It can't be told:
    no permission to look, a part of the path is a file (on POSIX), or the frontend can't.
    """


class VfsVerityEnableResult(IntEnum):
    """
    Return codes of :data:`retro_vfs_verity_enable_t`.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.
    """

    SEALED = 1
    """The file is sealed, now or before."""

    UNSUPPORTED = 0
    """
    The file can't be sealed here:
    no fs-verity (or not Linux or Android), a file that isn't the core's,
    or one open for writing somewhere.
    """

    ERROR = -1
    """Another error."""


VfsPath = bytes | str | PathLike[bytes] | PathLike[str]

__all__ = [
    "retro_vfs_file_handle",
    "retro_vfs_dir_handle",
    "VfsFileAccess",
    "retro_vfs_get_path_t",
    "retro_vfs_open_t",
    "retro_vfs_close_t",
    "retro_vfs_size_t",
    "retro_vfs_truncate_t",
    "retro_vfs_tell_t",
    "retro_vfs_seek_t",
    "retro_vfs_read_t",
    "retro_vfs_write_t",
    "retro_vfs_flush_t",
    "retro_vfs_remove_t",
    "retro_vfs_rename_t",
    "retro_vfs_stat_t",
    "retro_vfs_stat_64_t",
    "retro_vfs_mkdir_t",
    "retro_vfs_opendir_t",
    "retro_vfs_readdir_t",
    "retro_vfs_dirent_get_name_t",
    "retro_vfs_dirent_is_dir_t",
    "retro_vfs_closedir_t",
    "retro_vfs_interface",
    "retro_vfs_interface_info",
    "retro_vfs_authorized_location",
    "retro_vfs_authorized_locations",
    "VfsFileAccessHint",
    "VfsSeekPosition",
    "VfsStat",
    "VfsMkdirResult",
    "VfsPath",
    "RETRO_VFS_WRITE_AT_APPEND",
    "RETRO_VFS_VERITY_MAX",
    "retro_vfs_copy_handle",
    "retro_vfs_file_identity",
    "retro_vfs_volume",
    "retro_vfs_set_readonly_t",
    "retro_vfs_get_mtime_t",
    "retro_vfs_set_mtime_t",
    "retro_vfs_copy_begin_t",
    "retro_vfs_copy_step_t",
    "retro_vfs_copy_close_t",
    "retro_vfs_dirent_stat_t",
    "retro_vfs_read_at_t",
    "retro_vfs_write_at_t",
    "retro_vfs_view_t",
    "retro_vfs_map_t",
    "retro_vfs_identity_t",
    "retro_vfs_stat_identity_t",
    "retro_vfs_volume_t",
    "retro_vfs_stat_volume_t",
    "retro_vfs_verity_measure_t",
    "retro_vfs_verity_enable_t",
    "VfsCopyFlags",
    "VfsCopyStatus",
    "VfsIdentityType",
    "VfsIdentityFlags",
    "VfsVolumeFlags",
    "VfsVolumeKind",
    "VfsVolumeWant",
    "VfsPathQueryResult",
    "VfsVerityEnableResult",
]
