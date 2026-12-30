import catalog from './machines.json';
import faultShowcase from './fault-showcase.json';
import type { Recording } from './api';

export interface GearPosition {
  id: string;
  x: number;
  y: number;
  radius: number;
  direction: number;
}

export interface MachineLayout {
  id: string;
  name: string;
  kind: string;
  layout: string;
  period: number;
  gears: GearPosition[];
}

export const machineLayouts: MachineLayout[] = catalog;
export const layoutFor = (id: string) => machineLayouts.find((layout) => layout.id === id);
export const machineLabel = (id: string) => layoutFor(id)?.name ?? id;
export const defaultMachine = machineLayouts[0].id;
export const localizedCount = (count: number) => new Intl.NumberFormat('ar-EG').format(count);

export type FaultKind = 'crack' | 'chip' | 'wear';
export interface InjectedFault { gearId: string; phase: number; kind: FaultKind }
export const faultNames: Record<FaultKind, string> = { crack: 'شرخ', chip: 'سن مكسور', wear: 'تآكل' };
const scenarios = faultShowcase.machines as Record<string, InjectedFault[]>;
export const showroomCaptureId = faultShowcase.captureId;
export const faultSector = (fault: InjectedFault) => Math.floor(fault.phase * 8) + 1;

export function injectedFaults(recording: Recording | null): InjectedFault[] {
  if (recording?.source !== 'simulation' || recording.capture_id !== showroomCaptureId) return [];
  return scenarios[recording.machine_id] ?? [];
}
