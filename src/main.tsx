import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity, AudioLines, Bell, ChevronDown, CircleCheck, Cog, Download, Factory, FileAudio,
  History, LayoutGrid, RadioTower, RefreshCw, ScanLine, Upload, X,
} from 'lucide-react';
import {
  api, dateLabel, exportAlerts, exportRecordings, filterQuery, request, seconds, sourceLabels, statusLabels,
  type Alert, type Health, type Machine, type Page, type Recording, type RecordingDetail, type Waveform,
} from './api';
import { AlertCard, GearMap, SchematicPlayback, WavePanel } from './inspection';
import { defaultMachine, injectedFaults, layoutFor, localizedCount, machineLabel, machineLayouts, showroomCaptureId } from './machines';
import './style.css';
import { resetDemo } from './demo-api';

type View = 'overview' | 'alerts' | 'recordings';
type DialogName = 'upload' | 'simulation' | null;
interface Data {
  scope: string; source: string; health: Health; machines: Machine[]; alerts: Page<Alert>; recordings: Page<Recording>;
}
const pageSize = 25;
const nav = [
  { id: 'overview', label: 'نظرة عامة', Icon: LayoutGrid },
  { id: 'alerts', label: 'سجل التنبيهات', Icon: Bell },
  { id: 'recordings', label: 'التسجيلات والتقارير', Icon: History },
] as const;

function getView(): View {
  const hash = location.hash.slice(1);
  return hash === 'alerts' || hash === 'recordings' ? hash : 'overview';
}

function Modal({ title, children, onClose, wide = false }: {
  title: string; children: ReactNode; onClose: () => void; wide?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} className={wide ? 'modal wide' : 'modal'} onClose={onClose}
    onClick={(event) => { if (event.target === dialog.current) dialog.current?.close(); }}>
    <div className="modal-shell">
      <div className="modal-head"><h2>{title}</h2>
        <button className="icon-button" aria-label="إغلاق" onClick={() => dialog.current?.close()}><X size={20} /></button>
      </div>
      {children}
    </div>
  </dialog>;
}

function UploadForm({ machine, onSuccess, onClose }: {
  machine: string; onSuccess: (result: RecordingDetail) => void; onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const encoder = form.get('encoder');
    if (encoder instanceof File && !encoder.size) form.delete('encoder');
    if (!form.get('capture_id')) form.delete('capture_id');
    setBusy(true);
    setError('');
    try {
      const result = await request<RecordingDetail>(api + '/recordings', { method: 'POST', body: form });
      onSuccess(result);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'تعذر إرسال التسجيل.');
    } finally {
      setBusy(false);
    }
  }
  return <Modal title="رفع تسجيل للفحص" onClose={onClose}>
    <form className="upload-form" onSubmit={submit}>
      <p className="feedback">نسخة عرض: نتائج V2 المحفوظة متاحة للتجربة. تحليل ملفات جديدة يتم داخل المتصفح باستخدام تحليل إشارات مبسط.</p>
      <button className="button secondary" type="button" disabled={busy} onClick={async (event) => {
        const form = new FormData(event.currentTarget.form!);
        form.set('sample', '1');
        setBusy(true); setError('');
        try { onSuccess(await request<RecordingDetail>(api + '/recordings', {method:'POST',body:form})); }
        catch (failure) { setError(failure instanceof Error ? failure.message : 'تعذر تشغيل العينة.'); }
        finally { setBusy(false); }
      }}>جرّب تسجيل الماكينة الجاهز</button>
      <p>أضف تسجيل WAV. لو معاه مرجع بداية اللفة، هتظهر القطاعات والزوايا في النتيجة.</p>
      <div className="form-row">
        <label>معرّف الماكينة<input name="machine_id" dir="ltr" required maxLength={64} defaultValue={machine || 'GBX-01'} /></label>
        <label>معرّف الحساس<input name="sensor_id" dir="ltr" required maxLength={64} defaultValue="MIC-01" /></label>
      </div>
      <div className="form-row">
        <label>مصدر التسجيل<select name="source" defaultValue="simulation"><option value="simulation">محاكاة</option><option value="field">تسجيل ميداني</option></select></label>
        <label>معرّف الالتقاط (اختياري)<input name="capture_id" dir="ltr" maxLength={64} placeholder="RUN-001" /></label>
      </div>
      <label>التسجيل الصوتي<input type="file" name="audio" accept=".wav,audio/wav,audio/x-wav" required /></label>
      <label>مرجع اللفة (اختياري)<input type="file" name="encoder" accept=".csv,text/csv" /></label>
      {error && <p className="feedback error" role="alert">{error}</p>}
      <div className="form-actions"><button disabled={busy} className="button primary" type="submit"><ScanLine size={17} />
        {busy ? 'جارٍ تحليل الصوت…' : 'ابدأ الفحص'}</button></div>
    </form>
  </Modal>;
}

