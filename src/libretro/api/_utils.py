# pyright: reportPrivateUsage=false
# Some of these functions and type declarations
# rely on `ctypes` APIs that are technically private.
# However, their interfaces are documented and they're part of typeshed.

from __future__ import annotations

import ctypes
import mmap
import struct
import sys
from _ctypes import CFuncPtr
from collections.abc import Buffer, Generator, Iterator, Sized
from contextlib import contextmanager
from copy import deepcopy
from ctypes import (
    POINTER,
    Array,
    _Pointer,
    addressof,
    c_char_p,
    c_int,
    c_ssize_t,
    c_ubyte,
    c_uint8,
    c_void_p,
    cast,
    py_object,
    pythonapi,
    sizeof,
)
from os import PathLike
from typing import TYPE_CHECKING, Any, Literal, Protocol, overload, override

from libretro.ctypes import TypedPointer

if TYPE_CHECKING:
    from ctypes import _CData, _CDataType, _CVoidConstPLike

    from _typeshed import DataclassInstance

MAX_POINTER_VALUE = (1 << (struct.calcsize("P") * 8)) - 1


def address(
    ptr: c_void_p | c_char_p | int | _Pointer[Any] | CFuncPtr | TypedPointer[Any] | bytes | None,
) -> int:
    """
    Return the address of the given pointer as an integer.
    If the input is already an integer, return it as-is.

    :param ptr: A pointer, a C function pointer, an :class:`int` address, :class:`bytes`, or :obj:`None`.
    :return: The address of the pointer as an integer, or 0 if ``ptr`` is :obj:`None` or a ``NULL`` pointer.
    :raises ValueError: If ``ptr`` is an integer but not a valid pointer address.
    :raises TypeError: If ``ptr`` is not one of the expected types.
    """
    match ptr:
        case None:
            return 0
        case int() if 0 <= ptr <= MAX_POINTER_VALUE:
            return ptr
        case int():
            raise ValueError(f"Expected an int between 0 and {MAX_POINTER_VALUE}, got {ptr}")
        case bytes():
            return cast(c_char_p(ptr), c_void_p).value or 0
        case c_void_p():
            return ptr.value or 0
        case c_char_p() | _Pointer() | CFuncPtr():
            return cast(ptr, c_void_p).value or 0
        case _:
            raise TypeError(f"Expected a pointer type or int, got {type(ptr).__name__}")


@overload
def as_bytes(value: str | bytes) -> bytes: ...


@overload
def as_bytes(value: None) -> None: ...


def as_bytes(value: str | bytes | None) -> bytes | None:
    if isinstance(value, str):
        return value.encode("utf-8")
    return value


def is_zeroed(struct: _CData | _CDataType) -> bool:
    """Return :obj:`True` if the given :mod:`ctypes` type is zeroed (all bytes are zero)."""
    view = memoryview_at(addressof(struct), sizeof(struct), True)

    return not any(view)


def from_zero_terminated[T: _CData](ptr: _Pointer[T] | None) -> Iterator[T]:
    """
    Return an iterator that yields items from a zero-terminated array of :mod:`ctypes` types.
    The iterator will stop when it encounters an item that is zeroed (all bytes are zero).
    If no such item exists, the behavior is undefined.

    The iterator will be empty if ``ptr`` is :obj:`None` or a ``NULL`` pointer.
    """
    if ptr:
        i = 0
        while not is_zeroed(ptr[i]):
            yield ptr[i]
            i += 1


class NullPointerToNoneMixin:
    @override
    def __getattribute__(self, name: str) -> Any:
        result = object.__getattribute__(self, name)

        if isinstance(result, (CFuncPtr, _Pointer, c_void_p)) and address(result) == 0:  # type: ignore
            # ctypes doesn't implicitly convert NULL pointer objects to None except for bytes/c_char_p
            return None

        return result  # pyright: ignore[reportUnknownVariableType]

    @override
    def __setattr__(self: DataclassInstance, name: str, value: Any) -> None:
        if value is None:
            if field := self.__dataclass_fields__.get(name):
                if args := getattr(field.type, "__args__", None):
                    if issubclass(args[0], CFuncPtr):
                        value = args[0]()

                # If we're setting a function pointer field to None,
                # create an empty one instead and use that

            # Don't want to check against CField at runtime,
            # as it wasn't exposed until Python 3.14

        return object.__setattr__(self, name, value)


MemoDict = dict[int, Any] | None


@overload
def deepcopy_array(array: None, length: int, memo: MemoDict) -> None: ...


@overload
def deepcopy_array[T: _CDataType](
    array: _Pointer[T] | Array[T], length: int, memo: MemoDict = None
) -> Array[T] | None: ...
@overload
def deepcopy_array[T: _CDataType](array: Array[T], length: MemoDict = None) -> Array[T] | None: ...


def deepcopy_array[T: _CDataType](
    array: _Pointer[T] | Array[T] | None, length: int | MemoDict = None, memo: MemoDict = None
) -> Array[T] | None:
    if not array:
        return None

    match array, length, memo:
        case Array(), dict() | None, None:
            arraylength = len(array)
            array_type = array._type_ * arraylength
            memodict = length
        case Array(), int(length), _ if length > len(array):
            raise ValueError(f"Expected length to be at most {len(array)}, got {length}")
        case Array(), int(length), dict() | None:
            arraylength = length
            array_type = array._type_ * arraylength
            memodict = memo
        case _Pointer(), int(length), dict() | None:
            arraylength = length
            array_type = array._type_ * arraylength
            memodict = memo
        case _:
            raise TypeError(f"Invalid arguments: {array}, {length}, {memo}")

    return array_type(*(deepcopy(array[i], memodict) for i in range(arraylength)))


