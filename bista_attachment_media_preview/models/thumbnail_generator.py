# -*- coding: utf-8 -*-
"""Best-effort attachment thumbnail generation (PNG/JPEG bytes)."""
import base64
import io
import logging
import os
import re
import shutil
import subprocess
import tempfile

from odoo.tools.image import image_process

_logger = logging.getLogger(__name__)

THUMB_SIZE = (256, 256)

OFFICE_EXTENSIONS = frozenset({
    'doc', 'docx', 'xls', 'xlsx', 'rtf', 'odt', 'ods', 'ppt', 'pptx',
})
OFFICE_MIMETYPES = frozenset({
    'application/msword',
    'application/vnd.ms-excel',
    'application/vnd.ms-powerpoint',
    'application/rtf',
    'text/rtf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/vnd.ms-excel.sheet.macroenabled.12',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.template',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    'application/vnd.oasis.opendocument.text',
    'application/vnd.oasis.opendocument.spreadsheet',
    'application/vnd.oasis.opendocument.presentation',
})

MODEL3D_EXTENSIONS = frozenset({
    'stl', 'obj', 'dae', 'fbx', 'stp', 'step',
})
MODEL3D_MIMETYPES = frozenset({
    'model/stl',
    'application/sla',
    'application/vnd.ms-pki.stl',
    'model/vnd.collada+xml',
})

VIDEO_EXTENSIONS = frozenset({
    'mp4', 'webm', 'mkv', 'mov', 'avi', 'mpeg', 'mpg', 'm4v',
})


def _resize_png(raw_png):
    return image_process(raw_png, size=THUMB_SIZE, crop='center', quality=85, output_format='JPEG')


def _ext(name):
    if not name or '.' not in name:
        return ''
    return name.rsplit('.', 1)[-1].lower()


def preview_category(mimetype, name):
    """Return preview kind: pdf, office, vector, model3d, video, image, or empty."""
    ext = _ext(name)
    mt = (mimetype or '').lower()
    if mt.startswith('application/pdf') or ext == 'pdf':
        return 'pdf'
    if ext in OFFICE_EXTENSIONS or mt in OFFICE_MIMETYPES:
        return 'office'
    if ext == 'ai' or 'illustrator' in mt:
        return 'ai'
    if ext in ('eps', 'ps') or mt in ('application/postscript', 'application/eps', 'image/x-eps'):
        return 'eps'
    if ext == 'svg' or mt == 'image/svg+xml':
        return 'svg'
    if ext in MODEL3D_EXTENSIONS:
        return 'model3d'
    if mt in MODEL3D_MIMETYPES:
        return 'model3d'
    if mt.startswith('video/') or ext in VIDEO_EXTENSIONS:
        return 'video'
    if mt.startswith('image/') and mt != 'image/svg+xml':
        return 'image'
    return ''


def _raw_starts_pdf(raw):
    return raw[:5] == b'%PDF-'


def generate_thumbnail(raw, mimetype, name):
    """
    :return: (jpeg_bytes or None, error_message or None)
    """
    if not raw:
        return None, 'empty'

    category = preview_category(mimetype, name)
    if not category:
        return None, 'unsupported'

    try:
        if category == 'image':
            thumb = _resize_png(raw)
            return thumb, None if thumb else 'image_process_failed'
        if category == 'pdf':
            return _thumbnail_pdf(raw), None
        if category == 'office':
            thumb = _thumbnail_office(raw, name, mimetype)
            return thumb, None if thumb else 'office_conversion_failed'
        if category in ('ai',):
            return _thumbnail_pdf_or_vector(raw, name), None
        if category == 'svg':
            return _thumbnail_svg(raw), None
        if category == 'eps':
            return _thumbnail_eps(raw), None
        if category == 'video':
            return _thumbnail_video(raw, name), None
        if category == 'model3d':
            return _thumbnail_3d(raw, name), None
    except Exception as exc:
        _logger.info('Thumbnail generation failed for %s: %s', name, exc)
        return None, str(exc)
    return None, 'unsupported'


