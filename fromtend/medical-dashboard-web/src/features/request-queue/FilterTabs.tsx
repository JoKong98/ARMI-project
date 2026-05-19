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
  urgent?: boolean;
}

const TABS: Tab[] = [
  { key: 'all', label: '전체' },
  { key: 'EMERGENCY', label: '긴급', urgent: true },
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

export default function FilterTabs({ active, counts, onChange }: Props) {
  return (
    <div className="border-b border-[var(--armi-border-subtle)] bg-[var(--armi-surface-subbar)] px-[var(--armi-page-padding-x)] py-2.5 backdrop-blur-md">
      <div className="flex flex-wrap items-center gap-3">
        {TABS.map(({ key, label, urgent }) => {
          const count = countFor(key, counts);
          const isActive = active === key;
          const activeColor = urgent && count > 0 ? 'var(--armi-emergency)' : 'var(--armi-text-primary)';
          const inactiveColor = urgent && count > 0 ? 'var(--armi-emergency)' : 'var(--armi-text-secondary)';

          return (
            <button
              key={key}
              type="button"
              onClick={() => onChange(key)}
              className="armi-filter-chip flex items-center gap-2 rounded-[var(--armi-radius-md)] border px-4 py-2"
              style={
                isActive
                  ? {
                      background: urgent ? 'var(--armi-emergency-bg)' : 'var(--armi-color-ink-07)',
                      borderColor: urgent ? 'var(--armi-emergency-border)' : 'var(--armi-color-ink-42)',
                      color: activeColor,
                    }
                  : {
                      background: 'var(--armi-color-white)',
                      borderColor: urgent && count > 0 ? 'var(--armi-color-emergency-35)' : 'var(--armi-color-ink-16)',
                      color: inactiveColor,
                    }
              }
            >
              {urgent && count > 0 && (
                <span className="flex h-4 w-4 items-center justify-center rounded-[var(--armi-radius-pill)] border border-[var(--armi-color-emergency-35)] text-[var(--armi-text-micro-size)] leading-none">
                  !
                </span>
              )}
              <span className="armi-font-num font-bold leading-none" style={{ fontSize: 'var(--armi-text-filter-count-size)' }}>
                {count}
              </span>
              <span className="armi-text-caption font-semibold">{label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
