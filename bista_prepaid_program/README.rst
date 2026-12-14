===========================
Prepaid Programs & Releases
===========================

Odoo 19 Enterprise module for Crystal Sensations' prepaid release programs.

Flow
====

1. **Program SO** (Sales > Orders > Prepaid Programs): one line, the finished SKU
   (e.g. 100 × $50). The quotation is set to 100 % prepayment. It confirms
   automatically when the customer pays online; otherwise a *Program Manager*
   confirms it once the offline payment is received.
2. **On confirmation**: a held location ``WH/Held/<SO>`` is created, the BOM is
   exploded, free components in WH/Stock are moved into the held location and an
   RFQ is created for the shortfall (receipt goes straight into the held
   location). A draft upfront invoice is created (unless the online payment already
   invoiced it). Status: *Awaiting Components* → *Active* when everything is held.
3. **New Release** button on the program: $0 line for the SKU (price locked),
   *Artwork & Proof* task line, client PO, delivery address, engraving and artwork.
4. **Confirm release**: checks program status, customer, quantity against remaining
   (Program Manager override with reason), client PO when required. Creates the proof
   task (project *Artwork Proofs*), the MO through MTO + Manufacture with components
   forced from the program's held location, and the delivery.
5. **Proof approval**: move the task to *Proof Approved* (or *Approve Proof* on the
   release). Until then the MO and its work orders cannot start or be marked done.
6. **Close Program** (Program Manager): ship leftover components, return them to
   stock with a credit note, or return them without credit. The held location is
   archived when empty.

Configuration
=============

* Inventory > Settings: *Multi-Step Routes* on, unarchive *Replenish on Order (MTO)*.
* Finished SKU: storable, manufacturing BOM; components storable with a vendor.
* Sales > Settings > *Online Payment* for portal prepayment; *Automatic Invoice*
  to invoice and reconcile on payment.
* Sales > Settings > *Prepaid Programs*: spoilage policy (absorb or charge).
* Users: *Prepaid Programs / Program Manager* group.

Known limits
============

* Component receipts and release MOs bypass 2/3-step input and pick-components
  steps: receipts go straight to the held location and the MO consumes from it.
* Warehouse-level forecasts include held stock (it sits under the warehouse view);
  reordering rules on WH/Stock are not affected.
* Revenue is recognized at the upfront invoice (option A). Deferred revenue per
  release (option B) is not implemented.
* Multiple recipients per release: one release per shipping address.

Tests
=====

``odoo-bin -c odoo-19.conf -d <db> -i bista_prepaid_program --test-tags prepaid_program --stop-after-init``
