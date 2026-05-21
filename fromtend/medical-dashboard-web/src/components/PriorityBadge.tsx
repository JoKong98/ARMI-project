import type { Priority } from '../types/request';

interface Props {
  priority: Priority;
  size?: 'sm' | 'md';
  resolved?: boolean;
}

const CONFIG: Record<Priority, { label: string; className: string }> = {
  EMERGENCY: {
    label: '긴급요청',
    className: 'border-[var(--armi-priority-emergency-border)] bg-[var(--armi-priority-emergency-bg)] text-[var(--armi-priority-emergency-text)]',
  },
  HIGH: {
    label: '중요요청',
    className: 'border-[var(--armi-priority-high-border)] bg-[var(--armi-priority-high-bg)] text-[var(--armi-priority-high-text)]',
  },
  NORMAL: {
    label: '일반요청',
    className: 'border-[var(--armi-priority-normal-border)] bg-[var(--armi-priority-normal-bg)] text-[var(--armi-priority-normal-text)]',
  },
};

export default function PriorityBadge({
  priority,
  size = 'sm',
  resolved = false,
}: Props) {
  const { label, className } = CONFIG[priority];
  const sizeClass = size === 'md' ? 'armi-badge-md' : 'armi-badge-sm';
  const toneClass = resolved
    ? 'border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-05)] text-[var(--armi-text-tertiary)]'
    : className;

  return <span className={`armi-badge ${sizeClass} ${toneClass}`}>{label}</span>;
}
