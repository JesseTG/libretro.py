"""
Types for joining emulated consoles by link cable, infrared, or radio.

A *console* is one core instance, and a *port* is one of its link sockets.
A *bus* is a set of ports that the frontend has joined,
and the other ports on a port's bus are its *peers*.

Each port has its own clock, counted in *ticks*.
When a core *advances* a port it publishes where it is on that clock,
plus a *promise*: the tick before which it will send nothing.
The frontend answers with a *grant*: the tick that the core may run to.

.. seealso::

    :mod:`libretro.drivers`
        libretro.py's drivers, none of which provide a link bus yet.
"""

from collections.abc import Sequence
from copy import deepcopy
from ctypes import (
    POINTER,
    Array,
    Structure,
    c_bool,
    c_char_p,
    c_int,
    c_size_t,
    c_uint,
    c_uint32,
    c_uint64,
    pointer,
)
from dataclasses import dataclass
from enum import Enum, IntFlag
from typing import SupportsIndex

from libretro.api._utils import MemoDict, NullPointerToNoneMixin, from_zero_terminated
from libretro.ctypes import (
    CIntArg,
    CStringArg,
    TypedFunctionPointer,
    TypedPointer,
    c_void_ptr,
)

RETRO_LINK_INTERFACE_VERSION = 1
"""The newest version of :class:`retro_link_interface`."""

RETRO_LINK_MAX_PAYLOAD = 4096
"""The most bytes that one message may hold."""

RETRO_LINK_UNBOUNDED = (1 << 64) - 1
"""
The grant of a port that nothing holds back.

The port isn't attached, is cabled to nothing, or was released by the frontend.
"""

RETRO_LINK_BROADCAST = 0xFF
"""Stands for every peer in the ``to`` argument of :data:`retro_link_send_t`."""

RETRO_LINK_WAKE_NONE = 0
RETRO_LINK_WAKE_MESSAGE = 1 << 0
RETRO_LINK_WAKE_TOPOLOGY = 1 << 1
RETRO_LINK_WAKE_DETACHED = 1 << 2

RETRO_LINK_PORT_SHARED_MEDIUM = 1 << 0

RETRO_LINK_SAVE_IN_ADVANCE = 1 << 0

RETRO_LINK_PROTOCOL_ETHERNET = b"ethernet"
RETRO_LINK_PROTOCOL_GB_SIO = b"gb-sio"
RETRO_LINK_PROTOCOL_GBA_JOY = b"gba-joy"
RETRO_LINK_PROTOCOL_GBA_SIO = b"gba-sio"
RETRO_LINK_PROTOCOL_GBC_IR = b"gbc-ir"
RETRO_LINK_PROTOCOL_GG_EXT = b"gg-ext"
RETRO_LINK_PROTOCOL_JAG_UART = b"jag-uart"
RETRO_LINK_PROTOCOL_LYNX_COMLYNX = b"lynx-comlynx"
RETRO_LINK_PROTOCOL_NGP_SIO = b"ngp-sio"
RETRO_LINK_PROTOCOL_PS2_ILINK_1394 = b"ps2-ilink-1394"
RETRO_LINK_PROTOCOL_PSX_SIO = b"psx-sio"
RETRO_LINK_PROTOCOL_SATURN_SCI = b"saturn-sci"
RETRO_LINK_PROTOCOL_VB_COMM = b"vb-comm"
RETRO_LINK_PROTOCOL_VMU_SIO = b"vmu-sio"
RETRO_LINK_PROTOCOL_WS_SIO = b"ws-sio"


class LinkWakeFlags(IntFlag):
    """
    What happened on a port since its last report.

    Corresponds to the ``RETRO_LINK_WAKE_*`` constants in ``libretro.h``.

    An advance reports these if the core asks, and keeps them pending otherwise.
    They never make an advance return early.
    """

    NONE = RETRO_LINK_WAKE_NONE
    """Nothing. In a :class:`retro_link_wait` it also asks for no reports."""

    MESSAGE = RETRO_LINK_WAKE_MESSAGE
    """A message can be received that couldn't be before."""

    TOPOLOGY = RETRO_LINK_WAKE_TOPOLOGY
    """
    The members of the port's bus changed, e.g. because a cable was pulled.

    The core should call :attr:`.retro_link_interface.peers` before its next advance.
    """

    DETACHED = RETRO_LINK_WAKE_DETACHED
    """
    The port isn't attached, or the frontend released it.

    The grant is :data:`RETRO_LINK_UNBOUNDED`, and no other flag is set.
    """


