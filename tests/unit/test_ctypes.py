"""
Behaviour tests for :mod:`libretro.ctypes`.

These tests assert that the ``ctypes`` refinement layer
(``TypedPointer``, ``TypedArray``, ``TypedFunctionPointer``, ``Pointer``,
and ``c_void_ptr``) behaves identically to the underlying ``ctypes``
factories that it erases to at runtime.

Tests marked ``typecheck`` also cover static types.
Pyright checks each ``assert_type`` call,
and pytest-assert-type checks it at runtime.
"""

from __future__ import annotations

import operator
from ctypes import (
    CFUNCTYPE,
    POINTER,
    ArgumentError,
    Array,
    Structure,
    Union,
    c_bool,
    c_char,
    c_char_p,
    c_double,
    c_float,
    c_int,
    c_int32,
    c_size_t,
    c_uint8,
    c_uint32,
    c_void_p,
    cast,
    create_string_buffer,
    pointer,
)
from dataclasses import dataclass
from typing import assert_type

import pytest

from libretro.ctypes import (
    CFloatArg,
    CIntArg,
    CStringArg,
    Pointer,
    TypedArray,
    TypedFunctionPointer,
    TypedPointer,
    c_void_ptr,
)


def ident[T](t: T) -> T:
    return t


@dataclass(init=False)
class Arrays(Structure):
    """Array fields, declared as in :mod:`libretro.api` structures."""

    ints: TypedArray[c_int]
    uints: TypedArray[c_uint32]
    sizes: TypedArray[c_size_t]
    floats: TypedArray[c_float]
    doubles: TypedArray[c_double]
    arrays: TypedArray[TypedArray[c_int]]
    pointers: TypedArray[Pointer[c_int]]
    typed_pointers: TypedArray[TypedPointer[c_int]]
    bools: TypedArray[c_bool]
    chars: TypedArray[TypedArray[c_char]]  # A flat c_char array field reads as bytes
    strings: TypedArray[c_char_p]
    addresses: TypedArray[c_void_p]
    handles: TypedArray[c_void_ptr]

    _fields_ = (
        ("ints", c_int * 2),
        ("uints", c_uint32 * 2),
        ("sizes", c_size_t * 2),
        ("floats", c_float * 2),
        ("doubles", c_double * 2),
        ("arrays", c_int * 2 * 2),
        ("pointers", POINTER(c_int) * 2),
        ("typed_pointers", POINTER(c_int) * 2),
        ("bools", c_bool * 2),
        ("chars", c_char * 2 * 1),
        ("strings", c_char_p * 2),
        ("addresses", c_void_p * 2),
        ("handles", c_void_ptr * 2),
    )


def test_c_void_ptr_is_c_void_p_subclass() -> None:
    """Anywhere a ``c_void_p`` works, a ``c_void_ptr`` should too."""
    assert issubclass(c_void_ptr, c_void_p)
    assert isinstance(c_void_ptr(0), c_void_p)


def test_c_void_ptr_repr_uses_hex() -> None:
    assert repr(c_void_ptr(0x1234)) == "c_void_ptr(0x1234)"


def test_c_void_ptr_repr_uses_null() -> None:
    assert repr(c_void_ptr(0)) == "c_void_ptr(NULL)"


def test_c_void_ptr_value_round_trips() -> None:
    """``value`` returns the integer assigned at construction time."""
    ptr = c_void_ptr(0xDEADBEEF)
    assert ptr.value == 0xDEADBEEF


def test_typed_pointer_resolves_to_POINTER_at_runtime() -> None:
    """``TypedPointer[X]`` and ``POINTER(X)`` are the same factory."""
    assert TypedPointer[c_int] is POINTER(c_int)


def test_pointer_resolves_to_POINTER_at_runtime() -> None:
    """``Pointer[X]`` is the cached ``POINTER(X)`` factory."""
    assert Pointer[c_int] is POINTER(c_int)


def test_typed_pointer_indexes_primitives_back_to_python_ints() -> None:
    arr = (c_int * 3)(10, 20, 30)
    p = cast(arr, TypedPointer[c_int])
    assert p[0] == 10
    assert p[2] == 30
    p[0] = 99
    assert arr[0] == 99


