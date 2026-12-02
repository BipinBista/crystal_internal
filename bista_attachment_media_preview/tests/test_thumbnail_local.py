# -*- coding: utf-8 -*-
"""Run: python odoo-bin shell -d 19_default < tests/test_thumbnail_local.py"""
import base64

from odoo.addons.bista_attachment_media_preview.models.thumbnail_generator import (
    preview_category,
    generate_thumbnail,
)

Att = env['ir.attachment']  # noqa: F821 - odoo shell

SVG = b"""<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect fill="red" width="100" height="100"/></svg>"""
MINIMAL_PDF = base64.b64decode(
    'JVBERi0xLjQKJeLjz9MKMSAwIG9iago8PC9UeXBlL0NhdGFsb2cvUGFnZXMgMiAwIFI+PgplbmRvYmoKMiAwIG9iago8PC9UeXBlL1BhZ2VzL0tpZHNbMyAwIFJdL0NvdW50IDE+PgplbmRvYmoKMyAwIG9iago8PC9UeXBlL1BhZ2UvTWVkaWFCb3ggWzAgMCA2NCA2NF0+PgplbmRvYmoKeHJlZgowIDQKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDAwNTggMDAwMDAgbiAKMDAwMDAwMDExNSAwMDAwMCBuIAp0cmFpbGVyCjw8L1NpemUgNC9Sb290IDEgMCBSPj4Kc3RhcnR4cmVmCjE3NQolJUVPRgo='
)

STL = b"""solid test
  facet normal 0 0 1
    outer loop
      vertex 0 0 0
      vertex 1 0 0
      vertex 0 1 0
    endloop
  endfacet
endsolid test
"""

results = []

def check(label, cond, detail=''):
    results.append((label, cond, detail))
    print(f"{'PASS' if cond else 'FAIL'}: {label} {detail}")


# Unit: preview_category edge cases
check('txt not previewable', preview_category('text/plain', 'file.txt') == '')
check('svg by ext', preview_category('', 'icon.svg') == 'svg')
check('stl by ext', preview_category('application/octet-stream', 'part.stl') == 'model3d')
check('obj not plain text', preview_category('text/plain', 'readme.txt') != 'model3d')
check('obj by ext', preview_category('text/plain', 'model.obj') == 'model3d')
check('docx office', preview_category(
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'a.docx'
) == 'office')
check('xls office', preview_category('application/vnd.ms-excel', 'sheet.xls') == 'office')
check('rtf office', preview_category('application/rtf', 'doc.rtf') == 'office')
check('mp4 video', preview_category('video/mp4', 'clip.mp4') == 'video')
check('mov video', preview_category('video/quicktime', 'clip.mov') == 'video')
check('fbx 3d', preview_category('application/octet-stream', 'part.fbx') == 'model3d')
check('stp 3d', preview_category('', 'bracket.stp') == 'model3d')
check('svg vector', preview_category('image/svg+xml', 'logo.svg') == 'svg')
check('eps vector', preview_category('application/postscript', 'art.eps') == 'eps')

# Create attachments and sync generate (postcommit does not run in shell)
def create_and_generate(name, raw, mimetype=None):
    att = Att.create({'name': name, 'raw': raw, 'mimetype': mimetype or False})
    att.invalidate_recordset()
    if att.preview_category:
        att._generate_thumbnail_safe()
    att.invalidate_recordset()
    return att

att_svg = create_and_generate('test_preview.svg', SVG)
check('svg category', att_svg.preview_category == 'svg', att_svg.preview_category)
check('svg thumb or error', att_svg.thumbnail_status in ('ok', 'error'), att_svg.thumbnail_status)

att_pdf = create_and_generate('test_preview.pdf', MINIMAL_PDF, 'application/pdf')
check('pdf category', att_pdf.preview_category == 'pdf', att_pdf.preview_category)
check('pdf thumb or error', att_pdf.thumbnail_status in ('ok', 'error'), att_pdf.thumbnail_status)

att_txt = create_and_generate('notes.txt', b'hello')
check('txt unsupported', att_txt.thumbnail_status == 'unsupported', att_txt.thumbnail_status)

att_stl = create_and_generate('cube.stl', STL, 'model/stl')
check('stl category', att_stl.preview_category == 'model3d', att_stl.preview_category)
check('stl thumb or error', att_stl.thumbnail_status in ('ok', 'error'), att_stl.thumbnail_status)

# Write: plain text must not stay pending
att_url = Att.create({'name': 'link', 'type': 'url', 'url': 'https://example.com'})
check('url unsupported', att_url.thumbnail_status == 'unsupported', att_url.thumbnail_status)
att_url.unlink()

# Write mimetype change should re-pending when still previewable
if att_svg.thumbnail_status == 'ok':
    att_svg.write({'name': 'renamed.svg'})
    check('rename keeps status', att_svg.thumbnail_status in ('ok', 'pending'), att_svg.thumbnail_status)

att_plain = create_and_generate('was.txt', b'x')
att_plain.write({'name': 'now.svg', 'raw': SVG, 'mimetype': 'image/svg+xml'})
att_plain.invalidate_recordset()
if att_plain.preview_category == 'svg':
    att_plain._generate_thumbnail_safe()
att_plain.invalidate_recordset()
check('txt to svg regen', att_plain.preview_category == 'svg' and att_plain.thumbnail_status in ('ok', 'error'),
      f"{att_plain.preview_category}/{att_plain.thumbnail_status}")
Att.browse(att_plain.id).unlink()

# Cleanup
Att.browse([att_svg.id, att_pdf.id, att_txt.id, att_stl.id]).unlink()
env.cr.commit()  # noqa: F821

failed = [r for r in results if not r[1]]
print('---')
print(f"Total: {len(results)}, Failed: {len(failed)}")
