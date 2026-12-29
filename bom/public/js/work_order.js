
// frappe.ui.form.on("Work Order", {
//     refresh(frm) {
//         if (!frm.doc.custom_source_production_bom) {
//             return;
//         }

//         install_combined_finish_override();

//         // Remove ERPNext's standard single-FG Finish button.
//         frm.page.remove_inner_button(__("Finish"));

//         const is_active = ![
//             "Stopped",
//             "Completed",
//             "Closed"
//         ].includes(frm.doc.status);

//         const transfer_available =
//             cint(frm.doc.skip_transfer) ||
//             flt(frm.doc.material_transferred_for_manufacturing) > 0;

//         if (frm.doc.docstatus !== 1 || !is_active || !transfer_available) {
//             return;
//         }

//         const finish_btn = frm.add_custom_button(
//             __("Finish"),
//             () => open_combined_manufacture_dialog(frm)
//         );

//         finish_btn.addClass("btn-primary");
//     }
// });


// // ============================================================
// // Intercept standard ERPNext Finish method for Custom Work Orders
// // ============================================================

// function install_combined_finish_override() {
//     if (
//         !window.erpnext ||
//         !erpnext.work_order ||
//         !erpnext.work_order.make_se
//     ) {
//         return;
//     }

//     if (erpnext.work_order.__bom_combined_finish_override) {
//         return;
//     }

//     const standard_make_se = erpnext.work_order.make_se;

//     erpnext.work_order.make_se = function(frm, purpose) {
//         if (
//             frm &&
//             frm.doc &&
//             frm.doc.custom_source_production_bom &&
//             purpose === "Manufacture"
//         ) {
//             return open_combined_manufacture_dialog(frm);
//         }

//         // Keep the standard flow for all normal Work Orders.
//         return standard_make_se.apply(this, arguments);
//     };

//     erpnext.work_order.__bom_combined_finish_override = true;
// }


// // ============================================================
// // Load actual Finished Good progress from submitted Manufacture
// // Stock Entries. Do not trust potentially stale child quantities.
// // ============================================================

// function open_combined_manufacture_dialog(frm) {
//     frappe.call({
//         method: "bom.api.get_combined_finished_goods_progress",
//         args: {
//             work_order: frm.doc.name
//         },
//         freeze: true,
//         freeze_message: __("Checking Finished Good production quantities..."),

//         callback(r) {
//             if (!r.message) {
//                 return;
//             }

//             show_combined_manufacture_dialog(frm, r.message);
//         }
//     });
// }


// // ============================================================
// // Quantity dialog for multiple Finished Goods
// // ============================================================

// function show_combined_manufacture_dialog(frm, data) {
//     const rows = data.finished_goods || [];

//     if (!rows.length) {
//         frappe.msgprint(
//             __("There are no pending Finished Goods to manufacture.")
//         );
//         return;
//     }

//     let dialog;
//     const fields = [];

//     rows.forEach((fg, index) => {
//         const label = fg.model_number
//             ? `${fg.model_number} - ${fg.item_name || fg.item_code}`
//             : `${fg.item_name || fg.item_code}`;

//         fields.push({
//             fieldtype: "Section Break",
//             label: label
//         });

//         fields.push({
//             fieldtype: "Data",
//             fieldname: `fg_item_${index}`,
//             label: __("Finished Item"),
//             default: fg.item_code,
//             read_only: 1
//         });

//         fields.push({
//             fieldtype: "Data",
//             fieldname: `fg_pending_${index}`,
//             label: __("Pending Quantity"),
//             default: `${fg.pending_qty} ${fg.stock_uom || ""}`,
//             read_only: 1
//         });

//         fields.push({
//             fieldtype: "Float",
//             fieldname: `fg_make_qty_${index}`,
//             label: __("Quantity to Manufacture"),
//             default: fg.pending_qty,
//             description: __("Maximum: {0} {1}", [
//                 fg.pending_qty,
//                 fg.stock_uom || ""
//             ])
//         });
//     });

//     dialog = new frappe.ui.Dialog({
//         title: __("Combined Manufacture"),
//         size: "large",
//         fields: fields,

//         primary_action_label: __("Create Manufacture Stock Entry"),

//         primary_action(values) {
//             const selected = [];
//             let has_error = false;

//             rows.forEach((fg, index) => {
//                 const qty = flt(values[`fg_make_qty_${index}`]);