def test_typed_pointer_to_struct_returns_struct_instance() -> None:
    class Pt(Structure):
        _fields_ = (("x", c_int), ("y", c_int))

    pts = (Pt * 2)(Pt(7, 8), Pt(13, 21))
    pp = cast(pts, TypedPointer[Pt])
    assert pp[1].x == 13
    assert pp[1].y == 21


@pytest.mark.typecheck
def test_typed_pointer_to_chars_is_typed_as_bytes() -> None:
    p = cast(create_string_buffer(b"hi"), TypedPointer[c_char])
    assert_type(p[0], bytes)
    assert_type(p[0:2], bytes)


@pytest.mark.typecheck
def test_typed_pointer_to_char_pointers_is_typed_as_optional_bytes() -> None:
    p = cast((c_char_p * 2)(b"a", None), TypedPointer[c_char_p])
    assert_type(p[0], bytes | None)
    assert_type(p[0:2], list[bytes | None])
    assert p[1] is None


@pytest.mark.typecheck
def test_typed_pointer_to_void_pointers_is_typed_as_optional_int() -> None:
    p = cast((c_void_p * 2)(0x10, None), TypedPointer[c_void_p])
    assert_type(p[0], int | None)
    assert_type(p[0:2], list[int | None])
    assert p[1] is None


@pytest.mark.typecheck
def test_typed_pointer_to_primitive_subclasses_keeps_its_element_type() -> None:
    """``ctypes`` doesn't convert subclasses of primitive types."""
    p = cast((c_void_ptr * 1)(0x10), TypedPointer[c_void_ptr])
    assert_type(p[0], c_void_ptr)
    assert_type(p[0:1], list[c_void_ptr])


def test_typed_array_is_ctypes_Array_at_runtime() -> None:
    assert TypedArray is Array


def test_typed_array_iteration_yields_python_ints() -> None:
    a = (c_int * 4)(1, 2, 3, 4)
    assert list(a) == [1, 2, 3, 4]


def test_typed_array_slicing_returns_list_of_python_primitives() -> None:
    a = (c_int * 4)(1, 2, 3, 4)
    sliced = a[1:3]
    assert sliced == [2, 3]
    assert isinstance(sliced, list)


def test_typed_array_setitem_accepts_python_primitive() -> None:
    a = (c_int * 2)(0, 0)
    a[0] = 42
    assert a[0] == 42


def test_typed_array_setitem_accepts_ctypes_primitive() -> None:
    a = (c_int * 2)(0, 0)
    a[1] = c_int(99)
    assert a[1] == 99


@pytest.mark.typecheck
def test_typed_array_of_integers_is_typed_as_int() -> None:
    a = Arrays()
    assert_type(a.ints[0], int)
    assert_type(a.uints[0], int)
    assert_type(a.sizes[0], int)
    assert_type(a.uints[:], list[int])


@pytest.mark.typecheck
def test_typed_array_of_reals_is_typed_as_float() -> None:
    a = Arrays()
    assert_type(a.floats[0], float)
    assert_type(a.doubles[0], float)
    assert_type(a.floats[:], list[float])


@pytest.mark.typecheck
def test_typed_array_of_arrays_keeps_its_element_type() -> None:
    a = Arrays()
    assert_type(a.arrays[0], TypedArray[c_int])
    assert_type(a.arrays[:], list[TypedArray[c_int]])


@pytest.mark.typecheck
def test_typed_array_of_pointers_keeps_its_element_type() -> None:
    a = Arrays()
    assert_type(a.pointers[0], Pointer[c_int])
    assert_type(a.pointers[:], list[Pointer[c_int]])
    assert_type(a.typed_pointers[0], TypedPointer[c_int])
    assert_type(a.typed_pointers[:], list[TypedPointer[c_int]])


@pytest.mark.typecheck
def test_typed_array_of_bools_is_typed_as_bool() -> None:
    a = Arrays()
    assert_type(a.bools[0], bool)
    assert_type(a.bools[:], list[bool])
    assert_type(list(a.bools), list[bool])


