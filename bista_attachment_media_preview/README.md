# Attachment Media Preview & Thumbnails

Odoo 19 module for **ir.attachment** thumbnails and rich previews.

Supported thumbnail generation (best effort):

| Group | Formats |
|-------|---------|
| Office | DOCX, XLS, XLSX, RTF (+ ODT/ODS/PPT via LibreOffice) |
| Vector | AI, EPS, SVG |
| Video | MP4, MOV, WEBM, MKV, AVI, … (ffmpeg frame) |
| 3D | STL, OBJ, DAE, FBX, STP/STEP |
| Other | PDF, raster images |

## Features

- Server-side thumbnail generation on upload (stored on `ir.attachment.thumbnail`, reused everywhere).
- Chatter attachment cards, **Documents** kanban, and **FileViewer** (binary fields / previews).
- Click to open: PDF/AI in PDF.js, video player, SVG as image, STL/OBJ/DAE in Three.js 3D viewer.
- Fallback: standard mimetype icon when generation fails.
- **Settings ? Technical ? Generate media thumbnails** wizard + scheduled job for existing files.

## Install

1. Add this folder to your `addons_path`.
2. Install Python extras (recommended):

   ```bash
   pip install -r requirements.txt
   ```

3. Optional system tools:
   - **LibreOffice** (`soffice`) — office documents (DOCX, XLS, RTF)
   - **ffmpeg** — video (MP4, MOV)
   - **pdftoppm** (Poppler), **magick** or **gswin64c** — PDF/EPS/AI
   - **FreeCADCmd** — STEP/STP when Python mesh loaders are unavailable

4. Install module **Attachment Media Preview & Thumbnails** (depends on `mail`, `web`, `documents`).

## Backfill existing attachments

Run **Generate media thumbnails** from the menu, or wait for the cron (every 5 minutes, 100 records/batch).
