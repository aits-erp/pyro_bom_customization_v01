# import json
# from collections import defaultdict

# import frappe
# from frappe import _
# from frappe.utils import cint, flt

# from erpnext.stock.doctype.item.item import get_item_defaults
# from erpnext.stock.doctype.stock_entry.stock_entry import StockEntry


# # Exact fieldname supplied for the Stock Entry Detail to FG child link.
# FG_LINK_FIELD = "custom_work_order_finished_good"
# FG_SO_ITEM_FIELD = "custom_sales_order_item_"


# class CustomStockEntry(StockEntry):

#     # ---------------------------------------------------------
#     # Identify combined production Work Orders
#     # ---------------------------------------------------------

#     def is_combined_production(self):
#         if not self.work_order:
#             return False

#         return bool(
#             frappe.db.get_value(
#                 "Work Order",
#                 self.work_order,
#                 "custom_source_production_bom"
#             )
#         )

#     def get_combined_work_order(self):
#         if not getattr(self, "pro_doc", None):
#             self.pro_doc = frappe.get_doc("Work Order", self.work_order)

#         return self.pro_doc

#     def get_production_mapping(self):
#         wo = self.get_combined_work_order()

#         mapping = wo.get("custom_fg_raw_material_mapping") or "{}"

#         if isinstance(mapping, str):
#             mapping = json.loads(mapping)

#         if not isinstance(mapping, dict):
#             frappe.throw(_("Invalid Finished Good Raw Material Mapping."))

#         return mapping

#     # ---------------------------------------------------------
#     # Continuous Material Consumption mode
#     # This implementation uses ONLY the "Allow Continuous
#     # Material Consumption" setting (material_consumption).
#     # ---------------------------------------------------------

#     def is_continuous_material_consumption_enabled(self):
#         return bool(
#             cint(
#                 frappe.db.get_single_value(
#                     "Manufacturing Settings",
#                     "material_consumption"
#                 )
#             )
#         )

#     def get_submitted_material_consumption_entries(self):
#         if not self.work_order:
#             return []

#         return frappe.get_all(
#             "Stock Entry",
#             filters={
#                 "work_order": self.work_order,
#                 "purpose": "Material Consumption for Manufacture",
#                 "docstatus": 1,
#             },
#             pluck="name",
#         )

#     def has_submitted_material_consumption_entry(self):
#         return bool(self.get_submitted_material_consumption_entries())

#     def get_manually_rated_finished_items(self):
#         """Return manually rated finished-good quantity and value.

#         ERPNext 15.108.x does not provide this helper on StockEntry, while
#         later versions do. Define it here so the custom costing override
#         works on the user's installed ERPNext version.
#         """
#         rows = [
#             row
#             for row in self.get("items")
#             if row.is_finished_item
#             and row.t_warehouse
#             and not row.s_warehouse
#             and cint(row.get("set_basic_rate_manually"))
#         ]

#         manual_qty = sum(flt(row.transfer_qty) for row in rows)
#         manual_cost = sum(
#             flt(row.transfer_qty) * flt(row.basic_rate)
#             for row in rows
#         )

#         return manual_qty, manual_cost

#     def has_fg_link_field(self):
#         return frappe.db.has_column(
#             "Stock Entry Detail",
#             FG_LINK_FIELD
#         )

#     # ---------------------------------------------------------
#     # Work Order Finished Good mapping
#     # ---------------------------------------------------------

#     def get_fg_row_for_stock_item(self, stock_row):
#         wo = self.get_combined_work_order()

#         fg_link = stock_row.get(FG_LINK_FIELD)

#         if fg_link:
#             for fg in wo.get("custom_finished_goods"):
#                 if fg.name == fg_link:
#                     return fg

#             frappe.throw(
#                 _("Invalid Work Order Finished Good reference on Stock Entry row {0}.")
#                 .format(stock_row.idx)
#             )

#         # Fallback when the custom link field is not registered
#         # in server-side metadata.
#         matches = [
#             fg for fg in wo.get("custom_finished_goods")
#             if fg.finished_item == stock_row.item_code
#         ]

#         if len(matches) == 1:
#             return matches[0]

#         if len(matches) > 1:
#             frappe.throw(
#                 _(
#                     "Multiple Work Order Finished Good rows have Item {0}. "
#                     "The field {1} must be registered in Stock Entry Detail "
#                     "to distinguish them."
#                 ).format(stock_row.item_code, FG_LINK_FIELD)
#             )

#         frappe.throw(
#             _("Finished Good {0} is not present in this Work Order.")
#             .format(stock_row.item_code)
#         )

#     def get_fg_mapping_for_child(self, fg_row, mapping):
#         so_item = fg_row.get(FG_SO_ITEM_FIELD)

#         for entry in mapping.get("finished_goods", []):
#             if entry.get("sales_order_item") == so_item:
#                 return entry

#         matches = [
#             entry for entry in mapping.get("finished_goods", [])
#             if entry.get("item_code") == fg_row.finished_item
#         ]

#         if len(matches) == 1:
#             return matches[0]

#         frappe.throw(
#             _("Raw Material mapping not found for Finished Good {0}.")
#             .format(fg_row.finished_item)
#         )

#     # ---------------------------------------------------------
#     # Standard Stock Entry item creation helper
#     # ---------------------------------------------------------

#     def append_standard_stock_item(self, key, args, bom_no=None):
#         old_length = len(self.items)

#         self.add_to_stock_entry_detail(
#             {key: args},
#             bom_no=bom_no
#         )

#         if len(self.items) > old_length:
#             return self.items[-1]

#         return None

#     # ---------------------------------------------------------
#     # Main Get Items override
#     # ---------------------------------------------------------

#     @frappe.whitelist()
#     def get_items(self):

#         if not self.is_combined_production():
#             return super().get_items()

#         if self.purpose not in [
#             "Material Transfer for Manufacture",
#             "Manufacture",
#         ]:
#             return super().get_items()

#         wo = self.get_combined_work_order()

#         self.set("items", [])
#         self.set_work_order_details()

#         if not self.posting_date or not self.posting_time:
#             frappe.throw(
#                 _("Posting date and posting time is mandatory.")
#             )

#         self.from_bom = 1
#         self.bom_no = wo.bom_no

#         if self.purpose == "Material Transfer for Manufacture":
#             self.load_combined_material_transfer_items()

#         elif self.purpose == "Manufacture":
#             # Set a compatibility quantity from pending Finished Goods in the Work Order UOM.
#             self.fg_completed_qty = self.get_primary_fg_pending_qty()

#             if self.fg_completed_qty <= 0:
#                 frappe.throw(
#                     _("There are no pending Finished Goods available for manufacturing.")
#                 )

#             self.load_combined_manufacture_items()

#         self.validate_work_order()

#         self.set_scrap_items()
#         self.set_actual_qty()
#         self.validate_customer_provided_item()

#         self.calculate_rate_and_amount(
#             raise_error_if_no_rate=False
#         )

#     # ---------------------------------------------------------
#     # Actual produced quantity
#     # Read from submitted Manufacture entries
#     # ---------------------------------------------------------

#     def get_actual_fg_produced_qty(self, fg_row):
#         """Return the submitted Manufacture quantity for one FG child row.

#         Do not rely on the child table's produced_quantity value here. That
#         field can be stale while a Stock Entry is being created or cancelled.
#         The submitted Stock Entry Detail rows are the source of truth.
#         """

#         wo = self.get_combined_work_order()

#         if self.has_fg_link_field():
#             result = frappe.db.sql(
#                 """
#                 SELECT COALESCE(SUM(sed.transfer_qty), 0)
#                 FROM `tabStock Entry Detail` sed
#                 INNER JOIN `tabStock Entry` se ON se.name = sed.parent
#                 WHERE
#                     se.work_order = %s
#                     AND se.purpose = 'Manufacture'
#                     AND se.docstatus = 1
#                     AND sed.is_finished_item = 1
#                     AND sed.custom_work_order_finished_good = %s
#                 """,
#                 (wo.name, fg_row.name),
#             )
#         else:
#             # This fallback is safe only when the item code is unique in
#             # this Work Order. validate_finished_goods() checks this too.
#             result = frappe.db.sql(
#                 """
#                 SELECT COALESCE(SUM(sed.transfer_qty), 0)
#                 FROM `tabStock Entry Detail` sed
#                 INNER JOIN `tabStock Entry` se ON se.name = sed.parent
#                 WHERE
#                     se.work_order = %s
#                     AND se.purpose = 'Manufacture'
#                     AND se.docstatus = 1
#                     AND sed.is_finished_item = 1
#                     AND sed.item_code = %s
#                 """,
#                 (wo.name, fg_row.finished_item),
#             )

#         return flt(result[0][0] if result else 0)

#     # ---------------------------------------------------------
#     # Selected FG quantities passed by the combined Finish dialog
#     # ---------------------------------------------------------

#     def get_selected_fg_quantities(self):
#         selected = getattr(
#             self.flags,
#             "custom_fg_production_quantities",
#             None,
#         )

#         if not selected:
#             return None

#         if isinstance(selected, str):
#             try:
#                 selected = json.loads(selected)
#             except (TypeError, ValueError):
#                 frappe.throw(_("Invalid selected Finished Good quantities."))

#         if not isinstance(selected, dict):
#             frappe.throw(_("Selected Finished Good quantities must be a JSON object."))

#         return selected

#     # ---------------------------------------------------------
#     # Primary FG quantity for ERPNext compatibility
#     # ---------------------------------------------------------

#     def get_primary_fg_pending_qty(self):
#         """Return a compatibility quantity from pending FG rows.