@pytest.mark.typecheck
def test_typed_array_of_chars_is_typed_as_bytes() -> None:
    chars = Arrays().chars[0]
    assert_type(chars[0], bytes)
    assert_type(chars[:], bytes)
    assert_type(list(chars), list[bytes])


@pytest.mark.typecheck
def test_typed_array_of_char_pointers_is_typed_as_optional_bytes() -> None:
    a = Arrays()
    assert_type(a.strings[0], bytes | None)
    assert_type(a.strings[:], list[bytes | None])
    assert_type(list(a.strings), list[bytes | None])


@pytest.mark.typecheck
def test_typed_array_of_void_pointers_is_typed_as_optional_int() -> None:
    a = Arrays()
    assert_type(a.addresses[0], int | None)
    assert_type(a.addresses[:], list[int | None])
    assert_type(list(a.addresses), list[int | None])


@pytest.mark.typecheck
def test_typed_array_of_primitive_subclasses_keeps_its_element_type() -> None:
    """``ctypes`` doesn't convert subclasses of primitive types."""
    a = Arrays()
    assert_type(a.handles[0], c_void_ptr)
    assert_type(a.handles[:], list[c_void_ptr])
    assert_type(list(a.handles), list[c_void_ptr])


def test_typed_array_slice_assignment_accepts_any_element_type() -> None:
    a = Arrays()
    five = cast((c_int * 1)(5), TypedPointer[c_int])
    a.pointers[0:1] = [five]
    a.typed_pointers[0:1] = [five]
    a.bools[0:1] = [c_bool(True)]
    assert a.pointers[0][0] == 5
    assert a.typed_pointers[0][0] == 5
    assert a.bools[0] is True


def test_typed_array_setitem_accepts_python_values() -> None:
    a = Arrays()
    a.ints[0] = -5
    a.uints[0:2] = [1, 2]
    a.floats[0] = 1.5
    a.doubles[0:2] = [2, 2.5]
    a.bools[0] = True
    a.chars[0][0:2] = b"hi"
    a.chars[0][1] = b"o"
    a.strings[0] = b"a"
    a.strings[1] = None
    a.addresses[0] = 0x1234
    a.handles[0] = 0x5678
    a.handles[1] = None
    a.pointers[0] = None
    a.typed_pointers[0:1] = [None]
    a.typed_pointers[1] = pointer(c_int(7))

    assert a.ints[0] == -5
    assert a.uints[:] == [1, 2]
    assert a.floats[0] == 1.5
    assert a.doubles[:] == [2.0, 2.5]
    assert a.bools[0]
    assert a.chars[0][:] == b"ho"
    assert a.strings[:] == [b"a", None]
    assert a.addresses[0] == 0x1234
    assert a.handles[0].value == 0x5678
    assert not a.pointers[0]
    assert not a.typed_pointers[0]
    assert a.typed_pointers[1][0] == 7


def test_typed_function_pointer_resolves_to_CFUNCTYPE_at_runtime() -> None:
    assert TypedFunctionPointer[c_int, [c_int]] == CFUNCTYPE(c_int, c_int)


def test_typed_function_pointer_bool_return_converts_to_python_bool() -> None:
    as_bool = TypedFunctionPointer[c_bool, [CIntArg[c_int]]](ident)
    assert as_bool(0) is False
    assert as_bool(42) is True


def test_typed_function_pointer_int_return_converts_to_python_int() -> None:
    add = TypedFunctionPointer[c_int, [CIntArg[c_int], CIntArg[c_int]]](operator.add)
    assert add(2, 3) == 5


def test_typed_function_pointer_bytes_return_converts_to_python_bytes() -> None:
    echo = TypedFunctionPointer[c_char_p, [CStringArg]](ident)
    assert echo(b"hello") == b"hello"


def test_typed_function_pointer_void_return_is_none() -> None:
    noop = TypedFunctionPointer[None, []](lambda: None)
    assert noop() is None


def test_typed_function_pointer_int_param_accepts_what_ctypes_accepts() -> None:
    class Index:
        def __index__(self) -> int:
            return 7

    class Boxed:
        def __init__(self, value: int) -> None:
            self._as_parameter_ = c_int(value)

    echo = TypedFunctionPointer[c_int, [CIntArg[c_int]]](ident)
    assert echo(5) == 5
    assert echo(True) == 1
    assert echo(Index()) == 7
    assert echo(c_int(8)) == 8
    assert echo(Boxed(9)) == 9


