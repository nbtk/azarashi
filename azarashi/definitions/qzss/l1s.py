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
