// frappe.ui.form.on("BOM", {
//     setup(frm) {
//         set_custom_sales_order_query(frm);
//     },

//     refresh(frm) {
//         set_custom_sales_order_query(frm);
//         update_bom_fields(frm);

//         if (
//             frm.doc.docstatus === 1 &&
//             cint(frm.doc.custom_custom_production_bom)
//         ) {
//             refresh_fg_balance_panel(frm);

//             // Replace ERPNext's standard Work Order button.
//             frm.page.remove_inner_button(__("Work Order"), __("Create"));

//             frm.add_custom_button(
//                 __("Work Order"),
//                 () => open_custom_production_dialog(frm),
//                 __("Create")
//             );
//         } else if (frm.fields_dict.custom_fg_balance_html) {
//             frm.fields_dict.custom_fg_balance_html.$wrapper.empty();
//         }
//     },

//     custom_custom_production_bom(frm) {
//         update_bom_fields(frm);
//         set_custom_sales_order_query(frm);
//     },

//     custom_sales_order(frm) {
//         if (
//             frm.doc.docstatus === 1 &&
//             cint(frm.doc.custom_custom_production_bom)
//         ) {
//             refresh_fg_balance_panel(frm);
//         }
//     }
// });


// // ============================================================
// // Custom Production BOM field behaviour
// // ============================================================

// function update_bom_fields(frm) {
//     const is_custom = cint(frm.doc.custom_custom_production_bom) === 1;

//     frm.set_df_property("item", "reqd", is_custom ? 0 : 1);
//     frm.toggle_reqd("item", !is_custom);

//     frm.set_df_property("quantity", "reqd", 1);
//     frm.toggle_reqd("quantity", true);

//     frm.refresh_field("item");
//     frm.refresh_field("quantity");
// }


// // ============================================================
// // Sales Order Link filter
// // ============================================================

// function set_custom_sales_order_query(frm) {
//     if (!frm.fields_dict.custom_sales_order) {
//         return;
//     }

//     frm.set_query("custom_sales_order", function () {
//         return {
//             query: "bom.api.search_available_custom_production_sales_orders",
//             filters: {
//                 current_bom: frm.doc.name || ""
//             }
//         };
//     });
// }


// // ============================================================
// // Refresh and display Sales Order Finished Good balances
// // ============================================================

// function refresh_fg_balance_panel(frm) {
//     if (!frm.fields_dict.custom_fg_balance_html) {
//         return;
//     }

//     if (
//         !frm.doc.name ||
//         !frm.doc.custom_sales_order ||
//         frm.doc.docstatus !== 1 ||
//         !cint(frm.doc.custom_custom_production_bom)
//     ) {
//         frm.fields_dict.custom_fg_balance_html.$wrapper.empty();
//         return;
//     }

//     frappe.call({
//         method: "bom.api.get_production_order_data",
//         args: {
//             bom_no: frm.doc.name
//         },
//         callback(r) {
//             if (r.message) {
//                 render_fg_balance_panel(frm, r.message.fg_items || []);
//             }
//         }
//     });
// }


// function render_fg_balance_panel(frm, items) {
//     const field = frm.fields_dict.custom_fg_balance_html;

//     if (!field) {
//         return;
//     }

//     const wrapper = field.$wrapper;

//     if (!items || !items.length) {
//         wrapper.html(
//             `<p class="text-muted">${__("No Sales Order Finished Goods found.")}</p>`
//         );
//         return;
//     }

//     let html = `
//         <div class="table-responsive">
//             <table class="table table-bordered table-hover">
//                 <thead>
//                     <tr>
//                         <th>${__("Finished Good")}</th>
//                         <th>${__("Ordered Qty")}</th>
//                         <th>${__("Reserved Qty")}</th>
//                         <th>${__("Produced Qty")}</th>
//                         <th>${__("Available Balance")}</th>
//                         <th>${__("Status")}</th>
//                     </tr>
//                 </thead>
//                 <tbody>
//     `;

//     items.forEach(fg => {
//         const balance = flt(fg.balance_qty);
//         const uom = frappe.utils.escape_html(fg.stock_uom || fg.uom || "");
//         const status = balance > 0
//             ? `<span class="text-success">${__("Available")}</span>`
//             : `<span class="text-muted">${__("Fully Allocated")}</span>`;

//         html += `
//             <tr>
//                 <td>
//                     <strong>${frappe.utils.escape_html(fg.item_code || "")}</strong>
//                     <div class="text-muted small">
//                         ${frappe.utils.escape_html(fg.item_name || "")}
//                     </div>
//                 </td>
//                 <td>${frappe.format(fg.ordered_stock_qty, { fieldtype: "Float" })} ${uom}</td>
//                 <td>${frappe.format(fg.reserved_qty, { fieldtype: "Float" })} ${uom}</td>
//                 <td>${frappe.format(fg.produced_qty, { fieldtype: "Float" })} ${uom}</td>
//                 <td><strong>${frappe.format(balance, { fieldtype: "Float" })} ${uom}</strong></td>
//                 <td>${status}</td>
//             </tr>
//         `;
//     });

//     html += `
//                 </tbody>
//             </table>
//         </div>
//         <p class="text-muted small">
//             ${__("Available Balance = Ordered Stock Qty - Quantity Reserved by active Work Orders.")}
//         </p>
//     `;

//     wrapper.html(html);
// }


// // ============================================================
// // Fetch Sales Order Finished Goods and Custom BOM Raw Materials
// // ============================================================

// function open_custom_production_dialog(frm) {
//     frappe.call({
//         method: "bom.api.get_production_order_data",
//         args: {
//             bom_no: frm.doc.name
//         },
//         freeze: true,
//         freeze_message: __("Loading production data..."),

//         callback(r) {
//             if (r.message) {
//                 show_combined_production_dialog(frm, r.message);
//             }
//         }
//     });
// }


