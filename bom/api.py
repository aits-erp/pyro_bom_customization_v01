

# import json

# import frappe
# from frappe import _
# from frappe.utils import cint, flt, getdate
# from frappe import _ as frappe_translate

# from erpnext.manufacturing.doctype.work_order.work_order import get_item_details
# def get_sales_order_item_reservation_maps(so_item_names):
#     """
#     Calculate quantities reserved by active Custom Production Work Orders.

#     Draft and submitted Work Orders reserve quantities.
#     Cancelled Work Orders do not reserve quantities.
#     """

#     so_item_names = tuple(dict.fromkeys(so_item_names or []))

#     reserved_map = {}
#     produced_map = {}

#     if not so_item_names:
#         return reserved_map, produced_map

#     child_link_exists = frappe.db.has_column(
#         "Work Order Finished Good",
#         "custom_sales_order_item_"
#     )

#     produced_column_exists = frappe.db.has_column(
#         "Work Order Finished Good",
#         "produced_quantity"
#     )

#     if child_link_exists:

#         produced_expression = (
#             "COALESCE(SUM(fg.produced_quantity), 0)"
#             if produced_column_exists
#             else "0"
#         )

#         rows = frappe.db.sql(
#             f"""
#             SELECT
#                 fg.custom_sales_order_item_ AS sales_order_item,
#                 COALESCE(SUM(fg.quantity), 0) AS reserved_qty,
#                 {produced_expression} AS produced_qty

#             FROM `tabWork Order Finished Good` fg

#             INNER JOIN `tabWork Order` wo
#                 ON wo.name = fg.parent

#             WHERE
#                 wo.docstatus < 2
#                 AND IFNULL(wo.custom_source_production_bom, '') != ''
#                 AND fg.parenttype = 'Work Order'
#                 AND fg.parentfield = 'custom_finished_goods'
#                 AND IFNULL(fg.custom_sales_order_item_, '') != ''
#                 AND fg.custom_sales_order_item_ IN %s

#             GROUP BY fg.custom_sales_order_item_
#             """,
#             (so_item_names,),
#             as_dict=True
#         )

#         for row in rows:
#             key = row.sales_order_item

#             reserved_map[key] = (
#                 reserved_map.get(key, 0)
#                 + flt(row.reserved_qty)
#             )

#             produced_map[key] = (
#                 produced_map.get(key, 0)
#                 + flt(row.produced_qty)
#             )

#     # Compatibility with older custom Work Orders that do not
#     # contain the Finished Goods child rows.
#     parent_fields = []

#     if frappe.db.has_column("Work Order", "custom_so_item"):
#         parent_fields.append("NULLIF(wo.custom_so_item, '')")

#     if frappe.db.has_column("Work Order", "sales_order_item"):
#         parent_fields.append("NULLIF(wo.sales_order_item, '')")

#     if parent_fields:

#         parent_reference = "COALESCE({})".format(
#             ", ".join(parent_fields)
#         )

#         fallback_rows = frappe.db.sql(
#             f"""
#             SELECT
#                 {parent_reference} AS sales_order_item,
#                 COALESCE(SUM(wo.qty), 0) AS reserved_qty,
#                 COALESCE(SUM(wo.produced_qty), 0) AS produced_qty

#             FROM `tabWork Order` wo

#             WHERE
#                 wo.docstatus < 2
#                 AND IFNULL(wo.custom_source_production_bom, '') != ''
#                 AND {parent_reference} IN %s

#                 AND NOT EXISTS (
#                     SELECT 1
#                     FROM `tabWork Order Finished Good` fg
#                     WHERE
#                         fg.parent = wo.name
#                         AND fg.parenttype = 'Work Order'
#                         AND fg.parentfield = 'custom_finished_goods'
#                 )

#             GROUP BY {parent_reference}
#             """,
#             (so_item_names,),
#             as_dict=True
#         )

#         for row in fallback_rows:
#             key = row.sales_order_item

#             reserved_map[key] = (
#                 reserved_map.get(key, 0)
#                 + flt(row.reserved_qty)
#             )

#             produced_map[key] = (
#                 produced_map.get(key, 0)
#                 + flt(row.produced_qty)
#             )

#     return reserved_map, produced_map


# def build_sales_order_fg_balance(so):
#     """
#     Build the balance for every Sales Order Item.
#     Work Order quantities and SO stock quantities are compared
#     in Stock UOM.
#     """

#     so_item_names = [row.name for row in so.items]

#     reserved_map, produced_map = (
#         get_sales_order_item_reservation_maps(so_item_names)
#     )

#     result = []

#     for row in so.items:

#         ordered_stock_qty = (
#             flt(row.stock_qty)
#             or flt(row.qty)
#         )

#         reserved_qty = flt(
#             reserved_map.get(row.name, 0)
#         )

#         produced_qty = flt(
#             produced_map.get(row.name, 0)
#         )

#         balance_qty = max(
#             0,
#             ordered_stock_qty - reserved_qty
#         )

#         result.append({
#             "sales_order_item": row.name,
#             "item_code": row.item_code,
#             "item_name": row.item_name,
#             "model_number": row.get("custom_model_no"),
#             "uom": row.uom,
#             "stock_uom": row.stock_uom,
#             "ordered_qty": flt(row.qty),
#             "ordered_stock_qty": ordered_stock_qty,
#             "reserved_qty": reserved_qty,
#             "produced_qty": produced_qty,
#             "balance_qty": balance_qty,
#             "target_warehouse": row.warehouse,
#         })

#     return result


# def save_custom_bom_fg_balance(bom_name, so):   
#     """
#     Save the current FG balance snapshot in the Custom Production BOM.
#     """

#     bom_meta = frappe.get_meta("BOM")

#     if not bom_meta.has_field("custom_fg_balance_json"):
#         return

#     balance_rows = build_sales_order_fg_balance(so)

#     frappe.db.set_value(
#         "BOM",
#         bom_name,
#         "custom_fg_balance_json",
#         json.dumps(balance_rows),
#         update_modified=False
#     )


# def get_custom_bom_rm_planned_allocation_map(bom_name, exclude_work_order=None):
#     """Return planned RM quantities reserved by active Work Orders.

#     The allocation is keyed by the exact BOM Item child-row name stored in
#     each Work Order's custom_fg_raw_material_mapping. required_qty is in the
#     BOM Item UOM and is therefore compared with BOM Item.qty.
#     """

#     allocation_map = {}
#     latest_work_order_map = {}

#     if not frappe.db.has_column("Work Order", "custom_fg_raw_material_mapping"):
#         return allocation_map, latest_work_order_map

#     filters = {
#         "custom_source_production_bom": bom_name,
#         "docstatus": ["<", 2],
#     }
#     if exclude_work_order:
#         filters["name"] = ["!=", exclude_work_order]

#     work_orders = frappe.get_all(
#         "Work Order",
#         filters=filters,
#         fields=["name", "owner", "creation", "custom_fg_raw_material_mapping"],
#         order_by="creation asc, name asc",
#     )

#     for work_order in work_orders:
#         raw_mapping = work_order.get("custom_fg_raw_material_mapping")
#         if not raw_mapping:
#             continue

#         try:
#             mapping = (
#                 json.loads(raw_mapping)
#                 if isinstance(raw_mapping, str)
#                 else raw_mapping
#             )
#         except (TypeError, ValueError):
#             frappe.throw(
#                 _(
#                     "Could not read Raw Material allocation data from Work Order {0}. "
#                     "Please correct that Work Order before creating another one."
#                 ).format(work_order.name)
#             )

#         if not isinstance(mapping, dict):
#             frappe.throw(
#                 _("Raw Material allocation data is invalid in Work Order {0}.")
#                 .format(work_order.name)
#             )

#         # The per-FG mapping preserves the exact source BOM Item row. The
#         # combined raw_material_totals section does not, so do not aggregate it.
#         for fg in mapping.get("finished_goods", []) or []:
#             fg_qty = flt(fg.get("quantity") or fg.get("qty"))

#             for rm in fg.get("raw_materials", []) or []:
#                 bom_item_name = rm.get("source_bom_item") or rm.get("bom_item")
#                 if not bom_item_name:
#                     continue

#                 allocated_qty = flt(rm.get("required_qty"))
#                 if not allocated_qty:
#                     allocated_qty = flt(rm.get("consumption_per_fg")) * fg_qty

#                 if allocated_qty <= 0:
#                     continue

#                 allocation_map[bom_item_name] = (
#                     allocation_map.get(bom_item_name, 0) + allocated_qty
#                 )

#                 # Work Orders are read oldest first. The latest contributing
#                 # Work Order supplies the Issued Date and Issued By values.
#                 latest_work_order_map[bom_item_name] = {
#                     "work_order": work_order.name,
#                     "issued_date": getdate(work_order.creation),
#                     "issued_by": work_order.owner,
#                 }

#     return allocation_map, latest_work_order_map


# def update_custom_bom_item_planned_allocation(bom_name, exclude_work_order=None):
#     """Recalculate the four BOM Item fields from active Work Order plans.

#     Issued Qty means planned RM allocation at Work Order creation, as
#     requested. Draft and submitted Work Orders count; cancelled/deleted
#     Work Orders are excluded.
#     """

#     bom = frappe.get_doc("BOM", bom_name)
#     if not cint(bom.get("custom_custom_production_bom")):
#         return {}, {}

#     allocation_map, latest_work_order_map = (
#         get_custom_bom_rm_planned_allocation_map(
#             bom.name,
#             exclude_work_order=exclude_work_order,
#         )
#     )

#     item_meta = frappe.get_meta("BOM Item")
#     fieldnames = [
#         "custom_issued_qty",
#         "custom_balance_qty",
#         "custom_issued_date",
#         "custom_issued_by",
#     ]
#     available_fields = {
#         fieldname for fieldname in fieldnames if item_meta.has_field(fieldname)
#     }

#     # This allows the app to remain usable while fixtures are being deployed.
#     # Once the four fields exist, all four are recalculated on every call.
#     if not available_fields:
#         return allocation_map, latest_work_order_map

#     for row in bom.items:
#         issued_qty = flt(allocation_map.get(row.name, 0))
#         balance_qty = max(0, flt(row.qty) - issued_qty)
#         latest = latest_work_order_map.get(row.name) or {}

