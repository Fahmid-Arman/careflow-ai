import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { Select } from '../../components/ui/Select'
import { VISIT_STATUS_OPTIONS } from './visitMeta'
import type { Department, ServiceLane } from '../../api/types'

export interface VisitFilterValues {
  status: string
  department: string
  service_lane: string
}

interface VisitFiltersProps {
  departments: Department[]
  serviceLanes: ServiceLane[]
  values: VisitFilterValues
  onChange: (name: keyof VisitFilterValues, value: string) => void
  onClear: () => void
}

export function VisitFilters({
  departments,
  serviceLanes,
  values,
  onChange,
  onClear,
}: VisitFiltersProps) {
  const hasActiveFilter = Boolean(
    values.status || values.department || values.service_lane,
  )

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
      <Field label="Status" htmlFor="visit-filter-status">
        <Select
          id="visit-filter-status"
          value={values.status}
          onChange={(event) => onChange('status', event.target.value)}
        >
          <option value="">All statuses</option>
          {VISIT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      </Field>

      <Field label="Department" htmlFor="visit-filter-department">
        <Select
          id="visit-filter-department"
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

      <Field label="Service lane" htmlFor="visit-filter-service-lane">
        <Select
          id="visit-filter-service-lane"
          value={values.service_lane}
          onChange={(event) => onChange('service_lane', event.target.value)}
        >
          <option value="">All lanes</option>
          {serviceLanes.map((lane) => (
            <option key={lane.id} value={String(lane.id)}>
              {lane.name}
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