// // ============================================================
// // Create combined Work Order dialog
// // ============================================================

// function show_combined_production_dialog(frm, data) {
//     let dialog;

//     const fields = [];

//     // Keep the original array index because fieldnames and RM allocations
//     // are stored against that index throughout this dialog.
//     const available_fg_items = (data.fg_items || [])
//         .map((fg, index) => ({
//             ...fg,
//             _dialog_index: index
//         }))
//         .filter(fg => flt(fg.balance_qty) > 0);

//     if (!available_fg_items.length) {
//         frappe.msgprint(
//             __("All Finished Goods are already allocated to active Work Orders.")
//         );
//         return;
//     }

//     available_fg_items.forEach(fg => {
//         const index = fg._dialog_index;
//         const remaining = flt(fg.balance_qty);

//         const rm_field = `rm_select_${index}`;
//         const html_field = `rm_qty_html_${index}`;
//         const preview_field = `allocation_preview_${index}`;

//         const model_no = fg.model_number || fg.custom_model_no;
//         const fg_display_name = model_no
//             ? `${model_no} - ${fg.item_name || fg.item_code}`
//             : (fg.item_name || fg.item_code);

//         fields.push({
//             fieldtype: "Section Break",
//             label: fg_display_name
//         });

//         fields.push({
//             fieldtype: "Check",
//             fieldname: `select_fg_${index}`,
//             label: __("Select Finished Good"),

//             onchange() {
//                 update_rm_bom_availability(dialog, data);
//                 update_fg_balance_preview(
//                     dialog,
//                     index,
//                     remaining,
//                     fg.stock_uom || fg.uom
//                 );
//             }
//         });

//         fields.push({
//             fieldtype: "Float",
//             fieldname: `fg_qty_${index}`,
//             label: `Production Quantity (${fg.stock_uom || fg.uom})`,
//             default: 0,

//             onchange() {
//                 update_rm_bom_availability(dialog, data);
//                 update_fg_balance_preview(
//                     dialog,
//                     index,
//                     remaining,
//                     fg.stock_uom || fg.uom
//                 );
//             }
//         });

//         fields.push({
//             fieldtype: "Float",
//             fieldname: `remaining_${index}`,
//             label: __("Available Balance Before This Work Order"),
//             default: remaining,
//             read_only: 1
//         });

//         fields.push({
//             fieldtype: "HTML",
//             fieldname: preview_field
//         });

//         fields.push({
//             fieldtype: "MultiSelectList",
//             fieldname: rm_field,
//             label: `Select Raw Materials for ${fg.item_code}`,

//             get_data(txt) {
//                 const search = (txt || "").toLowerCase();

//                 return (data.raw_materials || [])
//                     .filter(rm => {
//                         const value =
//                             `${rm.item_code} ${rm.item_name || ""}`.toLowerCase();

//                         return value.includes(search);
//                     })
//                     .map(rm => ({
//                         value: get_rm_display_value(rm),
//                         description: __("Raw Material")
//                     }));
//             },

//             onchange() {
//                 render_selected_rm(dialog, data, index);
//             }
//         });

//         fields.push({
//             fieldtype: "HTML",
//             fieldname: html_field
//         });
//     });

//     dialog = new frappe.ui.Dialog({
//         title: __("Create Combined Work Order"),
//         size: "extra-large",
//         fields: fields,

//         primary_action_label: __("Create One Work Order"),

//         primary_action(values) {
//             const selected = [];
//             let has_error = false;

//             available_fg_items.forEach(fg => {
//                 const index = fg._dialog_index;

//                 if (!values[`select_fg_${index}`]) {
//                     return;
//                 }

//                 const qty = flt(values[`fg_qty_${index}`]);
//                 const remaining = flt(fg.balance_qty);

//                 if (qty <= 0 || qty > remaining) {
//                     frappe.msgprint(
//                         __(
//                             "Enter a valid production quantity for {0}. Available balance: {1} {2}.",
//                             [fg.item_code, remaining, fg.stock_uom || fg.uom]
//                         )
//                     );

//                     has_error = true;
//                     return;
//                 }

//                 const selected_rm = values[`rm_select_${index}`] || [];

//                 if (!selected_rm.length) {
//                     frappe.msgprint(
//                         __("Select at least one Raw Material for {0}.", [
//                             fg.item_code
//                         ])
//                     );

//                     has_error = true;
//                     return;
//                 }

//                 const wrapper = dialog.fields_dict[
//                     `rm_qty_html_${index}`
//                 ].$wrapper;

//                 const raw_materials = [];

//                 selected_rm.forEach(rm_label => {
//                     const rm = (data.raw_materials || []).find(
//                         row => get_rm_display_value(row) === rm_label
//                     );

//                     if (!rm) {
//                         frappe.msgprint(
//                             __("Could not identify selected Raw Material: {0}", [
//                                 rm_label
//                             ])
//                         );

//                         has_error = true;
//                         return;
//                     }

//                     const bom_item = String(rm.bom_item);

//                     const input = wrapper
//                         .find("input[data-bom-item]")
//                         .filter(function () {
//                             return String(
//                                 $(this).attr("data-bom-item")
//                             ) === bom_item;
//                         })
//                         .first();

//                     const consumption = flt(input.val());

//                     if (consumption <= 0) {
//                         frappe.msgprint(
//                             __("Enter a positive RM quantity for {0}.", [
//                                 get_rm_display_value(rm)
//                             ])
//                         );

//                         has_error = true;
//                         return;
//                     }

//                     // Check the quantity remaining in the Custom Production BOM
//                     // after allocations to earlier selected FGs in this dialog.
//                     const available_qty = get_available_rm_qty(
//                         dialog,
//                         data,
//                         bom_item,
//                         index
//                     );

