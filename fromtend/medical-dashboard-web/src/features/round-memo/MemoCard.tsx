import type { RoundMemo } from '../../types/roundMemo';

interface Props {
  memo: RoundMemo;
  isSelected: boolean;
  onSelect: () => void;
}

function elapsed(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);
  if (m < 1) return '방금';
  if (m < 60) return `${m}분 전`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}시간 전`;
  return `${Math.floor(h / 24)}일 전`;
}

const CATEGORY_LABEL: Record<string, string> = {
  SYMPTOM_REPORT: '증상 보고',
  CARE_REQUEST: '케어 요청',
  QUESTION: '질문',
  COMPLAINT: '불편사항',
};

function statusClass(isResolved: boolean, isChecked: boolean): string {
  if (isResolved) {
    return 'border-[var(--armi-status-canceled-border)] bg-[var(--armi-status-canceled-bg)] text-[var(--armi-status-canceled-text)]';
  }

  if (isChecked) {
    return 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]';
  }

  return 'border-[var(--armi-status-pending-border)] bg-[var(--armi-status-pending-bg)] text-[var(--armi-status-pending-text)]';
}

function statusBarColor(isResolved: boolean, isChecked: boolean): string {
  if (isResolved) return 'var(--armi-status-canceled-dot)';
  if (isChecked) return 'var(--armi-status-resolved-dot)';
  return 'var(--armi-status-pending-dot)';
}

export default function MemoCard({ memo, isSelected, onSelect }: Props) {
  const isChecked = memo.inquiryStatus === 'CHECKED';
  const isResolved = memo.inquiryStatus === 'RESOLVED';
  const isDone = isChecked || isResolved;

  return (
    <div
      onClick={onSelect}
      className={`armi-glass-card armi-card-motion mx-4 mb-2 cursor-pointer overflow-hidden rounded-[var(--armi-radius-panel)] ${
        isDone ? 'opacity-70' : ''
      } ${isSelected ? 'ring-2 ring-[var(--armi-focus-ring)] ring-offset-1' : ''}`}
    >
      <div className="h-1.5 w-full" style={{ background: statusBarColor(isResolved, isChecked) }} />

      <div className="px-[var(--armi-card-padding)] py-3">
        <div className="mb-1.5 flex items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <span className="armi-text-section-title">{memo.roomCode}호</span>
            {memo.bedNumber && (
              <span className="armi-chip armi-chip-sm bg-[var(--armi-color-ink-05)] text-[var(--armi-text-tertiary)]">
                {memo.bedNumber}침상
              </span>
            )}
            <span className="armi-text-body font-semibold text-[var(--armi-text-primary)]">{memo.patientName}</span>
            {(memo.gender || memo.age || memo.admissionDay) && (
              <span className="armi-text-caption">
                {[
                  memo.gender,
                  memo.age != null ? `${memo.age}세` : null,
                  memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null,
                ].filter(Boolean).join(' · ')}
              </span>
            )}
          </div>
          <span className={`armi-badge armi-badge-sm ${statusClass(isResolved, isChecked)}`}>
            {isResolved ? '처리 완료' : isChecked ? '확인됨' : '미확인'}
          </span>
        </div>

        {memo.category && (
          <p className="armi-text-caption mb-1">{CATEGORY_LABEL[memo.category] ?? memo.category}</p>
        )}

        <p className="armi-text-body line-clamp-1 mb-1 text-[var(--armi-text-primary)]">{memo.content}</p>

        {memo.question && (
          <p className="armi-text-caption line-clamp-1 italic">&ldquo;{memo.question}&rdquo;</p>
        )}

        <div className="mt-2 flex items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {memo.painScore !== undefined && (
              <span className="armi-badge armi-badge-sm border-[var(--armi-color-emergency-28)] bg-[var(--armi-emergency-bg)] text-[var(--armi-emergency)]">
                통증 {memo.painScore}/10
              </span>
            )}
            {memo.duration && (
              <span className="armi-badge armi-badge-sm">{memo.duration}</span>
            )}
          </div>
          <span className="armi-text-caption whitespace-nowrap">{elapsed(memo.createdAt)}</span>
        </div>
      </div>
    </div>
  );
}
