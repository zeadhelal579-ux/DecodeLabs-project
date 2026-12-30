import { useEffect, useRef, useState } from 'react';
import { Activity, AudioLines, CircleCheck, Cog, Focus, Radar, TriangleAlert, Video } from 'lucide-react';
import { dateLabel, seconds, sourceLabels, statusLabels, type Alert, type RecordingDetail, type Waveform } from './api';

import { faultNames, faultSector, layoutFor, localizedCount, type FaultKind, type InjectedFault, type MachineLayout } from './machines';

function drawTeeth(kind?: FaultKind) {
  return 'polygon(' + Array.from({ length: 24 }, (_, tooth) =>
    [[-.5, 42], [-.31, 42], [-.22, 49.5], [.22, 49.5], [.31, 42]].map(([step, radius]) => {
      const angle = (tooth + step) * Math.PI / 12;
      const tip = kind === 'chip' && tooth === 0 ? Math.min(radius, 41)
        : kind === 'wear' && tooth % 3 === 0 ? Math.min(radius, 46) : radius;
      return (50 + Math.cos(angle) * tip).toFixed(2) + '% ' + (50 + Math.sin(angle) * tip).toFixed(2) + '%';
    }),
  ).flat().join(',') + ')';
}

const gearOutline = { basic: drawTeeth(), crack: drawTeeth('crack'), chip: drawTeeth('chip'), wear: drawTeeth('wear') };

function GearDiagram({ layout, picks, faults = [], faultFocus, motion = 0, selected, onSelect }: {
  layout: MachineLayout; picks: Set<string>; faults?: InjectedFault[]; faultFocus?: number; motion?: number; selected?: string | null;
  onSelect?: (gear: string) => void;
}) {
  return <div className={'gear-diagram ' + layout.layout} dir="ltr">
    <div className="diagram-top"><span>{layout.id} / GEAR TRAIN</span><Focus size={15} /></div>
    <div className="gear-grid" aria-label={layout.name}>
      <span className="machine-housing" aria-hidden="true" />
      {layout.gears.map((gear, index) => {
        const { id, x, y, radius, direction } = gear;
        const fault = faults.find((item) => item.gearId === id);
        const klass = ['gear', picks.has(id) && 'candidate', selected === id && 'selected',
          fault && 'injected', fault && faultSector(fault) === faultFocus && 'fault-focus'].filter(Boolean).join(' ');
        const placement = { left: (x / 7) + '%', top: (y / 3.4) + '%', width: (radius / 3.5) + '%' };
        const angle = (index % 2 ? 7.5 : 0) + direction * 360 * motion / layout.period * 32 / radius;
        const artwork = <>
          <span className="gear-tooth" style={{ clipPath: gearOutline[fault?.kind ?? 'basic'], rotate: angle + 'deg' }}>
            {fault && <span className={'fault-shape ' + fault.kind} />}
          </span>
          <span className="gear-hub"><span /><span /><span /></span>
          <b className="gear-id">{id}</b>
        </>;
        return onSelect ? <button key={id} className={klass} style={placement}
          aria-label={'ترس ' + id + (picks.has(id) ? '، ضمن التروس المرشحة' : '') + (fault ? '، عيب محاكاة: ' + faultNames[fault.kind] : '')}
          aria-pressed={selected === id} onClick={() => onSelect(id)}>{artwork}</button>
          : <span key={id} className={klass} style={placement} aria-hidden="true">{artwork}</span>;
      })}
    </div>
  </div>;
}

export function GearMap({ alert, machine, faults, onSimulation }: {
  alert: Alert | null; machine: string; faults: InjectedFault[]; onSimulation: () => void;
}) {
  const layout = layoutFor(machine);
  const [selected, setSelected] = useState<string | null>(null);
  const picks = new Set(alert?.candidate_gear_ids ?? []);
  const selectedFault = faults.find((fault) => fault.gearId === selected);
  return <section className="panel gear-card" aria-labelledby="gear-title">
    <div className="panel-head">
      <div className="heading-icon"><span className="tile-icon cyan"><Cog /></span>
        <div><h2 id="gear-title">خريطة مجموعة التروس</h2><p>{layout ? localizedCount(layout.gears.length) + ' ترس · ' + layout.kind : 'مخطط التروس غير مهيأ'}
          {machine && <> · <bdi className="mono">{machine}</bdi></>}</p></div>
      </div>
      {layout && <button className="button subtle" onClick={onSimulation}><Video size={16} /> معاينة المحاكاة</button>}
    </div>
    {layout ? <GearDiagram layout={layout} picks={picks} selected={selected} faults={faults} faultFocus={alert?.sector}
      onSelect={(id) => setSelected(selected === id ? null : id)} />
      : <p className="empty">اختار ماكينة من ماكينات العرض عشان تشوف مخططها.</p>}
    {layout && <div className="map-footer">
      <div className="legend"><span><i /> ترس في المجموعة</span><span><i className="amber-dot" /> ضمن نطاق الحساس</span>
        {faults.length > 0 && <span><i className="fault-injected-dot" /> عيب مزروع في المحاكاة</span>}
      </div>
      {selected && <span className="map-selection"><bdi className="mono">{selected}</bdi> {selectedFault
        ? 'عيب محاكاة: ' + faultNames[selectedFault.kind]
        : picks.has(selected) ? 'ضمن نطاق التنبيه' : 'خارج نطاق التنبيه الحالي'}</span>}
      {faults.length > 0 && <div className="showcase-faults" aria-label="عيوب السيناريو">
        {faults.map((fault) => <span key={fault.gearId}><bdi className="mono">{fault.gearId}</bdi> · {faultNames[fault.kind]} · القطاع {localizedCount(faultSector(fault))}</span>)}
      </div>}
    </div>}
  </section>;
}

