#!/usr/bin/env python3
"""
Gradio Web Interface for Grid Nester Transformation
Fully fixed for Gradio 6+, handles file upload correctly.
"""

import gradio as gr
import os
import sys
import re
from pathlib import Path
import tempfile

# Add scripts directory to path for imports
scripts_dir = Path(__file__).parent
sys.path.insert(0, str(scripts_dir))

from grid_nester import GridNester

# ------------------------
# Helper functions
# ------------------------

def extract_page_ids(cshtml_content):
    pattern = r"<form\s+id=['\"]([^'\"]+)['\"]"
    matches = re.findall(pattern, cshtml_content, re.IGNORECASE)

    grid_pages = set()
    special_pages = set()

    for match in matches:
        if match.lower().startswith('form'):
            continue
        if match.endswith('GridPage'):
            grid_pages.add(match[:-8])
        elif match.endswith('DetailPage'):
            grid_pages.add(match[:-10])
        elif 'Page' in match:
            special_pages.add(match)

    return sorted(grid_pages), sorted(special_pages)

# ------------------------
# Gradio callbacks
# ------------------------

def process_template_file(file_obj):
    """
    Reads uploaded file and extracts pages.
    file_obj can be:
    - str: path (type="file")
    - tuple: (filename, bytes) (type="binary")
    """
    if file_obj is None:
        return gr.update(choices=[]), gr.update(choices=[]), gr.update(choices=[]), "No file uploaded"

    try:
        # Handle both cases: tuple (filename, bytes) or path string
        if isinstance(file_obj, tuple):
            # file_obj = (filename, bytes)
            content = file_obj[1].decode("utf-8")
        else:
            # file_obj is path
            with open(file_obj, "r", encoding="utf-8") as f:
                content = f.read()

        grid_pages, special_pages = extract_page_ids(content)
        if len(grid_pages) < 2:
            return gr.update(choices=[]), gr.update(choices=[]), gr.update(choices=[]), \
                f"❌ Need at least 2 grid pages. Found: {grid_pages}"

        all_pages = grid_pages + special_pages

        return (
            gr.update(choices=grid_pages, value=grid_pages[0]),
            gr.update(choices=grid_pages, value=grid_pages[1]),
            gr.update(choices=all_pages),
            f"✓ Loaded {len(grid_pages)} grid pages, {len(special_pages)} special pages"
        )

    except Exception as e:
        return gr.update(choices=[]), gr.update(choices=[]), gr.update(choices=[]), f"❌ Error: {str(e)}"
    

    
def run_transformation(file_path, outer_page, nested_page, completion_page):
    if not file_path:
        return None, "❌ No template file provided"
    if not outer_page or not nested_page:
        return None, "❌ Please select outer and nested pages"

    try:
        # Load template file (read as text)
        with open(file_path, "r", encoding="utf-8") as f:
            template_content = f.read()

        # Optional: write to temp file if GridNester needs a file
        temp_path = Path(file_path)

        # Run GridNester
        nester = GridNester()
        nester.outer_page = outer_page
        nester.nested_pages = [nested_page]
        nester.load_template(str(temp_path))
        nester.next_to_grid_page = completion_page
        nester.transform()

        # Save output using the **same filename**
        nester.save_output(str(temp_path))

        # Read the output to display
        with open(temp_path, "r", encoding="utf-8") as f:
            output_content = f.read()

        success_msg = f"""
✅ Transformation completed successfully!
• Outer Grid: {outer_page}
• Nested Grid: {nested_page}
• Completion Page: {completion_page}
Output file: {temp_path.name}
"""
        return output_content, success_msg

    except Exception as e:
        return None, f"❌ Transformation failed: {str(e)}"


# ------------------------
# Build Gradio interface
# ------------------------

def create_gradio_interface():
    with gr.Blocks(title="Grid Nester - Nested Grid Transformation") as interface:
        gr.Markdown("# 🔄 Grid Nester - Nested Grid Transformation Tool")

        with gr.Row():
            with gr.Column(scale=1):
                template_upload = gr.File(
                    label="Upload CSHTML Template",
                    file_types=[".cshtml"],
                    type="filepath"  # <-- this is the correct type now
                )

                status_text = gr.Textbox(label="Status", interactive=False, lines=2)

            with gr.Column(scale=1):
                outer_page_dropdown = gr.Dropdown(label="Select Outer Grid Page", choices=[], interactive=True)
                nested_page_dropdown = gr.Dropdown(label="Select Nested Grid Page", choices=[], interactive=True)
                completion_page_dropdown = gr.Dropdown(label="Select Completion Page", choices=[], interactive=True)
                transform_btn = gr.Button("🚀 Run Transformation", variant="primary", size="lg")

        output_textbox = gr.Textbox(label="Transformed CSHTML", lines=20)
        result_status = gr.Textbox(label="Result Status", interactive=False, lines=5)

        # Event bindings
        template_upload.change(
            fn=process_template_file,
            inputs=[template_upload],
            outputs=[outer_page_dropdown, nested_page_dropdown, completion_page_dropdown, status_text]
        )
        transform_btn.click(
            fn=run_transformation,
            inputs=[template_upload, outer_page_dropdown, nested_page_dropdown, completion_page_dropdown],
            outputs=[output_textbox, result_status]
        )

    return interface

# ------------------------
# Main
# ------------------------

def main():
    interface = create_gradio_interface()
    interface.launch(
        theme=gr.themes.Soft(),
        server_name="0.0.0.0",
        server_port=7860,
        share=True
    )

if __name__ == "__main__":
    main()
