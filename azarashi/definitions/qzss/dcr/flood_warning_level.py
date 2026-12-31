from ...code_table import CodeTable

flood_warning_level = CodeTable(
    {
        1: "警報解除",
        2: "氾濫警戒情報",
        3: "氾濫危険情報",
        4: "氾濫発生情報",
        15: "その他の警戒レベル",
    },
    undefined="警戒レベル(コード番号：%d)"
)


flood_warning_level_en = CodeTable(
    {
        1: "Warning Lifted",
        2: "Information to provide a warning on flooding",
        3: "Information on potential flood hazards",
        4: "Information on flooding",
        15: "Other Warning Level",
    },
    undefined="Undefined Warning Level (Code: %d)"
)