export function SchematicPlayback({ layout, detail, faults }: { layout: MachineLayout; detail: RecordingDetail | null; faults: InjectedFault[] }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [time, setTime] = useState(0);
  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    let frame = 0;
    const pause = () => {
      cancelAnimationFrame(frame);
      setTime(element.currentTime);
    };
    const next = () => {
      setTime(element.currentTime);
      if (!element.paused) frame = requestAnimationFrame(next);
    };
    const play = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(next);
    };
    element.addEventListener('play', play);
    element.addEventListener('pause', pause);
    element.addEventListener('seeked', pause);
    element.addEventListener('seeked', play);
    return () => {
      cancelAnimationFrame(frame);
      element.removeEventListener('play', play);
      element.removeEventListener('pause', pause);
      element.removeEventListener('seeked', pause);
      element.removeEventListener('seeked', play);
    };
  }, [detail?.id]);
  const nearby = detail?.events.find((event) => time >= event.time_s && time - event.time_s < .32);
  return <>
    <div className="preview-metrics">
      <span>{layout.kind}</span>
      <span><bdi className="mono">{seconds(layout.period)} s</bdi> لكل لفة</span>
      <span className={'tag ' + (nearby ? 'warm' : 'neutral')}>{nearby ? 'تكة مرصودة' : 'القطاع ' + localizedCount(Math.floor((time % layout.period) * 8 / layout.period) + 1)}</span>
    </div>
    <GearDiagram layout={layout} motion={time} faults={faults} faultFocus={nearby?.sector ?? undefined} picks={new Set(nearby?.candidate_gear_ids ?? [])} />
    {detail && <audio className="fleet-audio" ref={audio} key={detail.id} controls preload="metadata"
      src={detail.audio_url} aria-label="تشغيل صوت الماكينة المختارة" />}
    <p className="simulation-caption"><Activity size={16} /> حركة تخطيطية متزامنة مع تسجيل الماكينة المختارة.</p>
  </>;
}

export function AlertCard({ alert, onReview, busy, related = [], onChoose }: {
  alert: Alert | null; onReview: (id: string) => void; busy: boolean;
  related?: Alert[]; onChoose?: (id: string) => void;
}) {
  if (!alert) return <section className="panel alert-card vacant"><span className="tile-icon cyan"><Radar /></span>
    <h2>لا توجد تنبيهات في العرض الحالي</h2><p>هنا تظهر تفاصيل الأحداث المتكررة عند تحليل التسجيلات.</p></section>;
  return <section className="panel alert-card" aria-labelledby="alert-title">
    <div className="alert-heading"><span className="tile-icon amber"><TriangleAlert /></span><span className={'tag ' + (alert.review_status === 'new' ? 'warm' : 'mint')}>{alert.review_status === 'new' ? 'تنبيه جديد' : 'تمت المراجعة'}</span></div>
    <h2 id="alert-title">تكة صوتية متكررة</h2>
    <p className="alert-description">ظهرت في نفس القطاع خلال أكتر من لفة.</p>
    {related.length > 1 && <div className="alert-switch" aria-label="تنبيهات التسجيل">
      {related.map((item) => <button key={item.id} className="button subtle" onClick={() => onChoose?.(item.id)}
        aria-pressed={item.id === alert.id}>القطاع {localizedCount(item.sector)}</button>)}
    </div>}
    <div className="alert-locus">
      <div><span>القطاع</span><strong className="mono">{String(alert.sector).padStart(2, '0')}<small> / 08</small></strong></div>
      <div><span>زاوية اللفة</span><strong className="mono">{alert.phase_deg.toFixed(1)}°</strong></div>
    </div>
    <div className="phase-strip" dir="ltr" aria-label={'القطاع ' + alert.sector + ' من ٨'}>
      {Array.from({ length: 8 }, (_, i) => <span key={i} className={i + 1 === alert.sector ? 'hot' : ''}>{i + 1}</span>)}
    </div>
    <dl className="alert-facts">
      <div><dt>أول تكة</dt><dd><bdi className="mono">{seconds(alert.first_event_s)} s</bdi></dd></div>
      <div><dt>التكات المرتبطة</dt><dd><bdi className="mono">{String(alert.event_count).padStart(2, '0')}</bdi></dd></div>
      <div><dt>الحساس</dt><dd><bdi className="mono">{alert.sensor_id}</bdi></dd></div>
    </dl>
    <div className="scope"><span>التروس المرشحة من خريطة الحساس</span>
      <div dir="ltr">{alert.candidate_gear_ids.length ? alert.candidate_gear_ids.map((gear) => <b key={gear} className="mono">{gear}</b>) : <span dir="rtl">بدون خريطة حساسات</span>}</div>
    </div>
    <button className="button review" disabled={busy || alert.review_status === 'reviewed'} onClick={() => onReview(alert.id)}>
      <CircleCheck size={17} /> {busy ? 'جارٍ حفظ المراجعة…' : alert.review_status === 'reviewed' ? 'تمت المراجعة' : 'علّم كتمت مراجعته'}
    </button>
  </section>;
}

