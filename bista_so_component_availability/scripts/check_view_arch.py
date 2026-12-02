view = env['sale.order'].get_view(view_type='form')
arch = view['arch']
for needle in ['bista_component_availability', 'product_uom_qty', '<list']:
    print(needle, 'count', arch.count(needle))
# show every bista widget context
start = 0
while True:
    idx = arch.find('bista_component_availability', start)
    if idx < 0:
        break
    print('--- context ---')
    print(arch[max(0, idx - 350): idx + 120])
    start = idx + 1
