import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
import type { RoundMemo } from '../../types/roundMemo';
import type { RoomFilter } from './roomFilter';
import RequestList from './RequestList';
import RequestDetail from './RequestDetail';

interface Props {
  requests: RequestItem[];
  selectedRequest: RequestItem | null;
  selectedRequestMemos: RoundMemo[];
  counts: {
    all: number;
    emergency: number;
    pending: number;
    inProgress: number;
    resolved: number;
  };
  activeFilter: FilterType;
  selectedId: string | null;
  sortMode: 'latest' | 'oldest' | 'priority';
  patients: PatientItem[];
  patientSearch: string;
  selectedPatientId: number | null;
  roomFilter: RoomFilter;
  roomCounts: Record<RoomFilter, number>;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
  onSortModeChange: (mode: 'latest' | 'oldest' | 'priority') => void;
  onPatientSearchChange: (value: string) => void;
  onPatientChange: (patientId: number | null) => void;
  onRoomFilterChange: (room: RoomFilter) => void;
  onSelect: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
  updatingRequestIds: Set<RequestItem['id']>;
}

export default function RequestQueuePage({
  requests,
  selectedRequest,
  selectedRequestMemos,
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
  updatingRequestIds,
}: Props) {
  return (
    <div className="flex flex-1 min-h-0 armi-shell">
      <div className="flex min-h-0 w-[58%] flex-col border-r border-[var(--armi-border-strong)]">
        <RequestList
          requests={requests}
          counts={counts}
          activeFilter={activeFilter}
          selectedId={selectedId}
          sortMode={sortMode}
          patients={patients}
          patientSearch={patientSearch}
          selectedPatientId={selectedPatientId}
          roomFilter={roomFilter}
          roomCounts={roomCounts}
          isPatientsLoading={isPatientsLoading}
          onFilterChange={onFilterChange}
          onSortModeChange={onSortModeChange}
          onPatientSearchChange={onPatientSearchChange}
          onPatientChange={onPatientChange}
          onRoomFilterChange={onRoomFilterChange}
          onSelect={onSelect}
          onComplete={onComplete}
        />
      </div>

      <div className="flex min-h-0 w-[42%] flex-col overflow-hidden">
        <RequestDetail
          item={selectedRequest}
          relatedMemos={selectedRequestMemos}
          onComplete={onComplete}
          isUpdatingStatus={
            selectedRequest ? updatingRequestIds.has(selectedRequest.id) : false
          }
        />
      </div>
    </div>
  );
}
