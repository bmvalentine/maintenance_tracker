import type {
  Asset,
  AssetCreateInput,
  AssetUpdateInput,
  Dashboard,
  MaintenanceRecord,
  MaintenanceSchedule,
  RecordFilters,
  RecordInput,
  RestoreResult,
  ScheduleCompleteInput,
  ScheduleInput,
  ScheduleTemplate,
  ScheduleUpdateInput,
  ServiceType,
  SpendReport,
  SystemInfo,
  User,
} from './types'

const BASE = '/api'

/**
 * Downloads are plain links rather than fetch-plus-blob: the endpoints already
 * set Content-Disposition, and the session cookie rides along on a same-origin
 * navigation, so the browser does the whole job.
 */
export const DOWNLOAD_URLS = {
  backup: `${BASE}/export/backup`,
  recordsCsv: `${BASE}/export/csv/records`,
} as const

export class ApiError extends Error {
  readonly status: number
  /** Field-level messages from FastAPI's 422 body, keyed by field name. */
  readonly fieldErrors: Record<string, string>

  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
  }

  get isUnauthorized(): boolean {
    return this.status === 401
  }
}

interface ValidationItem {
  loc?: (string | number)[]
  msg?: string
}

/**
 * FastAPI reports validation two ways: a plain string for our own raised errors,
 * and a list of per-field objects for schema failures. Flatten both into one
 * message plus an optional field map so forms can show errors inline.
 */
function parseErrorBody(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail

  if (typeof detail === 'string') {
    return new ApiError(status, detail)
  }

  if (Array.isArray(detail)) {
    const fieldErrors: Record<string, string> = {}
    const messages: string[] = []

    for (const item of detail as ValidationItem[]) {
      const msg = item.msg ?? 'Invalid value'
      messages.push(msg)
      // loc looks like ["body", "car_details", "year"]; drop the "body" prefix.
      const path = (item.loc ?? []).filter((p) => p !== 'body').join('.')
      if (path) fieldErrors[path] = msg
    }

    return new ApiError(status, messages.join('; ') || 'Validation failed', fieldErrors)
  }

  return new ApiError(status, `Request failed (${status})`)
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  params?: Record<string, unknown>,
): Promise<T> {
  const url = new URL(BASE + path, window.location.origin)
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value))
    }
  }

  let response: Response
  try {
    response = await fetch(url, {
      method,
      // The session cookie is same-origin in dev via the Vite proxy, but being
      // explicit keeps this correct if the SPA is ever served from elsewhere.
      credentials: 'include',
      headers: body === undefined ? undefined : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Could not reach the server. Is the backend running?')
  }

  if (response.status === 204) return undefined as T

  const text = await response.text()
  const parsed: unknown = text ? JSON.parse(text) : null

  if (!response.ok) throw parseErrorBody(response.status, parsed)
  return parsed as T
}

export const api = {
  auth: {
    me: () => request<User>('GET', '/auth/me'),
    login: (username: string, password: string) =>
      request<User>('POST', '/auth/login', { username, password }),
    logout: () => request<void>('POST', '/auth/logout'),
    changePassword: (current_password: string, new_password: string) =>
      request<void>('POST', '/auth/password', { current_password, new_password }),
    updateDisplayName: (display_name: string) =>
      request<User>('PATCH', '/auth/me', { display_name }),
    users: () => request<User[]>('GET', '/auth/users'),
  },

  system: {
    info: () => request<SystemInfo>('GET', '/system'),
  },

  dashboard: {
    get: () => request<Dashboard>('GET', '/dashboard'),
  },

  reports: {
    spend: (startDate?: string, endDate?: string) =>
      request<SpendReport>('GET', '/reports/spend', undefined, {
        start_date: startDate,
        end_date: endDate,
      }),
  },

  transfer: {
    restore: (payload: unknown) => request<RestoreResult>('POST', '/import/backup', payload),
  },

  serviceTypes: {
    list: (includeInactive = false) =>
      request<ServiceType[]>('GET', '/service-types', undefined, {
        include_inactive: includeInactive || undefined,
      }),
    create: (key: string, label: string) =>
      request<ServiceType>('POST', '/service-types', { key, label }),
    update: (id: number, changes: { label?: string; active?: boolean; sort_order?: number }) =>
      request<ServiceType>('PATCH', `/service-types/${id}`, changes),
  },

  scheduleTemplates: {
    list: (assetType = 'car') =>
      request<ScheduleTemplate[]>('GET', '/schedule-templates', undefined, {
        asset_type: assetType,
      }),
  },

  assets: {
    list: (includeArchived = false) =>
      request<Asset[]>('GET', '/assets', undefined, {
        include_archived: includeArchived || undefined,
      }),
    get: (id: number) => request<Asset>('GET', `/assets/${id}`),
    create: (input: AssetCreateInput) => request<Asset>('POST', '/assets', input),
    update: (id: number, changes: AssetUpdateInput) =>
      request<Asset>('PATCH', `/assets/${id}`, changes),
    archive: (id: number) => request<void>('DELETE', `/assets/${id}`),
    setMeterReading: (id: number, reading: number, allowDecrease = false) =>
      request<Asset>('POST', `/assets/${id}/meter-reading`, {
        reading,
        allow_decrease: allowDecrease,
      }),
  },

  records: {
    listForAsset: (assetId: number, filters: RecordFilters = {}) =>
      request<MaintenanceRecord[]>(
        'GET',
        `/assets/${assetId}/records`,
        undefined,
        filters as Record<string, unknown>,
      ),
    get: (id: number) => request<MaintenanceRecord>('GET', `/records/${id}`),
    create: (assetId: number, input: RecordInput) =>
      request<MaintenanceRecord>('POST', `/assets/${assetId}/records`, input),
    update: (id: number, changes: Partial<RecordInput>) =>
      request<MaintenanceRecord>('PATCH', `/records/${id}`, changes),
    remove: (id: number) => request<void>('DELETE', `/records/${id}`),
  },

  schedules: {
    listForAsset: (assetId: number, includeInactive = false) =>
      request<MaintenanceSchedule[]>('GET', `/assets/${assetId}/schedules`, undefined, {
        include_inactive: includeInactive || undefined,
      }),
    get: (id: number) => request<MaintenanceSchedule>('GET', `/schedules/${id}`),
    create: (assetId: number, input: ScheduleInput) =>
      request<MaintenanceSchedule>('POST', `/assets/${assetId}/schedules`, input),
    update: (id: number, changes: ScheduleUpdateInput) =>
      request<MaintenanceSchedule>('PATCH', `/schedules/${id}`, changes),
    deactivate: (id: number) => request<void>('DELETE', `/schedules/${id}`),
    complete: (id: number, input: ScheduleCompleteInput) =>
      request<MaintenanceRecord>('POST', `/schedules/${id}/complete`, input),
  },
}
