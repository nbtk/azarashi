from ...code_table import CodeTable

weather_warning_state = CodeTable(
    {
        1: "発表",
        2: "解除",
    },
    undefined="発表状況(コード番号：%d)"
)


weather_warning_state_en = CodeTable(
    {
        1: "Announcement",
        2: "Cancel",
    },
    undefined="Undefined Warning State (Code: %d)"
)
