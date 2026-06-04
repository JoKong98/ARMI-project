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
    dotColor: 'bg-[var(--armi-status-pending-dot)]',
    className: 'text-[var(--armi-status-pending-text)] bg-[var(--armi-status-pending-bg)] border-[var(--armi-status-pending-border)]',
  },
  IN_PROGRESS: {
    label: '응답 중',
    dotColor: 'bg-[var(--armi-status-in-progress-dot)]',
    className: 'text-[var(--armi-status-in-progress-text)] bg-[var(--armi-status-in-progress-bg)] border-[var(--armi-status-in-progress-border)]',
  },
  RESOLVED: {
    label: '완료',
    dotColor: 'bg-[var(--armi-status-resolved-dot)]',
    className: 'text-[var(--armi-status-resolved-text)] bg-[var(--armi-status-resolved-bg)] border-[var(--armi-status-resolved-border)]',
  },
  CANCELED: {
    label: '취소',
    dotColor: 'bg-[var(--armi-status-canceled-dot)]',
    className: 'text-[var(--armi-status-canceled-text)] bg-[var(--armi-status-canceled-bg)] border-[var(--armi-status-canceled-border)]',
  },
};

export default function StatusBadge({ status, size = 'sm' }: Props) {
  const { label, dotColor, className } = CONFIG[status];
  const sizeClass = size === 'md' ? 'armi-badge-md gap-2' : 'armi-badge-sm gap-1.5';
  const dotSize = size === 'md' ? 'h-2.5 w-2.5' : 'h-2 w-2';

  return (
    <span className={`armi-badge ${sizeClass} ${className}`}>
      <span className={`flex-shrink-0 rounded-[var(--armi-radius-pill)] ${dotSize} ${dotColor}`} />
      {label}
    </span>
  );
}
