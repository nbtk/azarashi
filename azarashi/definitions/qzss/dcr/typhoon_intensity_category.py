from ...code_table import CodeTable

typhoon_intensity_category = CodeTable(
    {
        0: "なし",
        1: "強い",
        2: "非常に強い",
        3: "猛烈な",
        15: "その他の強さ階級分類",
    },
    undefined="強さ階級分類(コード番号：%d)"
)


typhoon_intensity_category_en = CodeTable(
    {
        0: "None",
        1: "Strong",
        2: "Very Strong",
        3: "Violent",
        15: "Other Intensity Category",
    },
    undefined="Undefined Typhoon Intensity (Code: %d)"
)