//                     // API consumption is maintained per one FG unit.
//                     const total_consumption = consumption * qty;

//                     if (total_consumption > available_qty + 0.000001) {
//                         frappe.msgprint(
//                             __(
//                                 "Raw Material {0}: Available BOM Qty is {1}, but requested total consumption is {2}.",
//                                 [
//                                     rm.item_code,
//                                     available_qty,
//                                     total_consumption
//                                 ]
//                             )
//                         );

//                         has_error = true;
//                         return;
//                     }

//                     dialog.rm_qty_values = dialog.rm_qty_values || {};
//                     dialog.rm_qty_values[index] = dialog.rm_qty_values[index] || {};
//                     dialog.rm_qty_values[index][bom_item] = input.val();

//                     raw_materials.push({
//                         bom_item: rm.bom_item,
//                         qty: consumption
//                     });
//                 });

//                 if (raw_materials.length) {
//                     selected.push({
//                         sales_order_item: fg.sales_order_item,
//                         item_code: fg.item_code,
//                         qty: qty,
//                         raw_materials: raw_materials
//                     });
//                 }
//             });

//             if (has_error) {
//                 return;
//             }

//             if (!selected.length) {
//                 frappe.msgprint(
//                     __("Please select at least one FG item.")
//                 );
//                 return;
//             }

//             dialog.hide();
//             create_custom_work_orders(frm, selected);
//         }
//     });

//     // Store RM quantities separately for every FG section.
//     dialog.rm_qty_values = {};

//     dialog.show();

//     // Render an initial remaining-balance preview for each visible FG.
//     available_fg_items.forEach(fg => {
//         update_fg_balance_preview(
//             dialog,
//             fg._dialog_index,
//             flt(fg.balance_qty),
//             fg.stock_uom || fg.uom
//         );
//     });
// }


// // ============================================================
// // Dynamic FG remaining-balance preview
// // ============================================================

// function update_fg_balance_preview(dialog, index, available, uom) {
//     if (!dialog || !dialog.fields_dict[`allocation_preview_${index}`]) {
//         return;
//     }

//     const selected = !!dialog.get_value(`select_fg_${index}`);
//     const qty = flt(dialog.get_value(`fg_qty_${index}`));
//     const after_qty = selected ? Math.max(0, flt(available) - qty) : flt(available);
//     const over_limit = selected && qty > flt(available);

//     const message = over_limit
//         ? `<span class="text-danger">${__("Entered quantity exceeds available balance.")}</span>`
//         : `<span class="text-success">${__("Balance after this Work Order:")} <strong>${frappe.format(after_qty, { fieldtype: "Float" })} ${frappe.utils.escape_html(uom || "")}</strong></span>`;

//     dialog.fields_dict[`allocation_preview_${index}`].$wrapper.html(
//         `<div class="small" style="margin: 4px 0 12px 0;">${message}</div>`
//     );
// }


// // ============================================================
// // Raw Material display label
// // ============================================================

// function get_rm_display_value(rm) {
//     return `${rm.item_code} - ${rm.item_name || ""}`.trim();
// }


// // ============================================================
// // Calculate remaining BOM Raw Material quantity for current FG
// // Only allocations from earlier selected FGs are deducted.
// // ============================================================

// function get_available_rm_qty(dialog, data, bom_item, fg_index) {
//     const rm = (data.raw_materials || []).find(
//         row => String(row.bom_item) === String(bom_item)
//     );

//     if (!rm) {
//         return 0;
//     }

//     const master_qty = flt(rm.master_qty);
//     let allocated_qty = 0;

//     for (let index = 0; index < fg_index; index++) {
//         // Fully allocated FGs are filtered out of the dialog, so their
//         // checkbox fields may not exist. Skip those missing fields safely.
//         if (!dialog.fields_dict[`select_fg_${index}`]) {
//             continue;
//         }

//         // Only selected earlier Finished Goods consume allocation.
//         if (!dialog.get_value(`select_fg_${index}`)) {
//             continue;
//         }

//         const selected_rm =
//             dialog.get_value(`rm_select_${index}`) || [];

//         const rm_selected = selected_rm.includes(
//             get_rm_display_value(rm)
//         );

//         if (!rm_selected) {
//             continue;
//         }

//         const previous_per_fg = flt(
//             dialog.rm_qty_values?.[index]?.[String(bom_item)]
//         );

//         const previous_fg_qty = flt(
//             dialog.get_value(`fg_qty_${index}`)
//         );

//         allocated_qty += previous_per_fg * previous_fg_qty;
//     }

//     return Math.max(0, master_qty - allocated_qty);
// }


// // ============================================================
// // Refresh available BOM quantities in every FG section
// // ============================================================

// function update_rm_bom_availability(dialog, data) {
//     if (!dialog || !dialog.fields_dict) {
//         return;
//     }

//     (data.fg_items || []).forEach((fg, index) => {
//         const html_field = `rm_qty_html_${index}`;
//         const field = dialog.fields_dict[html_field];

//         // This FG may be fully allocated and therefore hidden.
//         if (!field) {
//             return;
//         }

//         const wrapper = field.$wrapper;

//         wrapper.find(".bom-available-qty").each(function () {
//             const bom_item = String(
//                 $(this).attr("data-bom-item")
//             );

//             const available = get_available_rm_qty(
//                 dialog,
//                 data,
//                 bom_item,
//                 index
//             );

//             // Show remaining BOM quantity.
//             $(this).text(flt(available, 3));

//             const fg_qty = flt(
//                 dialog.get_value(`fg_qty_${index}`)
//             );

//             // Maximum consumption per one FG unit.
//             const max_per_fg = fg_qty > 0
//                 ? available / fg_qty
//                 : "";

//             wrapper.find("input[data-bom-item]").filter(function () {
//                 return String(
//                     $(this).attr("data-bom-item")
//                 ) === bom_item;
//             }).attr("max", max_per_fg);
//         });
//     });
// }


