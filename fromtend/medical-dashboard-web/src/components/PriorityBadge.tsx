import type { Priority } from '../types/request';

interface Props {
  priority: Priority;
  size?: 'sm' | 'md';
  resolved?: boolean;
}

const CONFIG: Record<Priority, { label: string; className: string }> = {
  EMERGENCY: {
    label: '긴급 호출',
    className: 'bg-red-100 text-red-700 border border-red-200',
  },
  HIGH: {
    label: '우선 대응',
    className: 'bg-orange-100 text-orange-700 border border-orange-200',
  },
  NORMAL: {
    label: '일반 요청',
    className: 'bg-slate-100 text-slate-600 border border-slate-200',
  },
};

export default function PriorityBadge({
  priority,
  size = 'sm',
  resolved = false,
}: Props) {
  const { label, className } = CONFIG[priority];
  const sizeClass =
    size === 'md'
      ? 'px-3 py-1.5 text-base font-semibold'
      : 'px-2.5 py-1 text-sm font-semibold';
  const toneClass = resolved
    ? 'bg-emerald-100 text-emerald-700 border border-emerald-200'
    : className;

  return (
    <span className={`inline-flex items-center rounded-full ${sizeClass} ${toneClass}`}>
      {label}
    </span>
  );
}
