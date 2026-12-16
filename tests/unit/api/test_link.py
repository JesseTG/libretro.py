"""Unit tests for :mod:`libretro.api.link`."""

from __future__ import annotations

import copy
import gc
from ctypes import (
    addressof,
    byref,
    c_size_t,
    c_uint,
    c_uint8,
    c_uint32,
    c_uint64,
    cast,
    memmove,
    pointer,
    string_at,
)

import pytest

from libretro.api import (
    RETRO_LINK_BROADCAST,
    RETRO_LINK_INTERFACE_VERSION,
    RETRO_LINK_MAX_PAYLOAD,
    RETRO_LINK_UNBOUNDED,
    LinkInterfaceFlags,
    LinkPortFlags,
    LinkProtocol,
    LinkWakeFlags,
    retro_link_advance_multi_t,
    retro_link_advance_t,
    retro_link_attach_t,
    retro_link_detach_t,
    retro_link_interface,
    retro_link_peek_t,
    retro_link_peers_t,
    retro_link_port,
    retro_link_port_info,
    retro_link_recv_t,
    retro_link_send_t,
    retro_link_wait,
)
from libretro.api._utils import address, from_zero_terminated
from libretro.ctypes import TypedPointer, c_void_ptr

# Each has a bit past the low 32, to catch a tick that is cut short
TICK_A = 1 << 40
TICK_B = 1 << 41
TICK_C = 1 << 42


def _port_infos() -> list[retro_link_port_info]:
    return [
        retro_link_port_info(0, LinkProtocol.GB_SIO, b"Link Cable", 1 << 22, 2),
        retro_link_port_info(
            port=1,
            protocol_id=LinkProtocol.ETHERNET,
            desc=b"Network Adapter",
            clock_rate=TICK_A,
            flags=LinkPortFlags.SHARED_MEDIUM,
            idle_ticks=TICK_B,
        ),
    ]


def _listed_ports(interface: retro_link_interface) -> list[retro_link_port_info]:
    return [port[0] for port in from_zero_terminated(interface.ports)]


def _handle(number: int = 7) -> TypedPointer[retro_link_port]:
    return cast(pointer(retro_link_port(number)), TypedPointer[retro_link_port])


def test_constants() -> None:
    assert RETRO_LINK_INTERFACE_VERSION == 1
    assert RETRO_LINK_MAX_PAYLOAD == 4096
    assert RETRO_LINK_UNBOUNDED == 0xFFFF_FFFF_FFFF_FFFF
    assert RETRO_LINK_BROADCAST == 0xFF


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        (LinkWakeFlags.NONE, 0),
        (LinkWakeFlags.MESSAGE, 1),
        (LinkWakeFlags.TOPOLOGY, 2),
        (LinkWakeFlags.DETACHED, 4),
        (LinkPortFlags.SHARED_MEDIUM, 1),
        (LinkInterfaceFlags.SAVE_IN_ADVANCE, 1),
    ],
)
def test_flag_values(flag: LinkWakeFlags | LinkPortFlags | LinkInterfaceFlags, value: int) -> None:
    assert flag.value == value


@pytest.mark.parametrize(
    ("protocol", "value"),
    [
        (LinkProtocol.ETHERNET, b"ethernet"),
        (LinkProtocol.GB_SIO, b"gb-sio"),
        (LinkProtocol.GBA_JOY, b"gba-joy"),
        (LinkProtocol.GBA_SIO, b"gba-sio"),
        (LinkProtocol.GBC_IR, b"gbc-ir"),
        (LinkProtocol.GG_EXT, b"gg-ext"),
        (LinkProtocol.JAG_UART, b"jag-uart"),
        (LinkProtocol.LYNX_COMLYNX, b"lynx-comlynx"),
        (LinkProtocol.NGP_SIO, b"ngp-sio"),
        (LinkProtocol.PS2_ILINK_1394, b"ps2-ilink-1394"),
        (LinkProtocol.PSX_SIO, b"psx-sio"),
        (LinkProtocol.SATURN_SCI, b"saturn-sci"),
        (LinkProtocol.VB_COMM, b"vb-comm"),
        (LinkProtocol.VMU_SIO, b"vmu-sio"),
        (LinkProtocol.WS_SIO, b"ws-sio"),
    ],
)
def test_link_protocol_is_its_id(protocol: LinkProtocol, value: bytes) -> None:
    assert protocol == value
    assert retro_link_port_info(protocol_id=protocol).protocol_id == value


