import type { RequestStatus } from '../types/request';

interface Props {
  status: RequestStatus;
  size?: 'sm' | 'md';
}

const CONFIG: Record<
  RequestStatus,
  { label: string; dotColor: string; className: string }
> = {
  PENDING: {
    label: '미응답',
    dotColor: 'bg-amber-500',
    className: 'text-amber-700 bg-amber-50 border border-amber-200',
  },
  IN_PROGRESS: {
    label: '응답 중',
    dotColor: 'bg-blue-500',
    className: 'text-blue-700 bg-blue-50 border border-blue-200',
  },
  RESOLVED: {
    label: '완료',
    dotColor: 'bg-emerald-500',
    className: 'text-emerald-700 bg-emerald-50 border border-emerald-200',
  },
  CANCELED: {
    label: '취소',
    dotColor: 'bg-slate-400',
    className: 'text-slate-600 bg-slate-50 border border-slate-200',
  },
};

export default function StatusBadge({ status, size = 'sm' }: Props) {
  const { label, dotColor, className } = CONFIG[status];
  const sizeClass =
    size === 'md'
      ? 'px-3 py-1.5 text-base gap-2'
      : 'px-2.5 py-1 text-sm gap-1.5';
  const dotSize = size === 'md' ? 'w-2.5 h-2.5' : 'w-2 h-2';

  return (
    <span className={`inline-flex items-center rounded-full font-medium ${sizeClass} ${className}`}>
      <span className={`rounded-full flex-shrink-0 ${dotSize} ${dotColor}`} />
      {label}
    </span>
  );
}
