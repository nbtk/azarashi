from ..code_table import CodeTable

GNSS_ID = 5
L1S_SIGNAL_ID = 1

# the PRN numbers that IS-QZSS-L1S assigns, by the svId of UBX
svid_to_prn: CodeTable[int, int] = CodeTable(
    {
        1: 183,
        2: 184,
        3: 185,
        4: 186,
        7: 189,
    },
    undefined=None  # no L1S PRN is assigned to the other svIds
)