class LinkPortFlags(IntFlag):
    """
    Properties of a :class:`retro_link_port_info`.

    Corresponds to the ``RETRO_LINK_PORT_*`` constants in ``libretro.h``.
    """

    SHARED_MEDIUM = RETRO_LINK_PORT_SHARED_MEDIUM
    """
    Every console shares the port's medium, such as a radio or an Ethernet hub.

    The frontend joins all such ports that have the same protocol,
    without the user cabling them.
    """


class LinkInterfaceFlags(IntFlag):
    """
    What a core supports, as it says in :attr:`.retro_link_interface.flags`.

    Corresponds to the ``RETRO_LINK_SAVE_IN_ADVANCE`` constant in ``libretro.h``.
    """

    SAVE_IN_ADVANCE = RETRO_LINK_SAVE_IN_ADVANCE
    """
    The frontend may call :c:func:`retro_serialize` while an advance is waiting.

    Once such a state is loaded,
    the next :c:func:`retro_run` makes that advance again and finishes the saved frame.
    """


class LinkProtocol(bytes, Enum):
    """
    The wire protocol that a port emulates.

    Corresponds to the ``RETRO_LINK_PROTOCOL_*`` constants in ``libretro.h``.
    Cores may use other IDs, too.

    The members are :class:`bytes`, so they work as C strings:

    >>> from libretro.api import LinkProtocol, retro_link_port_info
    >>> info = retro_link_port_info(protocol_id=LinkProtocol.GB_SIO)
    >>> info.protocol_id
    b'gb-sio'
    >>> LinkProtocol(info.protocol_id)
    <LinkProtocol.GB_SIO: b'gb-sio'>
    """

    ETHERNET = RETRO_LINK_PROTOCOL_ETHERNET
    """Ethernet, e.g. the PlayStation 2 Network Adapter and the GameCube Broadband Adapter."""

    GB_SIO = RETRO_LINK_PROTOCOL_GB_SIO
    """The Game Boy and Game Boy Color serial port."""

    GBA_JOY = RETRO_LINK_PROTOCOL_GBA_JOY
    """The Game Boy Advance link port in JOY Bus mode, as used by the GameCube's GBA cable."""

    GBA_SIO = RETRO_LINK_PROTOCOL_GBA_SIO
    """The Game Boy Advance serial port."""

    GBC_IR = RETRO_LINK_PROTOCOL_GBC_IR
    """The Game Boy Color infrared port."""

    GG_EXT = RETRO_LINK_PROTOCOL_GG_EXT
    """The Game Gear EXT port."""

    JAG_UART = RETRO_LINK_PROTOCOL_JAG_UART
    """The Atari Jaguar UART."""

    LYNX_COMLYNX = RETRO_LINK_PROTOCOL_LYNX_COMLYNX
    """The Atari Lynx ComLynx port."""

    NGP_SIO = RETRO_LINK_PROTOCOL_NGP_SIO
    """The Neo Geo Pocket serial port."""

    PS2_ILINK_1394 = RETRO_LINK_PROTOCOL_PS2_ILINK_1394
    """The PlayStation 2 i.LINK (IEEE 1394) port."""

    PSX_SIO = RETRO_LINK_PROTOCOL_PSX_SIO
    """The PlayStation serial port."""

    SATURN_SCI = RETRO_LINK_PROTOCOL_SATURN_SCI
    """The Sega Saturn Communication Connector."""

    VB_COMM = RETRO_LINK_PROTOCOL_VB_COMM
    """The Virtual Boy link port."""

    VMU_SIO = RETRO_LINK_PROTOCOL_VMU_SIO
    """The Dreamcast VMU serial port."""

    WS_SIO = RETRO_LINK_PROTOCOL_WS_SIO
    """The WonderSwan serial port."""


