from ...code_table import CodeTable

ash_fall_warning_type = CodeTable(
    {
        1: "速報",
        2: "詳細",
    },
    undefined="降灰予報(コード番号：%d)"
)


ash_fall_warning_type_en = CodeTable(
    {
        1: "Preliminary",
        2: "Detailed",
    },
    undefined="Undefined Ash Fall Forecast Type (Code: %d)"
)
