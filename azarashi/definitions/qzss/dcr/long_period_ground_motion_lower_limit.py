from ...code_table import CodeTable

long_period_ground_motion_lower_limit = CodeTable(
    {
        0: "該当情報なし",
        1: "長周期地震動階級1未満",
        2: "長周期地震動階級1",
        3: "長周期地震動階級2",
        4: "長周期地震動階級3",
        5: "長周期地震動階級4",
        7: "不明",
    },
    undefined="長周期地震動階級(下限)(コード番号：%d)"
)


long_period_ground_motion_lower_limit_en = CodeTable(
    {
        0: "No data",
        1: "Less than Long-Period Ground Motion class of 1",
        2: "Long-Period Ground Motion class of 1",
        3: "Long-Period Ground Motion class of 2",
        4: "Long-Period Ground Motion class of 3",
        5: "Long-Period Ground Motion class of 4",
        7: "Unknown",
    },
    undefined="Undefined Long-Period Ground Motion Lower Limit (Code: %d)"
)
