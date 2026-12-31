from ...code_table import CodeTable

seismic_intensity_upper_limit = CodeTable(
    {
        1: "震度0",
        2: "震度1",
        3: "震度2",
        4: "震度3",
        5: "震度4",
        6: "震度5弱",
        7: "震度5強",
        8: "震度6弱",
        9: "震度6強",
        10: "震度7",
        11: "〜程度以上",
        14: "なし",
        15: "不明",
    },
    undefined="震度(上限)(コード番号：%d)"
)


seismic_intensity_upper_limit_en = CodeTable(
    {
        1: "Seismic intensity of 0",
        2: "Seismic intensity of 1",
        3: "Seismic intensity of 2",
        4: "Seismic intensity of 3",
        5: "Seismic intensity of 4",
        6: "Seismic intensity of 5-lower",
        7: "Seismic intensity of 5-upper",
        8: "Seismic intensity of 6-lower",
        9: "Seismic intensity of 6-upper",
        10: "Seismic intensity of 7",
        11: "or greater",
        14: "None",
        15: "Unknown",
    },
    undefined="Undefined Seismic Intensity Upper Limit (Code: %d)"
)
