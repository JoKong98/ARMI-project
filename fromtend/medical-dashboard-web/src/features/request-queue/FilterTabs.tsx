import type { FilterType } from '../../types/request';

interface Props {
  active: FilterType;
  counts: {
    all: number;
    emergency: number;
    pending: number;
    inProgress: number;
    resolved: number;
  };
  onChange: (f: FilterType) => void;
}

interface Tab {
  key: FilterType;
  label: string;
}

const TABS: Tab[] = [
  { key: 'all',         label: '전체' },
  { key: 'EMERGENCY',   label: '긴급' },
  { key: 'PENDING',     label: '미응답' },
  { key: 'IN_PROGRESS', label: '응답 중' },
  { key: 'RESOLVED',    label: '완료' },
];

function countFor(key: FilterType, counts: Props['counts']): number {
  if (key === 'all') return counts.all;
  if (key === 'EMERGENCY') return counts.emergency;
  if (key === 'PENDING') return counts.pending;
  if (key === 'IN_PROGRESS') return counts.inProgress;
  if (key === 'RESOLVED') return counts.resolved;
  return 0;
}

export default function FilterTabs({ active, counts, onChange }: Props) {
  return (
    <div className="flex items-center gap-1 px-4 pt-4 pb-2 flex-wrap">
      {TABS.map(({ key, label }) => {
        const count = countFor(key, counts);
        const isActive = active === key;
        return (
          <button
            key={key}
            onClick={() => onChange(key)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-full text-base font-medium transition-all ${
              isActive
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100'
            }`}
          >
            {label}
            <span
              className={`text-sm font-bold tabular-nums ${
                isActive ? 'text-emerald-100' : 'text-slate-400'
              }`}
            >
              {count}
            </span>
          </button>
        );
      })}
    </div>
  );
}
