/** @odoo-module **/

import { today } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { DateTimeField, dateField } from "@web/views/fields/datetime/datetime_field";

export class ProjectopsDynamicMinDateField extends DateTimeField {
    static props = {
        ...DateTimeField.props,
        minDateField: { type: String, optional: true },
        additionalMinDateField: { type: String, optional: true },
        maxDateField: { type: String, optional: true },
        additionalMaxDateField: { type: String, optional: true },
    };

    parseLimitDate(value) {
        if (value === this.props.maxDate && this.props.maxDateField) {
            const maxDates = [this.props.maxDateField, this.props.additionalMaxDateField]
                .map((fieldName) => fieldName && this.props.record.data[fieldName])
                .filter(Boolean);
            return maxDates.length ? maxDates.reduce((earlier, date) => date < earlier ? date : earlier) : null;
        }
        const todayDt = today();
        let minDate = todayDt;
        for (const fieldName of [this.props.minDateField, this.props.additionalMinDateField]) {
            const refDate = fieldName && this.props.record.data[fieldName];
            if (refDate && refDate > minDate) {
                minDate = refDate;
            }
        }
        const defaultMinDate = super.parseLimitDate(value);
        return defaultMinDate && defaultMinDate > minDate ? defaultMinDate : minDate;
    }
}

export const projectopsDynamicMinDateField = {
    ...dateField,
    component: ProjectopsDynamicMinDateField,
    extractProps: (fieldInfo, dynamicInfo) => ({
        ...dateField.extractProps(fieldInfo, dynamicInfo),
        minDateField: fieldInfo.options.min_date_field,
        additionalMinDateField: fieldInfo.options.additional_min_date_field,
        maxDateField: fieldInfo.options.max_date_field,
        additionalMaxDateField: fieldInfo.options.additional_max_date_field,
    }),
};

registry.category("fields").add("projectops_dynamic_min_date", projectopsDynamicMinDateField);