function HistoryTable({ view, data, onSelect, onMore, loadingMore, reviewFilter, setReviewFilter }: {
  view: 'alerts' | 'recordings'; data: Data | null; onSelect: (value: string, alertId?: string) => void;
  onMore: () => void; loadingMore: boolean; reviewFilter: string; setReviewFilter: (value: string) => void;
}) {
  const isAlerts = view === 'alerts';
  const alerts = (data?.alerts.items ?? []).filter((alert) => !reviewFilter || alert.review_status === reviewFilter);
  const recordings = data?.recordings.items ?? [];
  const hasMore = (isAlerts ? data?.alerts : data?.recordings)?.has_more ?? false;
  return <section className="panel history-panel">
    <div className="panel-head">
      <div><h2>{isAlerts ? 'التنبيهات المسجلة' : 'سجل الفحوصات'}</h2>
        <p>{isAlerts ? 'راجع تفاصيل القطاع والتوقيت وحالة المراجعة.' : 'افتح التسجيل لمراجعة الموجة الصوتية ونتيجة الفحص.'}</p></div>
      {isAlerts && <label className="select-wrap"><span className="sr-only">فلترة المراجعة</span>
        <select value={reviewFilter} onChange={(event) => setReviewFilter(event.target.value)}>
          <option value="">كل حالات المراجعة</option><option value="new">جديد</option><option value="reviewed">تمت المراجعة</option>
        </select><ChevronDown /></label>}
    </div>
    <div className="table-overflow"><table>
      <thead><tr>{(isAlerts
        ? ['الماكينة', 'المصدر', 'القطاع', 'أول تكة', 'حالة المراجعة', 'وقت الإنشاء', 'التفاصيل']
        : ['الملف', 'الماكينة', 'المصدر', 'نتيجة الفحص', 'المدة', 'وقت التسجيل', 'التفاصيل']).map((key) => <th key={key}>{key}</th>)}</tr></thead>
      <tbody>{isAlerts ? alerts.map((item) => <tr key={item.id}>
        <td><span>{machineLabel(item.machine_id)}</span><small className="table-machine mono">{item.machine_id}</small></td><td>{sourceLabels[item.source]}</td>
        <td><bdi className="mono">{item.sector} / 8</bdi></td><td><bdi className="mono">{seconds(item.first_event_s)} s</bdi></td>
        <td><span className={'tag ' + (item.review_status === 'new' ? 'warm' : 'mint')}>{item.review_status === 'new' ? 'جديد' : 'تمت المراجعة'}</span></td>
        <td>{dateLabel(item.created_at)}</td><td><button className="button subtle" onClick={() => onSelect(item.recording_id, item.id)}>افتح التنبيه</button></td>
      </tr>) : recordings.map((item) => <tr key={item.id}>
        <td><bdi className="mono">{item.filename}</bdi></td><td><span>{machineLabel(item.machine_id)}</span><small className="table-machine mono">{item.machine_id}</small></td><td>{sourceLabels[item.source]}</td>
        <td>{statusLabels[item.status]}</td><td><bdi className="mono">{seconds(item.duration_s)} s</bdi></td>
        <td>{dateLabel(item.captured_at ?? item.created_at)}</td><td><button className="button subtle" onClick={() => onSelect(item.id)}>افتح التسجيل</button></td>
      </tr>)}</tbody>
    </table></div>
    {!(isAlerts ? alerts.length : recordings.length) && <p className="empty">مفيش نتائج للفلتر الحالي.</p>}
    {hasMore && <button className="button subtle load-more" onClick={onMore} disabled={loadingMore}>{loadingMore ? 'جارٍ التحميل…' : 'تحميل المزيد'}</button>}
  </section>;
}