def _thumbnail_pdf(raw):
    pdf_raw = raw
    if not _raw_starts_pdf(raw):
        return None
    try:
        import pymupdf
        doc = pymupdf.open(stream=pdf_raw, filetype='pdf')
        page = doc.load_page(0)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(0.5, 0.5), alpha=False)
        img_bytes = pix.tobytes('png')
        doc.close()
        return _resize_png(img_bytes)
    except ImportError:
        try:
            import fitz as pymupdf  # noqa: F401 - legacy PyMuPDF package name
        except ImportError:
            pymupdf = None
        if pymupdf:
            try:
                doc = pymupdf.open(stream=pdf_raw, filetype='pdf')
                page = doc.load_page(0)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(0.5, 0.5), alpha=False)
                img_bytes = pix.tobytes('png')
                doc.close()
                return _resize_png(img_bytes)
            except Exception as exc:
                _logger.debug('PyMuPDF PDF thumb failed: %s', exc)
    except Exception as exc:
        _logger.debug('PyMuPDF PDF thumb failed: %s', exc)

    pdftoppm = shutil.which('pdftoppm')
    if pdftoppm:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = os.path.join(tmp, 'in.pdf')
            out_prefix = os.path.join(tmp, 'page')
            with open(pdf_path, 'wb') as f:
                f.write(pdf_raw)
            subprocess.run(
                [pdftoppm, '-f', '1', '-l', '1', '-png', '-scale-to', '256', pdf_path, out_prefix],
                check=False,
                capture_output=True,
                timeout=60,
            )
            png_path = out_prefix + '-1.png'
            if os.path.isfile(png_path):
                with open(png_path, 'rb') as f:
                    return _resize_png(f.read())
    return None


def _thumbnail_pdf_or_vector(raw, name):
    if _raw_starts_pdf(raw):
        return _thumbnail_pdf(raw)
    # AI without PDF compatibility - try embedded PDF stream
    match = re.search(rb'%PDF-', raw)
    if match:
        return _thumbnail_pdf(raw[match.start():])
    return _thumbnail_eps(raw)


def _thumbnail_svg(raw):
    try:
        import cairosvg
        png = cairosvg.svg2png(bytestring=raw, output_width=256, output_height=256)
        return _resize_png(png)
    except Exception as exc:
        _logger.debug('CairoSVG failed: %s', exc)
    try:
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPM
        drawing = svg2rlg(io.BytesIO(raw))
        if not drawing:
            return None
        png = renderPM.drawToString(drawing, fmt='PNG')
        return _resize_png(png)
    except Exception as exc:
        _logger.debug('svglib renderPM failed: %s', exc)
    try:
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPDF
        drawing = svg2rlg(io.BytesIO(raw))
        if not drawing:
            return None
        pdf_bytes = renderPDF.drawToString(drawing)
        thumb = _thumbnail_pdf(pdf_bytes)
        if thumb:
            return thumb
    except Exception as exc:
        _logger.debug('svglib PDF raster fallback failed: %s', exc)
    return None


def _thumbnail_eps(raw):
    magick = shutil.which('magick') or shutil.which('convert')
    gs = shutil.which('gswin64c') or shutil.which('gs')
    with tempfile.TemporaryDirectory() as tmp:
        eps_path = os.path.join(tmp, 'in.eps')
        out_path = os.path.join(tmp, 'out.png')
        with open(eps_path, 'wb') as f:
            f.write(raw)
        if magick:
            subprocess.run(
                [magick, eps_path, '-density', '150', '-resize', '256x256', out_path],
                check=False,
                capture_output=True,
                timeout=60,
            )
        elif gs:
            subprocess.run(
                [
                    gs, '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=pngalpha',
                    '-r150', f'-sOutputFile={out_path}', eps_path,
                ],
                check=False,
                capture_output=True,
                timeout=60,
            )
        else:
            return None
        if os.path.isfile(out_path):
            with open(out_path, 'rb') as f:
                return _resize_png(f.read())
    return None


def _resolve_ffmpeg_path():
    """System ffmpeg, or bundled binary from imageio-ffmpeg (works on Odoo.sh)."""
    path = shutil.which('ffmpeg')
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        _logger.debug('imageio-ffmpeg unavailable: %s', exc)
    return None


