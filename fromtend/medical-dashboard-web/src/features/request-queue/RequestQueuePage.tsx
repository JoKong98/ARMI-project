import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
import type { RoundMemo } from '../../types/roundMemo';
import RequestList from './RequestList';
import RequestDetail from './RequestDetail';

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
  sortMode: 'latest' | 'oldest' | 'priority';
  patients: PatientItem[];
  memos: RoundMemo[];
  patientSearch: string;
  selectedPatientId: number | null;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
  onSortModeChange: (mode: 'latest' | 'oldest' | 'priority') => void;
  onPatientSearchChange: (value: string) => void;
  onPatientChange: (patientId: number | null) => void;
  onSelect: (id: string) => void;
  onRespond: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
  onEmergencyStopRobot: (robotId?: string) => void;
  onCancelMission: (requestId: RequestItem['id']) => void | Promise<void>;
  cancelingRequestIds: Set<RequestItem['id']>;
  updatingRequestIds: Set<RequestItem['id']>;
}

export default function RequestQueuePage({
  requests,
  counts,
  activeFilter,
  selectedId,
  sortMode,
  patients,
  memos,
  patientSearch,
  selectedPatientId,
  isPatientsLoading,
  onFilterChange,
  onSortModeChange,
  onPatientSearchChange,
  onPatientChange,
  onSelect,
  onRespond,
  onComplete,
  onEmergencyStopRobot,
  onCancelMission,
  cancelingRequestIds,
  updatingRequestIds,
}: Props) {
  const selectedItem = requests.find((request) => request.id === selectedId) ?? null;
  const relatedMemos = selectedItem?.patientId
    ? memos
        .filter((memo) => memo.patientId === selectedItem.patientId)
        .sort(
          (a, b) =>
            new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
        )
    : [];

  return (
    <div className="flex flex-1 min-h-0">
      <div className="flex min-h-0 w-[56%] flex-col border-r border-slate-200">
        <RequestList
          requests={requests}
          counts={counts}
          activeFilter={activeFilter}
          selectedId={selectedId}
          sortMode={sortMode}
          patients={patients}
          patientSearch={patientSearch}
          selectedPatientId={selectedPatientId}
          isPatientsLoading={isPatientsLoading}
          onFilterChange={onFilterChange}
          onSortModeChange={onSortModeChange}
          onPatientSearchChange={onPatientSearchChange}
          onPatientChange={onPatientChange}
          onSelect={onSelect}
          onRespond={onRespond}
        />
      </div>

      <div className="flex min-h-0 w-[44%] flex-col overflow-hidden">
        <RequestDetail
          item={selectedItem}
          relatedMemos={relatedMemos}
          onRespond={onRespond}
          onComplete={onComplete}
          onEmergencyStopRobot={onEmergencyStopRobot}
          onCancelMission={onCancelMission}
          isCancelingMission={
            selectedItem ? cancelingRequestIds.has(selectedItem.id) : false
          }
          isUpdatingStatus={
            selectedItem ? updatingRequestIds.has(selectedItem.id) : false
          }
        />
      </div>
    </div>
  );
}
