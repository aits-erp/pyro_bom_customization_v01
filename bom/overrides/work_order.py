import json

import frappe
from frappe import _
from frappe.utils import flt

from erpnext.manufacturing.doctype.work_order.work_order import (
    WorkOrder,
    validate_uom_is_integer,
)


class CustomWorkOrder(WorkOrder):

    def validate(self):
        # Preserve standard ERPNext validation for normal Work Orders.
        if not self.get("custom_source_production_bom"):
            return super().validate()

        # Custom Production BOM validation
        self.validate_production_item()
        self.validate_sales_order()
        self.set_default_warehouse()
        self.validate_warehouse_belongs_to_company()
        self.check_wip_warehouse_skip()
        self.calculate_operating_cost()
        self.validate_qty()
        self.validate_transfer_against()

        # ERPNext v15.128.0 compatibility
        # Replaces validate_operation_time()
        self.validate_operations()

        self.status = self.get_status()

        self.validate_workstation_type()
        self.reset_use_multi_level_bom()

        if self.source_warehouse:
            self.set_warehouses()

        validate_uom_is_integer(
            self, "stock_uom", ["required_qty"]
        )

        if (
            not len(self.get("required_items"))
            or not frappe.db.get_single_value(
                "Manufacturing Settings",
                "allow_editing_of_items_and_quantities_in_work_order"
            )
        ):
            self.set_required_items(
                reset_only_qty=bool(len(self.get("required_items")))
            )

        self.validate_operations_sequence()

    def set_required_items(self, reset_only_qty=False):

        if not self.get("custom_source_production_bom"):
            return super().set_required_items(
                reset_only_qty=reset_only_qty
            )

        mapping = self.get("custom_fg_raw_material_mapping") or "{}"

        if isinstance(mapping, str):
            mapping = json.loads(mapping)

        raw_materials = mapping.get("raw_material_totals") or []

        if not raw_materials:
            frappe.throw(
                _("Raw Material mapping is missing from this Work Order.")
            )

        self.set("required_items", [])

        for rm in raw_materials:
            required_qty = flt(rm.get("required_qty"))

            if required_qty <= 0:
                continue

            item_code = rm.get("item_code")

            source_warehouse = (
                rm.get("source_warehouse")
                or self.source_warehouse
                or frappe.db.get_value(
                    "Item Default",
                    {
                        "parent": item_code,
                        "company": self.company
                    },
                    "default_warehouse"
                )
            )

            if not source_warehouse:
                frappe.throw(
                    _("Source Warehouse is missing for Raw Material {0}.")
                    .format(item_code)
                )

            rate = flt(rm.get("rate"))

            self.append("required_items", {
                "item_code": item_code,
                "item_name": rm.get("item_name"),
                "description": rm.get("description"),
                "stock_uom": rm.get("stock_uom"),
                "required_qty": required_qty,
                "rate": rate,
                "amount": rate * required_qty,
                "operation": rm.get("operation"),
                "source_warehouse": source_warehouse,
                "allow_alternative_item": rm.get(
                    "allow_alternative_item"
                ),
                "include_item_in_manufacturing": rm.get(
                    "include_item_in_manufacturing"
                ),
            })

        if not self.required_items:
            frappe.throw(
                _("No valid Raw Material quantities were found.")
            )

        self.set_available_qty()