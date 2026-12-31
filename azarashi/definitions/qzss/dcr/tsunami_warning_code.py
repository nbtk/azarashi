from ...code_table import CodeTable

tsunami_warning_code = CodeTable(
    {
        1: "津波なし",
        2: "警報解除",
        3: "津波警報",
        4: "大津波警報",
        5: "大津波警報：発表",
        15: "その他の警報",
    },
    undefined="警報(コード番号：%d)"
)


tsunami_warning_code_en = CodeTable(
    {
        1: "No Tsunami",
        2: "Warning Lifted",
        3: "Tsunami Warning",
        4: "Major Tsunami Warning",
        5: "Major Tsunami Warning: Issued",
        15: "Other Warning",
    },
    undefined="Undefined Tsunami Warning (Code: %d)"
)
