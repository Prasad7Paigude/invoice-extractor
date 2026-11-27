import type { FieldGrounding, GroundingReport } from '../types/invoice'

/**
 * A single source location for an extracted field.
 *
 * Coordinates are normalized [x1, y1, x2, y2] in 0-1 relative to the rendered
 * page, exactly as returned by the backend. They must NOT be treated as CSS
 * pixels; conversion happens in the overlay component.
 */
export interface SourceLocation {
  page: number
  bbox: [number, number, number, number] | null
  status: FieldGrounding['status']
  method: string | null
  matchedText: string | null
}

export interface FieldSource {
  fieldPath: string
  value: string | null
  locations: SourceLocation[]
}

/**
 * Abstraction over backend source-mapping data. The real implementation reads
 * from GroundingReport; a future Phase 4 contract can replace it without
 * changing consuming components.
 */
export interface SourceMappingAdapter {
  isAvailable(report: GroundingReport | null): boolean
  getFieldSource(report: GroundingReport | null, fieldPath: string, value?: string | null): FieldSource | null
  getAllSources(report: GroundingReport | null): FieldSource[]
}

export function groundingToFieldSource(
  report: GroundingReport | null,
  fieldPath: string,
  value: string | null = null,
): FieldSource | null {
  if (!report) return null
  const grounding = report.fields[fieldPath]
  if (!grounding) {
    return { fieldPath, value, locations: [] }
  }
  const locations: SourceLocation[] = []
  if (grounding.page != null && grounding.bbox) {
    locations.push({
      page: grounding.page,
      bbox: grounding.bbox as [number, number, number, number],
      status: grounding.status,
      method: grounding.method,
      matchedText: grounding.matched_text,
    })
  } else if (grounding.page != null) {
    locations.push({
      page: grounding.page,
      bbox: null,
      status: grounding.status,
      method: grounding.method,
      matchedText: grounding.matched_text,
    })
  }
  return { fieldPath, value: grounding.value ?? value, locations }
}