#         values = {}
#         if "custom_issued_qty" in available_fields:
#             values["custom_issued_qty"] = issued_qty
#         if "custom_balance_qty" in available_fields:
#             values["custom_balance_qty"] = balance_qty
#         if "custom_issued_date" in available_fields:
#             values["custom_issued_date"] = latest.get("issued_date")
#         if "custom_issued_by" in available_fields:
#             values["custom_issued_by"] = latest.get("issued_by")

#         if values:
#             frappe.db.set_value(
#                 "BOM Item",
#                 row.name,
#                 values,
#                 update_modified=False,
#             )

#     return allocation_map, latest_work_order_map


# def refresh_bom_item_planned_allocation(doc, method=None):
#     """Refresh planned BOM Item allocation after Work Order lifecycle events."""

#     source_bom = doc.get("custom_source_production_bom")
#     if not source_bom:
#         return

#     # During cancellation or deletion, exclude the current row explicitly:
#     # the database may still return the document while its hook is running.
#     exclude_work_order = (
#         doc.name if method in ("on_cancel", "on_trash") else None
#     )
#     update_custom_bom_item_planned_allocation(
#         source_bom,
#         exclude_work_order=exclude_work_order,
#     )


# @frappe.whitelist()
# def search_available_custom_production_sales_orders(
#     doctype, txt, searchfield, start, page_len, filters=None
# ):
#     """
#     Show only submitted Sales Orders that do not have
#     another active Custom Production BOM.
#     """

#     if isinstance(filters, str):
#         filters = frappe.parse_json(filters)

#     filters = filters or {}
#     current_bom = filters.get("current_bom") or ""

#     search_txt = f"%{txt}%"

#     return frappe.db.sql(
#         """
#         SELECT so.name, so.customer_name
#         FROM `tabSales Order` so
#         WHERE
#             so.docstatus = 1
#             AND so.status NOT IN ('Closed', 'Cancelled')
#             AND (
#                 so.name LIKE %s
#                 OR so.customer_name LIKE %s
#             )
#             AND NOT EXISTS (
#                 SELECT 1
#                 FROM `tabBOM` b
#                 WHERE
#                     b.custom_custom_production_bom = 1
#                     AND b.custom_sales_order = so.name
#                     AND b.docstatus < 2
#                     AND b.name != %s
#             )
#         ORDER BY so.modified DESC
#         LIMIT %s, %s
#         """,
#         (
#             search_txt,
#             search_txt,
#             current_bom,
#             int(start),
#             int(page_len)
#         ),
#         as_list=True
#     )


# def validate_custom_production_bom_sales_order(doc, method=None):

#     if not cint(doc.get("custom_custom_production_bom")):
#         return

#     so_name = doc.get("custom_sales_order")

#     if not so_name:
#         return

#     frappe.db.sql(
#         """
#         SELECT name
#         FROM `tabSales Order`
#         WHERE name = %s
#         FOR UPDATE
#         """,
#         (so_name,)
#     )

#     existing = frappe.db.sql(
#         """
#         SELECT name
#         FROM `tabBOM`
#         WHERE
#             custom_custom_production_bom = 1
#             AND custom_sales_order = %s
#             AND docstatus < 2
#             AND name != %s
#         LIMIT 1
#         """,
#         (so_name, doc.name or ""),
#         as_list=True
#     )

#     if existing:
#         frappe.throw(
#             _(
#                 "Sales Order {0} is already linked to active "
#                 "Custom Production BOM {1}. Cancel the existing BOM first."
#             ).format(
#                 so_name,
#                 frappe.utils.get_link_to_form("BOM", existing[0][0])
#             )
#         )

# def refresh_source_bom_balance_from_work_order(doc, method=None):
#     """Refresh the source Custom Production BOM balance after WO insert/cancel."""

#     source_bom = doc.get("custom_source_production_bom")
#     if not source_bom:
#         return

#     bom = frappe.get_doc("BOM", source_bom)
#     if not cint(bom.get("custom_custom_production_bom")) or not bom.custom_sales_order:
#         return

#     so = frappe.get_doc("Sales Order", bom.custom_sales_order)
#     save_custom_bom_fg_balance(bom.name, so)


# def refresh_source_bom_balance_from_stock_entry(doc, method=None):
#     """Refresh the source BOM snapshot after Manufacture entry submit/cancel."""

#     if doc.get("purpose") != "Manufacture" or not doc.get("work_order"):
#         return

#     source_bom = frappe.db.get_value(
#         "Work Order", doc.work_order, "custom_source_production_bom"
#     )
#     if not source_bom:
#         return

#     bom = frappe.get_doc("BOM", source_bom)
#     if not cint(bom.get("custom_custom_production_bom")) or not bom.custom_sales_order:
#         return

#     so = frappe.get_doc("Sales Order", bom.custom_sales_order)
#     save_custom_bom_fg_balance(bom.name, so)


# @frappe.whitelist()
# def get_production_order_data(bom_no):
#     """Fetch Sales Order Finished Goods and Custom Production BOM materials."""

#     bom = frappe.get_doc("BOM", bom_no)
#     bom.check_permission("read")

#     if not cint(bom.get("custom_custom_production_bom")):
#         frappe.throw(_("This is not a Custom Production BOM."))

#     if bom.docstatus != 1:
#         frappe.throw(_("Please submit the Custom Production BOM first."))

#     if not bom.custom_sales_order:
#         frappe.throw(_("Please select a Sales Order in the BOM."))

#     so = frappe.get_doc("Sales Order", bom.custom_sales_order)
#     so.check_permission("read")

#     if so.docstatus != 1:
#         frappe.throw(_("The linked Sales Order must be submitted."))

#     if so.company != bom.company:
#         frappe.throw(_("The Sales Order and BOM must belong to the same Company."))

#     # Use the Work Order child-table allocations as the source of truth.
#     balance_rows = build_sales_order_fg_balance(so)
#     save_custom_bom_fg_balance(bom.name, so)
#     balance_by_so_item = {row["sales_order_item"]: row for row in balance_rows}

#     fg_items = []

#     for row in so.items:
#         balance = balance_by_so_item[row.name]
#         fg_items.append({
#             "sales_order_item": row.name,
#             "item_code": row.item_code,
#             "item_name": row.item_name,
#             "custom_model_no": row.get("custom_model_no"),
#             "uom": row.uom,
#             "stock_uom": row.stock_uom,
#             "ordered_qty": balance["ordered_qty"],
#             "ordered_stock_qty": balance["ordered_stock_qty"],
#             "reserved_qty": balance["reserved_qty"],
#             "produced_qty": balance["produced_qty"],
#             "balance_qty": balance["balance_qty"],
#             "work_order_qty": balance["reserved_qty"],
#             "target_warehouse": row.warehouse,
#         })

#     # Recalculate BOM Item planned allocation from existing active Work Orders.
#     # master_qty is the remaining amount available to the next Work Order.
#     rm_allocation_map, _ = update_custom_bom_item_planned_allocation(bom.name)

#     raw_materials = []

#     for row in bom.items:
#         issued_qty = flt(rm_allocation_map.get(row.name, 0))
#         original_master_qty = flt(row.qty)
#         available_master_qty = max(0, original_master_qty - issued_qty)

#         raw_materials.append({
#             "bom_item": row.name,
#             "item_code": row.item_code,
#             "item_name": row.item_name,
#             "description": row.description,
#             "uom": row.uom,
#             "stock_uom": row.stock_uom,
#             "conversion_factor": flt(row.conversion_factor) or 1,
#             "master_qty": available_master_qty,
#             "original_master_qty": original_master_qty,
#             "issued_qty": issued_qty,
#             "balance_qty": available_master_qty,
#             "stock_qty": flt(row.stock_qty),
#             "source_warehouse": row.source_warehouse,
#             "operation": row.operation,
#             "rate": flt(row.rate),
#             "allow_alternative_item": cint(row.allow_alternative_item),
#             "do_not_explode": cint(row.do_not_explode),
#             "include_item_in_manufacturing": cint(
#                 row.include_item_in_manufacturing
#             ),
#             "sourced_by_supplier": cint(row.sourced_by_supplier),
#         })

#     return {
#         "bom_no": bom.name,
#         "sales_order": so.name,
#         "customer": so.customer,
#         "company": so.company,
#         "project": bom.project or so.project,
#         "fg_items": fg_items,
#         "raw_materials": raw_materials,
#     }


# @frappe.whitelist()
# def create_production_work_orders(bom_no, production_data):
#     """
#     Create ONE draft standard Work Order for multiple Finished Goods.

#     No separate standard BOMs are generated.

#     Each FG retains its own RM consumption mapping in the Work Order JSON field.
#     The standard required_items table stores combined RM quantities.
#     """

#     if isinstance(production_data, str):
#         production_data = json.loads(production_data)

#     if not isinstance(production_data, list) or not production_data:
#         frappe.throw(_("Please select at least one Finished Good."))

#     master_bom = frappe.get_doc("BOM", bom_no)
#     master_bom.check_permission("read")

#     if not cint(master_bom.get("custom_custom_production_bom")):
#         frappe.throw(_("This is not a Custom Production BOM."))

#     if master_bom.docstatus != 1:
#         frappe.throw(_("The Custom Production BOM must be submitted."))

#     if not master_bom.custom_sales_order:
#         frappe.throw(_("Please select a Sales Order in the Custom Production BOM."))

#     # Serialize allocation attempts for this Sales Order. The lock is held
#     # until the transaction commits, preventing two requests from reserving
#     # the same Sales Order quantities at the same time.
#     frappe.db.sql(
#         "SELECT name FROM `tabSales Order` WHERE name = %s FOR UPDATE",
#         (master_bom.custom_sales_order,)
#     )

#     so = frappe.get_doc("Sales Order", master_bom.custom_sales_order)
#     so.check_permission("read")

#     if so.docstatus != 1:
#         frappe.throw(_("The linked Sales Order must be submitted."))

#     if so.company != master_bom.company:
#         frappe.throw(_("The Sales Order and BOM must belong to the same Company."))

#     # Ensure the required custom fields exist.
#     wo_meta = frappe.get_meta("Work Order")
#     fg_meta = frappe.get_meta("Work Order Finished Good")

