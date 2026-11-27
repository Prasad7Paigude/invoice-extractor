import type { GroundingReport } from '../types/invoice'
import type { FieldSource, SourceLocation, SourceMappingAdapter } from './types'
import { groundingToFieldSource } from './types'

export class GroundingSourceMappingAdapter implements SourceMappingAdapter {
  isAvailable(report: GroundingReport | null): boolean {
    return !!report && Object.keys(report.fields).length > 0
  }

  getFieldSource(report: GroundingReport | null, fieldPath: string, value: string | null = null): FieldSource | null {
    return groundingToFieldSource(report, fieldPath, value)
  }

  getAllSources(report: GroundingReport | null): FieldSource[] {
    if (!report) return []
    return Object.keys(report.fields).map((path) => groundingToFieldSource(report, path) as FieldSource)
  }
}

export const defaultSourceMappingAdapter = new GroundingSourceMappingAdapter()

export function toCssPercent(bbox: [number, number, number, number] | null): {
  left: string
  top: string
  width: string
  height: string
} | null {
  if (!bbox) return null
  const [x1, y1, x2, y2] = bbox
  // Defensive normalization: clamp to [0,1]. Never invent coordinates.
  const clamp = (n: number) => Math.min(1, Math.max(0, n))
  const a = clamp(x1)
  const b = clamp(y1)
  const c = clamp(x2)
  const d = clamp(y2)
  if (!(a < c && b < d)) return null
  return {
    left: `${a * 100}%`,
    top: `${b * 100}%`,
    width: `${(c - a) * 100}%`,
    height: `${(d - b) * 100}%`,
  }
}

export type { SourceLocation }