"""The DCX message types, L-Alert, J-Alert and the rest: DCX's own classification of a Japanese alert."""
import enum


class MessageType(enum.Enum):
    NULL_MSG = 'Null Message'
    OUTSIDE_JAPAN = 'Information from Organizations outside Japan'
    L_ALERT = 'L-Alert'
    J_ALERT = 'J-Alert'
    LOCAL_GOV = 'Information from Local Government'
    UNKNOWN = 'Unknown DCX Message Type'