#     for fieldname in [
#         "custom_finished_goods",
#         "custom_fg_raw_material_mapping",
#         "custom_source_production_bom",
#     ]:
#         if not wo_meta.has_field(fieldname):
#             frappe.throw(
#                 _("Missing Work Order field: {0}").format(fieldname)
#             )

#     if not fg_meta.has_field("custom_sales_order_item_"):
#         frappe.throw(
#             _("Missing Sales Order Item field in Work Order Finished Good.")
#         )

#     so_items = {row.name: row for row in so.items}
#     master_rm = {row.name: row for row in master_bom.items}

#     reserved_map, produced_map = get_sales_order_item_reservation_maps(
#         list(so_items.keys())
#     )

#     # Existing Work Orders already reserve part of each BOM Item quantity.
#     # Recheck this on the server; do not trust the browser's displayed balance.
#     # existing_rm_allocation_map, _ = get_custom_bom_rm_planned_allocation_map(
#     #     master_bom.name
#     # )

#     existing_rm_allocation_map, existing_latest_work_order_map = (
#     get_custom_bom_rm_planned_allocation_map(
#         master_bom.name
#     )
# )
#     new_request_rm_allocation_map = {}

#     selected_so_rows = set()
#     finished_goods = []
#     finished_good_mappings = []

#     # Combined RM totals, grouped by item, warehouse and operation.
#     rm_totals = {}

#     for fg_data in production_data:

#         so_item_name = fg_data.get("sales_order_item")
#         production_qty = flt(fg_data.get("qty"))

#         if so_item_name not in so_items:
#             frappe.throw(_("Invalid Sales Order Item selected."))

#         if so_item_name in selected_so_rows:
#             frappe.throw(
#                 _("The same Sales Order Item cannot be selected twice.")
#             )

#         selected_so_rows.add(so_item_name)

#         so_row = so_items[so_item_name]

#         if production_qty <= 0:
#             frappe.throw(
#                 _("Production quantity must be greater than zero for {0}.")
#                 .format(so_row.item_code)
#             )

#         # Dialog quantities are in Stock UOM, matching Work Order FG rows.
#         ordered_stock_qty = flt(so_row.stock_qty) or flt(so_row.qty)
#         already_reserved_qty = flt(reserved_map.get(so_item_name, 0))
#         remaining_qty = max(0, ordered_stock_qty - already_reserved_qty)

#         if production_qty > remaining_qty:
#             frappe.throw(
#                 _("Production quantity for {0} cannot exceed remaining quantity {1}.")
#                 .format(so_row.item_code, remaining_qty)
#             )

#         item_code = so_row.item_code
#         target_warehouse = so_row.warehouse

#         if not target_warehouse:
#             frappe.throw(
#                 _("Target Warehouse is missing for {0}.").format(item_code)
#             )

#         warehouse_company = frappe.db.get_value(
#             "Warehouse", target_warehouse, "company"
#         )

#         if warehouse_company and warehouse_company != so.company:
#             frappe.throw(
#                 _("Target Warehouse {0} belongs to another Company.")
#                 .format(target_warehouse)
#             )

#         item_stock_uom = frappe.db.get_value(
#             "Item", item_code, "stock_uom"
#         )

#         if not item_stock_uom:
#             frappe.throw(
#                 _("Stock UOM is missing for Item {0}.").format(item_code)
#             )

#         selected_rm = fg_data.get("raw_materials") or []

#         if not selected_rm:
#             frappe.throw(
#                 _("Please select Raw Materials for {0}.").format(item_code)
#             )

#         used_rm_rows = set()
#         fg_rm_mapping = []

#         for rm_data in selected_rm:

#             source_rm_name = rm_data.get("bom_item")
#             consumption_per_fg = flt(rm_data.get("qty"))

#             if source_rm_name not in master_rm:
#                 frappe.throw(_("Invalid Raw Material selected."))

#             if source_rm_name in used_rm_rows:
#                 frappe.throw(
#                     _("A Raw Material row cannot be entered twice for {0}.")
#                     .format(item_code)
#                 )

#             used_rm_rows.add(source_rm_name)

#             if consumption_per_fg < 0:
#                 frappe.throw(_("RM consumption cannot be negative."))

#             if consumption_per_fg == 0:
#                 continue

#             source_rm = master_rm[source_rm_name]

#             conversion_factor = flt(source_rm.conversion_factor) or 1

#             # User-entered consumption is per one FG.
#             required_qty = consumption_per_fg * production_qty

#             # Validate against the BOM Item's remaining quantity, including
#             # prior active Work Orders and earlier FGs in this same request.
#             already_allocated_qty = flt(
#                 existing_rm_allocation_map.get(source_rm.name, 0)
#             )
#             allocated_in_this_request = flt(
#                 new_request_rm_allocation_map.get(source_rm.name, 0)
#             )
#             available_bom_qty = max(
#                 0,
#                 flt(source_rm.qty)
#                 - already_allocated_qty
#                 - allocated_in_this_request,
#             )

#             if required_qty > available_bom_qty + 0.000001:
#                 frappe.throw(
#                     _(
#                         "Raw Material {0}: requested allocation {1} {2} exceeds "
#                         "the remaining BOM quantity {3} {2}."
#                     ).format(
#                         source_rm.item_code,
#                         required_qty,
#                         source_rm.uom or "",
#                         available_bom_qty,
#                     )
#                 )

#             new_request_rm_allocation_map[source_rm.name] = (
#                 allocated_in_this_request + required_qty
#             )

#             # Combined Work Order quantities are maintained in Stock UOM.
#             required_stock_qty = required_qty * conversion_factor

#             stock_uom = (
#                 source_rm.stock_uom
#                 or frappe.db.get_value("Item", source_rm.item_code, "stock_uom")
#             )

#             rm_record = {
#                 "source_bom_item": source_rm.name,
#                 "item_code": source_rm.item_code,
#                 "item_name": source_rm.item_name,
#                 "description": source_rm.description,
#                 "consumption_per_fg": consumption_per_fg,
#                 "uom": source_rm.uom,
#                 "stock_uom": stock_uom,
#                 "conversion_factor": conversion_factor,
#                 "required_qty": required_qty,
#                 "required_stock_qty": required_stock_qty,
#                 "source_warehouse": source_rm.source_warehouse,
#                 "operation": source_rm.operation,
#                 "rate": flt(source_rm.rate),
#                 "allow_alternative_item": cint(
#                     source_rm.allow_alternative_item
#                 ),
#                 "do_not_explode": cint(source_rm.do_not_explode),
#                 "include_item_in_manufacturing": cint(
#                     source_rm.include_item_in_manufacturing
#                 ),
#                 "sourced_by_supplier": cint(
#                     source_rm.sourced_by_supplier
#                 ),
#             }

#             fg_rm_mapping.append(rm_record)

#             # Same RM, source warehouse and operation are combined.
#             key = (
#                 source_rm.item_code,
#                 source_rm.source_warehouse or "",
#                 source_rm.operation or "",
#                 stock_uom or "",
#                 cint(source_rm.sourced_by_supplier),
#             )

#             if key not in rm_totals:
#                 rm_totals[key] = {
#                     "item_code": source_rm.item_code,
#                     "item_name": source_rm.item_name,
#                     "description": source_rm.description,
#                     "stock_uom": stock_uom,
#                     "source_warehouse": source_rm.source_warehouse,
#                     "operation": source_rm.operation,
#                     "required_qty": 0,
#                     "amount": 0,
#                     "rate": 0,
#                     "allow_alternative_item": cint(
#                         source_rm.allow_alternative_item
#                     ),
#                     "include_item_in_manufacturing": cint(
#                         source_rm.include_item_in_manufacturing
#                     ),
#                     "sourced_by_supplier": cint(
#                         source_rm.sourced_by_supplier
#                     ),
#                 }

#             rm_totals[key]["required_qty"] += required_stock_qty
#             rm_totals[key]["amount"] += (
#                 flt(source_rm.rate) * required_stock_qty
#             )

#         if not fg_rm_mapping:
#             frappe.throw(
#                 _("At least one positive Raw Material consumption is required for {0}.")
#                 .format(item_code)
#             )

#         fg_record = {
#             "sales_order_item": so_item_name,
#             "finished_item": item_code,
#             "item_name": so_row.item_name,
#             "model_number": so_row.get("custom_model_no"),
#             "quantity": production_qty,
#             "stock_uom": item_stock_uom,
#             "target_warehouse": target_warehouse,
#             "raw_materials": fg_rm_mapping,
#         }

#         finished_goods.append(fg_record)

#         finished_good_mappings.append({
#             "sales_order_item": so_item_name,
#             "item_code": item_code,
#             "quantity": production_qty,
#             "stock_uom": item_stock_uom,
#             "target_warehouse": target_warehouse,
#             "raw_materials": fg_rm_mapping,
#         })

#     combined_rm = list(rm_totals.values())

#     for rm in combined_rm:
#         if rm["required_qty"]:
#             rm["rate"] = rm["amount"] / rm["required_qty"]

#     if not combined_rm:
#         frappe.throw(_("No Raw Material quantities were calculated."))

#     # Use the Custom Production BOM directly.
#     # Do not require separate Default BOMs for individual Finished Goods.
#     primary_fg = finished_goods[0]

#     # ERPNext Work Order has one compatibility Production Item and one Qty.
#     # The custom_finished_goods child table remains the source of truth.
#     # When all selected FGs use the same Stock UOM, the Work Order Qty is
#     # their combined quantity so standard Operations and Job Cards are planned
#     # for the total production run.
#     stock_uoms = {fg["stock_uom"] for fg in finished_goods}

#     if len(stock_uoms) == 1:
#         work_order_qty = sum(
#             flt(fg["quantity"])
#             for fg in finished_goods
#         )
#     else:
#         # A single ERPNext Work Order/Job Card quantity cannot add unlike UOMs.
#         # Keep the first FG as the standard compatibility quantity. If this BOM
#         # has operations, reject a mixed-UOM group rather than create incorrect
#         # Job Card quantities.
#         if master_bom.get("operations"):
#             frappe.throw(
#                 _(
#                     "This Custom Production BOM has Operations, but the selected "
#                     "Finished Goods use different Stock UOMs. ERPNext v15 uses "
#                     "one quantity and UOM for standard Job Cards. Select Finished "
#                     "Goods with the same Stock UOM for this Work Order."
#                 )
#             )
#         work_order_qty = flt(primary_fg["quantity"])