def test_retro_link_port_info_defaults() -> None:
    info = retro_link_port_info()
    assert info.port == 0
    assert info.protocol_id is None
    assert info.desc is None
    assert info.clock_rate == 0
    assert info.max_ports == 0
    assert info.flags == 0
    assert info.idle_ticks == 0


def test_retro_link_port_info_kwarg_init() -> None:
    info = retro_link_port_info(
        port=1,
        protocol_id=b"custom",
        desc=b"Port",
        clock_rate=TICK_A,
        max_ports=4,
        flags=LinkPortFlags.SHARED_MEDIUM,
        idle_ticks=TICK_B,
    )
    assert info.port == 1
    assert info.protocol_id == b"custom"
    assert info.desc == b"Port"
    assert info.clock_rate == TICK_A
    assert info.max_ports == 4
    assert info.flags == LinkPortFlags.SHARED_MEDIUM
    assert info.idle_ticks == TICK_B


def test_retro_link_port_info_deepcopy() -> None:
    for info in _port_infos():
        dup = copy.deepcopy(info)
        assert dup is not info
        assert dup == info


def test_retro_link_wait_defaults() -> None:
    wait = retro_link_wait()
    assert wait.handle is None
    assert wait.local_tick == 0
    assert wait.safe_tick == 0
    assert wait.request_tick == 0
    assert wait.grant == 0
    assert wait.wake_flags == LinkWakeFlags.NONE


def test_retro_link_wait_deepcopy_keeps_the_handle() -> None:
    handle = _handle()
    wait = retro_link_wait(
        handle=handle,
        local_tick=TICK_A,
        safe_tick=TICK_B,
        request_tick=TICK_C,
        grant=RETRO_LINK_UNBOUNDED,
        wake_flags=LinkWakeFlags.DETACHED,
    )
    dup = copy.deepcopy(wait)

    assert dup is not wait
    assert address(dup.handle) == address(handle)
    assert (dup.local_tick, dup.safe_tick, dup.request_tick) == (TICK_A, TICK_B, TICK_C)
    assert dup.grant == RETRO_LINK_UNBOUNDED
    assert dup.wake_flags == LinkWakeFlags.DETACHED


def test_retro_link_interface_defaults() -> None:
    interface = retro_link_interface()
    assert interface.interface_version == 0
    assert interface.ports is None
    assert interface.flags == 0
    assert interface.attach is None
    assert interface.detach is None
    assert interface.peers is None
    assert interface.send_msg is None
    assert interface.recv_msg is None
    assert interface.advance is None
    assert interface.advance_multi is None
    assert interface.peek is None


def test_retro_link_interface_init_from_a_list() -> None:
    interface = retro_link_interface(RETRO_LINK_INTERFACE_VERSION, _port_infos())
    gc.collect()  # The interface must keep the list alive by itself

    assert interface.ports is not None
    assert interface.ports[0][0] == _port_infos()[0]
    assert interface.ports[1][0] == _port_infos()[1]
    assert not interface.ports[2]


def test_retro_link_interface_init_from_an_empty_list() -> None:
    interface = retro_link_interface(ports=[])
    assert interface.ports is not None
    assert not interface.ports[0]


def test_retro_link_interface_init_from_an_array_or_pointer() -> None:
    info = retro_link_port_info(port=5)
    array = (TypedPointer[retro_link_port_info] * 2)(pointer(info))
    array_pointer = cast(array, TypedPointer[TypedPointer[retro_link_port_info]])

    for ports in (array, array_pointer):
        interface = retro_link_interface(ports=ports)
        assert [port.port for port in _listed_ports(interface)] == [5]


