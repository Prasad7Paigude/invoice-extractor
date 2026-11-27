import type {
  ExtractionResponse,
  HealthResponse,
  UploadResponse,
} from '../types/invoice'
import { api } from './api'

export async function checkHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>('/health')
  return data
}

export async function uploadInvoice(file: File, ocrLanguage?: string): Promise<UploadResponse> {
  const form = new FormData()
  form.append('file', file)
  const params = ocrLanguage ? { ocr_language: ocrLanguage } : undefined
  const { data } = await api.post<UploadResponse>('/invoices/upload', form, {
    params,
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function extractInvoice(documentId: string, model?: string): Promise<ExtractionResponse> {
  const { data } = await api.post<ExtractionResponse>(`/invoices/${documentId}/extract`, null, {
    params: model ? { model } : undefined,
  })
  return data
}

export async function getResults(documentId: string): Promise<UploadResponse> {
  const { data } = await api.get<UploadResponse>(`/invoices/${documentId}/results`)
  return data
}

export function getFileUrl(documentId: string): string {
  const base = import.meta.env.VITE_API_BASE_URL ?? '/api'
  return `${base}/invoices/${documentId}/file`
}