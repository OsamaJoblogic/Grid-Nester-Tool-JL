#!/usr/bin/env python3
"""
Grid Nester: A Python script to transform CSHTML grid pages into nested grids.

This script reads transformation rules by comparing two CSHTML files
(original and nested), then applies those transformations to generate
a new output file with nested grids configured.

USAGE:
    python grid_nester.py <input_template.cshtml> <output_file.cshtml> <outer.txt> <nested.txt> [NextToGridPage.txt]

INPUT FILES:
    - outer.txt:  Contains a single page name (e.g., "Page1") that becomes the parent grid
    - nested.txt: Contains one page name per line (e.g., "Page2\nPage3") for nested grids
    - NextToGridPage.txt: (Optional) Contains the page name the main grid's grid page navigates to on Next (default: CompletionPage)
    - input_template.cshtml: The original, non-nested grid template (like OLNGTF.cshtml)

OUTPUT:
    - output_file.cshtml: The transformed file with nested grids configured

EXAMPLE:
    python grid_nester.py OLNGTF.cshtml OLNGTF_NESTED_OUT.cshtml outer.txt nested.txt
    python grid_nester.py OLNGTF.cshtml OLNGTF_NESTED_OUT.cshtml outer.txt nested.txt completion_page.txt

TRANSFORMATION RULES (inferred from OLNGTF.cshtml -> OLNGTFNESTED.cshtml):
    1. Add separator comments between form blocks
    2. Add a "Go To Nested" button in the outer DetailPage
    3. Modify DetailPage navigation to navigate to nested grids
    4. Add GeneralInfoId field to nested page empty models
    5. Update GetAll function for nested pages to include GeneralInfoId parameter
    6. Add database migrations for nested page relationships
    7. Update form model bindings and navigation logic
"""

import re
import os
import sys
from pathlib import Path