#     item_details = get_item_details(
#         primary_fg["finished_item"],
#         skip_bom_info=True,
#     )

#     if not item_details:
#         frappe.throw(
#             _("Item {0} is disabled, expired or unavailable.")
#             .format(primary_fg["finished_item"])
#         )

#     wo_doc = frappe.new_doc("Work Order")
#     wo_doc.update(item_details)

#     # Compatibility fields required by standard ERPNext v15.
#     wo_doc.production_item = primary_fg["finished_item"]
#     wo_doc.stock_uom = primary_fg["stock_uom"]
#     wo_doc.qty = work_order_qty
#     wo_doc.company = so.company
#     wo_doc.project = master_bom.project or so.project
#     wo_doc.fg_warehouse = primary_fg["target_warehouse"]
#     wo_doc.bom_no = master_bom.name
#     wo_doc.use_multi_level_bom = 0

#     wo_doc.sales_order = so.name
#     wo_doc.sales_order_item = primary_fg["sales_order_item"]

#     if wo_meta.has_field("custom_so_item"):
#         wo_doc.custom_so_item = primary_fg["sales_order_item"]

#     wo_doc.custom_source_production_bom = master_bom.name
#     wo_doc.transfer_material_against = master_bom.transfer_material_against
#     wo_doc.allow_alternative_item = cint(
#         master_bom.allow_alternative_item
#     )

#     # Store each Finished Good and its exact Sales Order row.
#     wo_doc.set("custom_finished_goods", [])

#     for fg in finished_goods:
#         wo_doc.append("custom_finished_goods", {
#             "finished_item": fg["finished_item"],
#             "model_number": fg["model_number"],
#             "quantity": fg["quantity"],
#             "produced_quantity": 0,
#             "target_warehouse": fg["target_warehouse"],
#             "custom_sales_order_item_": fg["sales_order_item"],
#         })

#     # Preserve per-FG RM consumption and combined RM totals.
#     mapping = {
#         "version": 1,
#         "source_production_bom": master_bom.name,
#         "sales_order": so.name,
#         "finished_goods": finished_good_mappings,
#         "raw_material_totals": combined_rm,
#     }

#     wo_doc.custom_fg_raw_material_mapping = json.dumps(mapping)

#     # Reuse standard ERPNext BOM Operation -> Work Order Operation mapping.
#     # Operations/Job Cards will use the combined Work Order Qty above.
#     wo_doc.set_work_order_operations()

#     # Populate standard Work Order Item rows from the combined RM quantities.
#     wo_doc.set_required_items()

#     # Save as one draft Work Order. No new BOM is created.
#     wo_doc.insert()

#     # Refresh the persisted Sales Order FG balance after reserving quantities.
#     save_custom_bom_fg_balance(master_bom.name, so)

#     return {
#         # "message": _("One combined draft Work Order was created successfully."),
#         "message": "One combined draft Work Order was created successfully.",
#         "work_order": wo_doc.name,
#         "work_order_qty": wo_doc.qty,
#         "work_order_stock_uom": wo_doc.stock_uom,
#         "finished_goods_count": len(finished_goods),
#         "finished_goods": [
#             {
#                 "item_code": fg["finished_item"],
#                 "item_name": fg["item_name"],
#                 "qty": fg["quantity"],
#                 "stock_uom": fg["stock_uom"],
#                 "sales_order_item": fg["sales_order_item"],
#             }
#             for fg in finished_goods
#         ],
#         "raw_material_count": len(combined_rm),
#     }


# def _get_actual_fg_produced_qty(work_order, fg_row):
#     """Calculate actual output from submitted Manufacture Stock Entries."""

#     if frappe.db.has_column(
#         "Stock Entry Detail",
#         "custom_work_order_finished_good"
#     ):
#         return flt(frappe.db.sql(
#             """
#             SELECT COALESCE(SUM(sed.transfer_qty), 0)
#             FROM `tabStock Entry Detail` sed
#             INNER JOIN `tabStock Entry` se
#                 ON se.name = sed.parent
#             WHERE
#                 se.work_order = %s
#                 AND se.purpose = 'Manufacture'
#                 AND se.docstatus = 1
#                 AND sed.is_finished_item = 1
#                 AND sed.custom_work_order_finished_good = %s
#             """,
#             (work_order, fg_row.name)
#         )[0][0])

#     # Fallback only where each FG Item Code is unique.
#     same_item_count = frappe.db.count(
#         "Work Order Finished Good",
#         {
#             "parent": work_order,
#             "finished_item": fg_row.finished_item
#         }
#     )

#     if same_item_count > 1:
#         frappe.throw(
#             _("Cannot distinguish duplicate Finished Good Item Codes without the Stock Entry Detail link field.")
#         )

#     return flt(frappe.db.sql(
#         """
#         SELECT COALESCE(SUM(sed.transfer_qty), 0)
#         FROM `tabStock Entry Detail` sed
#         INNER JOIN `tabStock Entry` se
#             ON se.name = sed.parent
#         WHERE
#             se.work_order = %s
#             AND se.purpose = 'Manufacture'
#             AND se.docstatus = 1
#             AND sed.is_finished_item = 1
#             AND sed.item_code = %s
#         """,
#         (work_order, fg_row.finished_item)
#     )[0][0])


# @frappe.whitelist()
# def get_combined_finished_goods_progress(work_order):
#     """Return actual and pending quantities for every Work Order FG."""

#     wo = frappe.get_doc("Work Order", work_order)
#     wo.check_permission("read")

#     if wo.docstatus != 1:
#         frappe.throw(_("Please submit the Work Order first."))

#     if not wo.custom_source_production_bom:
#         frappe.throw(_("This is not a combined production Work Order."))

#     result = []

#     for fg in wo.get("custom_finished_goods"):

#         actual_produced = _get_actual_fg_produced_qty(
#             wo.name,
#             fg
#         )

#         pending = max(
#             0,
#             flt(fg.quantity) - actual_produced
#         )

#         if pending <= 0:
#             continue

#         item = frappe.get_cached_doc("Item", fg.finished_item)

#         result.append({
#             "finished_good": fg.name,
#             "item_code": fg.finished_item,
#             "item_name": item.item_name,
#             "model_number": fg.model_number,
#             "planned_qty": flt(fg.quantity),
#             "produced_qty": actual_produced,
#             "pending_qty": pending,
#             "stock_uom": item.stock_uom,
#             "target_warehouse": fg.target_warehouse,
#             "is_primary": int(
#                 fg.finished_item == wo.production_item
#             ),
#         })

#     return {
#         "work_order": wo.name,
#         "finished_goods": result
#     }


# @frappe.whitelist()
# def make_combined_manufacture_stock_entry(work_order, production_data):
#     """Build one draft Manufacture Stock Entry for selected Finished Goods."""

#     if isinstance(production_data, str):
#         production_data = json.loads(production_data)

#     if not isinstance(production_data, list) or not production_data:
#         frappe.throw(_("Please select Finished Goods to manufacture."))

#     wo = frappe.get_doc("Work Order", work_order)
#     wo.check_permission("write")

#     if wo.docstatus != 1:
#         frappe.throw(_("The Work Order must be submitted."))

#     if not wo.custom_source_production_bom:
#         frappe.throw(_("This is not a combined production Work Order."))

#     if wo.status in ["Stopped", "Closed", "Completed"]:
#         frappe.throw(
#             _("Work Order status {0} does not allow manufacturing.")
#             .format(wo.status)
#         )

#     fg_rows = {
#         row.name: row
#         for row in wo.get("custom_finished_goods")
#     }

#     selected_quantities = {}
#     selected_fg_uoms = set()
#     selected_compatibility_qty = 0.0

#     for entry in production_data:

#         fg_name = entry.get("finished_good")
#         qty = flt(entry.get("qty"))

#         if fg_name not in fg_rows:
#             frappe.throw(_("Invalid Work Order Finished Good selected."))

#         if fg_name in selected_quantities:
#             frappe.throw(_("A Finished Good row cannot be selected twice."))

#         if qty <= 0:
#             frappe.throw(_("Manufacturing quantity must be greater than zero."))

#         fg = fg_rows[fg_name]

#         actual_produced = _get_actual_fg_produced_qty(
#             wo.name,
#             fg
#         )

#         pending = max(
#             0,
#             flt(fg.quantity) - actual_produced
#         )

#         if qty > pending:
#             frappe.throw(
#                 _("Quantity {0} exceeds pending quantity {1} for {2}.")
#                 .format(qty, pending, fg.finished_item)
#             )

#         if not fg.target_warehouse:
#             frappe.throw(
#                 _("Target Warehouse is missing for {0}.")
#                 .format(fg.finished_item)
#             )

#         selected_quantities[fg_name] = qty
#         fg_stock_uom = frappe.db.get_value("Item", fg.finished_item, "stock_uom")
#         selected_fg_uoms.add(fg_stock_uom)

#     # Work Order/Stock Entry has one standard scalar For Quantity.
#     # Never add quantities from different Stock UOMs.
#     if len(selected_fg_uoms) > 1:
#         frappe.throw(
#             _(
#                 "Please create separate Manufacture entries for Finished Goods "
#                 "with different Stock UOMs. ERPNext v15 has one For Quantity "
#                 "field per Stock Entry."
#             )
#         )

#     selected_compatibility_qty = sum(selected_quantities.values())

#     if not wo.skip_transfer:
#         if flt(wo.material_transferred_for_manufacturing) <= 0:
#             frappe.throw(
#                 _("Please transfer Raw Materials to WIP before manufacturing.")
#             )

#     from_warehouse = (
#         wo.source_warehouse
#         if wo.skip_transfer and not wo.from_wip_warehouse
#         else wo.wip_warehouse
#     )

#     stock_entry = frappe.new_doc("Stock Entry")

#     stock_entry.purpose = "Manufacture"
#     stock_entry.work_order = wo.name
#     stock_entry.company = wo.company
#     stock_entry.project = wo.project

#     stock_entry.from_bom = 1
#     stock_entry.bom_no = wo.bom_no
#     stock_entry.use_multi_level_bom = wo.use_multi_level_bom

#     # ERPNext compatibility field: total selected quantity, only after
#     # confirming all selected Finished Goods share the same Stock UOM.
#     stock_entry.fg_completed_qty = selected_compatibility_qty