function FleetPicker({ machines, active, onPick }: {
  machines: Machine[]; active: string; onPick: (id: string) => void;
}) {
  const shown = machineLayouts.filter((layout) => machines.some((machine) => machine.machine_id === layout.id));
  if (shown.length < 2) return null;
  return <section className="fleet-picker" aria-labelledby="fleet-title">
    <div className="fleet-heading"><h2 id="fleet-title">ماكينات العرض</h2><span>اختار ماكينة لسماع صوتها ومراجعة نتائجها.</span></div>
    <div className="fleet-tiles">
      {shown.map((layout) => {
        const reading = machines.find((item) => item.machine_id === layout.id);
        const state = reading?.latest_status;
        return <button type="button" key={layout.id} onClick={() => onPick(layout.id)}
          className={'machine-tile ' + (layout.id === active ? 'chosen' : '')}
          aria-pressed={layout.id === active}>
          <span className="tile-code"><bdi className="mono">{layout.id}</bdi>
            <i className={state === 'repeating_fault_detected' ? 'fault-dot' : state === 'no_repeating_fault_detected' ? 'healthy-dot' : 'pending-dot'}
              aria-label={state ? statusLabels[state] : 'بانتظار التسجيل'} /></span>
          <strong>{layout.name}</strong>
          <span>{localizedCount(layout.gears.length)} ترس · {layout.kind}</span>
        </button>;
      })}
    </div>
  </section>;
}

