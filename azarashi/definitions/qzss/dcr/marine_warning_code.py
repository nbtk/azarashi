from ...code_table import CodeTable

marine_warning_code = CodeTable(
    {
        0: "海上警報解除",
        10: "海上着氷警報",
        11: "海上濃霧警報",
        12: "海上うねり警報",
        20: "海上風警報",
        21: "海上強風警報",
        22: "海上暴風警報",
        23: "海上台風警報",
        31: "その他の警報等情報要素_海上警報",
    },
    undefined="警報等情報要素_海上警報(コード番号：%d)"
)


marine_warning_code_en = CodeTable(
    {
        0: "Marine Warning Lifted",
        10: "Ice Accretion Warning",
        11: "Fog Warning",
        12: "Swell Warning",
        20: "Wind Warning",
        21: "Gale Warning",
        22: "Storm Warning",
        23: "Typhoon Warning",
        31: "Other Marine Warning",
    },
    undefined="Undefined Marine Warning (Code: %d)"
)
