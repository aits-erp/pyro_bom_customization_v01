app_name = "bom"
app_title = "BOM"
app_publisher = "ummu"
app_description = "Custom BOM and Order-Based Manufacturing"
app_email = "umer@aitsind.com"
app_license = "mit"

# JavaScript
doctype_js = {
    "BOM": "public/js/bom.js",
    "Work Order": "public/js/work_order.js",
}


# Python Overrides
override_doctype_class = {
    "BOM": "bom.overrides.bom.CustomBOM",
    "Work Order": "bom.overrides.work_order.CustomWorkOrder",
    "Stock Entry": "bom.overrides.stock_entry.CustomStockEntry",
}

fixtures = [
    # ============================================================
    # CUSTOM FIELDS - ONLY THESE 32 RECORDS
    # ============================================================
    {
        "dt": "Custom Field",
        "filters": [
            [
                "name",
                "in",
                [
                    # ------------------------------------------------
                    # BOM - 4 fields
                    # ------------------------------------------------
                    "BOM-custom_sales_order",
                    "BOM-custom_fg_balance_data",
                    "BOM-custom_sales_order_fg_balance",
                    "BOM-custom_custom_production_bom",

                    # ------------------------------------------------
                    # BOM ITEM - 4 fields
                    # ------------------------------------------------
                    "BOM Item-custom_issued_qty",
                    "BOM Item-custom_balance_qty",
                    "BOM Item-custom_issued_date",
                    "BOM Item-custom_issued_by",

                    # ------------------------------------------------
                    # WORK ORDER - 5 fields
                    # ------------------------------------------------
                    "Work Order-custom_so_item",
                    "Work Order-custom_source_production_bom",
                    "Work Order-custom_fg_raw_material_mapping",
                    "Work Order-custom_section_break_hy2ti",
                    "Work Order-custom_finished_goods",

                    # ------------------------------------------------
                    # WORK ORDER FINISHED GOOD - 2 fields
                    # ------------------------------------------------
                    "Work Order Finished Good-custom_sales_order_item",
                    "Work Order Finished Good-custom_sales_order_item_",

                    # ------------------------------------------------
                    # STOCK ENTRY DETAIL - 17 fields
                    # ------------------------------------------------
                    "Stock Entry Detail-taxable_value",
                    "Stock Entry Detail-item_tax_template",
                    "Stock Entry Detail-gst_hsn_code",
                    "Stock Entry Detail-gst_treatment",
                    "Stock Entry Detail-gst_details_section",
                    "Stock Entry Detail-igst_rate",
                    "Stock Entry Detail-cgst_rate",
                    "Stock Entry Detail-sgst_rate",
                    "Stock Entry Detail-cess_rate",
                    "Stock Entry Detail-cess_non_advol_rate",
                    "Stock Entry Detail-cb_gst_details",
                    "Stock Entry Detail-igst_amount",
                    "Stock Entry Detail-cgst_amount",
                    "Stock Entry Detail-sgst_amount",
                    "Stock Entry Detail-cess_amount",
                    "Stock Entry Detail-cess_non_advol_amount",
                    "Stock Entry Detail-custom_work_order_finished_good",
                ],
            ]
        ],
    },

    # ============================================================
    # PROPERTY SETTER - BOM ITEM FIELD REQUIREMENT
    # Keep the existing Property Setter customization
    # ============================================================
    {
        "dt": "Property Setter",
        "filters": [
            ["doc_type", "=", "BOM"],
            ["field_name", "=", "item"],
            ["property", "=", "reqd"],
        ],
    },
]


# Document Events
doc_events = {
    "BOM": {
        "validate": [
            "bom.api.validate_custom_production_bom_sales_order"
        ],
    },

    "Work Order": {
        "after_insert": [
            "bom.api.refresh_source_bom_balance_from_work_order",
            "bom.api.refresh_bom_item_planned_allocation",
        ],

        "on_cancel": [
            "bom.api.refresh_source_bom_balance_from_work_order",
            "bom.api.refresh_bom_item_planned_allocation",
        ],

        "after_delete": [
            "bom.api.refresh_bom_item_planned_allocation",
        ],
    },

    "Stock Entry": {
        "on_submit": [
            "bom.api.refresh_source_bom_balance_from_stock_entry"
        ],
        "on_cancel": [
            "bom.api.refresh_source_bom_balance_from_stock_entry"
        ],
    },
}


# # JavaScript
# doctype_js = {
#     "BOM": "public/js/bom.js",
#     "Work Order": "public/js/work_order.js",
# }

# # Python Overrides
# override_doctype_class = {
#     "BOM": "bom.overrides.bom.CustomBOM",
#     "Work Order": "bom.overrides.work_order.CustomWorkOrder",
#     "Stock Entry": "bom.overrides.stock_entry.CustomStockEntry",
# }

# # Fixtures
# fixtures = [
#     {
#         "dt": "Custom Field",
#         "filters": [
#             [
#                 "dt",
#                 "in",
#                 [
#                     "BOM",
#                     "Work Order",
#                     "Work Order Finished Good",
#                     "Stock Entry Detail",
#                 ],
#             ]
#         ],
#     },
#     {
#         "dt": "Property Setter",
#         "filters": [
#             ["doc_type", "=", "BOM"],
#             ["field_name", "=", "item"],
#             ["property", "=", "reqd"],
#         ],
#     },
# ]

# # Document Events
# doc_events = {
#     "BOM": {
#         "validate": [
#             "bom.api.validate_custom_production_bom_sales_order"
#         ],
#     },
#     "Work Order": {
#         "after_insert": [
#             "bom.api.refresh_source_bom_balance_from_work_order"
#         ],
#         "on_cancel": [
#             "bom.api.refresh_source_bom_balance_from_work_order"
#         ],
#     },
#     "Stock Entry": {
#         "on_submit": [
#             "bom.api.refresh_source_bom_balance_from_stock_entry"
#         ],
#         "on_cancel": [
#             "bom.api.refresh_source_bom_balance_from_stock_entry"
#         ],
#     },
# }