def _ffmpeg_video_frame(ffmpeg, raw, ext, name):
    """Extract one scaled frame via ffmpeg subprocess."""
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, f'src.{ext}')
        with open(src, 'wb') as f:
            f.write(raw)
        for suffix in ('jpg', 'png'):
            out_path = os.path.join(tmp, f'frame.{suffix}')
            quality = ['-q:v', '2'] if suffix == 'jpg' else []
            cmd_variants = [
                [
                    '-hide_banner', '-loglevel', 'error', '-y', '-i', src,
                    '-map', '0:v:0', '-an', '-frames:v', '1',
                    '-vf', 'scale=256:-1', *quality, out_path,
                ],
                [
                    '-hide_banner', '-loglevel', 'error', '-y',
                    '-ss', '0', '-i', src, '-map', '0:v:0', '-an', '-frames:v', '1',
                    '-vf', 'scale=256:-1', *quality, out_path,
                ],
            ]
            for args in cmd_variants:
                if os.path.isfile(out_path):
                    os.remove(out_path)
                try:
                    result = subprocess.run(
                        [ffmpeg, *args],
                        capture_output=True,
                        timeout=120,
                    )
                except subprocess.TimeoutExpired:
                    _logger.info('ffmpeg timeout extracting frame from %s', name)
                    continue
                if result.returncode != 0 and result.stderr:
                    _logger.debug(
                        'ffmpeg frame failed for %s: %s',
                        name,
                        result.stderr.decode('utf-8', errors='replace')[:400],
                    )
                if os.path.isfile(out_path):
                    with open(out_path, 'rb') as f:
                        thumb = _resize_png(f.read())
                        if thumb:
                            return thumb
    return None


def _pyav_video_frame(raw, name):
    """Decode first video frame in-process (works when ffmpeg CLI fails)."""
    try:
        import av
    except ImportError:
        return None
    try:
        with av.open(io.BytesIO(raw), metadata_errors='ignore') as container:
            video_streams = container.streams.video
            if not video_streams:
                return None
            stream = video_streams[0]
            try:
                container.seek(0, stream=stream)
            except Exception:
                pass
            for frame in container.decode(stream):
                img = frame.to_image()
                buf = io.BytesIO()
                img.save(buf, format='PNG')
                thumb = _resize_png(buf.getvalue())
                if thumb:
                    return thumb
                break
    except Exception as exc:
        _logger.info('PyAV video thumb failed for %s: %s', name, exc)
    return None


def _thumbnail_video(raw, name):
    ext = _ext(name) or 'mp4'
    ffmpeg = _resolve_ffmpeg_path()
    if ffmpeg:
        thumb = _ffmpeg_video_frame(ffmpeg, raw, ext, name)
        if thumb:
            return thumb
    thumb = _pyav_video_frame(raw, name)
    if thumb:
        return thumb
    if _is_odoo_hosted():
        # Documents/Mail generate video frames in the browser (no ffmpeg on Odoo.sh).
        return None
    _logger.info('Video frame not extracted for %s', name)
    return _placeholder_thumbnail(ext.upper() if ext else 'VIDEO')


def _find_soffice():
    for name in ('soffice', 'soffice.exe'):
        path = shutil.which(name)
        if path:
            return path
    for env_key in ('PROGRAMFILES', 'PROGRAMFILES(X86)'):
        base = os.environ.get(env_key)
        if not base:
            continue
        candidate = os.path.join(base, 'LibreOffice', 'program', 'soffice.exe')
        if os.path.isfile(candidate):
            return candidate
    return None


def _thumbnail_spreadsheet_xls(raw):
    """Legacy .xls via xlrd (no LibreOffice)."""
    try:
        import xlrd
    except ImportError:
        return None
    try:
        book = xlrd.open_workbook(file_contents=raw)
        sheet = book.sheet_by_index(0)
    except Exception as exc:
        _logger.debug('xlrd cannot read .xls: %s', exc)
        return None
    lines = []
    for row_idx in range(min(sheet.nrows, 9)):
        cells = []
        for col_idx in range(min(sheet.ncols, 6)):
            value = sheet.cell_value(row_idx, col_idx)
            if value in (None, ''):
                continue
            text = str(value).strip()
            if text:
                cells.append(text[:16])
        line = ' | '.join(cells)
        if line:
            lines.append(line)
    title = sheet.name or 'Sheet'
    if not lines:
        lines = ['(empty worksheet)']
    return _render_text_thumbnail(title, lines, badge='XLS')


