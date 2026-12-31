"""The kinds of DCX message: a null message, one from outside Japan, and those of Japan by their provider (A3)."""
import enum


class MessageType(enum.Enum):
    NULL_MSG = 'Null Message'
    OUTSIDE_JAPAN = 'Information from Organizations outside Japan'
    L_ALERT = 'L-Alert'
    J_ALERT = 'J-Alert'
    LOCAL_GOV = 'Information from Local Government'
    UNKNOWN = 'Unknown DCX Message Type'
