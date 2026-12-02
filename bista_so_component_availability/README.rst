Sales Order Component Availability (Crystal Sensations)
=========================================================

Purpose
-------
Shows first-level BOM component availability on sales order lines for **Kit**
(phantom BoM) and **manufactured** products (normal BoM + manufacture route).
Informational only — no stock reservations or document creation.

Configuration
-------------
* Install **Sales**, **Inventory**, **Manufacturing**, and **Sales / MRP** (dependencies are declared in the manifest).
* Ensure kit products use a BoM of type **Kit** and manufactured products have a **Manufacture** route and a normal BoM.
* Warehouse on the sales order drives all quantity columns.

Usage
-----
On a quotation or sales order line (list or form):

* **In stock** / **Short** badge — line-level summary.
* **Cubes** icon — read-only popover with components, required quantities, on hand, available, forecast, and status.
* **Sub-assembly** label on components that have their own BoM.
* **Open BOM Overview** — standard Odoo multi-level BoM Overview (forecast mode) when sub-assemblies exist.

Manual QA checklist
-------------------
#. Kit with full component stock ? badge **In stock**, popover all **Available**.
#. Kit with one short component ? **Short**, tooltip names limiting part, buildable qty shown.
#. Manufactured product with normal BoM ? icon visible, components listed.
#. Change SO warehouse ? quantities follow selected warehouse.
#. Multi-level kit ? sub-assembly flag + **Open BOM Overview** opens ``mrp_bom_report``.
#. Plain storable product (no BoM) ? no badge/icon.
#. Section / note line ? no widget.

Limitations
-----------
* Only **first-level** BoM components appear in the popover; deeper levels use **BoM Overview**.
* Expected shortage dates use the next open incoming stock move when found (best effort).
* Legacy ``.doc`` / binary office previews are out of scope.
* Unsaved quotation lines use a preview RPC (product, qty, warehouse must be set on the order).

Tests
-----
::

    odoo-bin -c odoo.conf -d <db> -i bista_so_component_availability --test-enable --stop-after-init
