import re

# Read the file
with open('scripts/grid_nester.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace unicode characters with ASCII
content = content.replace('✓', '[OK]')
content = content.replace('❌', '[ERROR]')

# Write back
with open('scripts/grid_nester.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed unicode characters")
