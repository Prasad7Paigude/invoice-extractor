import { describe, it, expect } from 'vitest'
import { toCssPercent, defaultSourceMappingAdapter } from './adapter'
import type { GroundingReport } from '../types/invoice'

describe('toCssPercent', () => {
  it('converts normalized bbox to percentages', () => {
    expect(toCssPercent([0.1, 0.2, 0.3, 0.4])).toEqual({
      left: '10%',
      top: '20%',
      width: '20%',
      height: '20%',
    })
  })

  it('returns null for invalid bbox', () => {
    expect(toCssPercent([0.5, 0.5, 0.4, 0.6])).toBeNull()
    expect(toCssPercent(null as any)).toBeNull()
  })

  it('clamps out-of-range values', () => {
    const r = toCssPercent([-0.1, 0.2, 1.2, 0.4])
    expect(r?.left).toBe('0%')
    expect(r?.width).toBe('100%')
  })
})

describe('defaultSourceMappingAdapter', () => {
  it('reports unavailable for null report', () => {
    expect(defaultSourceMappingAdapter.isAvailable(null)).toBe(false)
  })

  it('getFieldSource returns null for null report', () => {
    expect(defaultSourceMappingAdapter.getFieldSource(null, 'seller.gstin')).toBeNull()
  })

  const report: GroundingReport = {
    fields: {
      'seller.gstin': { value: '27ABCDE', page: 1, bbox: [0.1, 0.2, 0.3, 0.25], status: 'matched', method: 'exact', matched_text: '27ABCDE', candidates: 1 },
    },
    summary: { matched: 1, unmatched: 0, ambiguous: 0, not_found: 0, total: 1 },
    algorithm_version: 'grounding-v1',
  }

  it('reports available when fields exist', () => {
    expect(defaultSourceMappingAdapter.isAvailable(report)).toBe(true)
  })

  it('getFieldSource returns location', () => {
    const src = defaultSourceMappingAdapter.getFieldSource(report, 'seller.gstin', '27ABCDE')
    expect(src?.locations[0].page).toBe(1)
    expect(src?.locations[0].bbox).toEqual([0.1, 0.2, 0.3, 0.25])
  })
})