order = env['sale.order'].browse(130)
print('SO exists:', order.exists(), order.name if order.exists() else '')
if order.exists():
    print('warehouse:', order.warehouse_id.name, order.warehouse_id.id)
    mod = env['ir.module.module'].search([('name', '=', 'bista_so_component_availability')])
    print('module state:', mod.state)
    for line in order.order_line:
        data = line.get_bista_component_availability_data()
        bom = line._bista_resolve_bom()
        pname = line.product_id.display_name[:60] if line.product_id else 'no product'
        print(
            f"  line {line.id} {pname!r} qty={line.product_uom_qty} "
            f"display_type={line.display_type!r} visible={data.get('visible')} bom={bom}"
        )
views = env['ir.ui.view'].search([('name', 'ilike', 'bista.component')])
for v in views:
    arch = v.arch_db or ''
    print('view', v.name, v.id, 'widget in arch:', 'bista_component_availability' in arch)