def _is_odoo_hosted():
    """Odoo.sh and similar PaaS: avoid long-running LibreOffice subprocesses."""
    return bool(os.environ.get('ODOO_STAGE'))


def _is_spreadsheet(ext, mimetype):
    ext = (ext or '').lower()
    if ext in ('xlsx', 'xlsm', 'xltx', 'xltm', 'xls'):
        return True
    mt = (mimetype or '').lower()
    return (
        'spreadsheetml.sheet' in mt
        or 'ms-excel.sheet' in mt
        or mt in (
            'application/vnd.ms-excel',
            'application/vnd.ms-excel.sheet.macroenabled.12',
        )
    )


def _is_word_document(ext, mimetype):
    ext = (ext or '').lower()
    if ext in ('docx', 'docm', 'dotx', 'dotm'):
        return True
    mt = (mimetype or '').lower()
    return 'wordprocessingml.document' in mt


def _thumbnail_spreadsheet_openpyxl(raw):
    """Preview first rows of .xlsx/.xlsm without LibreOffice (works on Odoo.sh)."""
    try:
        import openpyxl
    except ImportError:
        return None
    try:
        workbook = openpyxl.load_workbook(
            io.BytesIO(raw),
            read_only=True,
            data_only=True,
        )
    except Exception as exc:
        _logger.debug('openpyxl cannot read spreadsheet: %s', exc)
        return None
    try:
        worksheet = workbook.active
        if worksheet is None:
            return None
        lines = []
        for row_idx, row in enumerate(worksheet.iter_rows(values_only=True)):
            if row_idx >= 9:
                break
            cells = []
            for value in row[:6]:
                if value is None:
                    cells.append('')
                else:
                    cells.append(str(value).replace('\n', ' ')[:16])
            line = ' | '.join(c for c in cells if c).strip()
            if line:
                lines.append(line)
        title = (worksheet.title or 'Sheet')[:20]
    finally:
        workbook.close()
    if not lines:
        lines = ['(empty worksheet)']
    return _render_text_thumbnail(title, lines, badge='XLSX')


def _thumbnail_docx(raw):
    """Word .docx text preview via python-docx (works on Odoo.sh)."""
    try:
        from docx import Document
    except ImportError:
        return None
    try:
        document = Document(io.BytesIO(raw))
        lines = []
        for paragraph in document.paragraphs[:10]:
            text = (paragraph.text or '').strip()
            if text:
                lines.append(text[:48])
        title = 'Document'
        core = document.core_properties
        if core.title:
            title = str(core.title)[:28]
        if not lines:
            lines = ['(empty document)']
        return _render_text_thumbnail(title, lines, badge='DOCX')
    except Exception as exc:
        _logger.debug('python-docx cannot read docx: %s', exc)
        return None


def _thumbnail_office(raw, name, mimetype=''):
    """Office thumbnails: openpyxl/python-docx on SH, optional LibreOffice, then placeholder."""
    ext = _ext(name) or 'bin'
    label = ext.upper() or 'OFFICE'

    if _is_spreadsheet(ext, mimetype):
        thumb = _thumbnail_spreadsheet_openpyxl(raw)
        if thumb:
            return thumb
        if ext == 'xls' or (mimetype or '').lower() == 'application/vnd.ms-excel':
            thumb = _thumbnail_spreadsheet_xls(raw)
            if thumb:
                return thumb

    if _is_word_document(ext, mimetype):
        thumb = _thumbnail_docx(raw)
        if thumb:
            return thumb

    if not _is_odoo_hosted():
        thumb = _thumbnail_office_soffice(raw, name, ext)
        if thumb:
            return thumb

    return _placeholder_thumbnail(label)


