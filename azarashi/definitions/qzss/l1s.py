from ..code_table import CodeTable

preambles = CodeTable(
    {
        0x53: "A",
        0x9A: "B",
        0xC6: "C",
    },
    undefined="Undefined Preamble (Code: %d)"  # not an error: a later edition may add patterns
)

message_types = CodeTable(
    {
        43: "DCR",
        44: "DCX",
    },
    undefined=None
)


UNKNOWN_SATELLITE_ID = 55  # PRN183, for a sentence or a datagram when the satellite is not known


def content_of(message: bytes) -> bytes:
    """What a message says, without what differs from one satellite or copy to another.

    That is DCR from the message type on, and DCX from the CAMF on, after the designation mask.
    """
    start = 3 if message[1] >> 2 == 44 else 1
    return message[start:27] + bytes((message[27] & 0xF0,))
