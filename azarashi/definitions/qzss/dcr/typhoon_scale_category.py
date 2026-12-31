from ...code_table import CodeTable

typhoon_scale_category = CodeTable(
    {
        0: "なし",
        1: "大型",
        2: "超大型",
        15: "その他の大きさ階級分類",
    },
    undefined="大きさ階級分類(コード番号：%d)"
)


typhoon_scale_category_en = CodeTable(
    {
        0: "None",
        1: "Large",
        2: "Very large",
        15: "Other Scale Category",
    },
    undefined="Undefined Typhoon Scale (Code: %d)"
)