// // ============================================================
// // Render selected Raw Material quantity inputs
// // ============================================================

// function render_selected_rm(dialog, data, fg_index) {
//     const fieldname = `rm_select_${fg_index}`;
//     const html_field = `rm_qty_html_${fg_index}`;

//     const selected = dialog.get_value(fieldname) || [];
//     const wrapper = dialog.fields_dict[html_field].$wrapper;

//     dialog.rm_qty_values = dialog.rm_qty_values || {};
//     dialog.rm_qty_values[fg_index] =
//         dialog.rm_qty_values[fg_index] || {};

//     const saved_values = dialog.rm_qty_values[fg_index];

//     // Preserve values already entered before the RM selection changed.
//     wrapper.find("input[data-bom-item]").each(function () {
//         const bom_item = String(
//             $(this).attr("data-bom-item")
//         );

//         saved_values[bom_item] = $(this).val();
//     });

//     if (!selected.length) {
//         wrapper.html(
//             `<p class="text-muted">
//                 ${__("Select Raw Materials to enter consumption quantities.")}
//             </p>`
//         );

//         update_rm_bom_availability(dialog, data);
//         return;
//     }

//     let html = `
//         <div class="table-responsive">
//             <table class="table table-bordered">
//                 <thead>
//                     <tr>
//                         <th>${__("Raw Material")}</th>
//                         <th>${__("Available BOM Qty")}</th>
//                         <th>${__("UOM")}</th>
//                         <th>${__("Consumption per FG Unit")}</th>
//                     </tr>
//                 </thead>
//                 <tbody>
//     `;

//     selected.forEach(rm_label => {
//         const rm = (data.raw_materials || []).find(
//             row => get_rm_display_value(row) === rm_label
//         );

//         if (!rm) {
//             return;
//         }

//         const bom_item = String(rm.bom_item);

//         const available = get_available_rm_qty(
//             dialog,
//             data,
//             bom_item,
//             fg_index
//         );

//         const fg_qty = flt(
//             dialog.get_value(`fg_qty_${fg_index}`)
//         );

//         const max_per_fg = fg_qty > 0
//             ? available / fg_qty
//             : "";

//         const entered_qty = Object.prototype.hasOwnProperty.call(
//             saved_values,
//             bom_item
//         )
//             ? saved_values[bom_item]
//             : "";

//         html += `
//             <tr>
//                 <td>
//                     ${frappe.utils.escape_html(rm.item_code)}
//                     - ${frappe.utils.escape_html(rm.item_name || "")}
//                 </td>

//                 <td
//                     class="bom-available-qty"
//                     data-bom-item="${frappe.utils.escape_html(bom_item)}"
//                 >
//                     ${flt(available, 3)}
//                 </td>

//                 <td>
//                     ${frappe.utils.escape_html(
//                         rm.uom || rm.stock_uom || ""
//                     )}
//                 </td>

//                 <td>
//                     <input
//                         type="number"
//                         min="0"
//                         step="any"
//                         ${max_per_fg !== "" ? `max="${max_per_fg}"` : ""}
//                         class="form-control"
//                         data-bom-item="${frappe.utils.escape_html(bom_item)}"
//                         value="${frappe.utils.escape_html(String(entered_qty))}"
//                         placeholder="${__("Enter Qty")}"
//                     >
//                 </td>
//             </tr>
//         `;
//     });

//     html += `
//                 </tbody>
//             </table>
//         </div>

//         <p class="text-muted small">
//             ${__(
//                 "Available BOM Qty is reduced by allocations to earlier selected Finished Goods. Consumption is entered per one FG unit."
//             )}
//         </p>
//     `;

//     wrapper.html(html);

//     // Save changes independently for this FG.
//     wrapper.find("input[data-bom-item]").on("input", function () {
//         const bom_item = String(
//             $(this).attr("data-bom-item")
//         );

//         saved_values[bom_item] = $(this).val();

//         // Update the available quantity in later FG sections.
//         update_rm_bom_availability(dialog, data);
//     });

//     update_rm_bom_availability(dialog, data);
// }


// // ============================================================
// // Create ONE combined draft Work Order
// // ============================================================

// function create_custom_work_orders(frm, selected) {
//     frappe.call({
//         method: "bom.api.create_production_work_orders",

//         args: {
//             bom_no: frm.doc.name,
//             production_data: JSON.stringify(selected)
//         },

//         freeze: true,
//         freeze_message: __("Creating one combined draft Work Order..."),

//         callback(r) {
//             if (!r.message || !r.message.work_order) {
//                 return;
//             }

//             const result = r.message;

//             const work_order_url =
//                 `/app/work-order/${encodeURIComponent(result.work_order)}`;

//             let html = `
//                 <p>
//                     ${__("One combined draft Work Order was created successfully.")}
//                 </p>

//                 <p>
//                     <b>${__("Work Order")}:</b>
//                     <a href="${work_order_url}">
//                         ${frappe.utils.escape_html(result.work_order)}
//                     </a>
//                 </p>

//                 <p>
//                     <b>${__("Finished Goods")}:</b>
//                     ${result.finished_goods_count}
//                 </p>

//                 <p>
//                     <b>${__("Combined Raw Material Rows")}:</b>
//                     ${result.raw_material_count}
//                 </p>

//                 <table class="table table-bordered">
//                     <thead>
//                         <tr>
//                             <th>${__("Finished Item")}</th>
//                             <th>${__("Quantity")}</th>
//                             <th>${__("Sales Order Item")}</th>
//                         </tr>
//                     </thead>
//                     <tbody>
//             `;