function App() {
  const [view, setView] = useState<View>(getView);
  const [machine, setMachine] = useState('');
  const [source, setSource] = useState('');
  const [cached, setData] = useState<Data | null>(null);
  const scope = machine + '/' + source;
  const data = cached?.scope === scope ? cached : null;
  const availableMachines = cached?.source === source ? cached.machines : [];
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [revision, setRevision] = useState(0);
  const [dial, setDial] = useState<DialogName>(null);
  const [selectedId, setSelectedId] = useState('');
  const [selectedAlertId, setSelectedAlertId] = useState('');
  const [detail, setDetail] = useState<RecordingDetail | null>(null);
  const [waveform, setWaveform] = useState<Waveform | null>(null);
  const [fetchingDetail, setFetchingDetail] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [reviewFilter, setReviewFilter] = useState('');
  const [exporting, setExporting] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    const handle = () => setView(getView());
    window.addEventListener('hashchange', handle);
    return () => window.removeEventListener('hashchange', handle);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const filters = filterQuery(machine, source, pageSize);
    const sourceFilter = new URLSearchParams(source ? { source } : {});
    Promise.all([
      request<Health>('/health', { signal: controller.signal }),
      request<Machine[]>(api + '/machines?' + sourceFilter, { signal: controller.signal }),
      request<Page<Alert>>(api + '/alerts?' + filters, { signal: controller.signal }),
      request<Page<Recording>>(api + '/recordings?' + filters, { signal: controller.signal }),
    ]).then(([health, machines, alerts, recordings]) => {
      setData({ scope, source, health, machines, alerts, recordings });
      setError('');
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [machine, source, scope, revision]);

  useEffect(() => {
    if (!notice) return;
    const timeout = setTimeout(() => setNotice(''), 4200);
    return () => clearTimeout(timeout);
  }, [notice]);

  const scopedMachines = (data?.machines ?? []).filter((item) => !machine || item.machine_id === machine);
  const normalAlert = data?.alerts.items.find((item) => item.review_status === 'new') ?? data?.alerts.items[0] ?? null;
  const latestForMachine = machine ? scopedMachines[0]?.latest_recording_id : undefined;
  const recordingId = selectedId || latestForMachine || normalAlert?.recording_id || scopedMachines[0]?.latest_recording_id || '';
  const currentDetail = detail?.id === recordingId ? detail : null;
  const activeAlert = currentDetail?.alerts.find((item) => item.id === selectedAlertId)
    ?? currentDetail?.alerts.find((item) => item.review_status === 'new') ?? currentDetail?.alerts[0]
    ?? (normalAlert?.recording_id === recordingId ? normalAlert : null);

  useEffect(() => {
    setWaveform(null);
    setDetail(null);
    if (!recordingId || view !== 'overview') {
      setFetchingDetail(false);
      return;
    }
    const controller = new AbortController();
    setFetchingDetail(true);
    const base = api + '/recordings/' + recordingId;
    Promise.all([
      request<RecordingDetail>(base, { signal: controller.signal }),
      request<Waveform>(base + '/waveform', { signal: controller.signal }),
    ]).then(([recording, wave]) => {
      setDetail(recording);
      setWaveform(wave);
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    }).finally(() => { if (!controller.signal.aborted) setFetchingDetail(false); });
    return () => controller.abort();
  }, [recordingId, view]);

  const refresh = () => setRevision((old) => old + 1);
  function openRecording(id: string, alertId = '') {
    setSelectedAlertId(alertId);
    setSelectedId(id);
    location.hash = 'overview';
  }

  async function review(id: string) {
    setReviewing(true);
    try {
      const item = await request<Alert>(api + '/alerts/' + id + '/review', { method: 'POST' });
      setDetail((old) => old && ({ ...old, alerts: old.alerts.map((alert) => alert.id === id ? item : alert) }));
      setNotice('تم حفظ مراجعة التنبيه.');
      refresh();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'تعذّر حفظ المراجعة.');
    } finally {
      setReviewing(false);
    }
  }

  async function more() {
    if (!data) return;
    const table = view === 'alerts' ? 'alerts' : 'recordings';
    const current = data[table];
    const query = filterQuery(machine, source, pageSize, current.items.length);
    setLoadingMore(true);
    try {
      if (table === 'alerts') {
        const result = await request<Page<Alert>>(api + '/alerts?' + query);
        setData((old) => old?.scope === scope ? ({ ...old, alerts: { ...result, items: [...old.alerts.items, ...result.items] } }) : old);
      } else {
        const result = await request<Page<Recording>>(api + '/recordings?' + query);
        setData((old) => old?.scope === scope ? ({ ...old, recordings: { ...result, items: [...old.recordings.items, ...result.items] } }) : old);
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'تعذّر تحميل السجل.');
    } finally {
      setLoadingMore(false);
    }
  }

  async function download() {
    setExporting(true);
    try {
      if (view === 'recordings') {
        exportRecordings(await collect<Recording>('recordings', machine, source));
      } else {
        exportAlerts(await collect<Alert>('alerts', machine, source, view === 'alerts' ? reviewFilter : ''));
      }
      setNotice('تم تجهيز ملف التقرير.');
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'تعذّر تصدير التقرير.');
    } finally {
      setExporting(false);
    }
  }

  function uploadSuccess(result: RecordingDetail) {
    setDial(null);
    if (machine && result.machine_id !== machine) setMachine(result.machine_id);
    if (source && result.source !== source) setSource(result.source);
    setNotice('تم فحص التسجيل وحفظ النتيجة.');
    openRecording(result.id);
    refresh();
  }

  const counts = scopedMachines.reduce((out, item) => ({
    machines: out.machines + 1, recordings: out.recordings + item.recordings, alerts: out.alerts + item.new_alerts,
  }), { machines: 0, recordings: 0, alerts: 0 });
  const label = currentDetail?.machine_id || activeAlert?.machine_id || machine || scopedMachines[0]?.machine_id || '';
  const selectedLayout = layoutFor(label || defaultMachine);
  const faults = injectedFaults(currentDetail);
  function chooseMachine(id: string) {
    setSelectedId('');
    setSelectedAlertId('');
    setMachine(id);
  }
  const title = view === 'overview' ? 'مراقبة ماكينة التروس' : view === 'alerts' ? 'سجل التنبيهات' : 'التسجيلات والتقارير';

  return <div className="shell">
    <aside className="sidebar">
      <a className="brand" href="#overview"><span className="brand-icon"><Cog size={25} /></span>
        <div><b dir="ltr">DecodeLabs</b><span>المراقبة الصوتية</span></div></a>
      <nav aria-label="التنقل الرئيسي">
        {nav.map(({ id, label, Icon }) => <a key={id} href={'#' + id} aria-current={view === id ? 'page' : undefined}>
          <Icon size={19} /><span>{label}</span>{id === 'alerts' && counts.alerts > 0 && <small className="mono">{counts.alerts}</small>}
        </a>)}
      </nav>
      <div className="sidebar-footer"><div className="sensor-note"><span className="sensor-icon"><RadioTower size={19} /></span>
        <div><b>نظام مراقبة التروس</b><span className="mono" dir="ltr">{data?.health.model_version ?? '—'}</span></div>
      </div></div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="breadcrumb"><Factory size={17} /><b>خط الإنتاج</b><span>/</span><span>{view === 'overview' ? 'نظرة عامة' : title}</span></div>
        <div className="connection"><span className={error ? 'disconnected' : !data ? 'disconnected' : ''} />
          {error ? 'تعذر الاتصال' : data ? 'عرض تفاعلي • بيانات محاكاة' : 'جارٍ الاتصال'}</div></header>
      <div className="content">
        <section className="page-head">
          <div><h1>{title}</h1><p>{view === 'overview' ? 'خريطة التروس، تنبيهات الصيانة، وتتبع التكات من التسجيلات الصوتية.' : 'راجع نتائج الفحص وصدّر البيانات حسب الماكينة أو مصدر التسجيل.'}</p></div>
          <div className="page-actions">
            <button className="button secondary" onClick={resetDemo}>إعادة ضبط العرض</button>
            <button className="button secondary" onClick={download} disabled={exporting}><Download size={17} />{exporting ? 'جارٍ التصدير…' : 'تصدير CSV'}</button>
            <button className="button primary" onClick={() => setDial('upload')}><Upload size={17} /> رفع تسجيل</button>
          </div>
        </section>
        <div className="filters">
          <label className="select-wrap"><span className="sr-only">الماكينة</span><select value={machine} onChange={(event) => chooseMachine(event.target.value)}>
            <option value="">كل الماكينات</option>{availableMachines.map((item) => <option key={item.machine_id} value={item.machine_id}>{machineLabel(item.machine_id)} · {item.machine_id}</option>)}
          </select><ChevronDown /></label>
          <label className="select-wrap"><span className="sr-only">مصدر البيانات</span><select value={source} onChange={(event) => { setSelectedId(''); setSelectedAlertId(''); setMachine(''); setSource(event.target.value); }}>
            <option value="">كل المصادر</option><option value="simulation">محاكاة</option><option value="field">تسجيلات ميدانية</option>
          </select><ChevronDown /></label>
          <button className="button icon-only" onClick={refresh} title="تحديث البيانات" aria-label="تحديث البيانات"><RefreshCw size={17} /></button>
          {selectedId && view === 'overview' && <button className="button subtle clear" onClick={() => { setSelectedId(''); setSelectedAlertId(''); }}>اعرض أحدث تنبيه</button>}
        </div>
        {error && <p className="feedback error" role="alert">{error}</p>}
        {view === 'overview' ? <>
          <FleetPicker machines={availableMachines} active={label} onPick={chooseMachine} />
          <div className="stats">
            <div className="stat"><span className="tile-icon cyan"><Factory /></span><div><span>الماكينات</span><b className="mono">{data ? String(counts.machines).padStart(2, '0') : '—'}</b></div></div>
            <div className="stat"><span className="tile-icon blue"><FileAudio /></span><div><span>التسجيلات المفحوصة</span><b className="mono">{data ? String(counts.recordings).padStart(2, '0') : '—'}</b></div></div>
            <div className="stat"><span className="tile-icon amber"><Bell /></span><div><span>تنبيهات جديدة</span><b className="mono">{data ? String(counts.alerts).padStart(2, '0') : '—'}</b></div></div>
          </div>
          <div className="workbench">
            <GearMap key={label} alert={activeAlert} machine={label} faults={faults} onSimulation={() => setDial('simulation')} />
            <AlertCard alert={activeAlert} onReview={review} busy={reviewing} related={currentDetail?.alerts} onChoose={setSelectedAlertId} />
          </div>
          <WavePanel detail={currentDetail} waveform={waveform} loading={fetchingDetail} />
        </> : <HistoryTable view={view} data={data} onSelect={openRecording} onMore={more}
                           loadingMore={loadingMore} reviewFilter={reviewFilter} setReviewFilter={setReviewFilter} />}
      </div>
    </main>
    {notice && <div className="toast" role="status"><CircleCheck size={19} />{notice}</div>}
    {dial === 'upload' && <UploadForm machine={machine || scopedMachines[0]?.machine_id || ''} onSuccess={uploadSuccess} onClose={() => setDial(null)} />}
    {dial === 'simulation' && selectedLayout && <Modal title={selectedLayout.name} onClose={() => setDial(null)} wide>
      {selectedLayout.id === defaultMachine && currentDetail?.source === 'simulation'
        && ['BLENDER-faulty-v1', showroomCaptureId].includes(currentDetail.capture_id ?? '')
        ? <>
          <video controls preload="metadata" poster="/simulation/gearbox_overview.webp" src="/simulation/gearbox_demo.mp4" />
          <p className="simulation-caption"><Activity size={16} /> فيديو Blender يبيّن التكة في لفتين متتاليتين.</p>
        </>
        : <SchematicPlayback layout={selectedLayout} detail={currentDetail} faults={faults} />}
    </Modal>}
  </div>;
}

async function collect<T>(entity: 'alerts' | 'recordings', machine: string, source: string, review = ''): Promise<T[]> {
  const result: T[] = [];
  for (let offset = 0; ; offset += 100) {
    const filters = filterQuery(machine, source, 100, offset);
    if (review) filters.set('review_status', review);
    const batch = await request<Page<T>>(api + '/' + entity + '?' + filters);
    result.push(...batch.items);
    if (!batch.has_more) return result;
  }
}

createRoot(document.getElementById('root')!).render(<App />);