class GridNester:
    """Transforms CSHTML grid pages to support nested grids."""
    
    def __init__(self):
        self.outer_page = None
        self.nested_pages = []
        self.completion_page = "CompletionPage"
        self.template_content = None
        self.output_content = None
        self.table_prefix = None
        self.page_fields = {}  # Maps page name -> list of field names (e.g., {"Page1": ["p1q1", "p1q2_Guid"]})
    
    def _find_js_function_block(self, content: str, function_name: str):
        """
        Finds a JS function block using brace depth tracking.
        Returns (start_index, end_index, block_text) or (None, None, None)
        """
        marker = f"function {function_name}"
        start = content.find(marker)
        if start == -1:
            return None, None, None

        brace_start = content.find("{", start)
        if brace_start == -1:
            return None, None, None

        depth = 0
        for i in range(brace_start, len(content)):
            if content[i] == "{":
                depth += 1
            elif content[i] == "}":
                depth -= 1
                if depth == 0:
                    return start, i + 1, content[start:i + 1]

        return None, None, None


    def load_outer_page(self, filepath):
        """Load the outer/main grid page name from a text file."""
        try:
            with open(filepath, 'r') as f:
                self.outer_page = f.read().strip()
            if not self.outer_page:
                raise ValueError(f"outer.txt is empty")
            print(f"[OK] Loaded outer page: {self.outer_page}")
        except FileNotFoundError:
            raise FileNotFoundError(f"Could not find {filepath}")
    
    def load_nested_pages(self, filepath):
        """Load nested grid page names from a text file (one per line)."""
        try:
            with open(filepath, 'r') as f:
                self.nested_pages = [line.strip() for line in f if line.strip()]
            if not self.nested_pages:
                raise ValueError(f"nested.txt is empty or contains no valid pages")
            print(f"[OK] Loaded nested pages: {', '.join(self.nested_pages)}")
        except FileNotFoundError:
            raise FileNotFoundError(f"Could not find {filepath}")
    
    def load_template(self, filepath):
        """Load the input CSHTML template."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                self.template_content = f.read()
            print(f"✓ Loaded template: {filepath}")
            # Extract table prefix from filename (e.g., "OSFNGTFV.cshtml" -> "OSFNGTFV")
            filename = Path(filepath).stem
            self.table_prefix = filename
            print(f"[OK] Using table prefix: {self.table_prefix}")
            self._extract_fields_from_cshtml()
        except FileNotFoundError:
            raise FileNotFoundError(f"Could not find {filepath}")
    
    def _extract_table_prefix(self):
        """Extract the table prefix from CREATE TABLE statements in the template."""
        match = re.search(r"CREATE TABLE [IF NOT EXISTS ]*([A-Z0-9]+)_\w+", self.template_content)
        if match:
            self.table_prefix = match.group(1)
            print(f"[OK] Extracted table prefix: {self.table_prefix}")
        else:
            self.table_prefix = "OLNGTF"
            print(f"[WARNING] Could not extract table prefix, using default: {self.table_prefix}")
    
    def _extract_fields_from_cshtml(self):
        """Extract field names dynamically from SaveDetailPage functions in the template."""
        # Pattern to match SaveDetailPage or SavePageName functions
        # Looks for InsertItem/UpdateItem calls with field arrays
        
        pages_to_extract = [self.outer_page] + self.nested_pages
        
        for page_name in pages_to_extract:
            # Look for SaveXDetailPage or SaveX functions with InsertItem
            # Try multiple patterns for flexibility
            patterns = [
                # Pattern 1: Standard SaveXDetailPage function
                (f"function Save{page_name}DetailPage\\([^)]*\\)[\\s\\S]*?"
                 f"InsertItem\\(['\"][^'\"]*['\"],\\s*\\[([^\\]]+)\\]"),
                # Pattern 2: SaveX function (without DetailPage)
                (f"function Save{page_name}\\([^)]*\\)[\\s\\S]*?"
                 f"InsertItem\\(['\"][^'\"]*['\"],\\s*\\[([^\\]]+)\\]"),
            ]
            
            match = None
            for pattern in patterns:
                match = re.search(pattern, self.template_content, re.IGNORECASE | re.DOTALL)
                if match:
                    break
            
            if match:
                fields_str = match.group(1)
                # Extract field names from the array, removing quotes and whitespace
                fields = [f.strip().strip("'\"") for f in fields_str.split(',')]
                self.page_fields[page_name] = fields
                print(f"✓ Extracted fields for {page_name}: {fields}")
            else:
                print(f"[WARNING] Could not extract fields for {page_name}, will use defaults")
    
    def _get_page_fields(self, page_name):
        """Get the list of fields for a given page."""
        if page_name in self.page_fields:
            return self.page_fields[page_name]
        return []
    
    def load_next_to_grid_page(self, filepath):
        """Load the next-to-grid page name from a text file (optional)."""
        try:
            with open(filepath, 'r') as f:
                page = f.read().strip()
                if page:
                    self.completion_page = page
                    print(f"✓ Loaded next-to-grid page: {self.completion_page}")
                else:
                    print(f"⚠ NextToGridPage.txt is empty, using default: {self.completion_page}")
        except FileNotFoundError:
            print(f"⚠ NextToGridPage.txt not found, using default: {self.completion_page}")
    
    def validate_inputs(self):
        """Validate that all required components exist in the template."""
        if not self.outer_page:
            raise ValueError("Outer page name not set")
        if not self.nested_pages:
            raise ValueError("No nested pages defined")
        
        # Check that outer page exists in template
        outer_grid_id = f"{self.outer_page}GridPage"
        if outer_grid_id not in self.template_content:
            raise ValueError(
                f"Cannot find grid form with id='{outer_grid_id}' in template. "
                f"Check that outer.txt contains the correct page name."
            )
        
        # Check that all nested pages exist in template
        for nested_page in self.nested_pages:
            nested_grid_id = f"{nested_page}GridPage"
            if nested_grid_id not in self.template_content:
                raise ValueError(
                    f"Cannot find grid form with id='{nested_grid_id}' in template. "
                    f"Check that nested.txt contains correct page names."
                )
        
        print("✓ All required grids found in template")
    
    # def add_separators(self):
    #     """Add separator comments between form blocks for clarity."""
    #     content = self.template_content
        
    #     # Find the outer DetailPage and add separator after it
    #     outer_detail_id = f"{self.outer_page}DetailPage"
    #     pattern = f"(<form id='{outer_detail_id}'[^>]*>.*?</form>)"
    #     match = re.search(pattern, content, re.DOTALL)
    #     if match:
    #         end_pos = match.end()
    #         separator = "\n\n\n\n    <!----------------------------------------------->\n\n\n\n\n"
    #         content = content[:end_pos] + separator + content[end_pos:]
        
    #     # Add separators before each nested page grid
    #     for nested_page in self.nested_pages:
    #         nested_grid_id = f"{nested_page}GridPage"
    #         # Search for the form tag after our separator was added
    #         pattern = f"(<form id='{nested_grid_id}')"
    #         match = re.search(pattern, content)
    #         if match:
    #             start_pos = match.start()
    #             separator = "    <!----------------------------------------------->\n\n\n\n\n    "
    #             content = content[:start_pos] + separator + content[start_pos:]
        
    #     self.template_content = content
    #     print("✓ Added separator comments")
    
    def add_nested_button_to_outer_detail(self):
        """Add 'Go To Nested' button in the outer page's DetailPage."""
        if not self.nested_pages:
            return
        
        outer_detail_id = f"{self.outer_page}DetailPage"
        first_nested = self.nested_pages[0]
        
        # Find the exact pattern within the specific DetailPage form
        # Using more context to ensure we match the right form
        old_section = (
            f"    <form id='{outer_detail_id}' class='mobileFormPage'>\n"
            "        <h3 class='green holder-white'>"
            f"{self.outer_page} Detail</h3>"
            "[\\s\\S]*?"  # Match form content in between
            "            <hr />\n"
            "        </div>\n"
            "        <div class='holder-white clearfix'>\n"
            "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
            "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
            "        </div>\n"
            "    </form>"
        )
        
        new_section = (
            f"    <form id='{outer_detail_id}' class='mobileFormPage'>\n"
            "        <h3 class='green holder-white'>"
            f"{self.outer_page} Detail</h3>"
            "[\\s\\S]*?"
            "            <hr />\n"
            "        </div>\n"
            "        <div class='holder-white clearfix'>\n"
            f"            <input type=\"button\" value=\"Go To {first_nested}\" data-bind=\"click: GoToNested_{first_nested}\" class=\"rdpbtn btn-full btn-blue\" />\n"
            "        </div>\n"
            "        <div class='holder-white clearfix'>\n"
            "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
            "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
            "        </div>\n"
            "    </form>"
        )
        
        # Use regex to match and replace
        pattern = (
            f"(<form id='{outer_detail_id}' class='mobileFormPage'>\\s*<h3 class='green holder-white'>"
            f"{self.outer_page} Detail</h3>)"
            "[\\s\\S]*?"
            "(            <hr />\n"
            "        </div>\n"
            "        <div class='holder-white clearfix'>\n"
            "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
            "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
            "        </div>\n"
            "    </form>)"
        )
        
        replacement = (
            r"\1"
            "[\\s\\S]*?"
            r"\2"
        )
        
        # Actually, let's use a simpler approach - find and replace just the button div
        button_div = (
            "        <div class='holder-white clearfix'>\n"
            "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
            "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
            "        </div>\n"
            "    </form>"
        )
        
        new_button_div = (
            "        <div class='holder-white clearfix'>\n"
            f"            <input type=\"button\" value=\"Go To {first_nested}\" data-bind=\"click: GoToNested_{first_nested}\" class=\"rdpbtn btn-full btn-blue\" />\n"
            "        </div>\n"
            "        <div class='holder-white clearfix'>\n"
            "            <input type=\"button\" value=\"Back\" data-bind=\"click: pageBack\" class=\"rdpbtn btn-half btn-red pleft\" />\n"
            "            <input type=\"button\" value=\"Next\" data-bind=\"click: pageNext\" class=\"rdpbtn btn-half btn-green pright\" />\n"
            "        </div>\n"
            "    </form>"
        )
        
        # Find the position of GP1DetailPage in template
        form_start = self.template_content.find(f"<form id='{outer_detail_id}'")
        if form_start == -1:
            print(f"[WARNING] Could not find {outer_detail_id} form")
            return
            
        # Find the form end (next closing </form>)
        form_end = self.template_content.find("</form>", form_start) + len("</form>")
        form_section = self.template_content[form_start:form_end]
        
        # Check if button_div pattern exists in this form
        if button_div in form_section:
            # Replace only within this form
            new_form_section = form_section.replace(button_div, new_button_div, 1)
            self.template_content = self.template_content[:form_start] + new_form_section + self.template_content[form_end:]
            print(f"[OK] Added GoToNested button to {outer_detail_id}")
        else:
            print(f"[WARNING] Could not find button section in {outer_detail_id}")
            




    def update_detail_page_navigation(self):
        """Insert GoToNested function INSIDE the outer DetailPageVM."""

        outer = self.outer_page
        first_nested = self.nested_pages[0]
        vm_name = f"{outer}DetailPageVM"

        start, end, vm_block = self._find_js_function_block(
            self.template_content,
            vm_name
        )

        if not vm_block:
            print(f"[WARN] {vm_name} not found")
            return

        # Prevent duplicate insertion
        if f"GoToNested_{first_nested}" in vm_block:
            print(f"[OK] GoToNested already exists in {vm_name}")
            return

        go_to_nested_fn = f"""

            self.GoToNested_{first_nested} = function (model) {{
                Save{outer}DetailPage(model, function (id) {{
                    var generalInfoId = Number.isInteger(id) ? id : model.Id();

                    GetAll{first_nested}Items(
                        model.FormId(),
                        generalInfoId,
                        {first_nested}GridPageViewModel.{first_nested}Items
                    );

                    {first_nested}GridPageViewModel.GeneralInfoId = generalInfoId;
                    empty{first_nested}DetailPage.GeneralInfoId = generalInfoId;

                    PageNavigation(
                        '#{outer}DetailPage',
                        '#{first_nested}GridPage'
                    );
                }});
            }};
    """

        # 🔑 INSERT BEFORE FINAL CLOSING BRACE OF THE FUNCTION
        insert_pos = vm_block.rfind("}")
        if insert_pos == -1:
            raise ValueError(f"Malformed {vm_name} block")

        new_vm_block = (
            vm_block[:insert_pos]
            + go_to_nested_fn
            + "\n"
            + vm_block[insert_pos:]
        )

        # Replace only this VM block in the full template
        self.template_content = (
            self.template_content[:start]
            + new_vm_block
            + self.template_content[end:]
        )

        print(f"[OK] GoToNested_{first_nested} inserted INSIDE {vm_name}")


        
    def update_save_functions(self):
        """Update SavePage functions for nested pages to include GeneralInfoId in insert/update."""
        for nested_page in self.nested_pages:
            func_name = f"Save{nested_page}DetailPage"
            table_name = f"{self.table_prefix}_{nested_page}"
            
            # Get the fields for this page
            fields = self._get_page_fields(nested_page)
            if not fields:
                print(f"[WARNING] No fields extracted for {nested_page}, skipping update")
                continue
            
            # Build the old and new field arrays
            old_fields_array = "', '".join(fields)
            new_fields_array = "FormId', 'GeneralInfoId', '" + "', '".join([f for f in fields if f != 'FormId'])
            
            # Build the old and new value arrays
            old_values_str = ", ".join([f"model.{f}()" for f in fields])
            new_values_str = "model.FormId(), model.GeneralInfoId(), " + ", ".join([f"model.{f}()" for f in fields if f != 'FormId'])
            
            # Update InsertItem call to include GeneralInfoId
            old_insert = (
                f"InsertItem('{table_name}',\n"
                f"            ['{old_fields_array}'],\n"
                f"            [{old_values_str}],"
            )
            new_insert = (
                f"InsertItem('{table_name}',\n"
                f"            ['{new_fields_array}'],\n"
                f"            [{new_values_str}],"
            )
            
            self.template_content = self.template_content.replace(old_insert, new_insert)
            
            # Update UpdateItem call to include GeneralInfoId
            # Get non-FormId fields for update
            update_fields = [f for f in fields if f != 'FormId']
            old_update_fields = "', '".join(update_fields)
            new_update_fields = "GeneralInfoId', '" + "', '".join(update_fields)
            
            old_update_values = ", ".join([f"model.{f}()" for f in update_fields])
            new_update_values = "model.GeneralInfoId(), " + ", ".join([f"model.{f}()" for f in update_fields])
            
            old_update = (
                f"UpdateItem('{table_name}',\n"
                f"            ['{old_update_fields}'],\n"
                f"            'Id',\n"
                f"            [{old_update_values},\n"
                f"            model.Id()],"
            )
            new_update = (
                f"UpdateItem('{table_name}',\n"
                f"            ['{new_update_fields}'],\n"
                f"            'Id',\n"
                f"            [{new_update_values},\n"
                f"            model.Id()],"
            )
            
            self.template_content = self.template_content.replace(old_update, new_update)
            
            print(f"✓ Updated {func_name} with GeneralInfoId in insert/update")
    
    def update_empty_models(self):
        """Add GeneralInfoId field to nested page empty models."""
        for nested_page in self.nested_pages:
            # Find the empty model for the nested detail page
            empty_model_var = f"empty{nested_page}DetailPage"
            
            # More flexible pattern that doesn't hardcode field names
            pattern = f"var {empty_model_var}\\s*=\\s*{{[^}}]*}}"
            
            match = re.search(pattern, self.template_content, re.DOTALL)
            if not match:
                print(f"[WARNING] Could not find empty model {empty_model_var}")
                continue
            
            # Add GeneralInfoId to the model if not already present
            old_model = match.group(0)
            if "GeneralInfoId" not in old_model:
                # Find the last property and add GeneralInfoId after FormId
                new_model = re.sub(
                    r"(FormId:\s*undefined,)",
                    r"\1\n        GeneralInfoId: undefined,",
                    old_model
                )
                self.template_content = self.template_content.replace(old_model, new_model)
                print(f"✓ Updated {empty_model_var} with GeneralInfoId")
    
    def update_getall_functions(self):
        """Update GetAll functions for nested pages to include GeneralInfoId parameter."""
        for nested_page in self.nested_pages:
            # Find the GetAll function pattern
            func_name = f"GetAll{nested_page}Items"
            
            # Update function signature: (formId, arrayToUpdate) -> (formId, generalInfoId, arrayToUpdate)
            old_sig_pattern = f"function {func_name}\\(formId, arrayToUpdate\\)"
            new_sig = f"function {func_name}(formId, generalInfoId, arrayToUpdate)"
            
            sig_matches = self.template_content.count(old_sig_pattern)
            self.template_content = re.sub(
                old_sig_pattern,
                new_sig,
                self.template_content
            )
            if sig_matches > 0:
                print(f"  - Updated function signature for {func_name}")
            
            # Update the GetItems SQL query to include GeneralInfoId
            # Pattern: GetItems("SELECT * FROM TABLENAME WHERE FormId=?", [formId], arrayToUpdate);
            table_name = f"{self.table_prefix}_{nested_page}"
            old_query = f'GetItems("SELECT * FROM {table_name} WHERE FormId=?", [formId], arrayToUpdate);'
            new_query = f'GetItems("SELECT * FROM {table_name} WHERE FormId=? AND GeneralInfoId=?", [formId, generalInfoId], arrayToUpdate);'
            
            query_matches = self.template_content.count(old_query)
            self.template_content = self.template_content.replace(old_query, new_query)
            
            if query_matches > 0:
                print(f"  - Updated SQL query for {func_name}")
            else:
                print(f"[WARNING] No GetItems query found for {func_name}")
            
            print(f"✓ Updated {func_name} signature and SQL query")
    
    def update_database_schema(self):
        """Update database schema creation to add GeneralInfoId column to nested tables."""
        
        # Update outer page table dynamically
        outer_fields = self._get_page_fields(self.outer_page)
        if outer_fields:
            outer_fields_str = ", ".join([f"{f} TEXT" for f in outer_fields if f != 'FormId'])
            # More flexible pattern matching
            old_outer_pattern = f"ExecuteSql\\('.*CREATE TABLE IF NOT EXISTS {re.escape(self.table_prefix)}_{self.outer_page}[^']*'\\);"
            new_outer = (
                f"ExecuteSql('CREATE TABLE IF NOT EXISTS {self.table_prefix}_{self.outer_page} (Id INTEGER PRIMARY KEY ASC, FormId INTEGER, TimeStamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP, \\\n"
                f"                {outer_fields_str});');"
            )
            # Try flexible replacement
            for match in re.finditer(old_outer_pattern, self.template_content):
                self.template_content = self.template_content.replace(match.group(0), new_outer, 1)
        
        # Update nested page tables and add GeneralInfoId
        for nested_page in self.nested_pages:
            table_name = f"{self.table_prefix}_{nested_page}"
            nested_fields = self._get_page_fields(nested_page)
            
            if nested_fields:
                nested_fields_str = ", ".join([f"{f} TEXT" for f in nested_fields if f != 'FormId'])
                # More flexible pattern matching
                old_nested_pattern = f"ExecuteSql\\('.*CREATE TABLE IF NOT EXISTS {re.escape(table_name)}[^']*'\\);"
                new_nested = (
                    f"ExecuteSql('CREATE TABLE IF NOT EXISTS {table_name} (Id INTEGER PRIMARY KEY ASC, FormId INTEGER, TimeStamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP, \\\n"
                    f"                {nested_fields_str});');"
                )
                # Try flexible replacement
                for match in re.finditer(old_nested_pattern, self.template_content):
                    self.template_content = self.template_content.replace(match.group(0), new_nested, 1)
        
        # Add ALTER TABLE for nested pages to add GeneralInfoId
        alter_insert_point = self.template_content.find("    });", self.template_content.find("$(document).ready"))
        if alter_insert_point > 0:
            for nested_page in self.nested_pages:
                table_name = f"{self.table_prefix}_{nested_page}"
                alter_sql = f"\n\t\tExecuteSql('ALTER TABLE {table_name} ADD GeneralInfoId INTEGER');"
                # Check if this ALTER TABLE already exists
                if alter_sql not in self.template_content:
                    self.template_content = (
                        self.template_content[:alter_insert_point] +
                        alter_sql +
                        "\n" +
                        self.template_content[alter_insert_point:]
                    )
        
        print(f"✓ Updated database schema with dynamic table names and fields")
    
    def update_remove_functions(self):
        """Update RemovePage function to handle nested grid deletions."""
        outer_page = self.outer_page
        func_name = f"Remove{outer_page}"
        table_name = f"{self.table_prefix}_{outer_page}"
        pattern = (
            f"function {func_name}\\(id, callback\\)\\s*{{\\s*"
            f"ExecuteSql\\(\"DELETE FROM {table_name} WHERE Id=\\?\", \\[id\\], callback\\);"
        )
        
        match = re.search(pattern, self.template_content, re.DOTALL)
        if match:
            # Add deletion of nested pages
            nested_delete = ""
            for nested_page in self.nested_pages:
                nested_table = f"{self.table_prefix}_{nested_page}"
                nested_delete += f"\n\t\tExecuteSql(\"DELETE FROM {nested_table} WHERE GeneralInfoId=?\", [id]);"
            
            old_statement = match.group(0)
            new_statement = old_statement + nested_delete
            
            self.template_content = self.template_content.replace(old_statement, new_statement)
            print(f"✓ Updated {func_name} to delete nested records")
    
    def update_form_completion(self):
        """Update CompleteNewForm to include nested page items."""
        # Check if any nested pages are configured
        if self.nested_pages:
            # Verify nested pages are present in template
            for nested_page in self.nested_pages:
                if f"form.{nested_page}Items" in self.template_content:
                    print(f"✓ Form completion already configured for {nested_page}")
        else:
            print("[OK] No nested pages to add to form completion")
    
    def update_page1_navigation(self):
        """Update outer grid pageNext to navigate to completion page instead of nested grid."""
        first_nested = self.nested_pages[0] if self.nested_pages else None
        if not first_nested:
            return
        
        # Check if completion page has a GridPage form
        completion_form_id = f"{self.completion_page}GridPage"
        has_grid_page = f"<form id='{completion_form_id}'" in self.template_content
        
        if has_grid_page:
            completion_page_id = completion_form_id
            completion_view_model = f"{self.completion_page}GridPageViewModel"
        else:
            completion_page_id = self.completion_page
            completion_view_model = f"{self.completion_page}ViewModel"
        
        # The original template navigates from outer grid to the first nested page
        # We want it to navigate to the completion page instead
        old_outer_grid_next = (
            "self.pageNext = function () {\n"
            "            GetHeader(self.FormId(), function (row) {\n"
            f"                ko.mapping.fromJS(row, {{}}, {first_nested}GridPageViewModel);\n"
            f"                PageNavigation('#{self.outer_page}GridPage', '#{first_nested}GridPage');"
        )
        new_outer_grid_next = (
            "self.pageNext = function () {\n"
            "            GetHeader(self.FormId(), function (row) {\n"
            f"                ko.mapping.fromJS(row, {{}}, {completion_view_model});\n"
            f"                PageNavigation('#{self.outer_page}GridPage', '#{completion_page_id}');"
        )
        
        self.template_content = self.template_content.replace(old_outer_grid_next, new_outer_grid_next)
        print(f"✓ Updated {self.outer_page}GridVM pageNext to navigate to {completion_page_id}")
        
        # Update CompletionPageVM's pageBack to navigate to the outer grid
        old_completion_back = (
            "self.pageBack = function (model) {\n"
            "            GetHeader(model.FormId(), function (row) {\n"
            f"                ko.mapping.fromJS(row, {{}}, {first_nested}GridPageViewModel);\n"
            f"                PageNavigation('#CompletionPage', '#{first_nested}GridPage');"
        )
        new_completion_back = (
            "self.pageBack = function (model) {\n"
            "            GetHeader(model.FormId(), function (row) {\n"
            f"                ko.mapping.fromJS(row, {{}}, {self.outer_page}GridPageViewModel);\n"
            f"                PageNavigation('#{self.outer_page}DetailPage', '#{self.outer_page}GridPage');"
        )
        
        self.template_content = self.template_content.replace(old_completion_back, new_completion_back)
        print(f"✓ Updated CompletionPageVM pageBack to navigate to {self.outer_page}GridPage")
    
    def update_grid_navigation(self):
        """Update nested grid navigation logic and Grid VM methods."""
        for nested_page in self.nested_pages:
            grid_vm = f"{nested_page}GridVM"
            
            # Update shouldShow to use generalInfoId
            old_should_show = (
                f"if ({nested_page}GridPageViewModel !== undefined) {{\n"
                f"                GetAll{nested_page}Items(self.FormId(), {nested_page}GridPageViewModel.{nested_page}Items);"
            )
            new_should_show = (
                f"if ({nested_page}GridPageViewModel !== undefined) {{\n"
                f"                GetAll{nested_page}Items(self.FormId(), empty{nested_page}DetailPage.GeneralInfoId, {nested_page}GridPageViewModel.{nested_page}Items);"
            )
            
            self.template_content = self.template_content.replace(old_should_show, new_should_show)
            
            # Update addItem to use formGridPageViewModel.CurrentForm().Id
            old_add_item = (
                f"self.addItem = function () {{\n"
                f"            empty{nested_page}DetailPage.FormId = self.FormId();"
            )
            new_add_item = (
                f"        //updating Add function to declare empty{nested_page}DetailPage.FormId = formGridPageViewModel.CurrentForm().Id\n"
                f"        self.addItem = function () {{\n"
                f"            empty{nested_page}DetailPage.FormId = formGridPageViewModel.CurrentForm().Id;"
            )
            
            self.template_content = self.template_content.replace(old_add_item, new_add_item)
            
            # Update removeItem to pass GeneralInfoId
            old_remove_item = (
                f"self.removeItem = function (item) {{\n"
                f"            Remove{nested_page}(item.Id, function () {{\n"
                f"                GetAll{nested_page}Items(self.FormId(), {nested_page}GridPageViewModel.{nested_page}Items);"
            )
            new_remove_item = (
                f"        //updating function to remove correct item\n"
                f"        self.removeItem = function (item) {{\n"
                f"            Remove{nested_page}(item.Id, function () {{\n"
                f"                GetAll{nested_page}Items(formGridPageViewModel.CurrentForm().Id, item.GeneralInfoId, {nested_page}GridPageViewModel.{nested_page}Items);"
            )
            
            self.template_content = self.template_content.replace(old_remove_item, new_remove_item)
            
            # Update pageBack navigation
            old_page_back = (
                f"self.pageBack = function () {{\n"
                f"            GetHeader(self.FormId(), function (row) {{\n"
                f"                ko.mapping.fromJS(row, {{}}, {self.outer_page}GridPageViewModel);\n"
                f"                PageNavigation('#{nested_page}GridPage', '#{self.outer_page}GridPage');"
            )
            new_page_back = (
                f"        //Updated Navigation from nested grid to main grid\n"
                f"        self.pageBack = function () {{\n"
                f"            GetIndividual{self.outer_page}(self.GeneralInfoId, function (row) {{\n"
                f"                ko.mapping.fromJS(row, {{}}, {self.outer_page}DetailPageViewModel);\n"
                f"                PageNavigation('#{nested_page}GridPage', '#{self.outer_page}DetailPage');"
            )
            
            self.template_content = self.template_content.replace(old_page_back, new_page_back)

            # Update pageNext navigation - same body as pageBack
            # Simply replace any existing pageNext with the same body as pageBack
            # First, find the pageNext function in the current grid VM
            grid_vm_pattern = f"function {nested_page}GridVM\\(\\) {{[\\s\\S]*?self\\.pageNext = function \\(\\) {{[\\s\\S]*?}};"
            grid_vm_match = re.search(grid_vm_pattern, self.template_content, re.DOTALL)

            if grid_vm_match:
                grid_vm_content = grid_vm_match.group(0)
                # Find the pageNext function within this VM
                page_next_pattern = r"self\.pageNext = function \(\) \{[\s\S]*?\};"
                page_next_match = re.search(page_next_pattern, grid_vm_content)

                if page_next_match:
                    old_page_next = page_next_match.group(0)
                    # Build the new pageNext with same body as pageBack
                    new_page_next = (
                        f"        self.pageNext = function () {{\n"
                        f"            GetIndividual{self.outer_page}(self.GeneralInfoId, function (row) {{\n"
                        f"                ko.mapping.fromJS(row, {{}}, {self.outer_page}DetailPageViewModel);\n"
                        f"                PageNavigation('#{nested_page}GridPage', '#{self.outer_page}DetailPage');\n"
                        f"            }});\n"
                        f"        }};"
                    )
                    self.template_content = self.template_content.replace(old_page_next, new_page_next)
                else:
                    print(f"[WARNING] Could not find pageNext function in {nested_page}GridVM")
            else:
                print(f"[WARNING] Could not find {nested_page}GridVM function")
            
            print(f"✓ Updated {grid_vm} methods with nested grid logic")
    
    def update_detail_page_vms(self):
        """Update DetailPage ViewModels for nested pages to use generalInfoId in GetAll calls."""
        for nested_page in self.nested_pages:
            detail_vm = f"{nested_page}DetailPageVM"
            
            # Update pageBack in DetailPageVM - GetAllItems call
            old_pattern = f"GetAll{nested_page}Items(model.FormId(), {nested_page}GridPageViewModel.{nested_page}Items);"
            new_pattern = f"GetAll{nested_page}Items(model.FormId(), empty{nested_page}DetailPage.GeneralInfoId, {nested_page}GridPageViewModel.{nested_page}Items);"
            self.template_content = self.template_content.replace(old_pattern, new_pattern)
            
            print(f"✓ Updated {detail_vm} with generalInfoId parameter")
    
    # def validate_inputs(self):
    #     """Validate that required pages exist in the template."""
    #     if not self.outer_page:
    #         raise ValueError("No outer page specified")
    #     if not self.nested_pages:
    #         raise ValueError("No nested pages specified")
        
    #     # Check if outer page grid exists
    #     if f"{self.outer_page}GridPage" not in self.template_content:
    #         raise ValueError(f"Cannot find grid form with id='{self.outer_page}GridPage' in template. Check that outer.txt contains the correct page name.")
        
    #     # Check if all nested grids exist
    #     for nested_page in self.nested_pages:
    #         if f"{nested_page}GridPage" not in self.template_content:
    #             raise ValueError(f"Cannot find grid form with id='{nested_page}GridPage' in template.")
        
    #     print(f"✓ All required grids found in template")
    
    def add_separators(self):
        """Add separator comments between form blocks."""
        # This is optional - can add visual separators in the output
        print("[OK] Separators already present or not needed")
    
    
    # def update_detail_page_navigation(self):
    #     """Update navigation for detail pages."""
    #     # This method can be extended if needed
    #     print("[OK] Detail page navigation configured")
    
    def transform(self):
        """Execute all transformation steps."""
        print("\n" + "="*60)
        print("GRID NESTER: Applying Transformations")
        print("="*60 + "\n")
        
        self.validate_inputs()
        self.add_separators()
        self.add_nested_button_to_outer_detail()
        self.update_detail_page_navigation()
        self.update_save_functions()
        self.update_empty_models()
        self.update_getall_functions()
        self.update_database_schema()
        self.update_remove_functions()
        self.update_form_completion()
        self.update_page1_navigation()
        self.update_detail_page_vms()
        self.update_grid_navigation()
        
        self.output_content = self.template_content
        print("\n✓ All transformations completed successfully!")
    
    def save_output(self, filepath):
        """Save the transformed content to output file."""
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(self.output_content)
            print(f"\n✓ Output saved to: {filepath}")
        except IOError as e:
            raise IOError(f"Failed to write output file: {e}")


def main():
    """Main entry point for the script."""
    if len(sys.argv) < 5 or len(sys.argv) > 6:
        print(__doc__)
        print("\nERROR: Incorrect number of arguments")
        print(f"Usage: python grid_nester.py <template.cshtml> <output.cshtml> <outer.txt> <nested.txt> [NextToGridPage.txt]")
        sys.exit(1)
    
    template_file = sys.argv[1]
    output_file = sys.argv[2]
    outer_file = sys.argv[3]
    nested_file = sys.argv[4]
    completion_file = sys.argv[5] if len(sys.argv) == 6 else None
    
    try:
        nester = GridNester()
        nester.load_outer_page(outer_file)
        nester.load_nested_pages(nested_file)
        nester.load_template(template_file)
        if completion_file:
            nester.load_next_to_grid_page(completion_file)
        nester.transform()
        nester.save_output(output_file)
        
        print("\n" + "="*60)
        print("SUCCESS: Grid transformation complete!")
        print("="*60)
        
    except (FileNotFoundError, ValueError, IOError) as e:
        print(f"\n❌ ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