#     stock_entry.from_warehouse = from_warehouse
#     stock_entry.to_warehouse = wo.fg_warehouse

#     # Pass individual FG quantities to our custom Stock Entry controller.
#     stock_entry.flags.custom_fg_production_quantities = (
#         selected_quantities
#     )

#     stock_entry.set_stock_entry_type()
#     stock_entry.get_items()

#     # Retain ERPNext's standard Finished Good serial/batch preparation.
#     stock_entry.set_serial_no_batch_for_finished_good()

#     return stock_entry.as_dict()







import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate
from frappe import _ as frappe_translate

from erpnext.manufacturing.doctype.work_order.work_order import get_item_details
def get_sales_order_item_reservation_maps(so_item_names):
    """
    Calculate quantities reserved by active Custom Production Work Orders.

    Draft and submitted Work Orders reserve quantities.
    Cancelled Work Orders do not reserve quantities.
    """

    so_item_names = tuple(dict.fromkeys(so_item_names or []))

    reserved_map = {}
    produced_map = {}

    if not so_item_names:
        return reserved_map, produced_map

    child_link_exists = frappe.db.has_column(
        "Work Order Finished Good",
        "custom_sales_order_item_"
    )

    produced_column_exists = frappe.db.has_column(
        "Work Order Finished Good",
        "produced_quantity"
    )

    if child_link_exists:

        produced_expression = (
            "COALESCE(SUM(fg.produced_quantity), 0)"
            if produced_column_exists
            else "0"
        )

        rows = frappe.db.sql(
            f"""
            SELECT
                fg.custom_sales_order_item_ AS sales_order_item,
                COALESCE(SUM(fg.quantity), 0) AS reserved_qty,
                {produced_expression} AS produced_qty

            FROM `tabWork Order Finished Good` fg

            INNER JOIN `tabWork Order` wo
                ON wo.name = fg.parent

            WHERE
                wo.docstatus < 2
                AND IFNULL(wo.custom_source_production_bom, '') != ''
                AND fg.parenttype = 'Work Order'
                AND fg.parentfield = 'custom_finished_goods'
                AND IFNULL(fg.custom_sales_order_item_, '') != ''
                AND fg.custom_sales_order_item_ IN %s

            GROUP BY fg.custom_sales_order_item_
            """,
            (so_item_names,),
            as_dict=True
        )

        for row in rows:
            key = row.sales_order_item

            reserved_map[key] = (
                reserved_map.get(key, 0)
                + flt(row.reserved_qty)
            )

            produced_map[key] = (
                produced_map.get(key, 0)
                + flt(row.produced_qty)
            )

    # Release actual submitted loss from SO reservations (not RM allocations).
    # Loss-bearing entries have exactly one linked finished-good detail.
    if child_link_exists and frappe.db.has_column(
        "Stock Entry Detail", "custom_work_order_finished_good"
    ):
        loss_rows = frappe.db.sql(
            """
            SELECT fg.custom_sales_order_item_ AS sales_order_item,
                   COALESCE(SUM(se.process_loss_qty), 0) AS loss_qty
            FROM `tabStock Entry` se
            JOIN `tabStock Entry Detail` sed ON sed.parent = se.name
            JOIN `tabWork Order Finished Good` fg
                 ON fg.name = sed.custom_work_order_finished_good
                 AND fg.parent = se.work_order
            JOIN `tabWork Order` wo ON wo.name = se.work_order
            WHERE se.docstatus = 1 AND se.purpose = 'Manufacture'
                AND se.process_loss_qty > 0 AND sed.is_finished_item = 1
                AND wo.docstatus < 2
                AND IFNULL(wo.custom_source_production_bom, '') != ''
                AND fg.parenttype = 'Work Order'
                AND fg.parentfield = 'custom_finished_goods'
                AND fg.custom_sales_order_item_ IN %s
            GROUP BY fg.custom_sales_order_item_
            """,
            (so_item_names,), as_dict=True,
        )
        for row in loss_rows:
            key = row.sales_order_item
            reserved_map[key] = max(0, flt(reserved_map.get(key)) - flt(row.loss_qty))

    # Compatibility with older custom Work Orders that do not
    # contain the Finished Goods child rows.
    parent_fields = []

    if frappe.db.has_column("Work Order", "custom_so_item"):
        parent_fields.append("NULLIF(wo.custom_so_item, '')")

    if frappe.db.has_column("Work Order", "sales_order_item"):
        parent_fields.append("NULLIF(wo.sales_order_item, '')")

    if parent_fields:

        parent_reference = "COALESCE({})".format(
            ", ".join(parent_fields)
        )

        fallback_rows = frappe.db.sql(
            f"""
            SELECT
                {parent_reference} AS sales_order_item,
                COALESCE(SUM(wo.qty), 0) AS reserved_qty,
                COALESCE(SUM(wo.produced_qty), 0) AS produced_qty

            FROM `tabWork Order` wo

            WHERE
                wo.docstatus < 2
                AND IFNULL(wo.custom_source_production_bom, '') != ''
                AND {parent_reference} IN %s

                AND NOT EXISTS (
                    SELECT 1
                    FROM `tabWork Order Finished Good` fg
                    WHERE
                        fg.parent = wo.name
                        AND fg.parenttype = 'Work Order'
                        AND fg.parentfield = 'custom_finished_goods'
                )

            GROUP BY {parent_reference}
            """,
            (so_item_names,),
            as_dict=True
        )

        for row in fallback_rows:
            key = row.sales_order_item

            reserved_map[key] = (
                reserved_map.get(key, 0)
                + flt(row.reserved_qty)
            )

            produced_map[key] = (
                produced_map.get(key, 0)
                + flt(row.produced_qty)
            )

    return reserved_map, produced_map


def build_sales_order_fg_balance(so):
    """
    Build the balance for every Sales Order Item.
    Work Order quantities and SO stock quantities are compared
    in Stock UOM.
    """

    so_item_names = [row.name for row in so.items]

    reserved_map, produced_map = (
        get_sales_order_item_reservation_maps(so_item_names)
    )

    result = []

    for row in so.items:

        ordered_stock_qty = (
            flt(row.stock_qty)
            or flt(row.qty)
        )

        reserved_qty = flt(
            reserved_map.get(row.name, 0)
        )

        produced_qty = flt(
            produced_map.get(row.name, 0)
        )

        balance_qty = max(
            0,
            ordered_stock_qty - reserved_qty
        )

        result.append({
            "sales_order_item": row.name,
            "item_code": row.item_code,
            "item_name": row.item_name,
            "model_number": row.get("custom_model_no"),
            "uom": row.uom,
            "stock_uom": row.stock_uom,
            "ordered_qty": flt(row.qty),
            "ordered_stock_qty": ordered_stock_qty,
            "reserved_qty": reserved_qty,
            "produced_qty": produced_qty,
            "balance_qty": balance_qty,
            "target_warehouse": row.warehouse,
        })

    return result


def save_custom_bom_fg_balance(bom_name, so):   
    """
    Save the current FG balance snapshot in the Custom Production BOM.
    """

    bom_meta = frappe.get_meta("BOM")

    if not bom_meta.has_field("custom_fg_balance_json"):
        return

    balance_rows = build_sales_order_fg_balance(so)

    frappe.db.set_value(
        "BOM",
        bom_name,
        "custom_fg_balance_json",
        json.dumps(balance_rows),
        update_modified=False
    )


def get_custom_bom_rm_planned_allocation_map(bom_name, exclude_work_order=None):
    """Return planned RM quantities reserved by active Work Orders.

    The allocation is keyed by the exact BOM Item child-row name stored in
    each Work Order's custom_fg_raw_material_mapping. required_qty is in the
    BOM Item UOM and is therefore compared with BOM Item.qty.
    """

    allocation_map = {}
    latest_work_order_map = {}

    if not frappe.db.has_column("Work Order", "custom_fg_raw_material_mapping"):
        return allocation_map, latest_work_order_map

    filters = {
        "custom_source_production_bom": bom_name,
        "docstatus": ["<", 2],
    }
    if exclude_work_order:
        filters["name"] = ["!=", exclude_work_order]

    work_orders = frappe.get_all(
        "Work Order",
        filters=filters,
        fields=["name", "owner", "creation", "custom_fg_raw_material_mapping"],
        order_by="creation asc, name asc",
    )

    for work_order in work_orders:
        raw_mapping = work_order.get("custom_fg_raw_material_mapping")
        if not raw_mapping:
            continue

        try:
            mapping = (
                json.loads(raw_mapping)
                if isinstance(raw_mapping, str)
                else raw_mapping
            )
        except (TypeError, ValueError):
            frappe.throw(
                _(
                    "Could not read Raw Material allocation data from Work Order {0}. "
                    "Please correct that Work Order before creating another one."
                ).format(work_order.name)
            )

        if not isinstance(mapping, dict):
            frappe.throw(
                _("Raw Material allocation data is invalid in Work Order {0}.")
                .format(work_order.name)
            )

        # The per-FG mapping preserves the exact source BOM Item row. The
        # combined raw_material_totals section does not, so do not aggregate it.
        for fg in mapping.get("finished_goods", []) or []:
            fg_qty = flt(fg.get("quantity") or fg.get("qty"))

            for rm in fg.get("raw_materials", []) or []:
                bom_item_name = rm.get("source_bom_item") or rm.get("bom_item")
                if not bom_item_name:
                    continue

                allocated_qty = flt(rm.get("required_qty"))
                if not allocated_qty:
                    allocated_qty = flt(rm.get("consumption_per_fg")) * fg_qty

                if allocated_qty <= 0:
                    continue

                allocation_map[bom_item_name] = (
                    allocation_map.get(bom_item_name, 0) + allocated_qty
                )

                # Work Orders are read oldest first. The latest contributing
                # Work Order supplies the Issued Date and Issued By values.
                latest_work_order_map[bom_item_name] = {
                    "work_order": work_order.name,
                    "issued_date": getdate(work_order.creation),
                    "issued_by": work_order.owner,
                }

    return allocation_map, latest_work_order_map