def _thumbnail_office_soffice(raw, name, ext):
    soffice = _find_soffice()
    if not soffice:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, f'document.{ext}')
        with open(src, 'wb') as f:
            f.write(raw)
        try:
            completed = subprocess.run(
                [
                    soffice,
                    '--headless',
                    '--norestore',
                    '--nologo',
                    '--convert-to',
                    'png',
                    '--outdir',
                    tmp,
                    src,
                ],
                check=False,
                capture_output=True,
                timeout=30,
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            _logger.info('LibreOffice timeout/error for %s: %s', name, exc)
            return None
        if completed.returncode != 0:
            _logger.debug(
                'LibreOffice failed for %s: %s',
                name,
                (completed.stderr or b'').decode('utf-8', errors='replace')[:500],
            )
            return None
        png_files = sorted(f for f in os.listdir(tmp) if f.lower().endswith('.png'))
        if png_files:
            with open(os.path.join(tmp, png_files[0]), 'rb') as f:
                return _resize_png(f.read())
    return None


def _render_text_thumbnail(title, body_lines, badge=None):
    """Render title + preview lines into a JPEG thumbnail."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return _odoo_minimal_jpeg()
    img = Image.new('RGB', THUMB_SIZE, color=(236, 240, 245))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.rectangle([6, 6, THUMB_SIZE[0] - 7, THUMB_SIZE[1] - 7], outline=(180, 188, 200), width=2)
    y = 12
    if badge:
        draw.text((12, y), badge, fill=(17, 120, 68), font=font)
        y += 14
    draw.text((12, y), (title or '')[:28], fill=(30, 40, 55), font=font)
    y += 16
    for line in body_lines[:7]:
        draw.text((12, y), line[:38], fill=(60, 70, 85), font=font)
        y += 13
        if y > THUMB_SIZE[1] - 10:
            break
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=85)
    return buf.getvalue()


def _odoo_minimal_jpeg():
    """Fallback JPEG when Pillow is unavailable (uses Odoo image_process)."""
    tiny_png = base64.b64decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
    )
    return image_process(
        tiny_png,
        size=THUMB_SIZE,
        crop='center',
        quality=85,
        output_format='JPEG',
    )


def _placeholder_thumbnail(label):
    """Simple labeled JPEG when no converter is available."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return _odoo_minimal_jpeg()
    label = (label or 'FILE')[:24]
    img = Image.new('RGB', THUMB_SIZE, color=(236, 240, 245))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.rectangle([8, 8, THUMB_SIZE[0] - 9, THUMB_SIZE[1] - 9], outline=(180, 188, 200), width=2)
    draw.text((20, THUMB_SIZE[1] // 2 - 8), label, fill=(60, 70, 85), font=font)
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=85)
    return buf.getvalue()


def _thumbnail_3d(raw, name):
    ext = _ext(name)
    file_type = {
        'dae': 'dae',
        'obj': 'obj',
        'stl': 'stl',
        'fbx': 'fbx',
        'stp': 'step',
        'step': 'step',
    }.get(ext, ext)
    try:
        import trimesh
        mesh = trimesh.load(
            io.BytesIO(raw),
            file_type=file_type,
            force='mesh',
            process=False,
        )
        if isinstance(mesh, trimesh.Scene):
            scene = mesh
        else:
            scene = trimesh.Scene(mesh)
        png = scene.save_image(resolution=THUMB_SIZE, visible=True)
        if png:
            return _resize_png(png)
    except ImportError:
        return _placeholder_thumbnail(ext.upper() or '3D')
    except Exception as exc:
        _logger.debug('3D thumbnail failed for %s: %s', name, exc)
    if ext in ('stp', 'step'):
        thumb = _thumbnail_stp_freecad(raw, name)
        if thumb:
            return thumb
    return _placeholder_thumbnail(ext.upper() or '3D')


def _thumbnail_stp_freecad(raw, name):
    """Optional FreeCAD batch conversion for STEP/STP when trimesh/cascadio is unavailable."""
    freecad = shutil.which('FreeCADCmd') or shutil.which('freecadcmd')
    if not freecad:
        return None
    ext = _ext(name) or 'stp'
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, f'model.{ext}')
        stl_out = os.path.join(tmp, 'model.stl')
        script = os.path.join(tmp, 'export.py')
        with open(src, 'wb') as f:
            f.write(raw)
        src_safe = src.replace('\\', '/')
        stl_safe = stl_out.replace('\\', '/')
        with open(script, 'w', encoding='utf-8') as f:
            f.write(
                "import Part\n"
                "import Mesh\n"
                f"shape = Part.read('{src_safe}')\n"
                f"Mesh.export([shape], '{stl_safe}')\n"
            )
        subprocess.run(
            [freecad, script],
            check=False,
            capture_output=True,
            timeout=300,
        )
        if os.path.isfile(stl_out):
            with open(stl_out, 'rb') as f:
                return _thumbnail_3d(f.read(), 'model.stl')
    return None