def test_retro_link_interface_deepcopy_copies_the_port_list() -> None:
    interface = retro_link_interface(
        RETRO_LINK_INTERFACE_VERSION, _port_infos(), LinkInterfaceFlags.SAVE_IN_ADVANCE
    )
    dup = copy.deepcopy(interface)

    assert dup is not interface
    assert dup.interface_version == RETRO_LINK_INTERFACE_VERSION
    assert dup.flags == LinkInterfaceFlags.SAVE_IN_ADVANCE
    assert _listed_ports(dup) == _port_infos()

    _listed_ports(dup)[0].max_ports = 9
    assert _listed_ports(interface)[0].max_ports == 2


def test_retro_link_interface_deepcopy_tells_no_list_from_an_empty_one() -> None:
    assert copy.deepcopy(retro_link_interface()).ports is None

    dup = copy.deepcopy(retro_link_interface(ports=[]))
    assert dup.ports is not None
    assert not dup.ports[0]


def test_retro_link_interface_deepcopy_keeps_the_functions() -> None:
    interface = retro_link_interface(
        attach=retro_link_attach_t(lambda: None),
        detach=retro_link_detach_t(lambda: None),
        peers=retro_link_peers_t(lambda: None),
        send_msg=retro_link_send_t(lambda: None),
        recv_msg=retro_link_recv_t(lambda: None),
        advance=retro_link_advance_t(lambda: None),
        advance_multi=retro_link_advance_multi_t(lambda: None),
        peek=retro_link_peek_t(lambda: None),
    )

    def functions(interface: retro_link_interface) -> list[int]:
        return [
            address(interface.attach),
            address(interface.detach),
            address(interface.peers),
            address(interface.send_msg),
            address(interface.recv_msg),
            address(interface.advance),
            address(interface.advance_multi),
            address(interface.peek),
        ]

    assert all(functions(interface))
    assert functions(copy.deepcopy(interface)) == functions(interface)


def test_attach_returns_a_handle() -> None:
    port = retro_link_port(7)
    calls: list[tuple[int, bytes, int]] = []

    @retro_link_attach_t
    def attach(number: int, protocol_id: bytes, clock_rate: int) -> int:
        calls.append((number, protocol_id, clock_rate))
        return addressof(port)

    handle = attach(1, LinkProtocol.GB_SIO, TICK_A)
    assert address(handle) == addressof(port)
    assert calls == [(1, b"gb-sio", TICK_A)]


def test_attach_may_refuse() -> None:
    @retro_link_attach_t
    def attach(*_: object) -> None:
        return None

    assert not attach(1, LinkProtocol.GB_SIO, TICK_A)


def test_detach_gets_the_handle() -> None:
    detached: list[int] = []

    @retro_link_detach_t
    def detach(handle: TypedPointer[retro_link_port]) -> None:
        detached.append(handle[0].id)

    detach(_handle(7))
    assert detached == [7]


@pytest.mark.parametrize(("index", "peer_count"), [(1, 2), (-1, 0)])
def test_peers_returns_the_index_and_count(index: int, peer_count: int) -> None:
    @retro_link_peers_t
    def peers(handle: TypedPointer[retro_link_port], count: TypedPointer[c_uint]) -> int:
        assert handle
        count[0] = peer_count
        return index

    count = c_uint(99)
    assert peers(_handle(), cast(byref(count), TypedPointer[c_uint])) == index
    assert count.value == peer_count


def test_send_gets_the_payload() -> None:
    sent: list[tuple[int, int, int, bytes]] = []

    @retro_link_send_t
    def send(
        handle: TypedPointer[retro_link_port], tick: int, to: int, buf: c_void_ptr, size: int
    ) -> bool:
        sent.append((handle[0].id, tick, to, string_at(buf, size)))
        return True

    payload = (c_uint8 * 3)(1, 2, 3)
    assert send(_handle(7), TICK_A, RETRO_LINK_BROADCAST, cast(payload, c_void_ptr), 3) is True
    assert sent == [(7, TICK_A, RETRO_LINK_BROADCAST, b"\x01\x02\x03")]