#         Work Order has one standard quantity field. For Finished Goods using
#         the Work Order Stock UOM, use their combined pending quantity. If none
#         match (mixed-UOM, no-operation case), use the first pending FG quantity
#         without adding unlike UOMs.
#         """
#         wo = self.get_combined_work_order()
#         pending_rows = []

#         for fg in wo.get("custom_finished_goods"):
#             actual_produced = self.get_actual_fg_produced_qty(fg)
#             pending_qty = max(0, flt(fg.quantity) - actual_produced)
#             if pending_qty <= 0:
#                 continue

#             fg_stock_uom = frappe.db.get_value(
#                 "Item", fg.finished_item, "stock_uom"
#             )
#             pending_rows.append((fg_stock_uom, pending_qty))

#         if not pending_rows:
#             return 0

#         compatible_pending = [
#             qty for stock_uom, qty in pending_rows
#             if stock_uom == wo.stock_uom
#         ]

#         if compatible_pending:
#             return sum(compatible_pending)

#         # Do not sum quantities that use different Stock UOMs.
#         return pending_rows[0][1]

#     def get_primary_fg_entry_qty(self):
#         """Return a compatibility For Quantity for this combined entry.

#         Sum finished rows only when they share the Work Order Stock UOM.
#         This allows a non-primary FG to be manufactured independently while
#         keeping ERPNext's one scalar fg_completed_qty field populated.
#         """
#         wo = self.get_combined_work_order()
#         finished_rows = [row for row in self.items if row.is_finished_item]

#         if not finished_rows:
#             return 0

#         compatible_qty = 0
#         for row in finished_rows:
#             fg_row = self.get_fg_row_for_stock_item(row)
#             fg_stock_uom = frappe.db.get_value(
#                 "Item", fg_row.finished_item, "stock_uom"
#             )

#             if fg_stock_uom == wo.stock_uom:
#                 compatible_qty += flt(row.transfer_qty)

#         if compatible_qty > 0:
#             return compatible_qty

#         # Mixed-UOM compatibility fallback: a scalar cannot represent a sum
#         # of unlike units, so use the first output row only.
#         return flt(finished_rows[0].transfer_qty)

#     # ---------------------------------------------------------
#     # Supplier-sourced RM identification
#     # ---------------------------------------------------------

#     def get_supplier_sourced_rm_codes(self, mapping):
#         return {
#             row.get("item_code")
#             for row in mapping.get("raw_material_totals", [])
#             if cint(row.get("sourced_by_supplier"))
#         }

#     # ---------------------------------------------------------
#     # Material Transfer for Manufacture
#     # ---------------------------------------------------------

#     def load_combined_material_transfer_items(self):
#         wo = self.get_combined_work_order()
#         mapping = self.get_production_mapping()

#         if wo.skip_transfer:
#             frappe.throw(
#                 _("Skip Material Transfer to WIP is enabled for this Work Order.")
#             )

#         if not wo.wip_warehouse:
#             frappe.throw(
#                 _("Please set the Work-in-Progress Warehouse in the Work Order.")
#             )

#         supplier_rm_codes = self.get_supplier_sourced_rm_codes(mapping)

#         required_items = wo.get("required_items") or []

#         # ERPNext v15 updates transferred quantities by Item Code.
#         # Duplicate Item Codes in separate required rows are ambiguous.
#         rm_codes = [row.item_code for row in required_items]

#         if len(rm_codes) != len(set(rm_codes)):
#             frappe.throw(
#                 _(
#                     "The Work Order contains duplicate Raw Material Item Codes "
#                     "in Required Items. ERPNext v15 tracks transferred quantities "
#                     "by Item Code. Combine these rows before creating Stock Entries."
#                 )
#             )

#         job_card_item_codes = None

#         if wo.transfer_material_against == "Job Card":
#             if not self.job_card:
#                 frappe.throw(
#                     _("Please select the Job Card for Material Transfer.")
#                 )

#             job_card_item_codes = set(
#                 frappe.get_all(
#                     "Job Card Item",
#                     filters={"parent": self.job_card},
#                     pluck="item_code"
#                 )
#             )

#         item_dict = {}

#         for index, row in enumerate(required_items):

#             item_code = row.item_code

#             if item_code in supplier_rm_codes:
#                 # Supplier-sourced materials follow standard
#                 # ERPNext subcontracting workflow.
#                 continue

#             if not row.include_item_in_manufacturing:
#                 continue

#             if job_card_item_codes is not None:
#                 if item_code not in job_card_item_codes:
#                     continue

#             required_qty = flt(row.required_qty)
#             transferred_qty = flt(row.transferred_qty)

#             pending_qty = max(
#                 0,
#                 required_qty - transferred_qty
#             )

#             if pending_qty <= 0:
#                 continue

#             source_warehouse = (
#                 row.source_warehouse
#                 or wo.source_warehouse
#                 or self.from_warehouse
#             )

#             if not source_warehouse:
#                 frappe.throw(
#                     _("Source Warehouse is missing for Raw Material {0}.")
#                     .format(item_code)
#                 )

#             item_defaults = get_item_defaults(
#                 item_code,
#                 self.company
#             )

#             args = {
#                 "item_code": item_code,
#                 "item_name": row.item_name,
#                 "description": row.description,
#                 "qty": pending_qty,
#                 "uom": row.stock_uom,
#                 "stock_uom": row.stock_uom,
#                 "conversion_factor": 1,
#                 "from_warehouse": source_warehouse,
#                 "to_warehouse": wo.wip_warehouse,
#                 "allow_alternative_item": row.allow_alternative_item,
#                 "expense_account": item_defaults.get("expense_account"),
#                 "cost_center": item_defaults.get("buying_cost_center"),
#             }

#             if self.job_card:
#                 job_card_item = frappe.db.get_value(
#                     "Job Card Item",
#                     {
#                         "parent": self.job_card,
#                         "item_code": item_code
#                     },
#                     "name"
#                 )

#                 args["job_card_item"] = job_card_item

#             item_dict[f"RM-{index}-{item_code}"] = args

#         if not item_dict:
#             frappe.throw(
#                 _("No pending Raw Materials are available for transfer.")
#             )

#         for key, args in item_dict.items():
#             self.append_standard_stock_item(key, args)

#         if wo.transfer_material_against != "Job Card":
#             self.fg_completed_qty = max(
#                 0,
#                 flt(wo.qty)
#                 - flt(wo.material_transferred_for_manufacturing)
#             )
#         else:
#             self.fg_completed_qty = flt(
#                 frappe.db.get_value(
#                     "Job Card",
#                     self.job_card,
#                     "for_quantity"
#                 )
#             )

#     # ---------------------------------------------------------
#     # Combined Manufacture Stock Entry
#     # ---------------------------------------------------------

#     def load_combined_manufacture_items(self):
#         wo = self.get_combined_work_order()
#         mapping = self.get_production_mapping()

#         finished_goods = []
#         rm_totals = defaultdict(float)
#         rm_details = {}

#         selected_quantities = self.get_selected_fg_quantities()

#         # The single Manufacturing Settings checkbox controls the workflow:
#         # Checked: consume RM in separate Material Consumption entries.
#         # Unchecked: consume RM directly in the Manufacture entry.
#         continuous_consumption = (
#             self.is_continuous_material_consumption_enabled()
#         )
#         submitted_consumption_entries = (
#             self.get_submitted_material_consumption_entries()
#         )

#         if continuous_consumption and not submitted_consumption_entries:
#             frappe.throw(
#                 _(
#                     "Allow Continuous Material Consumption is enabled. "
#                     "Please submit a Material Consumption for Manufacture "
#                     "Stock Entry for this Work Order before clicking Finish."
#                 )
#             )

#         if not continuous_consumption and submitted_consumption_entries:
#             frappe.throw(
#                 _(
#                     "This Work Order already has submitted Material Consumption "
#                     "entries ({0}). Do not switch to direct RM consumption, "
#                     "because it may consume the same Raw Materials twice. "
#                     "Continue using the continuous consumption workflow."
#                 ).format(", ".join(submitted_consumption_entries))
#             )

#         for fg_row in wo.get("custom_finished_goods"):

#             actual_produced = self.get_actual_fg_produced_qty(fg_row)

#             pending_fg_qty = max(
#                 0,
#                 flt(fg_row.quantity) - actual_produced
#             )

#             if selected_quantities is not None:
#                 requested_qty = flt(
#                     selected_quantities.get(fg_row.name, 0)
#                 )

#                 if requested_qty <= 0:
#                     continue

#                 if requested_qty > pending_fg_qty:
#                     frappe.throw(
#                         _(
#                             "Finished Good {0}: Requested quantity {1} exceeds "
#                             "the pending quantity {2}."
#                         ).format(
#                             fg_row.finished_item,
#                             requested_qty,
#                             pending_fg_qty
#                         )
#                     )

#                 production_qty = requested_qty

#             else:
#                 production_qty = pending_fg_qty

#             if production_qty <= 0:
#                 continue

#             fg_mapping = self.get_fg_mapping_for_child(
#                 fg_row,
#                 mapping
#             )

#             finished_goods.append({
#                 "fg_row": fg_row,
#                 "qty": production_qty,
#                 "mapping": fg_mapping,
#             })

#             # In continuous-consumption mode, RM quantities are already
#             # consumed through Material Consumption for Manufacture entries.
#             if not continuous_consumption:
#                 # Calculate RM quantities using this FG's own mapping.
#                 for rm in fg_mapping.get("raw_materials", []):

#                     if not cint(rm.get("include_item_in_manufacturing", 1)):
#                         continue

#                     if cint(rm.get("sourced_by_supplier")):
#                         # Standard subcontracting handles this material.
#                         continue

#                     item_code = rm.get("item_code")
#                     stock_uom = rm.get("stock_uom")

#                     conversion_factor = (
#                         flt(rm.get("conversion_factor")) or 1
#                     )