//             (result.finished_goods || []).forEach(fg => {
//                 html += `
//                     <tr>
//                         <td>${frappe.utils.escape_html(fg.item_code)}</td>
//                         <td>
//                             ${fg.qty}
//                             ${frappe.utils.escape_html(fg.stock_uom || "")}
//                         </td>
//                         <td>
//                             ${frappe.utils.escape_html(fg.sales_order_item || "")}
//                         </td>
//                     </tr>
//                 `;
//             });

//             html += `
//                     </tbody>
//                 </table>
//             `;

//             frappe.msgprint({
//                 title: __("Combined Work Order Created"),
//                 indicator: "green",
//                 message: html
//             });

//             frm.reload_doc();
//         }
//     });
// }



frappe.ui.form.on("BOM", {
    setup(frm) {
        set_custom_sales_order_query(frm);
    },

    refresh(frm) {
        set_custom_sales_order_query(frm);
        update_bom_fields(frm);

        if (
            frm.doc.docstatus === 1 &&
            cint(frm.doc.custom_custom_production_bom)
        ) {
            refresh_fg_balance_panel(frm);

            // Replace ERPNext's standard Work Order button.
            frm.page.remove_inner_button(__("Work Order"), __("Create"));

            frm.add_custom_button(
                __("Work Order"),
                () => open_custom_production_dialog(frm),
                __("Create")
            );
        } else if (frm.fields_dict.custom_fg_balance_html) {
            frm.fields_dict.custom_fg_balance_html.$wrapper.empty();
        }
    },

    custom_custom_production_bom(frm) {
        update_bom_fields(frm);
        set_custom_sales_order_query(frm);
    },

    custom_sales_order(frm) {
        if (
            frm.doc.docstatus === 1 &&
            cint(frm.doc.custom_custom_production_bom)
        ) {
            refresh_fg_balance_panel(frm);
        }
    }
});


// ============================================================
// Custom Production BOM field behaviour
// ============================================================

function update_bom_fields(frm) {
    const is_custom = cint(frm.doc.custom_custom_production_bom) === 1;

    frm.set_df_property("item", "reqd", is_custom ? 0 : 1);
    frm.toggle_reqd("item", !is_custom);

    frm.set_df_property("quantity", "reqd", 1);
    frm.toggle_reqd("quantity", true);

    frm.refresh_field("item");
    frm.refresh_field("quantity");
}


// ============================================================
// Sales Order Link filter
// ============================================================

function set_custom_sales_order_query(frm) {
    if (!frm.fields_dict.custom_sales_order) {
        return;
    }

    frm.set_query("custom_sales_order", function () {
        return {
            query: "bom.api.search_available_custom_production_sales_orders",
            filters: {
                current_bom: frm.doc.name || ""
            }
        };
    });
}


// ============================================================
// Refresh and display Sales Order Finished Good balances
// ============================================================

function refresh_fg_balance_panel(frm) {
    if (!frm.fields_dict.custom_fg_balance_html) {
        return;
    }

    if (
        !frm.doc.name ||
        !frm.doc.custom_sales_order ||
        frm.doc.docstatus !== 1 ||
        !cint(frm.doc.custom_custom_production_bom)
    ) {
        frm.fields_dict.custom_fg_balance_html.$wrapper.empty();
        return;
    }

    frappe.call({
        method: "bom.api.get_production_order_data",
        args: {
            bom_no: frm.doc.name
        },
        callback(r) {
            if (r.message) {
                render_fg_balance_panel(frm, r.message.fg_items || []);
            }
        }
    });
}


function render_fg_balance_panel(frm, items) {
    const field = frm.fields_dict.custom_fg_balance_html;

    if (!field) {
        return;
    }

    const wrapper = field.$wrapper;

    if (!items || !items.length) {
        wrapper.html(
            `<p class="text-muted">${__("No Sales Order Finished Goods found.")}</p>`
        );
        return;
    }

    let html = `
        <div class="table-responsive">
            <table class="table table-bordered table-hover">
                <thead>
                    <tr>
                        <th>${__("Finished Good")}</th>
                        <th>${__("Ordered Qty")}</th>
                        <th>${__("Reserved Qty")}</th>
                        <th>${__("Produced Qty")}</th>
                        <th>${__("Available Balance")}</th>
                        <th>${__("Status")}</th>
                    </tr>
                </thead>
                <tbody>
    `;

    items.forEach(fg => {
        const balance = flt(fg.balance_qty);
        const uom = frappe.utils.escape_html(fg.stock_uom || fg.uom || "");
        const status = balance > 0
            ? `<span class="text-success">${__("Available")}</span>`
            : `<span class="text-muted">${__("Fully Allocated")}</span>`;

        html += `
            <tr>
                <td>
                    <strong>${frappe.utils.escape_html(fg.item_code || "")}</strong>
                    <div class="text-muted small">
                        ${frappe.utils.escape_html(fg.item_name || "")}
                    </div>
                </td>
                <td>${frappe.format(fg.ordered_stock_qty, { fieldtype: "Float" })} ${uom}</td>
                <td>${frappe.format(fg.reserved_qty, { fieldtype: "Float" })} ${uom}</td>
                <td>${frappe.format(fg.produced_qty, { fieldtype: "Float" })} ${uom}</td>
                <td><strong>${frappe.format(balance, { fieldtype: "Float" })} ${uom}</strong></td>
                <td>${status}</td>
            </tr>
        `;
    });

    html += `
                </tbody>
            </table>
        </div>
        <p class="text-muted small">
            ${__("Available Balance = Ordered Stock Qty - Quantity Reserved by active Work Orders.")}
        </p>
    `;

    wrapper.html(html);
}


// ============================================================
// Fetch Sales Order Finished Goods and Custom BOM Raw Materials
// ============================================================

function open_custom_production_dialog(frm) {
    frappe.call({
        method: "bom.api.get_production_order_data",
        args: {
            bom_no: frm.doc.name
        },
        freeze: true,
        freeze_message: __("Loading production data..."),

        callback(r) {
            if (r.message) {
                show_combined_production_dialog(frm, r.message);
            }
        }
    });
}