@overload
def deepcopy_buffer(ptr: None | Literal[0], size: int) -> Array[c_uint8]: ...


@overload
def deepcopy_buffer(ptr: c_void_p | int, size: int) -> Array[c_uint8] | None: ...


def deepcopy_buffer(ptr: c_void_p | int | None, size: int) -> Array[c_uint8] | None:
    """
    Copy a buffer.

    :param ptr: The buffer's first byte.
    :param size: Size of the buffer, in bytes.
    :return: The copy, or :obj:`None` if ``ptr`` is ``NULL`` or ``size`` is 0.
        ``void *`` fields reject arrays, so :func:`~ctypes.cast` it before storing it in one.
        The pointer keeps the copy alive.
    :raises TypeError: If ``ptr`` isn't a ``void *`` or an address.
    """
    if ptr is not None and not isinstance(ptr, (c_void_p, int)):
        raise TypeError(f"Expected c_void_p or int, got {type(ptr).__name__}")

    if not ptr:
        return None

    if not size:
        return None

    address = ptr if isinstance(ptr, int) else ptr.value

    if not address:
        return None

    array_type = c_uint8 * size
    existing_buffer = memoryview_at(address, size, True)
    return array_type.from_buffer_copy(existing_buffer)


def deepcopy_plane(
    plane: _Pointer[c_uint8], stride: int, row_bytes: int, rows: int
) -> _Pointer[c_uint8]:
    """
    Copy one plane of an image, reading no further than the end of its last row.

    :param plane: The plane's first byte.
    :param stride: Distance between the starts of adjacent rows, in bytes.
    :param row_bytes: Bytes used in each row.
    :param rows: Number of rows.
    :return: A pointer that owns the copy,
        or a ``NULL`` pointer if ``plane`` is ``NULL`` or empty.
    """
    if not plane or not row_bytes or not rows:
        return POINTER(c_uint8)()

    buffer = deepcopy_buffer(address(plane), stride * (rows - 1) + row_bytes)
    if buffer is None:
        return POINTER(c_uint8)()

    return cast(buffer, POINTER(c_uint8))


@contextmanager
def mmap_file(
    path: str | bytes | PathLike[str] | PathLike[bytes], mode: str = "rb"
) -> Generator[memoryview[int]]:
    with open(path, mode, buffering=0) as f:
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY) as m:
            view = memoryview(m)
            try:
                yield view
            finally:
                view.release()
            # If we don't release the memoryview manually,
            # we'll get a BufferError when the context manager exits
        f.close()


class SizedBuffer(Sized, Buffer, Protocol):
    pass


def addressof_buffer(buffer: SizedBuffer) -> int:
    array_type = c_ubyte * len(buffer)
    buffer_array = array_type.from_buffer(buffer)

    return ctypes.addressof(buffer_array)


if sys.version_info >= (3, 14):
    from ctypes import memoryview_at
else:
    # ctypes.memoryview_at was added in Python 3.14,
    # so we need to define it ourselves for older versions.
    # Taken from https://stackoverflow.com/a/72968176/1089957
    pythonapi.PyMemoryView_FromMemory.argtypes = (c_char_p, c_ssize_t, c_int)
    pythonapi.PyMemoryView_FromMemory.restype = py_object

    def memoryview_at(
        address: _CVoidConstPLike,
        size: int,
        readonly: bool = False,
    ) -> memoryview[int]:
        match address:
            case int():
                ptr = c_char_p(address)
            case c_char_p() | bytes():
                ptr = address
            case c_void_p() | _Pointer():
                ptr = cast(address, c_char_p)  # pyright: ignore[reportUnknownArgumentType]
            case Array():
                ptr = c_char_p(addressof(address))
            case _:
                ptr = cast(address, c_char_p)

        flags = 0x100 if readonly else 0x200
        return pythonapi.PyMemoryView_FromMemory(ptr, size, flags)

    # PyMemoryView_FromMemory's first argument is a char*,
    # so we need to cast our address to a char* before passing it.


if TYPE_CHECKING:

    class c_uintptr(ctypes._SimpleCData[int]):
        pass

else:
    if struct.calcsize("P") == struct.calcsize("Q"):
        c_uintptr = ctypes.c_uint64
    elif struct.calcsize("P") == struct.calcsize("I"):
        c_uintptr = ctypes.c_uint32
    else:

        class c_uintptr(ctypes._SimpleCData[int]):
            # Weird pointer size, but who am I to judge?
            _type_ = "P"


__all__ = [
    "address",
    "as_bytes",
    "is_zeroed",
    "from_zero_terminated",
    "deepcopy_array",
    "deepcopy_buffer",
    "deepcopy_plane",
    "mmap_file",
    "addressof_buffer",
    "memoryview_at",
    "c_uintptr",
    "MAX_POINTER_VALUE",
    "NullPointerToNoneMixin",
]
