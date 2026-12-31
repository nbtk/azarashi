from ...code_table import CodeTable

tsunami_height = CodeTable(
    {
        1: "0.2m未満",
        2: "1m",
        3: "3m",
        4: "5m",
        5: "10m",
        6: "10m超",
        13: "該当情報なし",
        14: "不明",
        15: "その他の津波の高さ",
    },
    undefined="津波の高さ(コード番号：%d)",
)


tsunami_height_en = CodeTable(
    {
        1: "Less than 0.2 m",
        2: "1 m",
        3: "3 m",
        4: "5 m",
        5: "10 m",
        6: "Over 10 m",
        13: "No data",
        14: "Unknown",
        15: "Other Tsunami Height",
    },
    undefined="Undefined Tsunami Height (Code: %d)"
)
