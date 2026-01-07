#!/usr/bin/env python3
with open(r'venv\templates\OSFNGTFV.cshtml', 'r', encoding='utf-8') as f:
    content = f.read()
    # Find the GP1DetailPage section
    start = content.find("id='GP1DetailPage'")
    if start > -1:
        # Find the Back button within this form
        back_idx = content.find('value="Back"', start)
        # Get section around it
        section = content[back_idx-300:back_idx+400]
        print("=== VISUAL ===")
        print(section)
        print("\n=== REPR ===")
        print(repr(section))
        
        # Try to find the exact pattern we're looking for
        search_pattern = '''            <hr />
        </div>
        <div class='holder-white clearfix'>
            <input type="button" value="Back"'''
        
        if search_pattern in content:
            print("\nPATTERN FOUND!")
        else:
            print("\nPATTERN NOT FOUND")
            print("Searching for just the Button section...")
            btn_section = '''<input type="button" value="Back" data-bind="click: pageBack" class="rdpbtn btn-half btn-red pleft" />
            <input type="button" value="Next" data-bind="click: pageNext" class="rdpbtn btn-half btn-green pright" />'''
            if btn_section in content:
                print("Found Back/Next in same div!")
            else:
                print("Not even the Back/Next together...")