//                 if (qty < 0 || qty > flt(fg.pending_qty)) {
//                     frappe.msgprint(
//                         __("Invalid quantity for {0}. Maximum pending quantity: {1}", [
//                             fg.item_code,
//                             fg.pending_qty
//                         ])
//                     );

//                     has_error = true;
//                     return;
//                 }

//                 // Zero means this FG is not included in this entry.
//                 if (qty === 0) {
//                     return;
//                 }

//                 selected.push({
//                     finished_good: fg.finished_good,
//                     qty: qty
//                 });
//             });

//             if (has_error) {
//                 return;
//             }

//             if (!selected.length) {
//                 frappe.msgprint(
//                     __("Enter a quantity for at least one Finished Good.")
//                 );
//                 return;
//             }

//             // ERPNext v15 requires a scalar For Quantity.
//             // The current controller uses the primary FG for this field.
//             const primary_fg_selected = selected.some(entry => {
//                 const fg = rows.find(
//                     row => row.finished_good === entry.finished_good
//                 );

//                 return fg && fg.is_primary;
//             });

//             if (!primary_fg_selected) {
//                 frappe.msgprint(
//                     __(
//                         "Please include the primary Finished Good ({0}) in this Manufacture Stock Entry. This is currently required for ERPNext v15 Work Order compatibility.",
//                         [frm.doc.production_item]
//                     )
//                 );
//                 return;
//             }

//             dialog.hide();

//             create_combined_manufacture_entry(
//                 frm,
//                 selected
//             );
//         }
//     });

//     dialog.show();
// }


// // ============================================================
// // Call backend to build one combined Manufacture Stock Entry
// // ============================================================

// function create_combined_manufacture_entry(frm, selected) {
//     frappe.call({
//         method: "bom.api.make_combined_manufacture_stock_entry",

//         args: {
//             work_order: frm.doc.name,
//             production_data: JSON.stringify(selected)
//         },

//         freeze: true,
//         freeze_message: __("Preparing combined Manufacture Stock Entry..."),

//         callback(r) {
//             if (!r.message) {
//                 return;
//             }

//             const stock_entry = r.message;

//             frappe.model.sync(stock_entry);

//             frappe.show_alert({
//                 message: __("Combined Manufacture Stock Entry prepared."),
//                 indicator: "green"
//             });

//             frappe.set_route(
//                 "Form",
//                 "Stock Entry",
//                 stock_entry.name
//             );
//         }
//     });
// }



frappe.ui.form.on("Work Order", {
    refresh(frm) {
        if (!frm.doc.custom_source_production_bom) {
            return;
        }

        install_combined_finish_override();

        // Remove ERPNext's standard single-FG Finish button.
        frm.page.remove_inner_button(__("Finish"));

        const is_active = ![
            "Stopped",
            "Completed",
            "Closed"
        ].includes(frm.doc.status);

        const transfer_available =
            cint(frm.doc.skip_transfer) ||
            flt(frm.doc.material_transferred_for_manufacturing) > 0;

        if (frm.doc.docstatus !== 1 || !is_active || !transfer_available) {
            return;
        }

        const finish_btn = frm.add_custom_button(
            __("Finish"),
            () => open_combined_manufacture_dialog(frm)
        );

        finish_btn.addClass("btn-primary");
    }
});


// ============================================================
// Intercept standard ERPNext Finish method for Custom Work Orders
// ============================================================

function install_combined_finish_override() {
    if (
        !window.erpnext ||
        !erpnext.work_order ||
        !erpnext.work_order.make_se
    ) {
        return;
    }

    if (erpnext.work_order.__bom_combined_finish_override) {
        return;
    }

    const standard_make_se = erpnext.work_order.make_se;

    erpnext.work_order.make_se = function(frm, purpose) {
        if (
            frm &&
            frm.doc &&
            frm.doc.custom_source_production_bom &&
            purpose === "Manufacture"
        ) {
            return open_combined_manufacture_dialog(frm);
        }

        // Keep the standard flow for all normal Work Orders.
        return standard_make_se.apply(this, arguments);
    };

    erpnext.work_order.__bom_combined_finish_override = true;
}


// ============================================================
// Load actual Finished Good progress from submitted Manufacture
// Stock Entries. Do not trust potentially stale child quantities.
// ============================================================

