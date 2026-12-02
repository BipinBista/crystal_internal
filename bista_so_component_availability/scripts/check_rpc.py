line = env['sale.order.line'].browse(164)
user = env.ref('base.user_admin')
line_as_user = line.with_user(user)
try:
    data = line_as_user.get_bista_component_availability_data()
    print('admin rpc ok', data.get('visible'), data.get('summary', {}).get('status'))
except Exception as e:
    print('admin error', e)
sales = env.ref('sales_team.group_sale_salesman', raise_if_not_found=False)
if sales:
    salesman = env['res.users'].search([('groups_id', 'in', sales.id)], limit=1)
    if salesman:
        data2 = line.with_user(salesman).get_bista_component_availability_data()
        print('salesman', salesman.login, data2.get('visible'))
