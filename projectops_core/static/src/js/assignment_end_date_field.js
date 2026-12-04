/** @odoo-module **/

import { today } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { DateTimeField, dateField } from "@web/views/fields/datetime/datetime_field";

export class ProjectopsDynamicMinDateField extends DateTimeField {
    static props = {
        ...DateTimeField.props,
        minDateField: { type: String, optional: true },
    };

    parseLimitDate(value) {
        if (this.props.minDateField) {
            const refDate = this.props.record.data[this.props.minDateField];
            if (refDate) {
                const todayDt = today();
                return refDate > todayDt ? refDate : todayDt;
            }
        }
        return super.parseLimitDate(value);
    }
}

export const projectopsDynamicMinDateField = {
    ...dateField,
    component: ProjectopsDynamicMinDateField,
    extractProps: (fieldInfo, dynamicInfo) => ({
        ...dateField.extractProps(fieldInfo, dynamicInfo),
        minDateField: fieldInfo.options.min_date_field,
    }),
};

registry.category("fields").add("projectops_dynamic_min_date", projectopsDynamicMinDateField);
