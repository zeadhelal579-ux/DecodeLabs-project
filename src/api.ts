export type Source = 'simulation' | 'field';
export type Status = 'no_repeating_fault_detected' | 'repeating_fault_detected' | 'phase_reference_missing';

export interface Health { status: 'ok'; model: string; model_version: string }
export interface Machine {
  machine_id: string; latest_recording_id: string; latest_status: Status; last_recorded_at: string;
  recordings: number; alerts: number; new_alerts: number;
}
export interface Tick {
  time_s: number; score: number; revolution: number | null; sector: number | null;
  phase_deg: number | null; candidate_gear_ids: string[];
}
export interface Alert {
  id: string; recording_id: string; machine_id: string; sensor_id: string; source: Source; sector: number;
  phase_deg: number; first_event_s: number; last_event_s: number; event_count: number; score: number;
  candidate_gear_ids: string[]; created_at: string; reviewed_at: string | null; review_status: 'new' | 'reviewed';
}
export interface Recording {
  id: string; machine_id: string; sensor_id: string; source: Source; filename: string; capture_id: string | null;
  captured_at: string | null; created_at: string; duration_s: number; model: string; model_version: string;
  status: Status; encoder_index_available: boolean; event_count: number; alert_count: number;
  audio_url: string; waveform_url: string;
}
export interface RecordingDetail extends Recording {
  events: Tick[]; alerts: Alert[]; gear_scope_source: 'configured_sensor_mapping' | null;
}
export interface Waveform { duration_s: number; format: 'min_max'; peaks: [number, number][] }
export interface Page<T> { items: T[]; limit: number; offset: number; has_more: boolean }

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, { cache: 'no-store', ...options });
  if (!response.ok) {
    const info = await response.json().catch(() => null);
    const message = typeof info?.detail === 'string' ? info.detail
      : Array.isArray(info?.detail) ? info.detail.map((entry: { msg: string }) => entry.msg).join(' · ')
      : 'الخدمة غير متاحة حاليًا. حاول مرة أخرى.';
    throw new Error(message);
  }
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('لم يصل رد صالح من خدمة الفحص.');
  }
  return response.json() as Promise<T>;
}

export const api = '/api/v1';
export const sourceLabels: Record<Source, string> = { simulation: 'محاكاة', field: 'تسجيل ميداني' };
export const statusLabels: Record<Status, string> = {
  no_repeating_fault_detected: 'بدون عيب متكرر',
  repeating_fault_detected: 'عيب متكرر مرصود',
  phase_reference_missing: 'المرجع الزاوي مفقود',
};

export const seconds = (time: number) => time.toFixed(2);
export const dateLabel = (value: string) =>
  new Intl.DateTimeFormat('ar-EG', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Cairo' })
    .format(new Date(value));

export function filterQuery(machine: string, source: string, limit?: number, offset = 0) {
  const query = new URLSearchParams();
  if (machine) query.set('machine_id', machine);
  if (source) query.set('source', source);
  if (limit !== undefined) {
    query.set('limit', String(limit));
    query.set('offset', String(offset));
  }
  return query;
}

function csvCell(value: unknown) {
  const text = String(value ?? '');
  const safe = /^[\s]*[=+\-@\t\r]/.test(text) ? "'" + text : text;
  return '"' + safe.replaceAll('"', '""') + '"';
}

const alertValues = (a: Alert) => [
  a.id, a.recording_id, a.machine_id, a.sensor_id, sourceLabels[a.source], a.sector, a.phase_deg,
  a.first_event_s, a.last_event_s, a.event_count, a.score, a.candidate_gear_ids.join(' / '),
  a.created_at, a.reviewed_at, a.review_status === 'reviewed' ? 'تمت المراجعة' : 'جديد',
];

function exportCsv(headers: string[], rows: unknown[][], name: string) {
  const lines = [headers, ...rows].map((row) => row.map(csvCell).join(','));
  const url = URL.createObjectURL(new Blob(['\uFEFF', lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
  const link = Object.assign(document.createElement('a'), { href: url, download: name + '.csv' });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportAlerts(alerts: Alert[]) {
  exportCsv([
    'معرف التنبيه', 'معرف التسجيل', 'الماكينة', 'الحساس', 'المصدر', 'القطاع', 'الزاوية',
    'أول تكة بالثانية', 'آخر تكة بالثانية', 'عدد التكات', 'درجة الموديل', 'التروس المرشحة',
    'وقت الإنشاء UTC', 'وقت المراجعة UTC', 'حالة المراجعة',
  ], alerts.map(alertValues), 'DecodeLabs-alerts');
}

export function exportRecordings(items: Recording[]) {
  exportCsv(['معرف التسجيل', 'الملف', 'الماكينة', 'الحساس', 'المصدر', 'الحالة', 'مدة التسجيل بالثانية',
    'عدد التكات', 'التنبيهات', 'إصدار الموديل', 'وقت التسجيل UTC'],
  items.map((r) => [r.id, r.filename, r.machine_id, r.sensor_id, sourceLabels[r.source], statusLabels[r.status],
    r.duration_s, r.event_count, r.alert_count, r.model_version, r.captured_at ?? r.created_at]),
  'DecodeLabs-recordings');
}