def update_custom_bom_item_planned_allocation(bom_name, exclude_work_order=None):
    """Recalculate the four BOM Item fields from active Work Order plans.

    Issued Qty means planned RM allocation at Work Order creation, as
    requested. Draft and submitted Work Orders count; cancelled/deleted
    Work Orders are excluded.
    """

    bom = frappe.get_doc("BOM", bom_name)
    if not cint(bom.get("custom_custom_production_bom")):
        return {}, {}

    allocation_map, latest_work_order_map = (
        get_custom_bom_rm_planned_allocation_map(
            bom.name,
            exclude_work_order=exclude_work_order,
        )
    )

    item_meta = frappe.get_meta("BOM Item")
    fieldnames = [
        "custom_issued_qty",
        "custom_balance_qty",
        "custom_issued_date",
        "custom_issued_by",
    ]
    available_fields = {
        fieldname for fieldname in fieldnames if item_meta.has_field(fieldname)
    }

    # This allows the app to remain usable while fixtures are being deployed.
    # Once the four fields exist, all four are recalculated on every call.
    if not available_fields:
        return allocation_map, latest_work_order_map

    for row in bom.items:
        issued_qty = flt(allocation_map.get(row.name, 0))
        balance_qty = max(0, flt(row.qty) - issued_qty)
        latest = latest_work_order_map.get(row.name) or {}

        values = {}
        if "custom_issued_qty" in available_fields:
            values["custom_issued_qty"] = issued_qty
        if "custom_balance_qty" in available_fields:
            values["custom_balance_qty"] = balance_qty
        if "custom_issued_date" in available_fields:
            values["custom_issued_date"] = latest.get("issued_date")
        if "custom_issued_by" in available_fields:
            values["custom_issued_by"] = latest.get("issued_by")

        if values:
            frappe.db.set_value(
                "BOM Item",
                row.name,
                values,
                update_modified=False,
            )

    return allocation_map, latest_work_order_map


def refresh_bom_item_planned_allocation(doc, method=None):
    """Refresh planned BOM Item allocation after Work Order lifecycle events."""

    source_bom = doc.get("custom_source_production_bom")
    if not source_bom:
        return

    # During cancellation or deletion, exclude the current row explicitly:
    # the database may still return the document while its hook is running.
    exclude_work_order = (
        doc.name if method in ("on_cancel", "on_trash") else None
    )
    update_custom_bom_item_planned_allocation(
        source_bom,
        exclude_work_order=exclude_work_order,
    )


@frappe.whitelist()
def search_available_custom_production_sales_orders(
    doctype, txt, searchfield, start, page_len, filters=None
):
    """
    Show only submitted Sales Orders that do not have
    another active Custom Production BOM.
    """

    if isinstance(filters, str):
        filters = frappe.parse_json(filters)

    filters = filters or {}
    current_bom = filters.get("current_bom") or ""

    search_txt = f"%{txt}%"

    return frappe.db.sql(
        """
        SELECT so.name, so.customer_name
        FROM `tabSales Order` so
        WHERE
            so.docstatus = 1
            AND so.status NOT IN ('Closed', 'Cancelled')
            AND (
                so.name LIKE %s
                OR so.customer_name LIKE %s
            )
            AND NOT EXISTS (
                SELECT 1
                FROM `tabBOM` b
                WHERE
                    b.custom_custom_production_bom = 1
                    AND b.custom_sales_order = so.name
                    AND b.docstatus < 2
                    AND b.name != %s
            )
        ORDER BY so.modified DESC
        LIMIT %s, %s
        """,
        (
            search_txt,
            search_txt,
            current_bom,
            int(start),
            int(page_len)
        ),
        as_list=True
    )


def validate_custom_production_bom_sales_order(doc, method=None):

    if not cint(doc.get("custom_custom_production_bom")):
        return

    so_name = doc.get("custom_sales_order")

    if not so_name:
        return

    frappe.db.sql(
        """
        SELECT name
        FROM `tabSales Order`
        WHERE name = %s
        FOR UPDATE
        """,
        (so_name,)
    )

    existing = frappe.db.sql(
        """
        SELECT name
        FROM `tabBOM`
        WHERE
            custom_custom_production_bom = 1
            AND custom_sales_order = %s
            AND docstatus < 2
            AND name != %s
        LIMIT 1
        """,
        (so_name, doc.name or ""),
        as_list=True
    )

    if existing:
        frappe.throw(
            _(
                "Sales Order {0} is already linked to active "
                "Custom Production BOM {1}. Cancel the existing BOM first."
            ).format(
                so_name,
                frappe.utils.get_link_to_form("BOM", existing[0][0])
            )
        )

def refresh_source_bom_balance_from_work_order(doc, method=None):
    """Refresh the source Custom Production BOM balance after WO insert/cancel."""

    source_bom = doc.get("custom_source_production_bom")
    if not source_bom:
        return

    bom = frappe.get_doc("BOM", source_bom)
    if not cint(bom.get("custom_custom_production_bom")) or not bom.custom_sales_order:
        return

    so = frappe.get_doc("Sales Order", bom.custom_sales_order)
    save_custom_bom_fg_balance(bom.name, so)


def refresh_source_bom_balance_from_stock_entry(doc, method=None):
    """Refresh the source BOM snapshot after Manufacture entry submit/cancel."""

    if doc.get("purpose") != "Manufacture" or not doc.get("work_order"):
        return

    source_bom = frappe.db.get_value(
        "Work Order", doc.work_order, "custom_source_production_bom"
    )
    if not source_bom:
        return

    bom = frappe.get_doc("BOM", source_bom)
    if not cint(bom.get("custom_custom_production_bom")) or not bom.custom_sales_order:
        return

    so = frappe.get_doc("Sales Order", bom.custom_sales_order)
    save_custom_bom_fg_balance(bom.name, so)


@frappe.whitelist()
def get_production_order_data(bom_no):
    """Fetch Sales Order Finished Goods and Custom Production BOM materials."""

    bom = frappe.get_doc("BOM", bom_no)
    bom.check_permission("read")

    if not cint(bom.get("custom_custom_production_bom")):
        frappe.throw(_("This is not a Custom Production BOM."))

    if bom.docstatus != 1:
        frappe.throw(_("Please submit the Custom Production BOM first."))

    if not bom.custom_sales_order:
        frappe.throw(_("Please select a Sales Order in the BOM."))

    so = frappe.get_doc("Sales Order", bom.custom_sales_order)
    so.check_permission("read")

    if so.docstatus != 1:
        frappe.throw(_("The linked Sales Order must be submitted."))

    if so.company != bom.company:
        frappe.throw(_("The Sales Order and BOM must belong to the same Company."))

    # Use the Work Order child-table allocations as the source of truth.
    balance_rows = build_sales_order_fg_balance(so)
    save_custom_bom_fg_balance(bom.name, so)
    balance_by_so_item = {row["sales_order_item"]: row for row in balance_rows}

    fg_items = []

    for row in so.items:
        balance = balance_by_so_item[row.name]
        fg_items.append({
            "sales_order_item": row.name,
            "item_code": row.item_code,
            "item_name": row.item_name,
            "custom_model_no": row.get("custom_model_no"),
            "uom": row.uom,
            "stock_uom": row.stock_uom,
            "ordered_qty": balance["ordered_qty"],
            "ordered_stock_qty": balance["ordered_stock_qty"],
            "reserved_qty": balance["reserved_qty"],
            "produced_qty": balance["produced_qty"],
            "balance_qty": balance["balance_qty"],
            "work_order_qty": balance["reserved_qty"],
            "target_warehouse": row.warehouse,
        })

    # Recalculate BOM Item planned allocation from existing active Work Orders.
    # master_qty is the remaining amount available to the next Work Order.
    rm_allocation_map, _ = update_custom_bom_item_planned_allocation(bom.name)

    raw_materials = []

    for row in bom.items:
        issued_qty = flt(rm_allocation_map.get(row.name, 0))
        original_master_qty = flt(row.qty)
        available_master_qty = max(0, original_master_qty - issued_qty)

        raw_materials.append({
            "bom_item": row.name,
            "item_code": row.item_code,
            "item_name": row.item_name,
            "description": row.description,
            "uom": row.uom,
            "stock_uom": row.stock_uom,
            "conversion_factor": flt(row.conversion_factor) or 1,
            "master_qty": available_master_qty,
            "original_master_qty": original_master_qty,
            "issued_qty": issued_qty,
            "balance_qty": available_master_qty,
            "stock_qty": flt(row.stock_qty),
            "source_warehouse": row.source_warehouse,
            "operation": row.operation,
            "rate": flt(row.rate),
            "allow_alternative_item": cint(row.allow_alternative_item),
            "do_not_explode": cint(row.do_not_explode),
            "include_item_in_manufacturing": cint(
                row.include_item_in_manufacturing
            ),
            "sourced_by_supplier": cint(row.sourced_by_supplier),
        })

    return {
        "bom_no": bom.name,
        "sales_order": so.name,
        "customer": so.customer,
        "company": so.company,
        "project": bom.project or so.project,
        "fg_items": fg_items,
        "raw_materials": raw_materials,
    }


