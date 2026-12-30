import sampleData from './demo-data.json';
import { machineLayouts, layoutFor } from './machines';
import type { Alert, Health, Machine, Page, RecordingDetail, Source, Tick, Waveform } from './api';

const fixture=sampleData as unknown as {recordings:RecordingDetail[];waveforms:Record<string,Waveform>;health:Health};
const key='decodelabs-showcase-v1';
let recordings=structuredClone(fixture.recordings);
let waveforms=structuredClone(fixture.waveforms);
const savedReviews=JSON.parse(sessionStorage.getItem(key+'-reviews')||'{}') as Record<string,string>;
for(const record of recordings) for(const alert of record.alerts) if(savedReviews[alert.id]) {
  alert.reviewed_at=savedReviews[alert.id];alert.review_status='reviewed';
}
const date=()=>new Date().toISOString();
const id=()=>crypto.randomUUID().replaceAll('-','');
function reset(){sessionStorage.removeItem(key+'-reviews');location.assign('/');}
export const resetDemo=reset;
function locate(value:string) {
  const record=recordings.find(r=>r.id===value);
  if(!record)throw Error('التسجيل غير موجود.');
  return record;
}
function bySource(source:string|null){return recordings.filter(r=>!source||r.source===source);}
function machines(source:string|null):Machine[]{
  const records=bySource(source);
  return machineLayouts.flatMap(layout=>{
    const current=records.filter(r=>r.machine_id===layout.id);
    if(!current.length)return [];
    const latest=current[0];
    return [{machine_id:layout.id,latest_recording_id:latest.id,latest_status:latest.status,last_recorded_at:latest.created_at,recordings:current.length,alerts:current.reduce((sum,r)=>sum+r.alerts.length,0),new_alerts:current.reduce((sum,r)=>sum+r.alerts.filter(a=>a.review_status==='new').length,0)}];
  });
}
function page<T>(items:T[],params:URLSearchParams):Page<T>{
  const limit=Math.max(1,Math.min(100,Number(params.get('limit'))||25));
  const offset=Math.max(0,Number(params.get('offset'))||0);
  return {items:items.slice(offset,offset+limit),limit,offset,has_more:offset+limit<items.length};
}
function storeRecord(record:RecordingDetail,wave:Waveform){
  recordings=[record,...recordings];waveforms[record.id]=wave;return record;
}
function cloneSample(sample:RecordingDetail,machine:string,filename?:string){
  const now=date(),recordId=id();
  const copy=structuredClone(sample);
  copy.id=recordId;copy.created_at=now;copy.captured_at=now;copy.machine_id=machine;
  copy.filename=filename||sample.filename;copy.capture_id='FLEET-FAULTS-v2';copy.source='simulation';
  copy.waveform_url='/api/v1/recordings/'+recordId+'/waveform';
  copy.alerts=copy.alerts.map((a)=>({...a,id:id(),recording_id:recordId,created_at:now,reviewed_at:null,review_status:'new'}));
  return storeRecord(copy,waveforms[sample.id]);
}
function parseEncoder(text:string):number[]{
  const lines=text.trim().split(/\r?\n/);
  const header=lines.shift()?.replace(/^\uFEFF/,'').split(',').map(s=>s.trim())??[];
  const time=header.indexOf('time_s'),pulse=header.indexOf('encoder_index');
  if(time<0||pulse<0)throw Error('مرجع اللفة لازم يحتوي time_s وencoder_index.');
  const rows=lines.map(line=>line.split(','));
  const pulses=rows.filter(row=>Number(row[pulse])===1).map(row=>Number(row[time]));
  if(pulses.length<2||pulses.some((t,i)=>!Number.isFinite(t)||t<0||(i>0&&t<=pulses[i-1])))throw Error('مرجع اللفة غير صالح. استخدم توقيتًا متزايدًا ونبضتين على الأقل.');
  return pulses;
}
async function inspectAudio(file:File,encoder:File|null,machine:string,sensor:string,source:Source,capture:string|null){
  if(file.size>32*1024*1024)throw Error('حجم الملف أكبر من الحد المسموح 32 MiB.');
  if(!/\.wav$/i.test(file.name))throw Error('اختر ملف WAV.');
  const bytes=await file.arrayBuffer();
  let decoded:AudioBuffer;
  const context=new AudioContext();
  try{decoded=await context.decodeAudioData(bytes.slice(0));}
  catch{throw Error('لم نتمكن من قراءة هذا التسجيل. اختر ملف WAV صالح.');}
  finally{void context.close();}
  const {duration,sampleRate,length}=decoded;
  if(duration<.25||duration>120)throw Error('مدة التسجيل لازم تكون من 0.25 إلى 120 ثانية.');
  const samples=new Float32Array(length);
  for(let channel=0;channel<decoded.numberOfChannels;channel++){
    const channelData=decoded.getChannelData(channel);
    for(let i=0;i<length;i++) samples[i]+=channelData[i]/decoded.numberOfChannels;
  }
  const bucket=Math.max(1,Math.ceil(length/650));
  const peaks:Waveform['peaks']=[];
  for(let i=0;i<length;i+=bucket){
    let lo=0,hi=0;
    for(let j=i;j<Math.min(length,i+bucket);j++){lo=Math.min(lo,samples[j]);hi=Math.max(hi,samples[j]);}
    peaks.push([Number(lo.toFixed(4)),Number(hi.toFixed(4))]);
  }
  const pulses=encoder?.size?parseEncoder(await encoder.text()):[];
  // Browser-only transient/phase analysis for arbitrary uploads. It is not the trained V2 model.
  const hop=Math.max(1,Math.round(sampleRate*.012));
  const energy:number[]=[];
  for(let i=1;i<length;i+=hop){
    let total=0,count=0;
    for(let j=i;j<Math.min(i+hop,length);j++){const diff=samples[j]-samples[j-1];total+=diff*diff;count++;}
    energy.push(Math.sqrt(total/Math.max(count,1)));
  }
  const ordered=[...energy].sort((a,b)=>a-b);
  const baseline=ordered[Math.floor(ordered.length*.5)]||0;
  const threshold=Math.max(baseline*3.5,.004);
  const candidates:{time:number;score:number}[]=[];
  for(let i=1;i<energy.length-1;i++){
    if(energy[i]<threshold||energy[i]<energy[i-1]||energy[i]<energy[i+1])continue;
    const time=i*hop/sampleRate,score=Math.min(.99,energy[i]/(energy[i]+threshold));
    if(candidates.length&&time-candidates.at(-1)!.time<.18){
      if(score>candidates.at(-1)!.score)candidates[candidates.length-1]={time,score};
      continue;
    }
    candidates.push({time,score});
  }
  const gearIds=(layoutFor(machine)?.gears??[]).map(g=>g.id);
  const ticks:Tick[]=candidates.map(candidate=>{
    const turn=pulses.findIndex((pulse,index)=>index<pulses.length-1&&candidate.time>=pulse&&candidate.time<pulses[index+1]);
    const phase=turn<0?null:(candidate.time-pulses[turn])/(pulses[turn+1]-pulses[turn]);
    return {time_s:candidate.time,score:candidate.score,revolution:turn<0?null:turn+1,sector:phase===null?null:Math.min(8,Math.floor(phase*8)+1),phase_deg:phase===null?null:phase*360,candidate_gear_ids:gearIds};
  });
  const groups=new Map<number,Tick[]>();
  for(const tick of ticks)if(tick.sector!==null){
    const group=groups.get(tick.sector)??[];
    const existing=group.findIndex(t=>t.revolution===tick.revolution);
    if(existing===-1)group.push(tick);
    else if(tick.score>group[existing].score)group[existing]=tick;
    groups.set(tick.sector,group);
  }
  const recordId=id(),created=date();
  const alerts:Alert[]=[];
  const events:Tick[]=[];
  for(const [sector,group] of groups){
    if(group.length<2)continue;
    group.sort((a,b)=>a.time_s-b.time_s);
    const strongest=[...group].sort((a,b)=>b.score-a.score)[0];
    events.push(...group);
    alerts.push({id:id(),recording_id:recordId,machine_id:machine,sensor_id:sensor,source,sector,phase_deg:strongest.phase_deg!,first_event_s:group[0].time_s,last_event_s:group.at(-1)!.time_s,event_count:group.length,score:strongest.score,candidate_gear_ids:gearIds,created_at:created,reviewed_at:null,review_status:'new'});
  }
  if(!pulses.length)events.push(...ticks);
  events.sort((a,b)=>a.time_s-b.time_s);
  const record:RecordingDetail={id:recordId,machine_id:machine,sensor_id:sensor,source,filename:file.name,capture_id:capture,captured_at:created,created_at:created,duration_s:duration,model:'browser-transient-demo',model_version:'local-preview',status:!pulses.length?'phase_reference_missing':alerts.length?'repeating_fault_detected':'no_repeating_fault_detected',encoder_index_available:!!pulses.length,event_count:events.length,alert_count:alerts.length,events,alerts,gear_scope_source:'configured_sensor_mapping',audio_url:URL.createObjectURL(file),waveform_url:'/api/v1/recordings/'+recordId+'/waveform'};
  return storeRecord(record,{duration_s:duration,format:'min_max',peaks});
}
async function upload(options?:RequestInit){
  if(!(options?.body instanceof FormData))throw Error('اختر تسجيل للفحص.');
  const form=options.body;
  const machine=String(form.get('machine_id')||'GBX-01'),sensor=String(form.get('sensor_id')||'MIC-01');
  if(!layoutFor(machine))throw Error('اختار ماكينة من الست ماكينات المتاحة في العرض.');
  const sample=fixture.recordings.find(r=>r.machine_id===machine&&r.capture_id==='FLEET-FAULTS-v2');
  if(form.has('sample')){
    if(!sample)throw Error('مفيش تسجيل عرض للماكينة دي.');
    return cloneSample(sample,machine);
  }
  const file=form.get('audio'),encoder=form.get('encoder');
  if(!(file instanceof File)||!file.size)throw Error('اختر تسجيل WAV.');
  const source=form.get('source')==='field'?'field':'simulation';
  return inspectAudio(file,encoder instanceof File?encoder:null,machine,sensor,source,String(form.get('capture_id')||'')||null);
}
export async function demoRequest<T>(path:string,options?:RequestInit):Promise<T>{
  if(options?.signal?.aborted)throw new DOMException('Aborted','AbortError');
  const url=new URL(path,location.origin),route=url.pathname,params=url.searchParams;
  let result:unknown;
  if(route==='/health')result=fixture.health;
  else if(route==='/api/v1/machines')result=machines(params.get('source'));
  else if(route==='/api/v1/recordings'&&options?.method==='POST')result=await upload(options);
  else if(route==='/api/v1/recordings'||route==='/api/v1/alerts'){
    const rows=bySource(params.get('source')).filter(r=>!params.get('machine_id')||r.machine_id===params.get('machine_id'));
    result=route.endsWith('/recordings')?page(rows,params):page(rows.flatMap(r=>r.alerts).filter(a=>!params.get('review_status')||a.review_status===params.get('review_status')),params);
  }else if(route.startsWith('/api/v1/recordings/')){
    const parts=route.split('/');
    const record=locate(parts[4]);
    result=parts[5]==='waveform'?waveforms[record.id]:record;
  }else if(route.startsWith('/api/v1/alerts/')){
    const parts=route.split('/');
    const alert=recordings.flatMap(r=>r.alerts).find(a=>a.id===parts[4]);
    if(!alert)throw Error('التنبيه غير موجود.');
    if(parts[5]==='review'){
      alert.reviewed_at=alert.reviewed_at||date();alert.review_status='reviewed';
      savedReviews[alert.id]=alert.reviewed_at;
      sessionStorage.setItem(key+'-reviews',JSON.stringify(savedReviews));
    }
    result=alert;
  }else throw Error('الخدمة غير متاحة في العرض.');
  return structuredClone(result) as T;
}
