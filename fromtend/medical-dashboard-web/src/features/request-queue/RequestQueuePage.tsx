import type { FilterType, RequestItem } from '../../types/request';
import RequestList from './RequestList';
import RequestDetail from './RequestDetail';

interface Props {
  requests: RequestItem[];
  activeFilter: FilterType;
  selectedId: string | null;
  onFilterChange: (f: FilterType) => void;
  onSelect: (id: string) => void;
  onRespond: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
  onEmergencyStopRobot: (robotId?: string) => void;
  onCancelMission: (requestId: RequestItem['id']) => void | Promise<void>;
  cancelingRequestIds: Set<RequestItem['id']>;
}

export default function RequestQueuePage({
  requests, activeFilter, selectedId,
  onFilterChange, onSelect, onRespond, onComplete, onEmergencyStopRobot,
  onCancelMission, cancelingRequestIds,
}: Props) {
  const selectedItem = requests.find(r => r.id === selectedId) ?? null;

  return (
    <div className="flex flex-1 min-h-0">
      {/* Left: list */}
      <div className="w-[56%] flex flex-col border-r border-slate-200 min-h-0">
        <RequestList
          requests={requests}
          activeFilter={activeFilter}
          selectedId={selectedId}
          onFilterChange={onFilterChange}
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
        />
      </div>
    </div>
  );
}
