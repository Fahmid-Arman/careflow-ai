import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { Select } from '../../components/ui/Select'
import { QUEUE_STATE_OPTIONS } from './queueMeta'
import type { Department, ServiceLane } from '../../api/types'

export interface QueueFilterValues {
  department: string
  service_lane: string
  state: string
}

interface QueueFiltersProps {
  departments: Department[]
  serviceLanes: ServiceLane[]
  values: QueueFilterValues
  onChange: (name: keyof QueueFilterValues, value: string) => void
  onClear: () => void
}

export function QueueFilters({
  departments,
  serviceLanes,
  values,
  onChange,
  onClear,
}: QueueFiltersProps) {
  const hasActiveFilter = Boolean(
    values.department || values.service_lane || values.state,
  )

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end">
      <Field label="Department" htmlFor="filter-department">
        <Select
          id="filter-department"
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

      <Field label="Service lane" htmlFor="filter-service-lane">
        <Select
          id="filter-service-lane"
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

      <Field label="Queue state" htmlFor="filter-state">
        <Select
          id="filter-state"
          value={values.state}
          onChange={(event) => onChange('state', event.target.value)}
        >
          <option value="">Active queue</option>
          {QUEUE_STATE_OPTIONS.map((option) => (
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