def test_typed_function_pointer_int_param_rejects_what_ctypes_rejects() -> None:
    """
    Each ignored line must stay a type error;
    pyright warns about an ignore that suppresses nothing.
    """

    class Int:
        def __int__(self) -> int:
            return 7

    echo = TypedFunctionPointer[c_int, [CIntArg[c_int]]](ident)
    with pytest.raises(ArgumentError):
        echo(1.5)  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(ArgumentError):
        echo(Int())  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(ArgumentError):
        echo(c_uint8(1))  # pyright: ignore[reportCallIssue, reportArgumentType]


def test_typed_function_pointer_float_param_accepts_what_ctypes_accepts() -> None:
    class Index:
        def __index__(self) -> int:
            return 7

    class Real:
        def __float__(self) -> float:
            return 2.5

    class Boxed:
        def __init__(self, value: float) -> None:
            self._as_parameter_ = c_double(value)

    echo = TypedFunctionPointer[c_double, [CFloatArg[c_double]]](ident)
    assert echo(1.5) == 1.5
    assert echo(2) == 2.0
    assert echo(Index()) == 7.0
    assert echo(Real()) == 2.5
    assert echo(c_double(3.5)) == 3.5
    assert echo(Boxed(4.5)) == 4.5


def test_typed_function_pointer_float_param_rejects_what_ctypes_rejects() -> None:
    """
    Each ignored line must stay a type error;
    pyright warns about an ignore that suppresses nothing.
    """
    echo = TypedFunctionPointer[c_double, [CFloatArg[c_double]]](ident)
    with pytest.raises(ArgumentError):
        echo(c_float(1.5))  # pyright: ignore[reportCallIssue, reportArgumentType]


def test_typed_function_pointer_string_param_accepts_what_ctypes_accepts() -> None:
    class Boxed[T]:
        def __init__(self, value: T) -> None:
            self._as_parameter_ = value

    received: list[object] = []

    def record(value: object) -> None:
        received.append(value)

    # A None return, since returning bytes to a char * leaks
    sink = TypedFunctionPointer[None, [CStringArg]](record)
    buffer = create_string_buffer(b"d")
    chars = cast(buffer, TypedPointer[c_char])
    sink(b"a")
    sink(c_char_p(b"b"))
    sink(Boxed(c_char_p(b"c")))
    sink(buffer)
    sink(Boxed(buffer))
    sink(chars)
    sink(Boxed(chars))
    assert received == [b"a", b"b", b"c", b"d", b"d", b"d", b"d"]


def test_typed_function_pointer_string_param_rejects_what_ctypes_rejects() -> None:
    """
    Each ignored line must stay a type error;
    pyright warns about an ignore that suppresses nothing.
    """

    class Text:
        def __bytes__(self) -> bytes:
            return b"a"

    def ignore(_: object) -> None:
        pass

    sink = TypedFunctionPointer[None, [CStringArg]](ignore)
    with pytest.raises(ArgumentError):
        sink(c_char(b"a"))  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(ArgumentError):
        sink(Text())  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(ArgumentError):
        sink((c_uint8 * 1)())  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(ArgumentError):
        sink(pointer(c_uint8(0)))  # pyright: ignore[reportCallIssue, reportArgumentType]


def test_as_parameter_protocol_accepts_user_type() -> None:
    """Classes that implement ``_as_parameter_`` work as a CFUNCTYPE arg."""

    class Boxed:
        def __init__(self, value: int) -> None:
            self._as_parameter_ = c_int(value)

    echo = CFUNCTYPE(c_int, c_int)(ident)
    assert echo(Boxed(42)) == 42
    # The Protocol declaration exists for typing; we exercise it
    # structurally rather than via isinstance.
    assert hasattr(Boxed(0), "_as_parameter_")


def test_typed_pointer_float_round_trip() -> None:
    arr = (c_float * 2)(1.5, 2.5)
    p = cast(arr, TypedPointer[c_float])
    assert p[0] == 1.5
    p[0] = -3.25
    assert arr[0] == -3.25


