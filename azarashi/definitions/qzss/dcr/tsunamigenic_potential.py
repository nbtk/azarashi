"""Tsunamigenic potentials of the JMA-DC Report (Northwest Pacific Tsunami).

7 is その他の津波発生の可能性有無, the code that JMA sends for a potential the table has no code for.
"""
from ...code_table import CodeTable

tsunamigenic_potential_en = CodeTable(
    {
        0: "There is No Possibility of a Tsunami",
        1: "There is a Possibility of a Destructive Ocean-Wide Tsunami",
        2: "There is a Possibility of a Destructive Regional Tsunami",
        3: "There is a Possibility of a Destructive Local Tsunami Near the Epicenter",
        4: "There is a Very Small Possibility of a Destructive Local Tsunami",
        7: "Other Tsunamigenic Potential",
    },
    undefined="Undefined Tsunamigenic Potential (Code: %d)"
)