// ============================================================
// Create combined Work Order dialog
// ============================================================

function show_combined_production_dialog(frm, data) {
    let dialog;

    const fields = [];

    // Keep the original array index because fieldnames and RM allocations
    // are stored against that index throughout this dialog.
    const available_fg_items = (data.fg_items || [])
        .map((fg, index) => ({
            ...fg,
            _dialog_index: index
        }))
        .filter(fg => flt(fg.balance_qty) > 0);

    if (!available_fg_items.length) {
        frappe.msgprint(
            __("All Finished Goods are already allocated to active Work Orders.")
        );
        return;
    }

    available_fg_items.forEach(fg => {
        const index = fg._dialog_index;
        const remaining = flt(fg.balance_qty);

        const rm_field = `rm_select_${index}`;
        const html_field = `rm_qty_html_${index}`;
        const preview_field = `allocation_preview_${index}`;

        const model_no = fg.model_number || fg.custom_model_no;
        const fg_display_name = model_no
            ? `${model_no} - ${fg.item_name || fg.item_code}`
            : (fg.item_name || fg.item_code);

        fields.push({
            fieldtype: "Section Break",
            label: fg_display_name
        });

        fields.push({
            fieldtype: "Check",
            fieldname: `select_fg_${index}`,
            label: __("Select Finished Good"),

            onchange() {
                update_rm_bom_availability(dialog, data);
                update_fg_balance_preview(
                    dialog,
                    index,
                    remaining,
                    fg.stock_uom || fg.uom
                );
            }
        });

        fields.push({
            fieldtype: "Float",
            fieldname: `fg_qty_${index}`,
            label: `Production Quantity (${fg.stock_uom || fg.uom})`,
            default: 0,

            onchange() {
                update_rm_bom_availability(dialog, data);
                update_fg_balance_preview(
                    dialog,
                    index,
                    remaining,
                    fg.stock_uom || fg.uom
                );
            }
        });

        fields.push({
            fieldtype: "Float",
            fieldname: `remaining_${index}`,
            label: __("Available Balance Before This Work Order"),
            default: remaining,
            read_only: 1
        });

        fields.push({
            fieldtype: "HTML",
            fieldname: preview_field
        });

        fields.push({
            fieldtype: "MultiSelectList",
            fieldname: rm_field,
            label: `Select Raw Materials for ${fg.item_code}`,

            get_data(txt) {
                const search = (txt || "").toLowerCase();

                return (data.raw_materials || [])
                    .filter(rm => {
                        const value =
                            `${rm.item_code} ${rm.item_name || ""}`.toLowerCase();

                        return value.includes(search);
                    })
                    .map(rm => ({
                        value: get_rm_display_value(rm),
                        description: __("Raw Material")
                    }));
            },

            onchange() {
                render_selected_rm(dialog, data, index);
            }
        });

        fields.push({
            fieldtype: "HTML",
            fieldname: html_field
        });
    });

    dialog = new frappe.ui.Dialog({
        title: __("Create Combined Work Order"),
        size: "extra-large",
        fields: fields,

        primary_action_label: __("Create One Work Order"),

        primary_action(values) {
            const selected = [];
            let has_error = false;

            available_fg_items.forEach(fg => {
                const index = fg._dialog_index;

                if (!values[`select_fg_${index}`]) {
                    return;
                }

                const qty = flt(values[`fg_qty_${index}`]);
                const remaining = flt(fg.balance_qty);

                if (qty <= 0 || qty > remaining) {
                    frappe.msgprint(
                        __(
                            "Enter a valid production quantity for {0}. Available balance: {1} {2}.",
                            [fg.item_code, remaining, fg.stock_uom || fg.uom]
                        )
                    );

                    has_error = true;
                    return;
                }

                const selected_rm = values[`rm_select_${index}`] || [];

                if (!selected_rm.length) {
                    frappe.msgprint(
                        __("Select at least one Raw Material for {0}.", [
                            fg.item_code
                        ])
                    );

                    has_error = true;
                    return;
                }

                const wrapper = dialog.fields_dict[
                    `rm_qty_html_${index}`
                ].$wrapper;

                const raw_materials = [];

                selected_rm.forEach(rm_label => {
                    const rm = (data.raw_materials || []).find(
                        row => get_rm_display_value(row) === rm_label
                    );

                    if (!rm) {
                        frappe.msgprint(
                            __("Could not identify selected Raw Material: {0}", [
                                rm_label
                            ])
                        );

                        has_error = true;
                        return;
                    }

                    const bom_item = String(rm.bom_item);

                    const input = wrapper
                        .find("input[data-bom-item]")
                        .filter(function () {
                            return String(
                                $(this).attr("data-bom-item")
                            ) === bom_item;
                        })
                        .first();

                    const consumption = flt(input.val());

                    if (consumption <= 0) {
                        frappe.msgprint(
                            __("Enter a positive RM quantity for {0}.", [
                                get_rm_display_value(rm)
                            ])
                        );

                        has_error = true;
                        return;
                    }

                    // Check the quantity remaining in the Custom Production BOM
                    // after allocations to earlier selected FGs in this dialog.
                    const available_qty = get_available_rm_qty(
                        dialog,
                        data,
                        bom_item,
                        index
                    );

                    // API consumption is maintained per one FG unit.
                    const total_consumption = consumption * qty;

                    if (total_consumption > available_qty + 0.000001) {
                        frappe.msgprint(
                            __(
                                "Raw Material {0}: Available BOM Qty is {1}, but requested total consumption is {2}.",
                                [
                                    rm.item_code,
                                    available_qty,
                                    total_consumption
                                ]
                            )
                        );

                        has_error = true;
                        return;
                    }

                    dialog.rm_qty_values = dialog.rm_qty_values || {};
                    dialog.rm_qty_values[index] = dialog.rm_qty_values[index] || {};
                    dialog.rm_qty_values[index][bom_item] = input.val();

                    raw_materials.push({
                        bom_item: rm.bom_item,
                        qty: consumption
                    });
                });

                if (raw_materials.length) {
                    selected.push({
                        sales_order_item: fg.sales_order_item,
                        item_code: fg.item_code,
                        qty: qty,
                        raw_materials: raw_materials
                    });
                }
            });

            if (has_error) {
                return;
            }

            if (!selected.length) {
                frappe.msgprint(
                    __("Please select at least one FG item.")
                );
                return;
            }

            dialog.hide();
            create_custom_work_orders(frm, selected);
        }
    });

    // Store RM quantities separately for every FG section.
    dialog.rm_qty_values = {};

    dialog.show();

    // Render an initial remaining-balance preview for each visible FG.
    available_fg_items.forEach(fg => {
        update_fg_balance_preview(
            dialog,
            fg._dialog_index,
            flt(fg.balance_qty),
            fg.stock_uom || fg.uom
        );
    });
}