function open_combined_manufacture_dialog(frm) {
    frappe.call({
        method: "bom.api.get_combined_finished_goods_progress",
        args: {
            work_order: frm.doc.name
        },
        freeze: true,
        freeze_message: __("Checking Finished Good production quantities..."),

        callback(r) {
            if (!r.message) {
                return;
            }

            show_combined_manufacture_dialog(frm, r.message);
        }
    });
}


// ============================================================
// Quantity dialog for multiple Finished Goods
// ============================================================

function show_combined_manufacture_dialog(frm, data) {
    const rows = data.finished_goods || [];

    if (!rows.length) {
        frappe.msgprint(
            __("There are no pending Finished Goods to manufacture.")
        );
        return;
    }

    let dialog;
    const fields = [{
        fieldtype: "HTML",
        fieldname: "standard_loss_help",
        options: '<p class="text-muted">' + __(
            "Standard Process Loss is applied in the Manufacture Stock Entry. When loss is applicable, manufacture one Finished Good at a time."
        ) + '</p>'
    }];

    rows.forEach((fg, index) => {
        const label = fg.model_number
            ? `${fg.model_number} - ${fg.item_name || fg.item_code}`
            : `${fg.item_name || fg.item_code}`;

        fields.push({
            fieldtype: "Section Break",
            label: label
        });

        fields.push({
            fieldtype: "Data",
            fieldname: `fg_item_${index}`,
            label: __("Finished Item"),
            default: fg.item_code,
            read_only: 1
        });

        fields.push({
            fieldtype: "Data",
            fieldname: `fg_pending_${index}`,
            label: __("Pending Quantity"),
            default: `${fg.pending_qty} ${fg.stock_uom || ""}`,
            read_only: 1
        });

        if (flt(fg.process_loss_qty) > 0) {
            fields.push({
                fieldtype: "Data",
                fieldname: `fg_loss_${index}`,
                label: __("Previously Booked Process Loss"),
                default: String(fg.process_loss_qty) + " " + (fg.stock_uom || ""),
                read_only: 1
            });
        }

        fields.push({
            fieldtype: "Float",
            fieldname: `fg_make_qty_${index}`,
            label: __("Quantity to Manufacture"),
            default: data.has_configured_process_loss && index > 0 ? 0 : fg.pending_qty,
            description: __("Maximum gross quantity: {0} {1}", [
                fg.pending_qty,
                fg.stock_uom || ""
            ])
        });
    });

    dialog = new frappe.ui.Dialog({
        title: __("Combined Manufacture"),
        size: "large",
        fields: fields,

        primary_action_label: __("Create Manufacture Stock Entry"),

        primary_action(values) {
            const selected = [];
            let has_error = false;

            rows.forEach((fg, index) => {
                const qty = flt(values[`fg_make_qty_${index}`]);

                if (qty < 0 || qty > flt(fg.pending_qty)) {
                    frappe.msgprint(
                        __("Invalid quantity for {0}. Maximum pending quantity: {1}", [
                            fg.item_code,
                            fg.pending_qty
                        ])
                    );

                    has_error = true;
                    return;
                }

                // Zero means this FG is not included in this entry.
                if (qty === 0) {
                    return;
                }

                selected.push({
                    finished_good: fg.finished_good,
                    qty: qty
                });
            });

            if (has_error) {
                return;
            }

            if (!selected.length) {
                frappe.msgprint(
                    __("Enter a quantity for at least one Finished Good.")
                );
                return;
            }

            // Non-primary FGs may be finished independently. The server
            // validates actual native BOM/Job Card loss and entry scope.
            dialog.hide();

            create_combined_manufacture_entry(
                frm,
                selected
            );
        }
    });

    dialog.show();
}


// ============================================================
// Call backend to build one combined Manufacture Stock Entry
// ============================================================

function create_combined_manufacture_entry(frm, selected) {
    frappe.call({
        method: "bom.api.make_combined_manufacture_stock_entry",

        args: {
            work_order: frm.doc.name,
            production_data: JSON.stringify(selected)
        },

        freeze: true,
        freeze_message: __("Preparing combined Manufacture Stock Entry..."),

        callback(r) {
            if (!r.message) {
                return;
            }

            const stock_entry = r.message;

            frappe.model.sync(stock_entry);

            frappe.show_alert({
                message: __("Combined Manufacture Stock Entry prepared."),
                indicator: "green"
            });

            frappe.set_route(
                "Form",
                "Stock Entry",
                stock_entry.name
            );
        }
    });
}
