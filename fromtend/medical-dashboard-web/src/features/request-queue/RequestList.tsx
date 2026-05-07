import type { FilterType, RequestItem } from '../../types/request';
import FilterTabs from './FilterTabs';
import RequestCard from './RequestCard';

interface Props {
  requests: RequestItem[];
  activeFilter: FilterType;
  selectedId: string | null;
  onFilterChange: (f: FilterType) => void;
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

const PRIORITY_ORDER: Record<string, number> = { EMERGENCY: 0, NORMAL: 1 };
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

export default function RequestList({ requests, activeFilter, selectedId, onFilterChange, onSelect, onRespond }: Props) {
  const filtered = sortRequests(filterRequests(requests, activeFilter));

  return (
    <div className="flex flex-col h-full">
      <FilterTabs active={activeFilter} requests={requests} onChange={onFilterChange} />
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
