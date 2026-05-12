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
  { key: 'all', label: '전체' },
  { key: 'EMERGENCY', label: '긴급' },
  { key: 'PENDING', label: '미응답' },
  { key: 'IN_PROGRESS', label: '응답 중' },
  { key: 'RESOLVED', label: '완료' },
];

function countFor(key: FilterType, counts: Props['counts']): number {
  if (key === 'all') return counts.all;
  if (key === 'EMERGENCY') return counts.emergency;
  if (key === 'PENDING') return counts.pending;
  if (key === 'IN_PROGRESS') return counts.inProgress;
  if (key === 'RESOLVED') return counts.resolved;
  return 0;
}

function tabTone(key: FilterType, isActive: boolean) {
  if (key === 'EMERGENCY') {
    return isActive
      ? {
          button:
            'border border-red-200 bg-red-50 text-red-700 shadow-sm',
          count: 'bg-white/80 text-red-700',
        }
      : {
          button:
            'border border-red-100 bg-red-50/60 text-red-600 hover:bg-red-50',
          count: 'bg-white text-red-500',
        };
  }

  if (key === 'PENDING') {
    return isActive
      ? {
          button:
            'border border-amber-200 bg-amber-50 text-amber-700 shadow-sm',
          count: 'bg-white/80 text-amber-700',
        }
      : {
          button:
            'border border-amber-100 bg-amber-50/60 text-amber-600 hover:bg-amber-50',
          count: 'bg-white text-amber-500',
        };
  }

  if (key === 'IN_PROGRESS') {
    return isActive
      ? {
          button:
            'border border-blue-200 bg-blue-50 text-blue-700 shadow-sm',
          count: 'bg-white/80 text-blue-700',
        }
      : {
          button:
            'border border-blue-100 bg-blue-50/60 text-blue-600 hover:bg-blue-50',
          count: 'bg-white text-blue-500',
        };
  }

  if (key === 'RESOLVED') {
    return isActive
      ? {
          button:
            'border border-emerald-200 bg-emerald-50 text-emerald-700 shadow-sm',
          count: 'bg-white/80 text-emerald-700',
        }
      : {
          button:
            'border border-emerald-100 bg-emerald-50/60 text-emerald-600 hover:bg-emerald-50',
          count: 'bg-white text-emerald-500',
        };
  }

  return isActive
    ? {
        button: 'border border-slate-200 bg-slate-100 text-slate-800 shadow-sm',
        count: 'bg-white/80 text-slate-700',
      }
    : {
        button:
          'border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-800',
        count: 'bg-white text-slate-500',
      };
}

export default function FilterTabs({ active, counts, onChange }: Props) {
  return (
    <div className="border-b border-slate-200 bg-white px-4 pt-3 pb-3">
      <div className="flex flex-wrap items-center gap-2">
        {TABS.map(({ key, label }) => {
          const count = countFor(key, counts);
          const isActive = active === key;
          const tone = tabTone(key, isActive);

          return (
            <button
              key={key}
              onClick={() => onChange(key)}
              className={`flex min-w-[108px] items-center justify-between gap-3 rounded-xl px-4 py-3 text-base font-semibold transition-all ${tone.button}`}
            >
              {label}
              <span
                className={`rounded-md px-2.5 py-0.5 text-sm font-bold tabular-nums ${tone.count}`}
              >
                {count}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
