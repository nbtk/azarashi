from ...code_table import CodeTable

seismic_intensity = CodeTable(
    {
        1: "4未満",
        2: "4",
        3: "5弱",
        4: "5強",
        5: "6弱",
        6: "6強",
        7: "7",
    },
    undefined="震度(コード番号：%d)"
)


seismic_intensity_en = CodeTable(
    {
        1: "Less than 4",
        2: "4",
        3: "5-lower",
        4: "5-upper",
        5: "6-lower",
        6: "6-upper",
        7: "7",
    },
    undefined="Undefined Seismic Intensity (Code: %d)"
)
