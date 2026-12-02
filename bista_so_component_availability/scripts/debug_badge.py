order = env['sale.order'].browse(130)
print('=== SO 130 ===', order.exists() and order.name)
if not order.exists():
    order = env['sale.order'].search([], limit=1, order='id desc')
    print('fallback SO', order.id, order.name)

mod = env['ir.module.module'].search([('name', '=', 'bista_so_component_availability')], limit=1)
print('module', mod.state, mod.latest_version)

for line in order.order_line.filtered(lambda l: not l.display_type):
    line.read(['bista_show_components', 'bista_component_status', 'bista_component_tooltip'])
    print(
        f"line {line.id} product={line.product_id.default_code} "
        f"show={line.bista_show_components} status={line.bista_component_status!r} "
        f"tooltip={line.bista_component_tooltip[:40] if line.bista_component_tooltip else ''!r}"
    )

view = env['ir.ui.view'].search([('name', '=', 'sale.order.form.bista.component.availability')], limit=1)
print('inherit view id', view.id, 'active', view.active)
combined = env['sale.order'].get_view(view_type='form')['arch']
print('arch has bista fields in list:', 'bista_show_components' in combined and 'bista_component_availability' in combined)

# Check another DB module if any
env.cr.execute(
    "SELECT state FROM ir_module_module WHERE name='bista_so_component_availability'"
)
print('db module row', env.cr.fetchone())
