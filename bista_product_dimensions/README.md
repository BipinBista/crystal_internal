# Product Dimensions (`bista_product_dimensions`)

Odoo 19 Enterprise · LGPL-3 · version 19.0.1.0.0 · depends on `product`, `stock`, `delivery`

Adds an optional **length, width and height** to products. The values are information only: they
change nothing in stock, pricing, delivery rating or the standard `volume` field. They are the
input of the packing engine of `bista_packaging`.

## Rules

| Rule | Behaviour |
| --- | --- |
| Unit | Inches, always. The list and form show an `in` suffix. |
| Precision | 2 decimals, `>= 0` (SQL check constraints on template and variant). |
| Optional | A product without dimensions is valid. `Has Dimensions` is true only when all three are above zero. |
| Where | Stored on the variant (`product.product`); mirrored on the template. A single-variant product edits them on the template form, a multi-variant product per variant. |
| Template of a multi-variant product | Shows nothing (0); `Has Dimensions` is true when every variant has dimensions. |
| Standard `volume` | Never touched. |
| Conversion | `product.template._bista_inch_to_package_unit()` gives the factor to the length unit of package types (mm by default, feet when `product.volume_in_cubic_feet` = 1). |

## Where to find it

* Product form, Inventory tab, below Weight and Volume. Variant quick-edit form, Logistics group.
* Product and variant lists: optional columns *Length*, *Width*, *Height* (hidden by default).
* Search: filter **Missing Dimensions** (goods without all three dimensions), on templates and variants.
* Import: the *Import Template for Products with Dimensions* (`static/xls/product_dimensions.xlsx`) is
  offered in the import wizard next to the standard template. Columns `Length`, `Width`, `Height`.

## Tests

```bash
odoo-bin -d <fresh db> -i bista_product_dimensions --test-enable --test-tags /bista_product_dimensions --stop-after-init
```
