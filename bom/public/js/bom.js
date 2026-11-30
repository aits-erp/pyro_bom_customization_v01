
frappe.ui.form.on("BOM", {
    refresh(frm) {
        update_bom_fields(frm);

        if (
            frm.doc.docstatus === 1 &&
            cint(frm.doc.custom_custom_production_bom)
        ) {
            // Replace the standard Work Order button.
            frm.page.remove_inner_button(__("Work Order"), __("Create"));

            frm.add_custom_button(
                __("Work Order"),
                () => open_custom_production_dialog(frm),
                __("Create")
            );
        }
    },

    custom_custom_production_bom(frm) {
        update_bom_fields(frm);
    }
});


// ============================================================
// Update Custom Production BOM fields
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
// Create production dialog
// ============================================================

function show_combined_production_dialog(frm, data) {
    let dialog;

    const fields = [];

    data.fg_items.forEach((fg, index) => {
        const remaining = flt(
            fg.ordered_qty - fg.produced_qty - fg.work_order_qty
        );

        const rm_field = `rm_select_${index}`;
        const html_field = `rm_qty_html_${index}`;

        const fg_display_name = fg.custom_model_no
            ? `${fg.custom_model_no} - ${fg.item_name || fg.item_code}`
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
            }
        });

        fields.push({
            fieldtype: "Float",
            fieldname: `fg_qty_${index}`,
            label: `Production Quantity (${fg.stock_uom || fg.uom})`,
            default: 0,

            onchange() {
                update_rm_bom_availability(dialog, data);
            }
        });

        fields.push({
            fieldtype: "Data",
            fieldname: `remaining_${index}`,
            label: __("Remaining Sales Order Quantity"),
            default: remaining,
            read_only: 1
        });

        fields.push({
            fieldtype: "MultiSelectList",
            fieldname: rm_field,
            label: `Select Raw Materials for ${fg.item_code}`,

            get_data(txt) {
                const search = (txt || "").toLowerCase();

                return data.raw_materials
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

            data.fg_items.forEach((fg, index) => {
                if (!values[`select_fg_${index}`]) {
                    return;
                }

                const qty = flt(values[`fg_qty_${index}`]);

                const remaining = flt(
                    fg.ordered_qty - fg.produced_qty - fg.work_order_qty
                );

                if (qty <= 0 || qty > remaining) {
                    frappe.msgprint(
                        __(
                            "Enter a valid production quantity for {0}. Remaining quantity: {1}",
                            [fg.item_code, remaining]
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
                    const rm = data.raw_materials.find(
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

                    // Available quantity after allocations to previous FGs.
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

                    // Save the current FG-specific consumption.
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
}


// ============================================================
// Raw Material display label
// ============================================================

function get_rm_display_value(rm) {
    return `${rm.item_code} - ${rm.item_name || ""}`.trim();
}


// ============================================================
// Calculate remaining BOM quantity for the current FG
// Only allocations from earlier selected FGs are deducted.
// ============================================================

function get_available_rm_qty(dialog, data, bom_item, fg_index) {
    const rm = data.raw_materials.find(
        row => String(row.bom_item) === String(bom_item)
    );

    if (!rm) {
        return 0;
    }

    const master_qty = flt(rm.master_qty);

    let allocated_qty = 0;

    for (let index = 0; index < fg_index; index++) {
        // Only selected earlier Finished Goods consume allocation.
        if (!dialog.get_value(`select_fg_${index}`)) {
            continue;
        }

        const selected_rm =
            dialog.get_value(`rm_select_${index}`) || [];

        const rm_selected = selected_rm.includes(
            get_rm_display_value(rm)
        );

        if (!rm_selected) {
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

    return Math.max(0, master_qty - allocated_qty);
}


// ============================================================
// Refresh available BOM quantities in every FG section
// ============================================================

function update_rm_bom_availability(dialog, data) {
    if (!dialog || !dialog.fields_dict) {
        return;
    }

    data.fg_items.forEach((fg, index) => {
        const html_field = `rm_qty_html_${index}`;

        const field = dialog.fields_dict[html_field];

        if (!field) {
            return;
        }

        const wrapper = field.$wrapper;

        wrapper.find(".bom-available-qty").each(function () {
            const bom_item = String(
                $(this).attr("data-bom-item")
            );

            const available = get_available_rm_qty(
                dialog,
                data,
                bom_item,
                index
            );

            // Show remaining BOM quantity.
            $(this).text(flt(available, 3));

            const fg_qty = flt(
                dialog.get_value(`fg_qty_${index}`)
            );

            // Maximum consumption per one FG unit.
            const max_per_fg = fg_qty > 0
                ? available / fg_qty
                : "";

            wrapper.find("input[data-bom-item]").filter(function () {
                return String(
                    $(this).attr("data-bom-item")
                ) === bom_item;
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
        const rm = data.raw_materials.find(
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
                        value="${frappe.utils.escape_html(
                            String(entered_qty)
                        )}"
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
                "Available BOM Qty is reduced by allocations to earlier selected Finished Goods. Consumption is entered per one FG unit."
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

        // Update the available quantity in later FG sections.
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
                    ${__(
                        "One combined draft Work Order was created successfully."
                    )}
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
                        <td>
                            ${frappe.utils.escape_html(fg.item_code)}
                        </td>

                        <td>
                            ${fg.qty}
                            ${frappe.utils.escape_html(fg.stock_uom || "")}
                        </td>

                        <td>
                            ${frappe.utils.escape_html(
                                fg.sales_order_item || ""
                            )}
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
// #hi