#                     required_stock_qty = (
#                         flt(rm.get("consumption_per_fg"))
#                         * production_qty
#                         * conversion_factor
#                     )

#                     if required_stock_qty <= 0:
#                         continue

#                     if wo.skip_transfer and not wo.from_wip_warehouse:
#                         source_warehouse = (
#                             rm.get("source_warehouse")
#                             or wo.source_warehouse
#                         )
#                     else:
#                         source_warehouse = wo.wip_warehouse

#                     if not source_warehouse:
#                         frappe.throw(
#                             _("Source Warehouse is missing for {0}.")
#                             .format(item_code)
#                         )

#                     key = (
#                         item_code,
#                         source_warehouse,
#                         stock_uom,
#                     )

#                     rm_totals[key] += required_stock_qty

#                     if key not in rm_details:
#                         rm_details[key] = {
#                             "item_code": item_code,
#                             "item_name": rm.get("item_name"),
#                             "description": rm.get("description"),
#                             "stock_uom": stock_uom,
#                             "source_warehouse": source_warehouse,
#                         }
#         if not finished_goods:
#             frappe.throw(
#                 _("There are no pending Finished Goods in this Work Order.")
#             )

#         # Add RM rows only when continuous consumption is unchecked.
#         if not continuous_consumption:
#             # Add combined Raw Material consumption rows.
#             for index, (key, required_qty) in enumerate(rm_totals.items()):

#                 details = rm_details[key]
#                 item_code = details["item_code"]

#                 item_defaults = get_item_defaults(
#                     item_code,
#                     self.company
#                 )

#                 args = {
#                     "item_code": item_code,
#                     "item_name": details["item_name"],
#                     "description": details["description"],
#                     "qty": required_qty,
#                     "uom": details["stock_uom"],
#                     "stock_uom": details["stock_uom"],
#                     "conversion_factor": 1,
#                     "from_warehouse": details["source_warehouse"],
#                     "to_warehouse": "",
#                     "expense_account": item_defaults.get("expense_account"),
#                     "cost_center": item_defaults.get("buying_cost_center"),
#                 }

#                 self.append_standard_stock_item(
#                     f"RM-CONSUME-{index}-{item_code}",
#                     args
#                 )

#         # Add all Finished Goods as separate output rows.
#         for index, fg_data in enumerate(finished_goods):

#             fg_row = fg_data["fg_row"]
#             item_code = fg_row.finished_item

#             item_defaults = get_item_defaults(
#                 item_code,
#                 self.company
#             )

#             args = {
#                 "item_code": item_code,
#                 "item_name": item_defaults.item_name,
#                 "description": item_defaults.description,
#                 "qty": fg_data["qty"],
#                 "uom": item_defaults.stock_uom,
#                 "stock_uom": item_defaults.stock_uom,
#                 "conversion_factor": 1,
#                 "from_warehouse": "",
#                 "to_warehouse": fg_row.target_warehouse,
#                 "expense_account": item_defaults.get("expense_account"),
#                 "cost_center": item_defaults.get("buying_cost_center"),
#                 "is_finished_item": 1,
#             }

#             se_row = self.append_standard_stock_item(
#                 f"FG-{index}-{fg_row.name}",
#                 args,
#                 bom_no=wo.bom_no
#             )

#             # Populate the exact custom link when registered.
#             # If metadata is not available, validation uses Item Code
#             # only when that Item Code is unique in the Work Order.
#             if se_row and self.has_fg_link_field():
#                 se_row.set(FG_LINK_FIELD, fg_row.name)

#         # ERPNext requires one scalar For Quantity. Use the selected FG quantity
#         # in the Work Order UOM; do not require the primary FG row.
#         self.fg_completed_qty = self.get_primary_fg_entry_qty()

#         if self.fg_completed_qty <= 0:
#             frappe.throw(
#                 _(
#                     "At least one Finished Good quantity is required for this "
#                     "combined Manufacture Stock Entry."
#                 )
#             )

#     # ---------------------------------------------------------
#     # Before validation: refresh primary FG quantity
#     # ---------------------------------------------------------

#     def before_validate(self):
#         super().before_validate()

#         if (
#             self.is_combined_production()
#             and self.purpose == "Manufacture"
#         ):
#             self.fg_completed_qty = self.get_primary_fg_entry_qty()

#     # ---------------------------------------------------------
#     # Skip single-FG BOM validation for Custom Production BOM
#     # ---------------------------------------------------------

#     def validate_bom(self):
#         if self.is_combined_production():
#             return

#         return super().validate_bom()

#     # ---------------------------------------------------------
#     # No single-UOM process loss calculation for multiple FGs
#     # ---------------------------------------------------------

#     def set_process_loss_qty(self):
#         if (
#             self.is_combined_production()
#             and self.purpose == "Manufacture"
#         ):
#             wo = self.get_combined_work_order()

#             bom_loss = frappe.db.get_value(
#                 "BOM",
#                 wo.bom_no,
#                 "process_loss_percentage"
#             )

#             operation_loss = any(
#                 flt(op.process_loss_qty)
#                 for op in wo.get("operations")
#             )

#             if (
#                 flt(self.process_loss_qty)
#                 or flt(self.process_loss_percentage)
#                 or flt(bom_loss)
#                 or operation_loss
#             ):
#                 frappe.throw(
#                     _(
#                         "Process Loss is not yet supported for multiple "
#                         "Finished Goods with different UOMs. Keep Process "
#                         "Loss at zero for this initial implementation."
#                     )
#                 )

#             self.process_loss_qty = 0
#             self.process_loss_percentage = 0
#             return

#         return super().set_process_loss_qty()

#     # ---------------------------------------------------------
#     # Allow multiple Finished Goods and validate each separately
#     # ---------------------------------------------------------

#     def validate_finished_goods(self):
#         if not self.is_combined_production():
#             return super().validate_finished_goods()

#         if self.purpose != "Manufacture":
#             return

#         wo = self.get_combined_work_order()

#         finished_rows = [
#             row for row in self.items
#             if row.is_finished_item
#         ]

#         if not finished_rows:
#             frappe.throw(
#                 _("At least one Finished Good is required.")
#             )

#         link_available = self.has_fg_link_field()

#         if not link_available:
#             fg_codes = [
#                 fg.finished_item
#                 for fg in wo.get("custom_finished_goods")
#             ]

#             if len(fg_codes) != len(set(fg_codes)):
#                 frappe.throw(
#                     _(
#                         "Duplicate Finished Good Item Codes exist. "
#                         "The Stock Entry Detail link field {0} must be "
#                         "registered before continuing."
#                     ).format(FG_LINK_FIELD)
#                 )

#         produced_in_this_entry = defaultdict(float)

#         allowance = flt(
#             frappe.db.get_single_value(
#                 "Manufacturing Settings",
#                 "overproduction_percentage_for_work_order"
#             )
#         )

#         for row in finished_rows:

#             fg_row = self.get_fg_row_for_stock_item(row)

#             if row.item_code != fg_row.finished_item:
#                 frappe.throw(
#                     _("Stock Entry Item {0} does not match Finished Good {1}.")
#                     .format(row.item_code, fg_row.finished_item)
#                 )

#             if not row.t_warehouse:
#                 frappe.throw(
#                     _("Target Warehouse is required for Finished Good {0}.")
#                     .format(row.item_code)
#                 )

#             if row.t_warehouse != fg_row.target_warehouse:
#                 frappe.throw(
#                     _("Target Warehouse does not match Work Order Finished Good {0}.")
#                     .format(fg_row.finished_item)
#                 )

#             produced_in_this_entry[fg_row.name] += flt(row.transfer_qty)

#         for fg_row in wo.get("custom_finished_goods"):

#             current_qty = produced_in_this_entry.get(fg_row.name, 0)

#             if current_qty <= 0:
#                 continue

#             allowed_qty = (
#                 flt(fg_row.quantity)
#                 + (flt(fg_row.quantity) * allowance / 100)
#             )

#             total_qty = (
#                 self.get_actual_fg_produced_qty(fg_row)
#                 + current_qty
#             )

#             if total_qty > allowed_qty:
#                 frappe.throw(
#                     _(
#                         "Finished Good {0}: Total produced quantity {1} "
#                         "cannot exceed allowed quantity {2}."
#                     ).format(
#                         fg_row.finished_item,
#                         total_qty,
#                         allowed_qty
#                     )
#                 )

#     # ---------------------------------------------------------
#     # Maintain ERPNext's scalar compatibility For Quantity
#     # ---------------------------------------------------------

#     def validate_fg_completed_qty(self):
#         if (
#             self.is_combined_production()
#             and self.purpose == "Manufacture"
#         ):
#             if flt(self.process_loss_qty):
#                 frappe.throw(
#                     _("Process Loss must be zero for this combined entry.")
#                 )

#             self.fg_completed_qty = self.get_primary_fg_entry_qty()

#             if self.fg_completed_qty <= 0:
#                 frappe.throw(
#                     _("For Quantity must be greater than zero for this combined Manufacture entry.")
#                 )

#             return

#         return super().validate_fg_completed_qty()

#     # ---------------------------------------------------------
#     # Continuous-consumption costing for combined Work Orders
#     # Uses the same single "Allow Continuous Material Consumption"
#     # checkbox. It does not depend on the separate costing checkbox.
#     # ---------------------------------------------------------

#     def has_consumption_basis(self):
#         if (
#             self.is_combined_production()
#             and self.purpose == "Manufacture"
#             and self.is_continuous_material_consumption_enabled()
#             and self.has_submitted_material_consumption_entry()
#         ):
#             # The actual cost basis exists in submitted consumption entries,
#             # including when their total valuation is zero.
#             return True