export function WavePanel({ detail, waveform, loading }: { detail: RecordingDetail | null; waveform: Waveform | null; loading: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const [active, setActive] = useState<number | null>(null);
  const recorded = detail ? detail.captured_at ?? detail.created_at : '';
  const duration = waveform?.duration_s ?? detail?.duration_s ?? 0;

  useEffect(() => {
    setActive(null);
  }, [detail?.id]);

  useEffect(() => {
    const element = canvas.current;
    if (!element || !waveform?.peaks.length) return;
    const draw = () => {
      const bounds = element.getBoundingClientRect();
      const ratio = window.devicePixelRatio || 1;
      element.width = Math.round(bounds.width * ratio);
      element.height = Math.round(bounds.height * ratio);
      const ctx = element.getContext('2d');
      if (!ctx) return;
      const center = element.height / 2;
      const amplitudes = waveform.peaks.map(([lo, hi]) => Math.max(Math.abs(lo), Math.abs(hi)));
      const sorted = amplitudes.toSorted((a, b) => a - b);
      // Use the background level for legibility and clip extreme display peaks.
      const scale = Math.max(sorted[Math.floor(sorted.length * .96)], 0.015);
      const step = element.width / waveform.peaks.length;
      ctx.fillStyle = '#54a6a4';
      waveform.peaks.forEach(([lo, hi], index) => {
        const bottom = Math.max(-center * .90, lo * center * .56 / scale);
        const top = Math.min(center * .90, hi * center * .56 / scale);
        ctx.fillRect(index * step, center - top, Math.max(ratio, step * .54), Math.max(ratio, top - bottom));
      });
    };
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    draw();
    return () => observer.disconnect();
  }, [waveform]);

  function jump(time: number) {
    if (audio.current) audio.current.currentTime = time;
    setActive(time);
  }

  return <section className="panel wave-card" aria-labelledby="wave-title">
    <div className="panel-head">
      <div className="heading-icon"><span className="tile-icon cyan"><AudioLines /></span><div><h2 id="wave-title">التسجيل الصوتي</h2>
        <p>{detail ? <><bdi className="mono">{detail.filename}</bdi> · {dateLabel(recorded)}</> : 'الموجة الصوتية ومواضع التكات'}</p>
      </div></div>
      {detail && <span className={'tag ' + (detail.source === 'simulation' ? 'neutral' : 'mint')}><Activity size={15} /> {sourceLabels[detail.source]}</span>}
    </div>
    {loading && !detail && <p className="empty">جارٍ تحميل التسجيل…</p>}
    {!loading && !detail && <p className="empty">اختار تسجيلًا أو ارفع ملف WAV لعرض الموجة الصوتية.</p>}
    {detail && <>
      <div className="wave-frame" dir="ltr"><canvas ref={canvas} aria-hidden="true" />
        {duration > 0 && detail.events.map((tick, i) => (
          <button type="button" className={'wave-marker ' + (active === tick.time_s ? 'active' : '')}
            style={{ left: (tick.time_s / duration * 100) + '%' }}
            key={i} onClick={() => jump(tick.time_s)} aria-label={'انتقل إلى التكة عند ' + seconds(tick.time_s) + ' ثانية'}>
            <span>{seconds(tick.time_s)}s</span>
          </button>
        ))}
      </div>
      <div className="wave-times mono" dir="ltr">{[0, .25, .5, .75, 1].map((part) =>
        <span key={part}>{(duration * part).toFixed(1)}s</span>)}</div>
      <div className="wave-bottom">
        <audio ref={audio} key={detail.id} controls preload="metadata" src={detail.audio_url} aria-label="تشغيل تسجيل الماكينة" />
        <span>{statusLabels[detail.status]}{detail.events.length > 0 ? ' · اضغط على علامة التكة للانتقال لتوقيتها' : ''}</span>
      </div>
    </>}
  </section>;
}