def test_recv_fills_the_buffer() -> None:
    message = b"\x01\x02\x03"

    @retro_link_recv_t
    def recv(
        handle: TypedPointer[retro_link_port],
        tick: TypedPointer[c_uint64],
        sender: TypedPointer[c_uint],
        buf: c_void_ptr,
        size: TypedPointer[c_size_t],
    ) -> bool:
        has_room = size[0] >= len(message)
        size[0] = len(message)
        if has_room:
            tick[0] = TICK_A
            sender[0] = handle[0].id
            memmove(buf, message, len(message))
        return has_room

    tick, sender, buf = c_uint64(), c_uint(), (c_uint8 * 4)()

    def receive(size: c_size_t) -> bool:
        return recv(
            _handle(7),
            cast(byref(tick), TypedPointer[c_uint64]),
            cast(byref(sender), TypedPointer[c_uint]),
            cast(buf, c_void_ptr),
            cast(byref(size), TypedPointer[c_size_t]),
        )

    size = c_size_t(2)
    assert receive(size) is False
    assert size.value == 3
    assert bytes(buf) == b"\x00\x00\x00\x00"

    assert receive(size) is True
    assert (tick.value, sender.value, size.value) == (TICK_A, 7, 3)
    assert bytes(buf) == b"\x01\x02\x03\x00"


def test_advance_returns_the_grant() -> None:
    calls: list[tuple[int, int, int, int]] = []

    @retro_link_advance_t
    def advance(
        handle: TypedPointer[retro_link_port],
        local_tick: int,
        safe_tick: int,
        request_tick: int,
        wake_flags: TypedPointer[c_uint32],
    ) -> int:
        calls.append((handle[0].id, local_tick, safe_tick, request_tick))
        if wake_flags:
            wake_flags[0] = LinkWakeFlags.DETACHED
        return RETRO_LINK_UNBOUNDED

    wake_flags = c_uint32()
    for out in (cast(byref(wake_flags), TypedPointer[c_uint32]), TypedPointer[c_uint32]()):
        assert advance(_handle(7), TICK_A, TICK_B, TICK_C, out) == RETRO_LINK_UNBOUNDED

    assert calls == [(7, TICK_A, TICK_B, TICK_C)] * 2
    assert wake_flags.value == LinkWakeFlags.DETACHED


def test_advance_multi_updates_every_entry() -> None:
    @retro_link_advance_multi_t
    def advance_multi(waits: TypedPointer[TypedPointer[retro_link_wait]], count: int) -> None:
        for i in range(count):
            wait = waits[i][0]
            wait.grant = wait.request_tick
            wait.wake_flags = LinkWakeFlags.MESSAGE

    waits = [retro_link_wait(_handle(), request_tick=tick) for tick in (TICK_A, TICK_B, TICK_C)]
    array = (TypedPointer[retro_link_wait] * 3)(*[pointer(wait) for wait in waits])
    advance_multi(cast(array, TypedPointer[TypedPointer[retro_link_wait]]), 2)

    assert [wait.grant for wait in waits] == [TICK_A, TICK_B, 0]
    assert [wait.wake_flags for wait in waits] == [1, 1, 0]


def test_peek_returns_the_payload() -> None:
    payload = (c_uint8 * 3)(1, 2, 3)

    @retro_link_peek_t
    def peek(
        handle: TypedPointer[retro_link_port],
        tick: TypedPointer[c_uint64],
        sender: TypedPointer[c_uint],
        size: TypedPointer[c_size_t],
    ) -> int:
        tick[0] = TICK_A
        sender[0] = handle[0].id
        size[0] = len(payload)
        return addressof(payload)

    tick, sender, size = c_uint64(), c_uint(), c_size_t()
    message = peek(
        _handle(7),
        cast(byref(tick), TypedPointer[c_uint64]),
        cast(byref(sender), TypedPointer[c_uint]),
        cast(byref(size), TypedPointer[c_size_t]),
    )
    assert address(message) == addressof(payload)
    assert string_at(message, size.value) == b"\x01\x02\x03"
    assert (tick.value, sender.value) == (TICK_A, 7)


def test_peek_may_find_nothing() -> None:
    @retro_link_peek_t
    def peek(*_: object) -> None:
        return None

    assert not peek(
        _handle(),
        TypedPointer[c_uint64](),
        TypedPointer[c_uint](),
        TypedPointer[c_size_t](),
    )