// ============================================================
// Dynamic FG remaining-balance preview
// ============================================================

function update_fg_balance_preview(dialog, index, available, uom) {
    if (!dialog || !dialog.fields_dict[`allocation_preview_${index}`]) {
        return;
    }

    const selected = !!dialog.get_value(`select_fg_${index}`);
    const qty = flt(dialog.get_value(`fg_qty_${index}`));
    const after_qty = selected ? Math.max(0, flt(available) - qty) : flt(available);
    const over_limit = selected && qty > flt(available);

    const message = over_limit
        ? `<span class="text-danger">${__("Entered quantity exceeds available balance.")}</span>`
        : `<span class="text-success">${__("Balance after this Work Order:")} <strong>${frappe.format(after_qty, { fieldtype: "Float" })} ${frappe.utils.escape_html(uom || "")}</strong></span>`;

    dialog.fields_dict[`allocation_preview_${index}`].$wrapper.html(
        `<div class="small" style="margin: 4px 0 12px 0;">${message}</div>`
    );
}


// ============================================================
// Raw Material display label
// ============================================================

function get_rm_display_value(rm) {
    return `${rm.item_code} - ${rm.item_name || ""}`.trim();
}


// ============================================================
// Calculate remaining BOM Raw Material quantity for current FG
// Only allocations from earlier selected FGs are deducted.
// ============================================================

function get_available_rm_qty(dialog, data, bom_item, fg_index) {
    const rm = (data.raw_materials || []).find(
        row => String(row.bom_item) === String(bom_item)
    );

    if (!rm) {
        return 0;
    }

    const master_qty = flt(rm.master_qty);
    let allocated_qty = 0;

    for (let index = 0; index < fg_index; index++) {
        // Some Finished Goods may be hidden because their Sales Order
        // quantity is already fully allocated. They have no dialog fields.
        if (!dialog.fields_dict[`select_fg_${index}`]) {
            continue;
        }

        // Only earlier Finished Goods selected for this Work Order reserve RM.
        if (!dialog.get_value(`select_fg_${index}`)) {
            continue;
        }

        const selected_rm = dialog.get_value(`rm_select_${index}`) || [];
        if (!selected_rm.includes(get_rm_display_value(rm))) {
            continue;
        }

        const previous_per_fg = flt(
            dialog.rm_qty_values?.[index]?.[String(bom_item)]
        );
        const previous_fg_qty = flt(
            dialog.get_value(`fg_qty_${index}`)
        );

        allocated_qty += previous_per_fg * previous_fg_qty;
    }

    // Quantity available BEFORE the current FG's planned consumption.
    return Math.max(0, master_qty - allocated_qty);
}


// Calculate the quantity used by the current FG section.
function get_current_fg_rm_allocation(dialog, bom_item, fg_index) {
    if (!dialog.get_value(`select_fg_${fg_index}`)) {
        return 0;
    }

    const consumption_per_fg = flt(
        dialog.rm_qty_values?.[fg_index]?.[String(bom_item)]
    );
    const production_qty = flt(
        dialog.get_value(`fg_qty_${fg_index}`)
    );

    return consumption_per_fg * production_qty;
}


// ============================================================
// Refresh available BOM quantities in every FG section
// ============================================================

function update_rm_bom_availability(dialog, data) {
    if (!dialog || !dialog.fields_dict) {
        return;
    }

    (data.fg_items || []).forEach((fg, index) => {
        const html_field = `rm_qty_html_${index}`;
        const field = dialog.fields_dict[html_field];

        // This FG may be fully allocated and therefore hidden.
        if (!field) {
            return;
        }

        const wrapper = field.$wrapper;

        wrapper.find(".bom-available-qty").each(function () {
            const bom_item = String($(this).attr("data-bom-item"));

            // First deduct allocations from earlier selected FGs.
            const available_before_current = get_available_rm_qty(
                dialog,
                data,
                bom_item,
                index
            );

            // Then deduct this FG's own planned consumption.
            // Consumption per FG unit * Work Order production quantity.
            const current_allocation = get_current_fg_rm_allocation(
                dialog,
                bom_item,
                index
            );

            const available_after_current = Math.max(
                0,
                available_before_current - current_allocation
            );

            // Show the remaining BOM quantity after the current FG allocation.
            $(this).text(flt(available_after_current, 3));

            // The maximum per-unit consumption is based on the quantity
            // available BEFORE this FG's own allocation.
            const fg_qty = flt(dialog.get_value(`fg_qty_${index}`));
            const max_per_fg = fg_qty > 0
                ? available_before_current / fg_qty
                : "";

            wrapper.find("input[data-bom-item]").filter(function () {
                return String($(this).attr("data-bom-item")) === bom_item;
            }).attr("max", max_per_fg);
        });
    });
}



