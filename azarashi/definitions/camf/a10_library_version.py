from ..code_table import CodeTable

a10_library_version = CodeTable(
    {
        0: '#1',
#        1: '#2',
#        2: '#3',
#        3: '#4',
#        4: '#5',
#        5: '#6',
#        6: '#7',
#        7: '#8',
    },
    undefined='Unsupported Library Version (Code: %d)'
)

#: the only version of the instruction libraries, A11 and C10, that azarashi has: #1
READABLE_VERSION = 0