#         # ERPNext 15.108.3 has no parent has_consumption_basis() method.
#         # A source-warehouse row is the native consumption basis in that version.
#         return any(row.s_warehouse for row in self.get("items"))

#     def get_basic_rate_for_manufactured_item(
#         self,
#         finished_item_qty,
#         outgoing_items_cost=0,
#         has_consumption_basis=False,
#     ):
#         if not (
#             self.is_combined_production()
#             and self.purpose == "Manufacture"
#             and self.is_continuous_material_consumption_enabled()
#         ):
#             # ERPNext 15.108.3 parent signature accepts only two arguments.
#             return super().get_basic_rate_for_manufactured_item(
#                 finished_item_qty,
#                 outgoing_items_cost,
#             )

#         consumption_entries = self.get_submitted_material_consumption_entries()

#         if not consumption_entries:
#             frappe.throw(
#                 _(
#                     "Allow Continuous Material Consumption is enabled. "
#                     "Submit a Material Consumption for Manufacture entry "
#                     "before creating the Manufacture entry."
#                 )
#             )

#         # This mode creates one combined Manufacture entry for the Work Order.
#         existing_manufacture = frappe.db.exists(
#             "Stock Entry",
#             {
#                 "docstatus": 1,
#                 "work_order": self.work_order,
#                 "purpose": "Manufacture",
#                 "name": ("!=", self.name or ""),
#             },
#         )

#         if existing_manufacture:
#             frappe.throw(
#                 _(
#                     "A submitted Manufacture entry ({0}) already exists for "
#                     "this Work Order. Continuous-consumption mode allows one "
#                     "combined Manufacture entry."
#                 ).format(existing_manufacture)
#             )

#         # Do not allow RM rows to be consumed again in the Manufacture entry.
#         for row in self.items:
#             if (
#                 row.s_warehouse
#                 and not row.is_finished_item
#                 and not row.is_scrap_item
#             ):
#                 frappe.throw(
#                     _(
#                         "Row {0}: Allow Continuous Material Consumption is "
#                         "enabled. Raw Materials must be consumed through "
#                         "Material Consumption for Manufacture, not through "
#                         "the Manufacture entry."
#                     ).format(row.idx)
#                 )

#         # Calculate value from submitted Material Consumption entries.
#         # This uses the single continuous-consumption checkbox as requested.
#         consumed_cost = frappe.db.sql(
#             """
#             SELECT COALESCE(
#                 SUM(sed.valuation_rate * sed.transfer_qty),
#                 0
#             )
#             FROM `tabStock Entry Detail` sed
#             INNER JOIN `tabStock Entry` se
#                 ON se.name = sed.parent
#             WHERE
#                 se.work_order = %s
#                 AND se.purpose = 'Material Consumption for Manufacture'
#                 AND se.docstatus = 1
#             """,
#             (self.work_order,),
#         )[0][0]

#         scrap_items_cost = sum(
#             flt(row.basic_amount)
#             for row in self.items
#             if row.is_scrap_item
#         )

#         _manual_qty, manual_cost = self.get_manually_rated_finished_items()

#         cost_left = flt(consumed_cost) - scrap_items_cost - flt(manual_cost)

#         if self.flags.via_repost:
#             cost_left = max(cost_left, 0)

#         return (
#             flt(cost_left / finished_item_qty)
#             if finished_item_qty
#             else 0.0
#         )

#     # ---------------------------------------------------------
#     # Validate actual RM consumption against FG-wise mapping
#     # ---------------------------------------------------------

#     def validate_component_and_quantities(self):
#         if (
#             not self.is_combined_production()
#             or self.purpose != "Manufacture"
#         ):
#             if self.is_combined_production():
#                 return

#             return super().validate_component_and_quantities()

#         if self.is_continuous_material_consumption_enabled():
#             if not self.has_submitted_material_consumption_entry():
#                 frappe.throw(
#                     _(
#                         "Allow Continuous Material Consumption is enabled. "
#                         "A submitted Material Consumption for Manufacture "
#                         "entry is required before manufacturing."
#                     )
#                 )

#             # Raw Materials have already been consumed in separate entries.
#             return

#         if self.has_submitted_material_consumption_entry():
#             frappe.throw(
#                 _(
#                     "Submitted Material Consumption entries already exist "
#                     "for this Work Order. Direct RM consumption in Manufacture "
#                     "is blocked to prevent duplicate consumption."
#                 )
#             )

#         wo = self.get_combined_work_order()
#         mapping = self.get_production_mapping()

#         expected = defaultdict(float)
#         actual = defaultdict(float)

#         for row in self.items:

#             if (
#                 not row.is_finished_item
#                 and not row.is_scrap_item
#                 and row.s_warehouse
#             ):
#                 actual[row.item_code] += flt(row.transfer_qty)

#         for row in self.items:

#             if not row.is_finished_item:
#                 continue

#             fg_row = self.get_fg_row_for_stock_item(row)

#             fg_mapping = self.get_fg_mapping_for_child(
#                 fg_row,
#                 mapping
#             )

#             for rm in fg_mapping.get("raw_materials", []):

#                 if not cint(rm.get("include_item_in_manufacturing", 1)):
#                     continue

#                 if cint(rm.get("sourced_by_supplier")):
#                     continue

#                 item_code = rm.get("item_code")

#                 required_stock_qty = (
#                     flt(rm.get("consumption_per_fg"))
#                     * flt(row.transfer_qty)
#                     * (flt(rm.get("conversion_factor")) or 1)
#                 )

#                 expected[item_code] += required_stock_qty

#         precision = frappe.get_precision(
#             "Stock Entry Detail",
#             "transfer_qty"
#         )

#         all_items = set(expected) | set(actual)

#         for item_code in all_items:

#             expected_qty = flt(expected.get(item_code), precision)
#             actual_qty = flt(actual.get(item_code), precision)

#             if expected_qty != actual_qty:
#                 frappe.throw(
#                     _(
#                         "Raw Material {0}: Expected consumption {1}, "
#                         "but Stock Entry contains {2}."
#                     ).format(
#                         item_code,
#                         expected_qty,
#                         actual_qty
#                     )
#                 )

#     # ---------------------------------------------------------
#     # Update FG-wise produced quantities after submit/cancel
#     # ---------------------------------------------------------

#     def update_work_order(self):
#         if not self.is_combined_production():
#             return super().update_work_order()

#         # Keep standard ERPNext Work Order and Job Card updates.
#         super().update_work_order()

#         if self.purpose not in [
#             "Manufacture",
#             "Material Transfer for Manufacture",
#         ]:
#             return

#         wo = frappe.get_doc("Work Order", self.work_order)

#         link_available = self.has_fg_link_field()

#         for fg_row in wo.get("custom_finished_goods"):

#             if link_available:
#                 produced_qty = frappe.db.sql(
#                     """
#                     SELECT COALESCE(SUM(sed.transfer_qty), 0)
#                     FROM `tabStock Entry Detail` sed
#                     INNER JOIN `tabStock Entry` se
#                         ON se.name = sed.parent
#                     WHERE
#                         se.work_order = %s
#                         AND se.purpose = 'Manufacture'
#                         AND se.docstatus = 1
#                         AND sed.is_finished_item = 1
#                         AND sed.custom_work_order_finished_good = %s
#                     """,
#                     (wo.name, fg_row.name)
#                 )[0][0]

#             else:
#                 produced_qty = frappe.db.sql(
#                     """
#                     SELECT COALESCE(SUM(sed.transfer_qty), 0)
#                     FROM `tabStock Entry Detail` sed
#                     INNER JOIN `tabStock Entry` se
#                         ON se.name = sed.parent
#                     WHERE
#                         se.work_order = %s
#                         AND se.purpose = 'Manufacture'
#                         AND se.docstatus = 1
#                         AND sed.is_finished_item = 1
#                         AND sed.item_code = %s
#                     """,
#                     (wo.name, fg_row.finished_item)
#                 )[0][0]

#             fg_row.db_set(
#                 "produced_quantity",
#                 flt(produced_qty),
#                 update_modified=False
#             )

#             # Reuse ERPNext's standard Sales Order produced-qty updater.
#             so_item = fg_row.get(FG_SO_ITEM_FIELD)

#             if wo.sales_order and so_item:
#                 from erpnext.selling.doctype.sales_order.sales_order import (
#                     update_produced_qty_in_so_item,
#                 )

#                 update_produced_qty_in_so_item(
#                     wo.sales_order,
#                     so_item
#                 )

#         # Recalculate combined Work Order status using all FGs.
#         wo.reload()

#         if wo.status not in ["Stopped", "Closed"]:

#             fg_rows = wo.get("custom_finished_goods")

#             all_completed = bool(fg_rows) and all(
#                 flt(row.produced_quantity) >= flt(row.quantity)
#                 for row in fg_rows
#             )

#             any_produced = any(
#                 flt(row.produced_quantity) > 0
#                 for row in fg_rows
#             )

#             if all_completed:
#                 new_status = "Completed"

#             elif (
#                 any_produced
#                 or flt(wo.material_transferred_for_manufacturing) > 0
#             ):
#                 new_status = "In Process"

#             else:
#                 new_status = "Not Started"

#             wo.db_set("status", new_status)







import json
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt

from erpnext.stock.doctype.item.item import get_item_defaults
from erpnext.stock.doctype.stock_entry.stock_entry import StockEntry


# Exact fieldname supplied for the Stock Entry Detail to FG child link.
FG_LINK_FIELD = "custom_work_order_finished_good"
FG_SO_ITEM_FIELD = "custom_sales_order_item_"


