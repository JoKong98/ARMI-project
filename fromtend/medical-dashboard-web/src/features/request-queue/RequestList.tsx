import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
import FilterTabs from './FilterTabs';
import RequestCard from './RequestCard';
import { ROOM_FILTER_OPTIONS, type RoomFilter } from './roomFilter';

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
  roomFilter: RoomFilter;
  roomCounts: Record<RoomFilter, number>;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
  onSortModeChange: (mode: SortMode) => void;
  onPatientSearchChange: (value: string) => void;
  onPatientChange: (patientId: number | null) => void;
  onRoomFilterChange: (room: RoomFilter) => void;
  onSelect: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
}

function patientOptionLabel(patient: PatientItem): string {
  const bedLabel =
    patient.roomCode && patient.bedNumber
      ? `${patient.roomCode}-${patient.bedNumber}`
      : '병상 미배정';

  return `${patient.name} / ${bedLabel}`;
}

function roomOptions(): RoomFilter[] {
  return ['ALL', ...ROOM_FILTER_OPTIONS];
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
  roomFilter,
  roomCounts,
  isPatientsLoading,
  onFilterChange,
  onSortModeChange,
  onPatientSearchChange,
  onPatientChange,
  onRoomFilterChange,
  onSelect,
  onComplete,
}: Props) {
  return (
    <div className="flex h-full flex-col bg-transparent">
      <div className="armi-glass-panel border-b px-[var(--armi-page-padding-x)] pt-4 pb-3">
        <div className="mb-3 flex items-center justify-between gap-4">
          <div>
            <p className="armi-text-section-title">요청 목록</p>
            <p className="armi-text-caption mt-1">
              기존 API와 상태 흐름은 유지하고 병실, 환자, 정렬 조건만 조정합니다.
            </p>
          </div>
          <div className="armi-chip armi-chip-md text-[var(--armi-text-secondary)]">
            {isPatientsLoading ? '환자 목록 로딩 중' : `환자 ${patients.length}명`}
          </div>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_220px_160px] gap-3">
          <input
            value={patientSearch}
            onChange={(event) => onPatientSearchChange(event.target.value)}
            placeholder="환자 이름, 병실, 침상 검색"
            className="armi-input"
          />
          <select
            value={selectedPatientId ?? ''}
            onChange={(event) =>
              onPatientChange(
                event.target.value ? Number(event.target.value) : null,
              )
            }
            className="armi-input"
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
            className="armi-input"
          >
            <option value="latest">최신순</option>
            <option value="oldest">오래된순</option>
            <option value="priority">우선순위</option>
          </select>
        </div>
      </div>

      <FilterTabs active={activeFilter} counts={counts} onChange={onFilterChange} />

      <div className="border-b border-[var(--armi-border-subtle)] px-[var(--armi-page-padding-x)] py-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {roomOptions().map((room) => {
            const active = roomFilter === room;
            const count = roomCounts[room] ?? 0;

            return (
              <button
                key={room}
                type="button"
                onClick={() => onRoomFilterChange(room)}
                className="armi-filter-chip inline-flex items-center gap-1.5 rounded-[var(--armi-radius-pill)] border px-3 py-1 font-semibold"
                style={
                  active
                    ? {
                        background: 'var(--armi-filter-active-bg)',
                        borderColor: 'var(--armi-filter-active-border)',
                        color: 'var(--armi-text-primary)',
                        fontSize: 'var(--armi-text-body-small-size)',
                      }
                    : {
                        background: 'var(--armi-filter-bg)',
                        borderColor: 'var(--armi-filter-border)',
                        color: 'var(--armi-text-tertiary)',
                        fontSize: 'var(--armi-text-body-small-size)',
                      }
                }
              >
                {room === 'ALL' ? '전체' : room}
                <span className="armi-font-num inline-flex h-4 min-w-4 items-center justify-center rounded-[var(--armi-radius-pill)] bg-[var(--armi-color-ink-07)] px-1 font-bold" style={{ fontSize: 'var(--armi-text-micro-size)' }}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="scrollbar-thin flex-1 overflow-y-auto px-2 pt-3">
        {requests.length === 0 ? (
          <div className="mx-4 mt-3 flex h-44 flex-col items-center justify-center rounded-[var(--armi-radius-xl)] border border-dashed border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] text-[var(--armi-text-tertiary)]">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-[var(--armi-radius-pill)] border border-[var(--armi-border-card)] bg-[var(--armi-color-ink-07)] font-bold text-[var(--armi-text-primary)]">
              0
            </div>
            <p className="armi-text-body font-semibold">조건에 맞는 요청이 없습니다</p>
            <p className="armi-text-caption mt-1">
              필터를 변경하거나 신규 요청 수신을 기다려 주세요.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-[var(--armi-list-gap)] px-2 pb-4">
            {requests.map((item) => (
              <RequestCard
                key={item.id}
                item={item}
                isSelected={selectedId === item.id}
                onSelect={() => onSelect(item.id)}
                onComplete={() => onComplete(item.id, '')}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
