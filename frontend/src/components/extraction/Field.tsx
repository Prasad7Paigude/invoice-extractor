import { cn } from '../../lib/utils'
import type { FieldGrounding, GroundingStatus } from '../../types/invoice'

interface FieldProps {
  label: string
  value: string | number | boolean | null | undefined
  fieldPath?: string
  grounding?: FieldGrounding | null
  selected?: boolean
  onSelect?: (fieldPath: string) => void
  className?: string
}

function statusColor(status: GroundingStatus | undefined) {
  switch (status) {
    case 'matched':
      return 'bg-emerald-100 text-emerald-700'
    case 'ambiguous':
      return 'bg-amber-100 text-amber-700'
    case 'unmatched':
      return 'bg-orange-100 text-orange-700'
    case 'not_found':
      return 'bg-slate-100 text-slate-500'
    default:
      return 'bg-slate-100 text-slate-500'
  }
}

export function Field({ label, value, fieldPath, grounding, selected, onSelect, className }: FieldProps) {
  const display =
    value === null || value === undefined || value === ''
      ? '—'
      : typeof value === 'boolean'
        ? value
          ? 'Yes'
          : 'No'
        : String(value)

  const clickable = !!fieldPath && !!onSelect

  return (
    <div
      data-field-path={fieldPath}
      className={cn(
        'flex flex-col gap-0.5 rounded-md border border-transparent px-2 py-1.5',
        clickable && 'cursor-pointer hover:bg-slate-50',
        selected && 'border-slate-300 bg-slate-100',
        className,
      )}
      onClick={() => fieldPath && onSelect?.(fieldPath)}
      role={clickable ? 'button' : undefined}
      tabIndex={clickable ? 0 : undefined}
      onKeyDown={(e) => {
        if (clickable && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault()
          fieldPath && onSelect?.(fieldPath)
        }
      }}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</span>
        {grounding && (
          <span className={cn('rounded-full px-1.5 py-0.5 text-[10px] font-medium', statusColor(grounding.status))}>
            {grounding.status}
          </span>
        )}
      </div>
      <span className="break-words text-sm text-slate-900">{display}</span>
      {grounding?.matched_text && grounding.status !== 'matched' ? null : null}
    </div>
  )
}