class CustomStockEntry(StockEntry):

    # ---------------------------------------------------------
    # Identify combined production Work Orders
    # ---------------------------------------------------------

    def is_combined_production(self):
        if not self.work_order:
            return False

        return bool(
            frappe.db.get_value(
                "Work Order",
                self.work_order,
                "custom_source_production_bom"
            )
        )

    def get_combined_work_order(self):
        if not getattr(self, "pro_doc", None):
            self.pro_doc = frappe.get_doc("Work Order", self.work_order)

        return self.pro_doc

    def get_production_mapping(self):
        wo = self.get_combined_work_order()

        mapping = wo.get("custom_fg_raw_material_mapping") or "{}"

        if isinstance(mapping, str):
            mapping = json.loads(mapping)

        if not isinstance(mapping, dict):
            frappe.throw(_("Invalid Finished Good Raw Material Mapping."))

        return mapping

    # ---------------------------------------------------------
    # Continuous Material Consumption mode
    # This implementation uses ONLY the "Allow Continuous
    # Material Consumption" setting (material_consumption).
    # ---------------------------------------------------------

    def is_continuous_material_consumption_enabled(self):
        return bool(
            cint(
                frappe.db.get_single_value(
                    "Manufacturing Settings",
                    "material_consumption"
                )
            )
        )

    def get_submitted_material_consumption_entries(self):
        if not self.work_order:
            return []

        return frappe.get_all(
            "Stock Entry",
            filters={
                "work_order": self.work_order,
                "purpose": "Material Consumption for Manufacture",
                "docstatus": 1,
            },
            pluck="name",
        )

    def has_submitted_material_consumption_entry(self):
        return bool(self.get_submitted_material_consumption_entries())

    def get_manually_rated_finished_items(self):
        """Return manually rated finished-good quantity and value.

        ERPNext 15.108.x does not provide this helper on StockEntry, while
        later versions do. Define it here so the custom costing override
        works on the user's installed ERPNext version.
        """
        rows = [
            row
            for row in self.get("items")
            if row.is_finished_item
            and row.t_warehouse
            and not row.s_warehouse
            and cint(row.get("set_basic_rate_manually"))
        ]

        manual_qty = sum(flt(row.transfer_qty) for row in rows)
        manual_cost = sum(
            flt(row.transfer_qty) * flt(row.basic_rate)
            for row in rows
        )

        return manual_qty, manual_cost

    def has_fg_link_field(self):
        return frappe.db.has_column(
            "Stock Entry Detail",
            FG_LINK_FIELD
        )

    # ---------------------------------------------------------
    # Work Order Finished Good mapping
    # ---------------------------------------------------------

    def get_fg_row_for_stock_item(self, stock_row):
        wo = self.get_combined_work_order()

        fg_link = stock_row.get(FG_LINK_FIELD)

        if fg_link:
            for fg in wo.get("custom_finished_goods"):
                if fg.name == fg_link:
                    return fg

            frappe.throw(
                _("Invalid Work Order Finished Good reference on Stock Entry row {0}.")
                .format(stock_row.idx)
            )

        # Fallback when the custom link field is not registered
        # in server-side metadata.
        matches = [
            fg for fg in wo.get("custom_finished_goods")
            if fg.finished_item == stock_row.item_code
        ]

        if len(matches) == 1:
            return matches[0]

        if len(matches) > 1:
            frappe.throw(
                _(
                    "Multiple Work Order Finished Good rows have Item {0}. "
                    "The field {1} must be registered in Stock Entry Detail "
                    "to distinguish them."
                ).format(stock_row.item_code, FG_LINK_FIELD)
            )

        frappe.throw(
            _("Finished Good {0} is not present in this Work Order.")
            .format(stock_row.item_code)
        )

    def get_fg_mapping_for_child(self, fg_row, mapping):
        so_item = fg_row.get(FG_SO_ITEM_FIELD)

        for entry in mapping.get("finished_goods", []):
            if entry.get("sales_order_item") == so_item:
                return entry

        matches = [
            entry for entry in mapping.get("finished_goods", [])
            if entry.get("item_code") == fg_row.finished_item
        ]

        if len(matches) == 1:
            return matches[0]

        frappe.throw(
            _("Raw Material mapping not found for Finished Good {0}.")
            .format(fg_row.finished_item)
        )

    # ---------------------------------------------------------
    # Standard Stock Entry item creation helper
    # ---------------------------------------------------------

    def append_standard_stock_item(self, key, args, bom_no=None):
        old_length = len(self.items)

        self.add_to_stock_entry_detail(
            {key: args},
            bom_no=bom_no
        )

        if len(self.items) > old_length:
            return self.items[-1]

        return None

    # ---------------------------------------------------------
    # Main Get Items override
    # ---------------------------------------------------------

    @frappe.whitelist()
    def get_items(self):

        if not self.is_combined_production():
            return super().get_items()

        if self.purpose not in [
            "Material Transfer for Manufacture",
            "Manufacture",
        ]:
            return super().get_items()

        wo = self.get_combined_work_order()

        # Preserve the single FG selection and gross quantity when the user
        # clicks the standard Get Items button again on a draft.
        if self.purpose == "Manufacture" and self.get_selected_fg_quantities() is None:
            previous_fg_rows = [row for row in (self.get("items") or []) if row.is_finished_item]
            if len(previous_fg_rows) == 1 and flt(self.fg_completed_qty) > 0:
                fg = self.get_fg_row_for_stock_item(previous_fg_rows[0])
                self.flags.custom_fg_production_quantities = {
                    fg.name: flt(self.fg_completed_qty)
                }

        self.set("items", [])
        self.set_work_order_details()

        if not self.posting_date or not self.posting_time:
            frappe.throw(
                _("Posting date and posting time is mandatory.")
            )

        self.from_bom = 1
        self.bom_no = wo.bom_no

        if self.purpose == "Material Transfer for Manufacture":
            self.load_combined_material_transfer_items()

        elif self.purpose == "Manufacture":
            # Set a compatibility quantity from pending Finished Goods in the Work Order UOM.
            self.fg_completed_qty = self.get_primary_fg_pending_qty()

            if self.fg_completed_qty <= 0:
                frappe.throw(
                    _("There are no pending Finished Goods available for manufacturing.")
                )

            self.load_combined_manufacture_items()

        self.validate_work_order()

        self.set_scrap_items()
        self.set_actual_qty()
        self.validate_customer_provided_item()

        self.calculate_rate_and_amount(
            raise_error_if_no_rate=False
        )

    # ---------------------------------------------------------
    # Actual produced quantity
    # Read from submitted Manufacture entries
    # ---------------------------------------------------------

    def get_actual_fg_produced_qty(self, fg_row):
        """Return the submitted Manufacture quantity for one FG child row.

        Do not rely on the child table's produced_quantity value here. That
        field can be stale while a Stock Entry is being created or cancelled.
        The submitted Stock Entry Detail rows are the source of truth.
        """

        wo = self.get_combined_work_order()

        if self.has_fg_link_field():
            result = frappe.db.sql(
                """
                SELECT COALESCE(SUM(sed.transfer_qty), 0)
                FROM `tabStock Entry Detail` sed
                INNER JOIN `tabStock Entry` se ON se.name = sed.parent
                WHERE
                    se.work_order = %s
                    AND se.purpose = 'Manufacture'
                    AND se.docstatus = 1
                    AND sed.is_finished_item = 1
                    AND sed.custom_work_order_finished_good = %s
                """,
                (wo.name, fg_row.name),
            )
        else:
            # This fallback is safe only when the item code is unique in
            # this Work Order. validate_finished_goods() checks this too.
            result = frappe.db.sql(
                """
                SELECT COALESCE(SUM(sed.transfer_qty), 0)
                FROM `tabStock Entry Detail` sed
                INNER JOIN `tabStock Entry` se ON se.name = sed.parent
                WHERE
                    se.work_order = %s
                    AND se.purpose = 'Manufacture'
                    AND se.docstatus = 1
                    AND sed.is_finished_item = 1
                    AND sed.item_code = %s
                """,
                (wo.name, fg_row.finished_item),
            )

        return flt(result[0][0] if result else 0)

    def get_actual_fg_process_loss_qty(self, fg_row):
        from bom.api import get_actual_fg_process_loss_qty
        return get_actual_fg_process_loss_qty(self.work_order, fg_row)

    # ---------------------------------------------------------
    # Selected FG quantities passed by the combined Finish dialog
    # ---------------------------------------------------------

    def get_selected_fg_quantities(self):
        selected = getattr(
            self.flags,
            "custom_fg_production_quantities",
            None,
        )

        if not selected:
            return None

        if isinstance(selected, str):
            try:
                selected = json.loads(selected)
            except (TypeError, ValueError):
                frappe.throw(_("Invalid selected Finished Good quantities."))

        if not isinstance(selected, dict):
            frappe.throw(_("Selected Finished Good quantities must be a JSON object."))

        return selected

    # ---------------------------------------------------------
    # Primary FG quantity for ERPNext compatibility
    # ---------------------------------------------------------

    def get_primary_fg_pending_qty(self):
        """Return a compatibility quantity from pending FG rows.

        Work Order has one standard quantity field. For Finished Goods using
        the Work Order Stock UOM, use their combined pending quantity. If none
        match (mixed-UOM, no-operation case), use the first pending FG quantity
        without adding unlike UOMs.
        """
        wo = self.get_combined_work_order()
        pending_rows = []

        for fg in wo.get("custom_finished_goods"):
            actual_produced = self.get_actual_fg_produced_qty(fg)
            pending_qty = max(
                0, flt(fg.quantity) - actual_produced - self.get_actual_fg_process_loss_qty(fg)
            )
            if pending_qty <= 0:
                continue

            fg_stock_uom = frappe.db.get_value(
                "Item", fg.finished_item, "stock_uom"
            )
            pending_rows.append((fg_stock_uom, pending_qty))

        if not pending_rows:
            return 0

        compatible_pending = [
            qty for stock_uom, qty in pending_rows
            if stock_uom == wo.stock_uom
        ]

        if compatible_pending:
            return sum(compatible_pending)

        # Do not sum quantities that use different Stock UOMs.
        return pending_rows[0][1]

    def get_primary_fg_entry_qty(self):
        """Return a compatibility For Quantity for this combined entry.

        Sum finished rows only when they share the Work Order Stock UOM.
        This allows a non-primary FG to be manufactured independently while
        keeping ERPNext's one scalar fg_completed_qty field populated.
        """
        wo = self.get_combined_work_order()
        finished_rows = [row for row in self.items if row.is_finished_item]

        if not finished_rows:
            return 0

        compatible_qty = 0
        for row in finished_rows:
            fg_row = self.get_fg_row_for_stock_item(row)
            fg_stock_uom = frappe.db.get_value(
                "Item", fg_row.finished_item, "stock_uom"
            )

            if fg_stock_uom == wo.stock_uom:
                compatible_qty += flt(row.transfer_qty)

        if compatible_qty > 0:
            return compatible_qty

        # Mixed-UOM compatibility fallback: a scalar cannot represent a sum
        # of unlike units, so use the first output row only.
        return flt(finished_rows[0].transfer_qty)

    # ---------------------------------------------------------
    # Supplier-sourced RM identification
    # ---------------------------------------------------------

    def get_supplier_sourced_rm_codes(self, mapping):
        return {
            row.get("item_code")
            for row in mapping.get("raw_material_totals", [])
            if cint(row.get("sourced_by_supplier"))
        }

    # ---------------------------------------------------------
    # Material Transfer for Manufacture
    # ---------------------------------------------------------

    def load_combined_material_transfer_items(self):
        wo = self.get_combined_work_order()
        mapping = self.get_production_mapping()

        if wo.skip_transfer:
            frappe.throw(
                _("Skip Material Transfer to WIP is enabled for this Work Order.")
            )

        if not wo.wip_warehouse:
            frappe.throw(
                _("Please set the Work-in-Progress Warehouse in the Work Order.")
            )

        supplier_rm_codes = self.get_supplier_sourced_rm_codes(mapping)

        required_items = wo.get("required_items") or []

        # ERPNext v15 updates transferred quantities by Item Code.
        # Duplicate Item Codes in separate required rows are ambiguous.
        rm_codes = [row.item_code for row in required_items]

        if len(rm_codes) != len(set(rm_codes)):
            frappe.throw(
                _(
                    "The Work Order contains duplicate Raw Material Item Codes "
                    "in Required Items. ERPNext v15 tracks transferred quantities "
                    "by Item Code. Combine these rows before creating Stock Entries."
                )
            )

        job_card_item_codes = None

        if wo.transfer_material_against == "Job Card":
            if not self.job_card:
                frappe.throw(
                    _("Please select the Job Card for Material Transfer.")
                )

            job_card_item_codes = set(
                frappe.get_all(
                    "Job Card Item",
                    filters={"parent": self.job_card},
                    pluck="item_code"
                )
            )

        item_dict = {}

        for index, row in enumerate(required_items):

            item_code = row.item_code

            if item_code in supplier_rm_codes:
                # Supplier-sourced materials follow standard
                # ERPNext subcontracting workflow.
                continue

            if not row.include_item_in_manufacturing:
                continue

            if job_card_item_codes is not None:
                if item_code not in job_card_item_codes:
                    continue

            required_qty = flt(row.required_qty)
            transferred_qty = flt(row.transferred_qty)

            pending_qty = max(
                0,
                required_qty - transferred_qty
            )

            if pending_qty <= 0:
                continue

            source_warehouse = (
                row.source_warehouse
                or wo.source_warehouse
                or self.from_warehouse
            )

            if not source_warehouse:
                frappe.throw(
                    _("Source Warehouse is missing for Raw Material {0}.")
                    .format(item_code)
                )

            item_defaults = get_item_defaults(
                item_code,
                self.company
            )

            args = {
                "item_code": item_code,
                "item_name": row.item_name,
                "description": row.description,
                "qty": pending_qty,
                "uom": row.stock_uom,
                "stock_uom": row.stock_uom,
                "conversion_factor": 1,
                "from_warehouse": source_warehouse,
                "to_warehouse": wo.wip_warehouse,
                "allow_alternative_item": row.allow_alternative_item,
                "expense_account": item_defaults.get("expense_account"),
                "cost_center": item_defaults.get("buying_cost_center"),
            }

            if self.job_card:
                job_card_item = frappe.db.get_value(
                    "Job Card Item",
                    {
                        "parent": self.job_card,
                        "item_code": item_code
                    },
                    "name"
                )

                args["job_card_item"] = job_card_item

            item_dict[f"RM-{index}-{item_code}"] = args

        if not item_dict:
            frappe.throw(
                _("No pending Raw Materials are available for transfer.")
            )

        for key, args in item_dict.items():
            self.append_standard_stock_item(key, args)

        if wo.transfer_material_against != "Job Card":
            self.fg_completed_qty = max(
                0,
                flt(wo.qty)
                - flt(wo.material_transferred_for_manufacturing)
            )
        else:
            self.fg_completed_qty = flt(
                frappe.db.get_value(
                    "Job Card",
                    self.job_card,
                    "for_quantity"
                )
            )

    # ---------------------------------------------------------
    # Combined Manufacture Stock Entry
    # ---------------------------------------------------------

    def load_combined_manufacture_items(self):
        wo = self.get_combined_work_order()
        mapping = self.get_production_mapping()

        finished_goods = []
        rm_totals = defaultdict(float)
        rm_details = {}

        selected_quantities = self.get_selected_fg_quantities()

        # The single Manufacturing Settings checkbox controls the workflow:
        # Checked: consume RM in separate Material Consumption entries.
        # Unchecked: consume RM directly in the Manufacture entry.
        continuous_consumption = (
            self.is_continuous_material_consumption_enabled()
        )
        submitted_consumption_entries = (
            self.get_submitted_material_consumption_entries()
        )

        if continuous_consumption and not submitted_consumption_entries:
            frappe.throw(
                _(
                    "Allow Continuous Material Consumption is enabled. "
                    "Please submit a Material Consumption for Manufacture "
                    "Stock Entry for this Work Order before clicking Finish."
                )
            )

        if not continuous_consumption and submitted_consumption_entries:
            frappe.throw(
                _(
                    "This Work Order already has submitted Material Consumption "
                    "entries ({0}). Do not switch to direct RM consumption, "
                    "because it may consume the same Raw Materials twice. "
                    "Continue using the continuous consumption workflow."
                ).format(", ".join(submitted_consumption_entries))
            )

        for fg_row in wo.get("custom_finished_goods"):

            actual_produced = self.get_actual_fg_produced_qty(fg_row)

            pending_fg_qty = max(
                0,
                flt(fg_row.quantity) - actual_produced
                - self.get_actual_fg_process_loss_qty(fg_row)
            )

            if selected_quantities is not None:
                requested_qty = flt(
                    selected_quantities.get(fg_row.name, 0)
                )

                if requested_qty <= 0:
                    continue

                if requested_qty > pending_fg_qty:
                    frappe.throw(
                        _(
                            "Finished Good {0}: Requested quantity {1} exceeds "
                            "the pending quantity {2}."
                        ).format(
                            fg_row.finished_item,
                            requested_qty,
                            pending_fg_qty
                        )
                    )

                production_qty = requested_qty

            else:
                production_qty = pending_fg_qty

            if production_qty <= 0:
                continue

            fg_mapping = self.get_fg_mapping_for_child(
                fg_row,
                mapping
            )

            finished_goods.append({
                "fg_row": fg_row,
                "qty": production_qty,
                "mapping": fg_mapping,
            })

            # In continuous-consumption mode, RM quantities are already
            # consumed through Material Consumption for Manufacture entries.
            if not continuous_consumption:
                # Calculate RM quantities using this FG's own mapping.
                for rm in fg_mapping.get("raw_materials", []):

                    if not cint(rm.get("include_item_in_manufacturing", 1)):
                        continue

                    if cint(rm.get("sourced_by_supplier")):
                        # Standard subcontracting handles this material.
                        continue

                    item_code = rm.get("item_code")
                    stock_uom = rm.get("stock_uom")

                    conversion_factor = (
                        flt(rm.get("conversion_factor")) or 1
                    )

                    required_stock_qty = (
                        flt(rm.get("consumption_per_fg"))
                        * production_qty
                        * conversion_factor
                    )

                    if required_stock_qty <= 0:
                        continue

                    if wo.skip_transfer and not wo.from_wip_warehouse:
                        source_warehouse = (
                            rm.get("source_warehouse")
                            or wo.source_warehouse
                        )
                    else:
                        source_warehouse = wo.wip_warehouse

                    if not source_warehouse:
                        frappe.throw(
                            _("Source Warehouse is missing for {0}.")
                            .format(item_code)
                        )

                    key = (
                        item_code,
                        source_warehouse,
                        stock_uom,
                    )

                    rm_totals[key] += required_stock_qty

                    if key not in rm_details:
                        rm_details[key] = {
                            "item_code": item_code,
                            "item_name": rm.get("item_name"),
                            "description": rm.get("description"),
                            "stock_uom": stock_uom,
                            "source_warehouse": source_warehouse,
                        }
        if not finished_goods:
            frappe.throw(
                _("There are no pending Finished Goods in this Work Order.")
            )

        # Add RM rows only when continuous consumption is unchecked.
        if not continuous_consumption:
            # Add combined Raw Material consumption rows.
            for index, (key, required_qty) in enumerate(rm_totals.items()):

                details = rm_details[key]
                item_code = details["item_code"]

                item_defaults = get_item_defaults(
                    item_code,
                    self.company
                )

                args = {
                    "item_code": item_code,
                    "item_name": details["item_name"],
                    "description": details["description"],
                    "qty": required_qty,
                    "uom": details["stock_uom"],
                    "stock_uom": details["stock_uom"],
                    "conversion_factor": 1,
                    "from_warehouse": details["source_warehouse"],
                    "to_warehouse": "",
                    "expense_account": item_defaults.get("expense_account"),
                    "cost_center": item_defaults.get("buying_cost_center"),
                }

                self.append_standard_stock_item(
                    f"RM-CONSUME-{index}-{item_code}",
                    args
                )

        # Add all Finished Goods as separate output rows.
        for index, fg_data in enumerate(finished_goods):

            fg_row = fg_data["fg_row"]
            item_code = fg_row.finished_item

            item_defaults = get_item_defaults(
                item_code,
                self.company
            )

            args = {
                "item_code": item_code,
                "item_name": item_defaults.item_name,
                "description": item_defaults.description,
                "qty": fg_data["qty"],
                "uom": item_defaults.stock_uom,
                "stock_uom": item_defaults.stock_uom,
                "conversion_factor": 1,
                "from_warehouse": "",
                "to_warehouse": fg_row.target_warehouse,
                "expense_account": item_defaults.get("expense_account"),
                "cost_center": item_defaults.get("buying_cost_center"),
                "is_finished_item": 1,
            }

            se_row = self.append_standard_stock_item(
                f"FG-{index}-{fg_row.name}",
                args,
                bom_no=wo.bom_no
            )

            # Populate the exact custom link when registered.
            # If metadata is not available, validation uses Item Code
            # only when that Item Code is unique in the Work Order.
            if se_row and self.has_fg_link_field():
                se_row.set(FG_LINK_FIELD, fg_row.name)

        # Rows contain gross quantity here. Use gross for RM and scrap.
        # The standard process loss method then reduces the physical FG output.
        self.fg_completed_qty = self.get_primary_fg_entry_qty()

        if self.fg_completed_qty <= 0:
            frappe.throw(
                _(
                    "At least one Finished Good quantity is required for this "
                    "combined Manufacture Stock Entry."
                )
            )

        self.set_process_loss_qty()
        if flt(self.process_loss_qty):
            self.validate_fg_completed_qty()

    # ---------------------------------------------------------
    # Before validation: retain gross For Quantity
    # ---------------------------------------------------------

    def before_validate(self):
        super().before_validate()

        if (
            self.is_combined_production()
            and self.purpose == "Manufacture"
        ):
            finished_rows = [row for row in self.items if row.is_finished_item]
            if len(finished_rows) == 1:
                # Do not overwrite gross quantity with a net output on Save/Submit.
                if not flt(self.fg_completed_qty):
                    self.fg_completed_qty = (
                        self.get_primary_fg_entry_qty() + flt(self.process_loss_qty)
                    )
            else:
                # Loss-free combined entries retain their existing behaviour.
                self.fg_completed_qty = self.get_primary_fg_entry_qty()

    # ---------------------------------------------------------
    # Skip single-FG BOM validation for Custom Production BOM
    # ---------------------------------------------------------

    def validate_bom(self):
        if self.is_combined_production():
            return

        return super().validate_bom()

    # ---------------------------------------------------------
    # Native ERPNext process loss; no custom proportional formula.
    # ---------------------------------------------------------

    def set_process_loss_qty(self):
        result = super().set_process_loss_qty()
        if self.is_combined_production() and self.purpose == "Manufacture":
            self.validate_native_loss_scope()
        return result

    def validate_native_loss_scope(self):
        loss = flt(self.process_loss_qty)
        gross = flt(self.fg_completed_qty)
        percentage = flt(self.process_loss_percentage)

        if loss < 0 or percentage < 0 or percentage > 100:
            frappe.throw(_("Process Loss must be between zero and the quantity to manufacture."))
        if not loss:
            return

        # ERPNext has one scalar loss per Stock Entry. The native quantity
        # validator would assign the same net quantity to every FG row.
        finished_rows = [row for row in self.items if row.is_finished_item]
        if len(finished_rows) != 1:
            frappe.throw(_(
                "Standard Process Loss requires one Finished Good per Manufacture "
                "Stock Entry. Set the other quantities to zero in the Finish dialog "
                "and manufacture those Finished Goods separately."
            ))

        wo = self.get_combined_work_order()
        # Work Order process_loss_qty is also a single stock-UOM quantity.
        uoms = {
            frappe.db.get_value("Item", fg.finished_item, "stock_uom")
            for fg in wo.get("custom_finished_goods")
        }
        if len(uoms) != 1 or wo.stock_uom not in uoms:
            frappe.throw(_("Standard Process Loss requires one Stock UOM across this Work Order."))

        if not self.has_fg_link_field() or not finished_rows[0].get(FG_LINK_FIELD):
            frappe.throw(_("The Work Order Finished Good link field is required for Process Loss."))

        # Existing continuous-consumption costing permits only ONE Manufacture
        # entry. Splitting it would double count consumption or strand other FGs.
        if self.is_continuous_material_consumption_enabled():
            if len(wo.get("custom_finished_goods")) != 1:
                frappe.throw(_(
                    "Continuous Material Consumption is enabled. Standard Process Loss "
                    "requires a single-Finished-Good Work Order in this mode."
                ))
            fg = self.get_fg_row_for_stock_item(finished_rows[0])
            pending = flt(fg.quantity) - self.get_actual_fg_produced_qty(fg) - self.get_actual_fg_process_loss_qty(fg)
            if flt(gross, self.precision("fg_completed_qty")) != flt(pending, self.precision("fg_completed_qty")):
                frappe.throw(_(
                    "Continuous Material Consumption requires the full remaining gross "
                    "quantity in its single Manufacture Stock Entry."
                ))

        if finished_rows[0].s_warehouse or finished_rows[0].is_scrap_item:
            frappe.throw(_("The Process Loss entry must contain a genuine Finished Good receipt row."))

        precision = self.precision("process_loss_qty")
        if flt(gross - loss, precision) <= 0:
            frappe.throw(_("Process Loss must be less than the quantity to manufacture."))

        if frappe.db.get_value("UOM", wo.stock_uom, "must_be_whole_number"):
            net_qty = flt(gross - loss, precision)
            if net_qty != int(net_qty):
                frappe.throw(_("The remaining Finished Good quantity must be a whole number."))

    # ---------------------------------------------------------
    # Allow multiple Finished Goods and validate each separately
    # ---------------------------------------------------------

    def validate_finished_goods(self):
        if not self.is_combined_production():
            return super().validate_finished_goods()

        if self.purpose != "Manufacture":
            return

        wo = self.get_combined_work_order()

        finished_rows = [
            row for row in self.items
            if row.is_finished_item
        ]

        if not finished_rows:
            frappe.throw(
                _("At least one Finished Good is required.")
            )

        link_available = self.has_fg_link_field()

        if not link_available:
            fg_codes = [
                fg.finished_item
                for fg in wo.get("custom_finished_goods")
            ]

            if len(fg_codes) != len(set(fg_codes)):
                frappe.throw(
                    _(
                        "Duplicate Finished Good Item Codes exist. "
                        "The Stock Entry Detail link field {0} must be "
                        "registered before continuing."
                    ).format(FG_LINK_FIELD)
                )

        produced_in_this_entry = defaultdict(float)

        allowance = flt(
            frappe.db.get_single_value(
                "Manufacturing Settings",
                "overproduction_percentage_for_work_order"
            )
        )

        for row in finished_rows:

            fg_row = self.get_fg_row_for_stock_item(row)

            if row.item_code != fg_row.finished_item:
                frappe.throw(
                    _("Stock Entry Item {0} does not match Finished Good {1}.")
                    .format(row.item_code, fg_row.finished_item)
                )

            if not row.t_warehouse:
                frappe.throw(
                    _("Target Warehouse is required for Finished Good {0}.")
                    .format(row.item_code)
                )

            if row.t_warehouse != fg_row.target_warehouse:
                frappe.throw(
                    _("Target Warehouse does not match Work Order Finished Good {0}.")
                    .format(fg_row.finished_item)
                )

            # Validate the processed quantity including loss, not just output.
            current_qty = (
                flt(self.fg_completed_qty)
                if len(finished_rows) == 1
                else flt(row.transfer_qty)
            )
            produced_in_this_entry[fg_row.name] += current_qty

        for fg_row in wo.get("custom_finished_goods"):

            current_qty = produced_in_this_entry.get(fg_row.name, 0)

            if current_qty <= 0:
                continue

            allowed_qty = (
                flt(fg_row.quantity)
                + (flt(fg_row.quantity) * allowance / 100)
            )

            total_qty = (
                self.get_actual_fg_produced_qty(fg_row)
                + self.get_actual_fg_process_loss_qty(fg_row)
                + current_qty
            )

            if total_qty > allowed_qty:
                frappe.throw(
                    _(
                        "Finished Good {0}: Total produced quantity {1} "
                        "cannot exceed allowed quantity {2}."
                    ).format(
                        fg_row.finished_item,
                        total_qty,
                        allowed_qty
                    )
                )

    # ---------------------------------------------------------
    # Maintain ERPNext's scalar compatibility For Quantity
    # ---------------------------------------------------------

    def validate_fg_completed_qty(self):
        if not (self.is_combined_production() and self.purpose == "Manufacture"):
            return super().validate_fg_completed_qty()

        finished_rows = [row for row in self.items if row.is_finished_item]
        if flt(self.fg_completed_qty) <= 0:
            frappe.throw(_("For Quantity must be greater than zero."))

        if len(finished_rows) == 1:
            # Native method sets net output and may infer loss from reduced output.
            self.validate_native_loss_scope()
            result = super().validate_fg_completed_qty()
            self.validate_native_loss_scope()
            return result

        # Do not use the single-FG parent validator for loss-free combined rows.
        self.validate_native_loss_scope()
        self.fg_completed_qty = self.get_primary_fg_entry_qty()
        if flt(self.fg_completed_qty) <= 0:
            frappe.throw(_("For Quantity must be greater than zero for this combined entry."))

    # ---------------------------------------------------------
    # Continuous-consumption costing for combined Work Orders
    # Uses the same single "Allow Continuous Material Consumption"
    # checkbox. It does not depend on the separate costing checkbox.
    # ---------------------------------------------------------

    def has_consumption_basis(self):
        if (
            self.is_combined_production()
            and self.purpose == "Manufacture"
            and self.is_continuous_material_consumption_enabled()
            and self.has_submitted_material_consumption_entry()
        ):
            # The actual cost basis exists in submitted consumption entries,
            # including when their total valuation is zero.
            return True

        # ERPNext 15.108.3 has no parent has_consumption_basis() method.
        # A source-warehouse row is the native consumption basis in that version.
        return any(row.s_warehouse for row in self.get("items"))

    def get_basic_rate_for_manufactured_item(
        self,
        finished_item_qty,
        outgoing_items_cost=0,
        has_consumption_basis=False,
    ):
        if not (
            self.is_combined_production()
            and self.purpose == "Manufacture"
            and self.is_continuous_material_consumption_enabled()
        ):
            # ERPNext 15.108.3 parent signature accepts only two arguments.
            return super().get_basic_rate_for_manufactured_item(
                finished_item_qty,
                outgoing_items_cost,
            )

        consumption_entries = self.get_submitted_material_consumption_entries()

        if not consumption_entries:
            frappe.throw(
                _(
                    "Allow Continuous Material Consumption is enabled. "
                    "Submit a Material Consumption for Manufacture entry "
                    "before creating the Manufacture entry."
                )
            )

        # This mode creates one combined Manufacture entry for the Work Order.
        existing_manufacture = frappe.db.exists(
            "Stock Entry",
            {
                "docstatus": 1,
                "work_order": self.work_order,
                "purpose": "Manufacture",
                "name": ("!=", self.name or ""),
            },
        )

        if existing_manufacture:
            frappe.throw(
                _(
                    "A submitted Manufacture entry ({0}) already exists for "
                    "this Work Order. Continuous-consumption mode allows one "
                    "combined Manufacture entry."
                ).format(existing_manufacture)
            )

        # Do not allow RM rows to be consumed again in the Manufacture entry.
        for row in self.items:
            if (
                row.s_warehouse
                and not row.is_finished_item
                and not row.is_scrap_item
            ):
                frappe.throw(
                    _(
                        "Row {0}: Allow Continuous Material Consumption is "
                        "enabled. Raw Materials must be consumed through "
                        "Material Consumption for Manufacture, not through "
                        "the Manufacture entry."
                    ).format(row.idx)
                )

        # Calculate value from submitted Material Consumption entries.
        # This uses the single continuous-consumption checkbox as requested.
        consumed_cost = frappe.db.sql(
            """
            SELECT COALESCE(
                SUM(sed.valuation_rate * sed.transfer_qty),
                0
            )
            FROM `tabStock Entry Detail` sed
            INNER JOIN `tabStock Entry` se
                ON se.name = sed.parent
            WHERE
                se.work_order = %s
                AND se.purpose = 'Material Consumption for Manufacture'
                AND se.docstatus = 1
            """,
            (self.work_order,),
        )[0][0]

        scrap_items_cost = sum(
            flt(row.basic_amount)
            for row in self.items
            if row.is_scrap_item
        )

        _manual_qty, manual_cost = self.get_manually_rated_finished_items()

        cost_left = flt(consumed_cost) - scrap_items_cost - flt(manual_cost)

        if self.flags.via_repost:
            cost_left = max(cost_left, 0)

        return (
            flt(cost_left / finished_item_qty)
            if finished_item_qty
            else 0.0
        )

    # ---------------------------------------------------------
    # Validate actual RM consumption against FG-wise mapping
    # ---------------------------------------------------------

    def validate_component_and_quantities(self):
        if (
            not self.is_combined_production()
            or self.purpose != "Manufacture"
        ):
            if self.is_combined_production():
                return

            return super().validate_component_and_quantities()

        if self.is_continuous_material_consumption_enabled():
            if not self.has_submitted_material_consumption_entry():
                frappe.throw(
                    _(
                        "Allow Continuous Material Consumption is enabled. "
                        "A submitted Material Consumption for Manufacture "
                        "entry is required before manufacturing."
                    )
                )

            # Raw Materials have already been consumed in separate entries.
            return

        if self.has_submitted_material_consumption_entry():
            frappe.throw(
                _(
                    "Submitted Material Consumption entries already exist "
                    "for this Work Order. Direct RM consumption in Manufacture "
                    "is blocked to prevent duplicate consumption."
                )
            )

        wo = self.get_combined_work_order()
        mapping = self.get_production_mapping()

        expected = defaultdict(float)
        actual = defaultdict(float)

        for row in self.items:

            if (
                not row.is_finished_item
                and not row.is_scrap_item
                and row.s_warehouse
            ):
                actual[row.item_code] += flt(row.transfer_qty)

        for row in self.items:

            if not row.is_finished_item:
                continue

            fg_row = self.get_fg_row_for_stock_item(row)

            fg_mapping = self.get_fg_mapping_for_child(
                fg_row,
                mapping
            )

            for rm in fg_mapping.get("raw_materials", []):

                if not cint(rm.get("include_item_in_manufacturing", 1)):
                    continue

                if cint(rm.get("sourced_by_supplier")):
                    continue

                item_code = rm.get("item_code")

                # Native loss reduces FG output, not the planned RM consumed.
                consumed_for_qty = flt(
                    self.fg_completed_qty if self.process_loss_qty else row.transfer_qty
                )
                required_stock_qty = (
                    flt(rm.get("consumption_per_fg"))
                    * consumed_for_qty
                    * (flt(rm.get("conversion_factor")) or 1)
                )

                expected[item_code] += required_stock_qty

        precision = frappe.get_precision(
            "Stock Entry Detail",
            "transfer_qty"
        )

        all_items = set(expected) | set(actual)

        for item_code in all_items:

            expected_qty = flt(expected.get(item_code), precision)
            actual_qty = flt(actual.get(item_code), precision)

            if expected_qty != actual_qty:
                frappe.throw(
                    _(
                        "Raw Material {0}: Expected consumption {1}, "
                        "but Stock Entry contains {2}."
                    ).format(
                        item_code,
                        expected_qty,
                        actual_qty
                    )
                )

    # ---------------------------------------------------------
    # Update FG-wise produced quantities after submit/cancel
    # ---------------------------------------------------------

    def update_work_order(self):
        if not self.is_combined_production():
            return super().update_work_order()

        # Keep standard ERPNext Work Order and Job Card updates.
        super().update_work_order()

        if self.purpose not in [
            "Manufacture",
            "Material Transfer for Manufacture",
        ]:
            return

        wo = frappe.get_doc("Work Order", self.work_order)

        link_available = self.has_fg_link_field()

        for fg_row in wo.get("custom_finished_goods"):

            if link_available:
                produced_qty = frappe.db.sql(
                    """
                    SELECT COALESCE(SUM(sed.transfer_qty), 0)
                    FROM `tabStock Entry Detail` sed
                    INNER JOIN `tabStock Entry` se
                        ON se.name = sed.parent
                    WHERE
                        se.work_order = %s
                        AND se.purpose = 'Manufacture'
                        AND se.docstatus = 1
                        AND sed.is_finished_item = 1
                        AND sed.custom_work_order_finished_good = %s
                    """,
                    (wo.name, fg_row.name)
                )[0][0]

            else:
                produced_qty = frappe.db.sql(
                    """
                    SELECT COALESCE(SUM(sed.transfer_qty), 0)
                    FROM `tabStock Entry Detail` sed
                    INNER JOIN `tabStock Entry` se
                        ON se.name = sed.parent
                    WHERE
                        se.work_order = %s
                        AND se.purpose = 'Manufacture'
                        AND se.docstatus = 1
                        AND sed.is_finished_item = 1
                        AND sed.item_code = %s
                    """,
                    (wo.name, fg_row.finished_item)
                )[0][0]

            fg_row.db_set(
                "produced_quantity",
                flt(produced_qty),
                update_modified=False
            )

            # Reuse ERPNext's standard Sales Order produced-qty updater.
            so_item = fg_row.get(FG_SO_ITEM_FIELD)

            if wo.sales_order and so_item:
                from erpnext.selling.doctype.sales_order.sales_order import (
                    update_produced_qty_in_so_item,
                )

                update_produced_qty_in_so_item(
                    wo.sales_order,
                    so_item
                )

        # Recalculate combined Work Order status using all FGs.
        wo.reload()

        if wo.status not in ["Stopped", "Closed"]:

            fg_rows = wo.get("custom_finished_goods")

            all_completed = bool(fg_rows) and all(
                flt(
                    flt(row.produced_quantity) + self.get_actual_fg_process_loss_qty(row),
                    row.precision("quantity")
                ) >= flt(row.quantity, row.precision("quantity"))
                for row in fg_rows
            )

            any_produced = any(
                flt(row.produced_quantity) > 0
                for row in fg_rows
            )

            if all_completed:
                new_status = "Completed"

            elif (
                any_produced
                or flt(wo.material_transferred_for_manufacturing) > 0
            ):
                new_status = "In Process"

            else:
                new_status = "Not Started"

            wo.db_set("status", new_status)