// ============================================================
// Render selected Raw Material quantity inputs
// ============================================================

function render_selected_rm(dialog, data, fg_index) {
    const fieldname = `rm_select_${fg_index}`;
    const html_field = `rm_qty_html_${fg_index}`;

    const selected = dialog.get_value(fieldname) || [];
    const wrapper = dialog.fields_dict[html_field].$wrapper;

    dialog.rm_qty_values = dialog.rm_qty_values || {};
    dialog.rm_qty_values[fg_index] =
        dialog.rm_qty_values[fg_index] || {};

    const saved_values = dialog.rm_qty_values[fg_index];

    // Preserve values already entered before the RM selection changed.
    wrapper.find("input[data-bom-item]").each(function () {
        const bom_item = String(
            $(this).attr("data-bom-item")
        );

        saved_values[bom_item] = $(this).val();
    });

    if (!selected.length) {
        wrapper.html(
            `<p class="text-muted">
                ${__("Select Raw Materials to enter consumption quantities.")}
            </p>`
        );

        update_rm_bom_availability(dialog, data);
        return;
    }

    let html = `
        <div class="table-responsive">
            <table class="table table-bordered">
                <thead>
                    <tr>
                        <th>${__("Raw Material")}</th>
                        <th>${__("Available BOM Qty")}</th>
                        <th>${__("UOM")}</th>
                        <th>${__("Consumption per FG Unit")}</th>
                    </tr>
                </thead>
                <tbody>
    `;

    selected.forEach(rm_label => {
        const rm = (data.raw_materials || []).find(
            row => get_rm_display_value(row) === rm_label
        );

        if (!rm) {
            return;
        }

        const bom_item = String(rm.bom_item);

        const available = get_available_rm_qty(
            dialog,
            data,
            bom_item,
            fg_index
        );

        const fg_qty = flt(
            dialog.get_value(`fg_qty_${fg_index}`)
        );

        const max_per_fg = fg_qty > 0
            ? available / fg_qty
            : "";

        const entered_qty = Object.prototype.hasOwnProperty.call(
            saved_values,
            bom_item
        )
            ? saved_values[bom_item]
            : "";

        html += `
            <tr>
                <td>
                    ${frappe.utils.escape_html(rm.item_code)}
                    - ${frappe.utils.escape_html(rm.item_name || "")}
                </td>

                <td
                    class="bom-available-qty"
                    data-bom-item="${frappe.utils.escape_html(bom_item)}"
                >
                    ${flt(available, 3)}
                </td>

                <td>
                    ${frappe.utils.escape_html(
                        rm.uom || rm.stock_uom || ""
                    )}
                </td>

                <td>
                    <input
                        type="number"
                        min="0"
                        step="any"
                        ${max_per_fg !== "" ? `max="${max_per_fg}"` : ""}
                        class="form-control"
                        data-bom-item="${frappe.utils.escape_html(bom_item)}"
                        value="${frappe.utils.escape_html(String(entered_qty))}"
                        placeholder="${__("Enter Qty")}"
                    >
                </td>
            </tr>
        `;
    });

    html += `
                </tbody>
            </table>
        </div>

        <p class="text-muted small">
            ${__(
                "Available BOM Qty shows the balance after this Finished Good allocation. Total allocation = Consumption per FG Unit × Production Quantity."
            )}
        </p>
    `;

    wrapper.html(html);

    // Save changes independently for this FG.
    wrapper.find("input[data-bom-item]").on("input", function () {
        const bom_item = String(
            $(this).attr("data-bom-item")
        );

        saved_values[bom_item] = $(this).val();

        // Update this FG and every later FG section immediately.
        update_rm_bom_availability(dialog, data);
    });

    update_rm_bom_availability(dialog, data);
}


// ============================================================
// Create ONE combined draft Work Order
// ============================================================

function create_custom_work_orders(frm, selected) {
    frappe.call({
        method: "bom.api.create_production_work_orders",

        args: {
            bom_no: frm.doc.name,
            production_data: JSON.stringify(selected)
        },

        freeze: true,
        freeze_message: __("Creating one combined draft Work Order..."),

        callback(r) {
            if (!r.message || !r.message.work_order) {
                return;
            }

            const result = r.message;

            const work_order_url =
                `/app/work-order/${encodeURIComponent(result.work_order)}`;

            let html = `
                <p>
                    ${__("One combined draft Work Order was created successfully.")}
                </p>

                <p>
                    <b>${__("Work Order")}:</b>
                    <a href="${work_order_url}">
                        ${frappe.utils.escape_html(result.work_order)}
                    </a>
                </p>

                <p>
                    <b>${__("Finished Goods")}:</b>
                    ${result.finished_goods_count}
                </p>

                <p>
                    <b>${__("Combined Raw Material Rows")}:</b>
                    ${result.raw_material_count}
                </p>

                <table class="table table-bordered">
                    <thead>
                        <tr>
                            <th>${__("Finished Item")}</th>
                            <th>${__("Quantity")}</th>
                            <th>${__("Sales Order Item")}</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            (result.finished_goods || []).forEach(fg => {
                html += `
                    <tr>
                        <td>${frappe.utils.escape_html(fg.item_code)}</td>
                        <td>
                            ${fg.qty}
                            ${frappe.utils.escape_html(fg.stock_uom || "")}
                        </td>
                        <td>
                            ${frappe.utils.escape_html(fg.sales_order_item || "")}
                        </td>
                    </tr>
                `;
            });

            html += `
                    </tbody>
                </table>
            `;

            frappe.msgprint({
                title: __("Combined Work Order Created"),
                indicator: "green",
                message: html
            });

            frm.reload_doc();
        }
    });
}
