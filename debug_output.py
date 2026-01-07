#!/usr/bin/env python3
with open(r'venv\output\OSFNGTFV_NESTED_OUT.cshtml', 'r', encoding='utf-8') as f:
    content = f.read()
    # Find the GP1DetailPage Back button
    start = content.find("id='GP1DetailPage'")
    if start > -1:
        # Find the Back button within this form
        back_idx = content.find('value="Back"', start)
        if back_idx > -1:
            # Get section around it
            section = content[back_idx-200:back_idx+500]
            print("=== VISUAL ===")
            print(section)
            print("\n=== REPR ===")
            print(repr(section))
