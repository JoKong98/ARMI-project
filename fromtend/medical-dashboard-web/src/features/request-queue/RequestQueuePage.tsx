import type { FilterType, RequestItem } from '../../types/request';
import type { PatientItem } from '../../types/patient';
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
  patients: PatientItem[];
  patientSearch: string;
  selectedPatientId: number | null;
  isPatientsLoading: boolean;
  onFilterChange: (f: FilterType) => void;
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
  requests, counts, activeFilter, selectedId, patients, patientSearch,
  selectedPatientId, isPatientsLoading, onFilterChange, onPatientSearchChange,
  onPatientChange, onSelect, onRespond, onComplete, onEmergencyStopRobot,
  onCancelMission, cancelingRequestIds, updatingRequestIds,
}: Props) {
  const selectedItem = requests.find(r => r.id === selectedId) ?? null;

  return (
    <div className="flex flex-1 min-h-0">
      {/* Left: list */}
      <div className="w-[56%] flex flex-col border-r border-slate-200 min-h-0">
        <RequestList
          requests={requests}
          counts={counts}
          activeFilter={activeFilter}
          selectedId={selectedId}
          patients={patients}
          patientSearch={patientSearch}
          selectedPatientId={selectedPatientId}
          isPatientsLoading={isPatientsLoading}
          onFilterChange={onFilterChange}
          onPatientSearchChange={onPatientSearchChange}
          onPatientChange={onPatientChange}
          onSelect={onSelect}
          onRespond={onRespond}
        />
      </div>

      {/* Right: detail */}
      <div className="w-[44%] flex flex-col min-h-0 overflow-hidden">
        <RequestDetail
          item={selectedItem}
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
