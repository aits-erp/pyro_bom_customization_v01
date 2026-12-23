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

# Fixtures
fixtures = [
    {
        "dt": "Custom Field",
        "filters": [
            [
                "dt",
                "in",
                [
                    "BOM",
                    "Work Order",
                    "Work Order Finished Good",
                    "Stock Entry Detail",
                ],
            ]
        ],
    },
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
            "bom.api.refresh_source_bom_balance_from_work_order"
        ],
        "on_cancel": [
            "bom.api.refresh_source_bom_balance_from_work_order"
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
