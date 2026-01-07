#!/usr/bin/env python3
with open(r'venv\templates\OSFNGTFV.cshtml', 'r', encoding='utf-8') as f:
    content = f.read()
    
# Try to find the exact pattern
pattern = (
    "            <hr />\n"
    "        </div>\n"
    "        <div class='holder-white clearfix'>\n"
    "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
    "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
    "        </div>\n"
    "    </form>"
)

if pattern in content:
    print("[OK] Pattern FOUND in template!")
else:
    print("[FAIL] Pattern NOT found in template")
    
    # Try shorter pattern
    short_pattern = (
        "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
        "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />"
    )
    
    if short_pattern in content:
        print("[OK] Short pattern found - hr/divs missing")
    else:
        print("[FAIL] Even short pattern not found")
