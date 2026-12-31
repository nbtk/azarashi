from ...code_table import CodeTable

typhoon_reference_time_type = CodeTable(
    {
        1: "実況",
        2: "推定",
        3: "予報",
    },
    undefined="基点時刻分類(コード番号：%d)"
)


typhoon_reference_time_type_en = CodeTable(
    {
        1: "Analysis",
        2: "Estimate",
        3: "Forecast",
    },
    undefined="Undefined Reference Time Type (Code: %d)"
)
