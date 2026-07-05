import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { Select } from '../../components/ui/Select'
import { STEP_STATUS_OPTIONS, STEP_TYPE_OPTIONS } from './flowMeta'
import type { Department } from '../../api/types'

export interface FlowFilterValues {
  status: string
  department: string
  step_type: string
}

interface FlowBoardFiltersProps {
  departments: Department[]
  values: FlowFilterValues
  onChange: (name: keyof FlowFilterValues, value: string) => void
  onClear: () => void
}

export function FlowBoardFilters({
  departments,
  values,
  onChange,
  onClear,
}: FlowBoardFiltersProps) {
  const hasActiveFilter = Boolean(
    values.status || values.department || values.step_type,
  )

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
      <Field label="Status" htmlFor="flow-filter-status">
        <Select
          id="flow-filter-status"
          value={values.status}
          onChange={(event) => onChange('status', event.target.value)}
        >
          <option value="">All statuses</option>
          {STEP_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </Field>

      <Field label="Department" htmlFor="flow-filter-department">
        <Select
          id="flow-filter-department"
          value={values.department}
          onChange={(event) => onChange('department', event.target.value)}
        >
          <option value="">All departments</option>
          {departments.map((department) => (
            <option key={department.id} value={String(department.id)}>
              {department.name}
            </option>
          ))}
        </Select>
      </Field>

      <Field label="Step type" htmlFor="flow-filter-step-type">
        <Select
          id="flow-filter-step-type"
          value={values.step_type}
          onChange={(event) => onChange('step_type', event.target.value)}
        >
          <option value="">All step types</option>
          {STEP_TYPE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </Field>

      <Button
        variant="ghost"
        onClick={onClear}
        disabled={!hasActiveFilter}
        className="justify-self-start"
      >
        Clear filters
      </Button>
    </div>
  )
}
