#!/usr/bin/env python3
"""
Convenience script to run Grid Nester transformation with organized folder structure.
"""

import sys
import os
import re
from pathlib import Path

# Add scripts directory to path
scripts_dir = Path(__file__).parent 
sys.path.insert(0, str(scripts_dir))

from grid_nester import GridNester

def extract_page_ids(cshtml_content):
    """Extract all usable page names from CSHTML content."""
    # Find all form elements with id attributes
    pattern = r"<form\s+id=['\"]([^'\"]+)['\"]"
    matches = re.findall(pattern, cshtml_content, re.IGNORECASE)
    
    grid_pages = set()  # Pages with GridPage/DetailPage
    special_pages = set()  # Pages without GridPage/DetailPage (like CompletionPage)
    
    for match in matches:
        # Skip generic forms like "formGridPage"
        if match.lower().startswith('form'):
            continue
        # Extract base names by removing standard suffixes
        if match.endswith('GridPage'):
            base = match[:-8]  # Remove "GridPage"
            grid_pages.add(base)
        elif match.endswith('DetailPage'):
            base = match[:-10]  # Remove "DetailPage"
            grid_pages.add(base)
        elif 'Page' in match:
            # Handle special pages like "CompletionPage" 
            special_pages.add(match)
    
    return sorted(grid_pages), sorted(special_pages)

def select_from_list(items, prompt_text):
    """Display a numbered list and get user selection."""
    if not items:
        print(f"❌ No items found")
        return None
    
    print(f"\n{prompt_text}:")
    for i, item in enumerate(items, 1):
        print(f"  {i}. {item}")
    print()
    
    while True:
        try:
            choice = input("Select number: ").strip()
            index = int(choice) - 1
            if 0 <= index < len(items):
                return items[index]
            else:
                print(f"Invalid selection. Please enter a number between 1 and {len(items)}")
        except ValueError:
            print("Invalid input. Please enter a number.")

def main():
    """Run the grid nester transformation with interactive page selection."""
    
    # Step 1: Select input file
    if len(sys.argv) > 1:
        template_file = sys.argv[1]
    else:
        print("\n" + "="*60)
        print("GRID NESTER - Interactive Mode")
        print("="*60)
        
        # List available templates
        templates_dir = Path("templates")
        cshtml_files = []
        
        if templates_dir.exists():
            cshtml_files = sorted(templates_dir.glob("*.cshtml"))
        
        if not cshtml_files:
            print("\n❌ No CSHTML files found in templates/ folder")
            sys.exit(1)
        
        print("\nAvailable CSHTML files:")
        for i, file in enumerate(cshtml_files, 1):
            print(f"  {i}. {file.name}")
        print()
        
        while True:
            try:
                choice = input("Select file number: ").strip()
                index = int(choice) - 1
                if 0 <= index < len(cshtml_files):
                    template_file = str(cshtml_files[index])
                    break
                else:
                    print(f"Invalid selection. Please enter a number between 1 and {len(cshtml_files)}")
            except ValueError:
                print("Invalid input. Please enter a number.")
    
    # Step 2: Read the CSHTML file and extract page IDs
    try:
        with open(template_file, 'r', encoding='utf-8') as f:
            cshtml_content = f.read()
    except FileNotFoundError:
        print(f"❌ Error: File not found - {template_file}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        sys.exit(1)
    
    # Step 3: Extract available page IDs
    grid_pages, special_pages = extract_page_ids(cshtml_content)
    
    if len(grid_pages) < 2:
        print(f"❌ Error: Need at least 2 grid pages. Found: {grid_pages}")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("Page Configuration")
    print("="*60)
    
    # Step 4: Select outer grid page
    outer_page = select_from_list(grid_pages, "Select OUTER GRID page")
    if not outer_page:
        sys.exit(1)
    
    # Step 5: Select nested grid page (exclude outer grid)
    remaining_grid_pages = [p for p in grid_pages if p != outer_page]
    nested_page = select_from_list(remaining_grid_pages, "Select NESTED GRID page")
    if not nested_page:
        sys.exit(1)
    
    # Step 6: Select completion page (can be any grid page or special page)
    all_pages = grid_pages + special_pages
    remaining_pages = [p for p in all_pages if p not in [outer_page, nested_page]]
    if not remaining_pages:
        completion_page = nested_page  # Fallback if no other pages
        print(f"\n✓ Completion page set to: {completion_page}")
    else:
        completion_page = select_from_list(remaining_pages, "Select COMPLETION page (page after outer grid's Next)")
        if not completion_page:
            sys.exit(1)
    
    # Step 7: Generate output filename
    output_file = f"output/{Path(template_file).stem}_NESTED_OUT.cshtml"
    
    try:
        print("\n" + "="*60)
        print("Running Transformation...")
        print("="*60)
        
        nester = GridNester()
        # Load pages using the selected values (not from text files)
        nester.outer_page = outer_page
        nester.nested_pages = [nested_page]
        nester.load_template(template_file)
        nester.next_to_grid_page = completion_page
        nester.transform()
        nester.save_output(output_file)
        
        print("\n" + "="*60)
        print("SUCCESS: Grid transformation complete!")
        print("="*60)
        print(f"\nInput:  {template_file}")
        print(f"Output: {output_file}")
        print(f"\nConfiguration:")
        print(f"  Outer Grid:    {outer_page}")
        print(f"  Nested Grid:   {nested_page}")
        print(f"  Completion:    {completion_page}")
        
    except (FileNotFoundError, ValueError, IOError) as e:
        print(f"\n❌ ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
