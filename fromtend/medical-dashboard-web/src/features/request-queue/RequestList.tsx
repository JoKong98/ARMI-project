import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
import FilterTabs from './FilterTabs';
import RequestCard from './RequestCard';

interface Props {
  requests: RequestItem[];
  counts: {
    all: number;
    emergency: number;
    pending: number;
    inProgress: number;
    resolved: number;
  };
  activeFilter: FilterType;
  selectedId: string | null;
  patients: PatientItem[];
  patientSearch: string;
  selectedPatientId: number | null;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
  onPatientSearchChange: (value: string) => void;
  onPatientChange: (patientId: number | null) => void;
  onSelect: (id: string) => void;
  onRespond: (id: string) => void;
}

function filterRequests(requests: RequestItem[], filter: FilterType): RequestItem[] {
  switch (filter) {
    case 'EMERGENCY':   return requests.filter(r => r.priority === 'EMERGENCY');
    case 'PENDING':     return requests.filter(r => r.status === 'PENDING');
    case 'IN_PROGRESS': return requests.filter(r => r.status === 'IN_PROGRESS');
    case 'RESOLVED':    return requests.filter(r => r.status === 'RESOLVED');
    default:            return requests;
  }
}

const PRIORITY_ORDER: Record<string, number> = { EMERGENCY: 0, HIGH: 1, NORMAL: 2 };
const STATUS_ORDER: Record<string, number>   = { PENDING: 0, IN_PROGRESS: 1, RESOLVED: 2, CANCELED: 3 };

function sortRequests(items: RequestItem[]): RequestItem[] {
  return [...items].sort((a, b) => {
    const pDiff = PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority];
    if (pDiff !== 0) return pDiff;
    const sDiff = (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9);
    if (sDiff !== 0) return sDiff;
    return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
  });
}

function patientOptionLabel(patient: PatientItem): string {
  const bedLabel =
    patient.roomCode && patient.bedNumber
      ? `${patient.roomCode}-${patient.bedNumber}`
      : '병상 미배정';

  return `${patient.name} / ${bedLabel}`;
}

export default function RequestList({
  requests,
  counts,
  activeFilter,
  selectedId,
  patients,
  patientSearch,
  selectedPatientId,
  isPatientsLoading,
  onFilterChange,
  onPatientSearchChange,
  onPatientChange,
  onSelect,
  onRespond,
}: Props) {
  const filtered = sortRequests(filterRequests(requests, activeFilter));

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 pt-4 pb-2 space-y-3 border-b border-slate-100">
        <div className="grid grid-cols-[minmax(0,1fr)_260px] gap-3">
          <input
            value={patientSearch}
            onChange={(event) => onPatientSearchChange(event.target.value)}
            placeholder="환자 이름 검색"
            className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-400"
          />
          <select
            value={selectedPatientId ?? ''}
            onChange={(event) =>
              onPatientChange(
                event.target.value ? Number(event.target.value) : null,
              )
            }
            className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-400"
          >
            <option value="">전체 환자</option>
            {patients.map((patient) => (
              <option key={patient.patientId} value={patient.patientId}>
                {patientOptionLabel(patient)}
              </option>
            ))}
          </select>
        </div>
        <div className="text-xs text-slate-400">
          {isPatientsLoading
            ? '환자 목록을 불러오는 중입니다.'
            : `${patients.length}명의 입원 환자`}
        </div>
      </div>
      <FilterTabs active={activeFilter} counts={counts} onChange={onFilterChange} />
      <div className="flex-1 overflow-y-auto scrollbar-thin pt-1">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-40 text-slate-400">
            <span className="text-3xl mb-2">✓</span>
            <p className="text-base">해당하는 요청이 없습니다</p>
          </div>
        ) : (
          filtered.map(item => (
            <RequestCard
              key={item.id}
              item={item}
              isSelected={selectedId === item.id}
              onSelect={() => onSelect(item.id)}
              onRespond={() => onRespond(item.id)}
            />
          ))
        )}
        <div className="h-4" />
      </div>
    </div>
  );
}