@dataclass(init=False, slots=True)
class retro_link_port(Structure):
    r"""
    Opaque handle for an attached port.

    Corresponds to :c:type:`retro_link_port` in ``libretro.h``.

    A port number keeps the same handle until :c:func:`retro_deinit` returns,
    even if the port is detached and attached again.

    .. note::

        Unlike most other :mod:`ctypes`-wrapped ``struct``\s in libretro.py,
        the fields in this class are not part of libretro.h.
        They are provided as a convenience for driver implementations.

        :class:`.Core`\s should treat instances of this class as opaque handles
        and *not* access or modify its fields directly.
    """

    id: int
    """Opaque identifier for this port."""

    _fields_ = (("id", c_uint64),)


@dataclass(init=False, slots=True)
class retro_link_port_info(Structure):
    """
    Describes one of a core's ports before it is attached.

    Corresponds to :c:type:`retro_link_port_info` in ``libretro.h``.

    .. seealso:: :attr:`.retro_link_interface.ports`
    """

    port: int
    """The core's number for the port."""

    protocol_id: bytes | None
    """The protocol that the port emulates, such as a :class:`LinkProtocol`. Required."""

    desc: bytes | None
    """A name for the port, for the frontend's menus."""

    clock_rate: int
    """Ticks of the port's clock per second of emulated time."""

    max_ports: int
    """
    The most ports that one bus may join, including this one.

    This is 2 for a Game Boy cable and 4 for a Game Boy Advance cable.
    0 is no limit, although no bus joins more than 255.
    """

    flags: LinkPortFlags
    """Properties of the port."""

    idle_ticks: int
    """
    How many ticks must pass in silence before the frontend may treat the bus as idle.

    This is only a hint; 0 leaves it to the frontend.
    """

    _fields_ = (
        ("port", c_uint),
        ("protocol_id", c_char_p),
        ("desc", c_char_p),
        ("clock_rate", c_uint64),
        ("max_ports", c_uint),
        ("flags", c_uint),
        ("idle_ticks", c_uint64),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct, including its strings.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_link_port_info(
            self.port,
            self.protocol_id,
            self.desc,
            self.clock_rate,
            self.max_ports,
            self.flags,
            self.idle_ticks,
        )


@dataclass(init=False, slots=True)
class retro_link_wait(Structure, NullPointerToNoneMixin):
    """
    One port's entry in a call to :attr:`.retro_link_interface.advance_multi`.

    Corresponds to :c:type:`retro_link_wait` in ``libretro.h``.

    The core sets everything except :attr:`grant` before each call.
    """

    handle: TypedPointer[retro_link_port] | None
    """The port to advance."""

    local_tick: int
    """Where the core is now on the port's clock."""

    safe_tick: int
    """The port's promise: the core will send nothing before this tick."""

    request_tick: int
    """The tick that the core asks to run to."""

    grant: int
    """Output: the tick that the core may run to, or :data:`RETRO_LINK_UNBOUNDED`."""

    wake_flags: LinkWakeFlags
    """
    What happened on the port since its last report.

    The core sets this to anything but :attr:`.LinkWakeFlags.NONE` to ask for a report,
    and the call replaces it.
    """

    _fields_ = (
        ("handle", POINTER(retro_link_port)),
        ("local_tick", c_uint64),
        ("safe_tick", c_uint64),
        ("request_tick", c_uint64),
        ("grant", c_uint64),
        ("wake_flags", c_uint32),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct with the same handle.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_link_wait(
            self.handle,
            self.local_tick,
            self.safe_tick,
            self.request_tick,
            self.grant,
            self.wake_flags,
        )


retro_link_attach_t = TypedFunctionPointer[
    TypedPointer[retro_link_port], [CIntArg[c_uint], CStringArg, CIntArg[c_uint64]]
]
"""
Attach one of the core's ports, so that the frontend can join it to a bus.

Registered by the :term:`frontend` and called by the :term:`core`.
If the core gave a port list, the arguments must match one of its entries.
Attaching an attached port with the same arguments returns the same handle.

:param port: The core's number for the port.
:param protocol_id: The protocol that the port emulates, such as a :class:`LinkProtocol`.
    Ports with different protocols are never joined.
:param clock_rate: Ticks of the port's clock per second of emulated time. Not 0.
:return: A :class:`~libretro.ctypes.c_void_ptr` to a :class:`retro_link_port`,
    which is ``NULL`` if the port couldn't be attached.

Corresponds to :c:type:`retro_link_attach_t` in ``libretro.h``.
"""

retro_link_detach_t = TypedFunctionPointer[None, [TypedPointer[retro_link_port]]]
"""
Detach a port, so that it leaves its bus.

Registered by the :term:`frontend` and called by the :term:`core`.
During :c:func:`retro_run` the port only leaves at the end of this frame or a later one,
but it stops holding back its peers at once.

:param handle: The port, from :data:`retro_link_attach_t`.

Corresponds to :c:type:`retro_link_detach_t` in ``libretro.h``.
"""

retro_link_peers_t = TypedFunctionPointer[
    c_int, [TypedPointer[retro_link_port], TypedPointer[c_uint]]
]
"""
Get a port's index on its bus.

Registered by the :term:`frontend` and called by the :term:`core`.
The bus's members only change between calls to :c:func:`retro_run`,
and :attr:`.LinkWakeFlags.TOPOLOGY` reports that they did.

:param handle: The port, from :data:`retro_link_attach_t`.
:param count: Set to the number of ports on the bus, including this one,
    or to 0 if there is no bus.
    May be :obj:`None`.
:return: The index, or -1 if the port isn't attached or is cabled to nothing.

Corresponds to :c:type:`retro_link_peers_t` in ``libretro.h``.
"""

retro_link_send_t = TypedFunctionPointer[
    c_bool,
    [
        TypedPointer[retro_link_port],
        CIntArg[c_uint64],
        CIntArg[c_uint],
        c_void_ptr,
        CIntArg[c_size_t],
    ],
]
"""
Send a message to one peer, or to all of them.

Registered by the :term:`frontend` and called by the :term:`core`
during :c:func:`retro_run`.
The frontend copies the payload before this returns.

:param handle: The port, from :data:`retro_link_attach_t`.
:param tick: When the message is sent, on the port's clock.
    This must not be before the port's last ``local_tick``,
    and the frontend raises it to the port's promise if it is lower.
:param to: The peer's index on the bus, or :data:`RETRO_LINK_BROADCAST`.
:param buf: The payload. May be ``NULL`` if ``len`` is 0.
:param len: Size of the payload in bytes, up to :data:`RETRO_LINK_MAX_PAYLOAD`.
:return: :obj:`True` if the message was sent,
    or if it was dropped because the port is cabled to nothing.
    :obj:`False` if the port isn't attached, the payload is invalid,
    or ``to`` isn't a peer.

Corresponds to :c:type:`retro_link_send_t` in ``libretro.h``.
"""

retro_link_recv_t = TypedFunctionPointer[
    c_bool,
    [
        TypedPointer[retro_link_port],
        TypedPointer[c_uint64],
        TypedPointer[c_uint],
        c_void_ptr,
        TypedPointer[c_size_t],
    ],
]
"""
Take the next message that a port has received.

Registered by the :term:`frontend` and called by the :term:`core`
during :c:func:`retro_run`.
A message is available once the port's grant is past the tick that it lands on,
so a core calls this after every advance until no message is left.
Messages are ordered by that tick, then by sender, then by when they were sent.

:param handle: The port, from :data:`retro_link_attach_t`.
:param tick: Set to the tick that the message lands on, on this port's clock.
    May be :obj:`None`.
:param from: Set to the sender's index on the bus.
    May be :obj:`None`.
:param buf: Filled with the payload, or ``NULL`` to discard the message.
:param len: Set by the core to the size of ``buf``, and by the frontend to the payload's size.
    If this returns :obj:`False`, it is the size that ``buf`` needs, or 0 if there is no message.
    May be :obj:`None` if ``buf`` is ``NULL``.
:return: :obj:`True` if a message was taken,
    :obj:`False` if there is none or ``buf`` is too small.

Corresponds to :c:type:`retro_link_recv_t` in ``libretro.h``.
"""

retro_link_advance_t = TypedFunctionPointer[
    c_uint64,
    [
        TypedPointer[retro_link_port],
        CIntArg[c_uint64],
        CIntArg[c_uint64],
        CIntArg[c_uint64],
        TypedPointer[c_uint32],
    ],
]
"""
Publish where the core is on a port's clock, and ask how far it may run.

Registered by the :term:`frontend` and called by the :term:`core`
during :c:func:`retro_run`.
It may block for any length of time while the peers catch up.

Each :c:func:`retro_run` starts with an advance,
makes more whenever the core needs to run further,
and ends with one whose ``local_tick`` and ``request_tick`` are both the end of the frame.
That last one doesn't wait.

A core with several attached ports calls :data:`retro_link_advance_multi_t` instead.

:param handle: The port, from :data:`retro_link_attach_t`.
:param local_tick: Where the core is now on the port's clock.
:param safe_tick: The port's promise: the core will send nothing before this tick.
    At least ``local_tick``.
:param request_tick: The tick that the core asks to run to.
    The frontend grants no more than the port's promise, or the end of the frame.
:param wake_flags: Set to the :class:`LinkWakeFlags` since the last report,
    or :obj:`None` to leave them pending.
:return: The port's grant: the tick that the core may run to,
    or :data:`RETRO_LINK_UNBOUNDED`.

Corresponds to :c:type:`retro_link_advance_t` in ``libretro.h``.
"""

retro_link_advance_multi_t = TypedFunctionPointer[
    None, [TypedPointer[TypedPointer[retro_link_wait]], CIntArg[c_uint]]
]
"""
Advance all of a core's attached ports at once.

Registered by the :term:`frontend` and called by the :term:`core`
during :c:func:`retro_run`.
A core with several attached ports must use this rather than :data:`retro_link_advance_t`:
while it waited on one bus, it would hold back the others.

:param waits: An array of pointers to :class:`retro_link_wait`, one for each attached port.
:param count: The number of pointers in ``waits``.

Corresponds to :c:type:`retro_link_advance_multi_t` in ``libretro.h``.
"""

retro_link_peek_t = TypedFunctionPointer[
    c_void_ptr,
    [
        TypedPointer[retro_link_port],
        TypedPointer[c_uint64],
        TypedPointer[c_uint],
        TypedPointer[c_size_t],
    ],
]
"""
Look at the message that :data:`retro_link_recv_t` would take next, without taking it.

Registered by the :term:`frontend` and called by the :term:`core`
during :c:func:`retro_run`.

:param handle: The port, from :data:`retro_link_attach_t`.
:param tick: Set to the tick that the message lands on, on this port's clock.
    May be :obj:`None`.
:param from: Set to the sender's index on the bus.
    May be :obj:`None`.
:param len: Set to the payload's size in bytes, or to 0 if there is no message.
    May be :obj:`None`.
:return: The payload, which is ``NULL`` only if there is no message.
    The frontend owns it, and it is valid
    until the port's next receive, peek, or advance, or until :c:func:`retro_run` returns.

Corresponds to :c:type:`retro_link_peek_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_link_interface(Structure, NullPointerToNoneMixin):
    """
    The frontend's link bus.

    Corresponds to :c:type:`retro_link_interface` in ``libretro.h``.

    The core sets :attr:`interface_version`, :attr:`ports`, and :attr:`flags`,
    then asks for the interface in :c:func:`retro_init` or :c:func:`retro_load_game`.
    If the frontend refuses, then nothing is plugged in.
    If it accepts, it sets the functions, which are valid until :c:func:`retro_deinit`.
    The core may ask again to change its port list.

    The core calls these functions on the thread that runs its entry points.
    It may call :attr:`attach`, :attr:`detach`, and :attr:`peers`
    while it runs, resets, loads or unloads content, or loads a state,
    and the others only during :c:func:`retro_run`.

    .. seealso:: :attr:`.EnvironmentCall.GET_LINK_INTERFACE`
    """

    interface_version: int
    """Highest version the core supports, then the version the frontend provides."""

    ports: TypedPointer[TypedPointer[retro_link_port_info]] | None
    """
    The core's port list, or :obj:`None` if it doesn't give one.

    This is an array of pointers that ends with a ``NULL`` one.
    """

    flags: LinkInterfaceFlags
    """What the core supports."""

    attach: retro_link_attach_t | None
    """Attaches a port."""

    detach: retro_link_detach_t | None
    """Detaches a port."""

    peers: retro_link_peers_t | None
    """Gets a port's index on its bus."""

    send_msg: retro_link_send_t | None
    """Sends a message."""

    recv_msg: retro_link_recv_t | None
    """Takes the next received message."""

    advance: retro_link_advance_t | None
    """Publishes where a port is, and asks how far it may run."""

    advance_multi: retro_link_advance_multi_t | None
    """Like :attr:`advance`, for several ports."""

    peek: retro_link_peek_t | None
    """Looks at the next received message without taking it."""

    _fields_ = (
        ("interface_version", c_uint),
        ("ports", POINTER(POINTER(retro_link_port_info))),
        ("flags", c_uint),
        ("attach", retro_link_attach_t),
        ("detach", retro_link_detach_t),
        ("peers", retro_link_peers_t),
        ("send_msg", retro_link_send_t),
        ("recv_msg", retro_link_recv_t),
        ("advance", retro_link_advance_t),
        ("advance_multi", retro_link_advance_multi_t),
        ("peek", retro_link_peek_t),
    )

    def __init__(
        self,
        interface_version: c_uint | SupportsIndex = 0,
        ports: TypedPointer[TypedPointer[retro_link_port_info]]
        | Array[TypedPointer[retro_link_port_info]]
        | Sequence[retro_link_port_info]
        | None = None,
        flags: c_uint | SupportsIndex = 0,
        attach: retro_link_attach_t | None = None,
        detach: retro_link_detach_t | None = None,
        peers: retro_link_peers_t | None = None,
        send_msg: retro_link_send_t | None = None,
        recv_msg: retro_link_recv_t | None = None,
        advance: retro_link_advance_t | None = None,
        advance_multi: retro_link_advance_multi_t | None = None,
        peek: retro_link_peek_t | None = None,
    ):
        """
        Initialize a link interface.

        :param interface_version: The version of the interface.
        :param ports: The core's ports, as a sequence of :class:`retro_link_port_info`,
            or as a pointer to or array of pointers that ends with a ``NULL`` one.
        :param flags: :class:`LinkInterfaceFlags`.
        :param attach: Attaches a port.
        :param detach: Detaches a port.
        :param peers: Gets a port's index on its bus.
        :param send_msg: Sends a message.
        :param recv_msg: Takes the next received message.
        :param advance: Publishes where a port is, and asks how far it may run.
        :param advance_multi: Like ``advance``, for several ports.
        :param peek: Looks at the next received message without taking it.
        """
        if isinstance(ports, Sequence) and not isinstance(ports, Array):
            items = [pointer(port) for port in ports]
            # The extra element is the NULL that ends the list.
            ports = (TypedPointer[retro_link_port_info] * (len(items) + 1))(*items)

        super(retro_link_interface, self).__init__(
            interface_version,
            ports,
            flags,
            attach,
            detach,
            peers,
            send_msg,
            recv_msg,
            advance,
            advance_multi,
            peek,
        )

    def __deepcopy__(self, memodict: MemoDict = None):
        """
        Return a copy of this interface with the same functions and its own port list.

        Intended for use with :func:`copy.deepcopy`.
        """
        ports = None
        if self.ports:
            ports = [deepcopy(port[0], memodict) for port in from_zero_terminated(self.ports)]

        return retro_link_interface(
            self.interface_version,
            ports,
            self.flags,
            self.attach,
            self.detach,
            self.peers,
            self.send_msg,
            self.recv_msg,
            self.advance,
            self.advance_multi,
            self.peek,
        )


__all__ = [
    "RETRO_LINK_INTERFACE_VERSION",
    "RETRO_LINK_MAX_PAYLOAD",
    "RETRO_LINK_UNBOUNDED",
    "RETRO_LINK_BROADCAST",
    "LinkWakeFlags",
    "LinkPortFlags",
    "LinkInterfaceFlags",
    "LinkProtocol",
    "retro_link_port",
    "retro_link_port_info",
    "retro_link_wait",
    "retro_link_interface",
    "retro_link_attach_t",
    "retro_link_detach_t",
    "retro_link_peers_t",
    "retro_link_send_t",
    "retro_link_recv_t",
    "retro_link_advance_t",
    "retro_link_advance_multi_t",
    "retro_link_peek_t",
]