def test_typed_pointer_uint8_round_trip() -> None:
    arr = (c_uint8 * 4)(0xAA, 0xBB, 0xCC, 0xDD)
    p = cast(arr, TypedPointer[c_uint8])
    assert p[0] == 0xAA
    assert p[3] == 0xDD


def test_pointer_factory_caches_across_subscript_styles() -> None:
    """Both ``Pointer[T]`` and ``TypedPointer[T]`` resolve to the same cached factory."""
    assert Pointer[c_int32] is TypedPointer[c_int32]


def test_typed_pointer_setitem_accepts_none() -> None:
    strings = cast((c_char_p * 1)(b"a"), TypedPointer[c_char_p])
    pointers = cast((POINTER(c_int) * 1)(pointer(c_int(1))), TypedPointer[TypedPointer[c_int]])
    strings[0] = None
    pointers[0] = None
    assert strings[0] is None
    assert not pointers[0]


def test_typed_pointer_setitem_accepts_python_values() -> None:
    class Number(Union):
        _fields_ = (("i", c_int), ("f", c_float))

    chars = cast(create_string_buffer(b"hi"), TypedPointer[c_char])
    addresses = cast((c_void_p * 2)(), TypedPointer[c_void_p])
    handles = cast((c_void_ptr * 2)(), TypedPointer[c_void_ptr])
    numbers = cast((Number * 1)(), TypedPointer[Number])
    chars[0] = b"y"
    chars[1] = ord("o")
    addresses[0] = 0x10
    addresses[1] = None
    handles[0] = c_void_ptr(0x20)
    handles[1] = 0x30
    numbers[0] = Number(i=5)
    assert chars[0:2] == b"yo"
    assert addresses[0:2] == [0x10, None]
    assert [handles[0].value, handles[1].value] == [0x20, 0x30]
    assert numbers[0].i == 5


def test_typed_pointer_setitem_rejects_what_ctypes_rejects() -> None:
    """
    Each ignored line must stay a type error;
    pyright warns about an ignore that suppresses nothing.
    """
    ints = cast((c_int * 1)(), TypedPointer[c_int])
    floats = cast((c_float * 1)(), TypedPointer[c_float])
    strings = cast((c_char_p * 1)(), TypedPointer[c_char_p])
    chars = cast(create_string_buffer(1), TypedPointer[c_char])
    addresses = cast((c_void_p * 1)(), TypedPointer[c_void_p])
    handles = cast((c_void_ptr * 1)(), TypedPointer[c_void_ptr])
    with pytest.raises(TypeError):
        ints[0] = 1.5  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        ints[0] = c_uint8(1)  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        floats[0] = c_double(1)  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        strings[0] = c_char(b"a")  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        chars[0] = "a"  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        addresses[0] = 1.5  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        handles[0] = c_void_p(1)  # pyright: ignore[reportCallIssue, reportArgumentType]


def test_item_assignment_rejects_as_parameter() -> None:
    """
    ``ctypes`` reads ``_as_parameter_`` only for function arguments.

    Each ignored line must stay a type error;
    pyright warns about an ignore that suppresses nothing.
    """

    class Boxed[T]:
        def __init__(self, value: T) -> None:
            self._as_parameter_ = value

    a = Arrays()
    ints = cast((c_int * 1)(), TypedPointer[c_int])
    strings = cast((c_char_p * 1)(), TypedPointer[c_char_p])
    with pytest.raises(TypeError):
        a.ints[0] = Boxed(c_int(1))  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        a.uints[0:1] = [Boxed(c_uint32(1))]  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        a.pointers[0] = Boxed(pointer(c_int(1)))  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        ints[0] = Boxed(c_int(1))  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(TypeError):
        strings[0] = Boxed(c_char_p(b"a"))  # pyright: ignore[reportCallIssue, reportArgumentType]

    # c_bool takes any object, so ctypes stores the box's truthiness
    a.bools[0] = Boxed(c_bool(False))  # pyright: ignore[reportCallIssue, reportArgumentType]
    assert a.bools[0]
