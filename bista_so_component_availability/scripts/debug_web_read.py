order = env['sale.order'].browse(130)
print('state', order.state)
for row in order.order_line.read(['product_id', 'product_uom_qty', 'display_type', 'bista_show_components', 'bista_component_status']):
    if not row.get('display_type'):
        print(row)