@frappe.whitelist()
def create_production_work_orders(bom_no, production_data):
    """
    Create ONE draft standard Work Order for multiple Finished Goods.

    No separate standard BOMs are generated.

    Each FG retains its own RM consumption mapping in the Work Order JSON field.
    The standard required_items table stores combined RM quantities.
    """

    if isinstance(production_data, str):
        production_data = json.loads(production_data)

    if not isinstance(production_data, list) or not production_data:
        frappe.throw(_("Please select at least one Finished Good."))

    master_bom = frappe.get_doc("BOM", bom_no)
    master_bom.check_permission("read")

    if not cint(master_bom.get("custom_custom_production_bom")):
        frappe.throw(_("This is not a Custom Production BOM."))

    if master_bom.docstatus != 1:
        frappe.throw(_("The Custom Production BOM must be submitted."))

    if not master_bom.custom_sales_order:
        frappe.throw(_("Please select a Sales Order in the Custom Production BOM."))

    # Serialize allocation attempts for this Sales Order. The lock is held
    # until the transaction commits, preventing two requests from reserving
    # the same Sales Order quantities at the same time.
    frappe.db.sql(
        "SELECT name FROM `tabSales Order` WHERE name = %s FOR UPDATE",
        (master_bom.custom_sales_order,)
    )

    so = frappe.get_doc("Sales Order", master_bom.custom_sales_order)
    so.check_permission("read")

    if so.docstatus != 1:
        frappe.throw(_("The linked Sales Order must be submitted."))

    if so.company != master_bom.company:
        frappe.throw(_("The Sales Order and BOM must belong to the same Company."))

    # Ensure the required custom fields exist.
    wo_meta = frappe.get_meta("Work Order")
    fg_meta = frappe.get_meta("Work Order Finished Good")

    for fieldname in [
        "custom_finished_goods",
        "custom_fg_raw_material_mapping",
        "custom_source_production_bom",
    ]:
        if not wo_meta.has_field(fieldname):
            frappe.throw(
                _("Missing Work Order field: {0}").format(fieldname)
            )

    if not fg_meta.has_field("custom_sales_order_item_"):
        frappe.throw(
            _("Missing Sales Order Item field in Work Order Finished Good.")
        )

    so_items = {row.name: row for row in so.items}
    master_rm = {row.name: row for row in master_bom.items}

    reserved_map, produced_map = get_sales_order_item_reservation_maps(
        list(so_items.keys())
    )

    # Existing Work Orders already reserve part of each BOM Item quantity.
    # Recheck this on the server; do not trust the browser's displayed balance.
    # existing_rm_allocation_map, _ = get_custom_bom_rm_planned_allocation_map(
    #     master_bom.name
    # )

    existing_rm_allocation_map, existing_latest_work_order_map = (
    get_custom_bom_rm_planned_allocation_map(
        master_bom.name
    )
)
    new_request_rm_allocation_map = {}

    selected_so_rows = set()
    finished_goods = []
    finished_good_mappings = []

    # Combined RM totals, grouped by item, warehouse and operation.
    rm_totals = {}

    for fg_data in production_data:

        so_item_name = fg_data.get("sales_order_item")
        production_qty = flt(fg_data.get("qty"))

        if so_item_name not in so_items:
            frappe.throw(_("Invalid Sales Order Item selected."))

        if so_item_name in selected_so_rows:
            frappe.throw(
                _("The same Sales Order Item cannot be selected twice.")
            )

        selected_so_rows.add(so_item_name)

        so_row = so_items[so_item_name]

        if production_qty <= 0:
            frappe.throw(
                _("Production quantity must be greater than zero for {0}.")
                .format(so_row.item_code)
            )

        # Dialog quantities are in Stock UOM, matching Work Order FG rows.
        ordered_stock_qty = flt(so_row.stock_qty) or flt(so_row.qty)
        already_reserved_qty = flt(reserved_map.get(so_item_name, 0))
        remaining_qty = max(0, ordered_stock_qty - already_reserved_qty)

        if production_qty > remaining_qty:
            frappe.throw(
                _("Production quantity for {0} cannot exceed remaining quantity {1}.")
                .format(so_row.item_code, remaining_qty)
            )

        item_code = so_row.item_code
        target_warehouse = so_row.warehouse

        if not target_warehouse:
            frappe.throw(
                _("Target Warehouse is missing for {0}.").format(item_code)
            )

        warehouse_company = frappe.db.get_value(
            "Warehouse", target_warehouse, "company"
        )

        if warehouse_company and warehouse_company != so.company:
            frappe.throw(
                _("Target Warehouse {0} belongs to another Company.")
                .format(target_warehouse)
            )

        item_stock_uom = frappe.db.get_value(
            "Item", item_code, "stock_uom"
        )

        if not item_stock_uom:
            frappe.throw(
                _("Stock UOM is missing for Item {0}.").format(item_code)
            )

        selected_rm = fg_data.get("raw_materials") or []

        if not selected_rm:
            frappe.throw(
                _("Please select Raw Materials for {0}.").format(item_code)
            )

        used_rm_rows = set()
        fg_rm_mapping = []

        for rm_data in selected_rm:

            source_rm_name = rm_data.get("bom_item")
            consumption_per_fg = flt(rm_data.get("qty"))

            if source_rm_name not in master_rm:
                frappe.throw(_("Invalid Raw Material selected."))

            if source_rm_name in used_rm_rows:
                frappe.throw(
                    _("A Raw Material row cannot be entered twice for {0}.")
                    .format(item_code)
                )

            used_rm_rows.add(source_rm_name)

            if consumption_per_fg < 0:
                frappe.throw(_("RM consumption cannot be negative."))

            if consumption_per_fg == 0:
                continue

            source_rm = master_rm[source_rm_name]

            conversion_factor = flt(source_rm.conversion_factor) or 1

            # User-entered consumption is per one FG.
            required_qty = consumption_per_fg * production_qty

            # Validate against the BOM Item's remaining quantity, including
            # prior active Work Orders and earlier FGs in this same request.
            already_allocated_qty = flt(
                existing_rm_allocation_map.get(source_rm.name, 0)
            )
            allocated_in_this_request = flt(
                new_request_rm_allocation_map.get(source_rm.name, 0)
            )
            available_bom_qty = max(
                0,
                flt(source_rm.qty)
                - already_allocated_qty
                - allocated_in_this_request,
            )

            if required_qty > available_bom_qty + 0.000001:
                frappe.throw(
                    _(
                        "Raw Material {0}: requested allocation {1} {2} exceeds "
                        "the remaining BOM quantity {3} {2}."
                    ).format(
                        source_rm.item_code,
                        required_qty,
                        source_rm.uom or "",
                        available_bom_qty,
                    )
                )

            new_request_rm_allocation_map[source_rm.name] = (
                allocated_in_this_request + required_qty
            )

            # Combined Work Order quantities are maintained in Stock UOM.
            required_stock_qty = required_qty * conversion_factor

            stock_uom = (
                source_rm.stock_uom
                or frappe.db.get_value("Item", source_rm.item_code, "stock_uom")
            )

            rm_record = {
                "source_bom_item": source_rm.name,
                "item_code": source_rm.item_code,
                "item_name": source_rm.item_name,
                "description": source_rm.description,
                "consumption_per_fg": consumption_per_fg,
                "uom": source_rm.uom,
                "stock_uom": stock_uom,
                "conversion_factor": conversion_factor,
                "required_qty": required_qty,
                "required_stock_qty": required_stock_qty,
                "source_warehouse": source_rm.source_warehouse,
                "operation": source_rm.operation,
                "rate": flt(source_rm.rate),
                "allow_alternative_item": cint(
                    source_rm.allow_alternative_item
                ),
                "do_not_explode": cint(source_rm.do_not_explode),
                "include_item_in_manufacturing": cint(
                    source_rm.include_item_in_manufacturing
                ),
                "sourced_by_supplier": cint(
                    source_rm.sourced_by_supplier
                ),
            }

            fg_rm_mapping.append(rm_record)

            # Same RM, source warehouse and operation are combined.
            key = (
                source_rm.item_code,
                source_rm.source_warehouse or "",
                source_rm.operation or "",
                stock_uom or "",
                cint(source_rm.sourced_by_supplier),
            )

            if key not in rm_totals:
                rm_totals[key] = {
                    "item_code": source_rm.item_code,
                    "item_name": source_rm.item_name,
                    "description": source_rm.description,
                    "stock_uom": stock_uom,
                    "source_warehouse": source_rm.source_warehouse,
                    "operation": source_rm.operation,
                    "required_qty": 0,
                    "amount": 0,
                    "rate": 0,
                    "allow_alternative_item": cint(
                        source_rm.allow_alternative_item
                    ),
                    "include_item_in_manufacturing": cint(
                        source_rm.include_item_in_manufacturing
                    ),
                    "sourced_by_supplier": cint(
                        source_rm.sourced_by_supplier
                    ),
                }

            rm_totals[key]["required_qty"] += required_stock_qty
            rm_totals[key]["amount"] += (
                flt(source_rm.rate) * required_stock_qty
            )

        if not fg_rm_mapping:
            frappe.throw(
                _("At least one positive Raw Material consumption is required for {0}.")
                .format(item_code)
            )

        fg_record = {
            "sales_order_item": so_item_name,
            "finished_item": item_code,
            "item_name": so_row.item_name,
            "model_number": so_row.get("custom_model_no"),
            "quantity": production_qty,
            "stock_uom": item_stock_uom,
            "target_warehouse": target_warehouse,
            "raw_materials": fg_rm_mapping,
        }

        finished_goods.append(fg_record)

        finished_good_mappings.append({
            "sales_order_item": so_item_name,
            "item_code": item_code,
            "quantity": production_qty,
            "stock_uom": item_stock_uom,
            "target_warehouse": target_warehouse,
            "raw_materials": fg_rm_mapping,
        })

    combined_rm = list(rm_totals.values())

    for rm in combined_rm:
        if rm["required_qty"]:
            rm["rate"] = rm["amount"] / rm["required_qty"]

    if not combined_rm:
        frappe.throw(_("No Raw Material quantities were calculated."))

    # Use the Custom Production BOM directly.
    # Do not require separate Default BOMs for individual Finished Goods.
    primary_fg = finished_goods[0]

    # ERPNext Work Order has one compatibility Production Item and one Qty.
    # The custom_finished_goods child table remains the source of truth.
    # When all selected FGs use the same Stock UOM, the Work Order Qty is
    # their combined quantity so standard Operations and Job Cards are planned
    # for the total production run.
    stock_uoms = {fg["stock_uom"] for fg in finished_goods}

    if len(stock_uoms) == 1:
        work_order_qty = sum(
            flt(fg["quantity"])
            for fg in finished_goods
        )
    else:
        # A single ERPNext Work Order/Job Card quantity cannot add unlike UOMs.
        # Keep the first FG as the standard compatibility quantity. If this BOM
        # has operations, reject a mixed-UOM group rather than create incorrect
        # Job Card quantities.
        if master_bom.get("operations"):
            frappe.throw(
                _(
                    "This Custom Production BOM has Operations, but the selected "
                    "Finished Goods use different Stock UOMs. ERPNext v15 uses "
                    "one quantity and UOM for standard Job Cards. Select Finished "
                    "Goods with the same Stock UOM for this Work Order."
                )
            )
        work_order_qty = flt(primary_fg["quantity"])

    item_details = get_item_details(
        primary_fg["finished_item"],
        skip_bom_info=True,
    )

    if not item_details:
        frappe.throw(
            _("Item {0} is disabled, expired or unavailable.")
            .format(primary_fg["finished_item"])
        )

    wo_doc = frappe.new_doc("Work Order")
    wo_doc.update(item_details)

    # Compatibility fields required by standard ERPNext v15.
    wo_doc.production_item = primary_fg["finished_item"]
    wo_doc.stock_uom = primary_fg["stock_uom"]
    wo_doc.qty = work_order_qty
    wo_doc.company = so.company
    wo_doc.project = master_bom.project or so.project
    wo_doc.fg_warehouse = primary_fg["target_warehouse"]
    wo_doc.bom_no = master_bom.name
    wo_doc.use_multi_level_bom = 0

    wo_doc.sales_order = so.name
    wo_doc.sales_order_item = primary_fg["sales_order_item"]

    if wo_meta.has_field("custom_so_item"):
        wo_doc.custom_so_item = primary_fg["sales_order_item"]

    wo_doc.custom_source_production_bom = master_bom.name
    wo_doc.transfer_material_against = master_bom.transfer_material_against
    wo_doc.allow_alternative_item = cint(
        master_bom.allow_alternative_item
    )

    # Store each Finished Good and its exact Sales Order row.
    wo_doc.set("custom_finished_goods", [])

    for fg in finished_goods:
        wo_doc.append("custom_finished_goods", {
            "finished_item": fg["finished_item"],
            "model_number": fg["model_number"],
            "quantity": fg["quantity"],
            "produced_quantity": 0,
            "target_warehouse": fg["target_warehouse"],
            "custom_sales_order_item_": fg["sales_order_item"],
        })

    # Preserve per-FG RM consumption and combined RM totals.
    mapping = {
        "version": 1,
        "source_production_bom": master_bom.name,
        "sales_order": so.name,
        "finished_goods": finished_good_mappings,
        "raw_material_totals": combined_rm,
    }

    wo_doc.custom_fg_raw_material_mapping = json.dumps(mapping)

    # Reuse standard ERPNext BOM Operation -> Work Order Operation mapping.
    # Operations/Job Cards will use the combined Work Order Qty above.
    wo_doc.set_work_order_operations()

    # Populate standard Work Order Item rows from the combined RM quantities.
    wo_doc.set_required_items()

    # Save as one draft Work Order. No new BOM is created.
    wo_doc.insert()

    # Refresh the persisted Sales Order FG balance after reserving quantities.
    save_custom_bom_fg_balance(master_bom.name, so)

    return {
        # "message": _("One combined draft Work Order was created successfully."),
        "message": "One combined draft Work Order was created successfully.",
        "work_order": wo_doc.name,
        "work_order_qty": wo_doc.qty,
        "work_order_stock_uom": wo_doc.stock_uom,
        "finished_goods_count": len(finished_goods),
        "finished_goods": [
            {
                "item_code": fg["finished_item"],
                "item_name": fg["item_name"],
                "qty": fg["quantity"],
                "stock_uom": fg["stock_uom"],
                "sales_order_item": fg["sales_order_item"],
            }
            for fg in finished_goods
        ],
        "raw_material_count": len(combined_rm),
    }


