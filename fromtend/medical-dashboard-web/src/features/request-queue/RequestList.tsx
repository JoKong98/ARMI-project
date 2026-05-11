import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
import FilterTabs from './FilterTabs';
import RequestCard from './RequestCard';

type SortMode = 'latest' | 'oldest' | 'priority';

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
  sortMode: SortMode;
  patients: PatientItem[];
  patientSearch: string;
  selectedPatientId: number | null;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
  onSortModeChange: (mode: SortMode) => void;
  onPatientSearchChange: (value: string) => void;
  onPatientChange: (patientId: number | null) => void;
  onSelect: (id: string) => void;
  onRespond: (id: string) => void;
}

function filterRequests(requests: RequestItem[], filter: FilterType): RequestItem[] {
  switch (filter) {
    case 'EMERGENCY':
      return requests.filter((request) => request.priority === 'EMERGENCY');
    case 'PENDING':
      return requests.filter((request) => request.status === 'PENDING');
    case 'IN_PROGRESS':
      return requests.filter((request) => request.status === 'IN_PROGRESS');
    case 'RESOLVED':
      return requests.filter((request) => request.status === 'RESOLVED');
    default:
      return requests;
  }
}

const PRIORITY_ORDER: Record<string, number> = {
  HIGH: 0,
  NORMAL: 1,
  EMERGENCY: 2,
};

function isPinnedEmergency(item: RequestItem): boolean {
  return item.priority === 'EMERGENCY' && item.status !== 'RESOLVED';
}

function sortRequests(items: RequestItem[], sortMode: SortMode): RequestItem[] {
  const pinnedEmergencyItems = items
    .filter(isPinnedEmergency)
    .sort(
      (a, b) =>
        new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
    );

  const otherItems = items
    .filter((item) => !isPinnedEmergency(item))
    .sort((a, b) => {
      if (sortMode === 'oldest') {
        return new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime();
      }

      if (sortMode === 'priority') {
        const rankA = PRIORITY_ORDER[a.priority] ?? 99;
        const rankB = PRIORITY_ORDER[b.priority] ?? 99;

        if (rankA !== rankB) {
          return rankA - rankB;
        }
      }

      return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
    });

  return [...pinnedEmergencyItems, ...otherItems];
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
  sortMode,
  patients,
  patientSearch,
  selectedPatientId,
  isPatientsLoading,
  onFilterChange,
  onSortModeChange,
  onPatientSearchChange,
  onPatientChange,
  onSelect,
  onRespond,
}: Props) {
  const filtered = sortRequests(filterRequests(requests, activeFilter), sortMode);

  return (
    <div className="flex h-full flex-col bg-slate-50/60">
      <div className="border-b border-slate-200 bg-white px-4 pt-4 pb-3">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <p className="text-lg font-semibold text-slate-800">요청 필터</p>
            <p className="text-sm text-slate-500">
              환자 검색과 정렬 기준을 조정해 우선 대응 요청을 빠르게 확인합니다.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500">
            {isPatientsLoading
              ? '환자 목록을 불러오는 중입니다.'
              : `${patients.length}명의 입원 환자`}
          </div>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_240px_190px] gap-3">
          <input
            value={patientSearch}
            onChange={(event) => onPatientSearchChange(event.target.value)}
            placeholder="환자 이름으로 검색"
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3.5 text-base text-slate-700 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-400"
          />
          <select
            value={selectedPatientId ?? ''}
            onChange={(event) =>
              onPatientChange(
                event.target.value ? Number(event.target.value) : null,
              )
            }
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3.5 text-base text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            <option value="">전체 환자</option>
            {patients.map((patient) => (
              <option key={patient.patientId} value={patient.patientId}>
                {patientOptionLabel(patient)}
              </option>
            ))}
          </select>
          <select
            value={sortMode}
            onChange={(event) => onSortModeChange(event.target.value as SortMode)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3.5 text-base text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            <option value="latest">최신순</option>
            <option value="oldest">오래된순</option>
            <option value="priority">위험도순</option>
          </select>
        </div>
      </div>

      <FilterTabs active={activeFilter} counts={counts} onChange={onFilterChange} />

      <div className="flex-1 overflow-y-auto scrollbar-thin px-1 pt-2">
        {filtered.length === 0 ? (
          <div className="mx-4 mt-3 flex h-44 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white text-slate-400">
            <span className="mb-2 text-4xl">📭</span>
            <p className="text-lg font-medium">해당하는 요청이 없습니다</p>
            <p className="mt-1 text-sm text-slate-400">
              필터 조건을 변경하거나 새로운 요청 수신을 기다려 주세요.
            </p>
          </div>
        ) : (
          filtered.map((item) => (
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