def _get_actual_fg_produced_qty(work_order, fg_row):
    """Calculate actual output from submitted Manufacture Stock Entries."""

    if frappe.db.has_column(
        "Stock Entry Detail",
        "custom_work_order_finished_good"
    ):
        return flt(frappe.db.sql(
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
            (work_order, fg_row.name)
        )[0][0])

    # Fallback only where each FG Item Code is unique.
    same_item_count = frappe.db.count(
        "Work Order Finished Good",
        {
            "parent": work_order,
            "finished_item": fg_row.finished_item
        }
    )

    if same_item_count > 1:
        frappe.throw(
            _("Cannot distinguish duplicate Finished Good Item Codes without the Stock Entry Detail link field.")
        )

    return flt(frappe.db.sql(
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
        (work_order, fg_row.finished_item)
    )[0][0])


def get_actual_fg_process_loss_qty(work_order, fg_row):
    """Read native submitted loss for one FG; never apportion the scalar loss."""
    if not frappe.db.has_column("Stock Entry Detail", "custom_work_order_finished_good"):
        return 0.0

    return flt(frappe.db.sql(
        """
        SELECT COALESCE(SUM(se.process_loss_qty), 0)
        FROM `tabStock Entry` se
        WHERE se.work_order = %s AND se.purpose = 'Manufacture'
            AND se.docstatus = 1 AND se.process_loss_qty > 0
            AND EXISTS (
                SELECT 1 FROM `tabStock Entry Detail` sed
                WHERE sed.parent = se.name AND sed.is_finished_item = 1
                    AND sed.custom_work_order_finished_good = %s
            )
        """,
        (work_order, fg_row.name),
    )[0][0])


@frappe.whitelist()
def get_combined_finished_goods_progress(work_order):
    """Return actual and pending quantities for every Work Order FG."""

    wo = frappe.get_doc("Work Order", work_order)
    wo.check_permission("read")

    if wo.docstatus != 1:
        frappe.throw(_("Please submit the Work Order first."))

    if not wo.custom_source_production_bom:
        frappe.throw(_("This is not a combined production Work Order."))

    result = []

    for fg in wo.get("custom_finished_goods"):

        actual_produced = _get_actual_fg_produced_qty(
            wo.name,
            fg
        )

        loss_qty = get_actual_fg_process_loss_qty(wo.name, fg)
        pending = max(
            0,
            flt(fg.quantity) - actual_produced - loss_qty
        )

        if pending <= 0:
            continue

        item = frappe.get_cached_doc("Item", fg.finished_item)

        result.append({
            "finished_good": fg.name,
            "item_code": fg.finished_item,
            "item_name": item.item_name,
            "model_number": fg.model_number,
            "planned_qty": flt(fg.quantity),
            "produced_qty": actual_produced,
            "process_loss_qty": loss_qty,
            "pending_qty": pending,
            "stock_uom": item.stock_uom,
            "target_warehouse": fg.target_warehouse,
            "is_primary": int(
                fg.finished_item == wo.production_item
            ),
        })

    return {
        "work_order": wo.name,
        "finished_goods": result,
        "has_configured_process_loss": bool(
            flt(frappe.db.get_value("BOM", wo.bom_no, "process_loss_percentage"))
            or any(flt(op.process_loss_qty) for op in wo.get("operations"))
        ),
    }


@frappe.whitelist()
def make_combined_manufacture_stock_entry(work_order, production_data):
    """Build one draft Manufacture Stock Entry for selected Finished Goods."""

    if isinstance(production_data, str):
        production_data = json.loads(production_data)

    if not isinstance(production_data, list) or not production_data:
        frappe.throw(_("Please select Finished Goods to manufacture."))

    wo = frappe.get_doc("Work Order", work_order)
    wo.check_permission("write")

    if wo.docstatus != 1:
        frappe.throw(_("The Work Order must be submitted."))

    if not wo.custom_source_production_bom:
        frappe.throw(_("This is not a combined production Work Order."))

    if wo.status in ["Stopped", "Closed", "Completed"]:
        frappe.throw(
            _("Work Order status {0} does not allow manufacturing.")
            .format(wo.status)
        )

    fg_rows = {
        row.name: row
        for row in wo.get("custom_finished_goods")
    }

    selected_quantities = {}
    selected_fg_uoms = set()
    selected_compatibility_qty = 0.0

    for entry in production_data:

        fg_name = entry.get("finished_good")
        qty = flt(entry.get("qty"))

        if fg_name not in fg_rows:
            frappe.throw(_("Invalid Work Order Finished Good selected."))

        if fg_name in selected_quantities:
            frappe.throw(_("A Finished Good row cannot be selected twice."))

        if qty <= 0:
            frappe.throw(_("Manufacturing quantity must be greater than zero."))

        fg = fg_rows[fg_name]

        actual_produced = _get_actual_fg_produced_qty(
            wo.name,
            fg
        )

        loss_qty = get_actual_fg_process_loss_qty(wo.name, fg)
        pending = max(
            0,
            flt(fg.quantity) - actual_produced - loss_qty
        )

        if qty > pending:
            frappe.throw(
                _("Quantity {0} exceeds pending quantity {1} for {2}.")
                .format(qty, pending, fg.finished_item)
            )

        if not fg.target_warehouse:
            frappe.throw(
                _("Target Warehouse is missing for {0}.")
                .format(fg.finished_item)
            )

        selected_quantities[fg_name] = qty
        fg_stock_uom = frappe.db.get_value("Item", fg.finished_item, "stock_uom")
        selected_fg_uoms.add(fg_stock_uom)

    # Work Order/Stock Entry has one standard scalar For Quantity.
    # Never add quantities from different Stock UOMs.
    if len(selected_fg_uoms) > 1:
        frappe.throw(
            _(
                "Please create separate Manufacture entries for Finished Goods "
                "with different Stock UOMs. ERPNext v15 has one For Quantity "
                "field per Stock Entry."
            )
        )

    selected_compatibility_qty = sum(selected_quantities.values())

    if not wo.skip_transfer:
        if flt(wo.material_transferred_for_manufacturing) <= 0:
            frappe.throw(
                _("Please transfer Raw Materials to WIP before manufacturing.")
            )

    from_warehouse = (
        wo.source_warehouse
        if wo.skip_transfer and not wo.from_wip_warehouse
        else wo.wip_warehouse
    )

    stock_entry = frappe.new_doc("Stock Entry")

    stock_entry.purpose = "Manufacture"
    stock_entry.work_order = wo.name
    stock_entry.company = wo.company
    stock_entry.project = wo.project

    stock_entry.from_bom = 1
    stock_entry.bom_no = wo.bom_no
    stock_entry.use_multi_level_bom = wo.use_multi_level_bom

    # ERPNext compatibility field: total selected quantity, only after
    # confirming all selected Finished Goods share the same Stock UOM.
    stock_entry.fg_completed_qty = selected_compatibility_qty

    stock_entry.from_warehouse = from_warehouse
    stock_entry.to_warehouse = wo.fg_warehouse

    # Pass individual FG quantities to our custom Stock Entry controller.
    stock_entry.flags.custom_fg_production_quantities = (
        selected_quantities
    )

    stock_entry.set_stock_entry_type()
    stock_entry.get_items()

    # Retain ERPNext's standard Finished Good serial/batch preparation.
    stock_entry.set_serial_no_batch_for_finished_good()

    return stock_entry.as_dict()
