import type { CSSProperties } from 'react';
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

function cardTone(isResolved: boolean, isChecked: boolean): {
  borderColor: string;
  glowColor: string;
} {
  if (isResolved) {
    return {
      borderColor: 'var(--armi-color-ink-10)',
      glowColor: 'var(--armi-color-ink-05)',
    };
  }

  if (isChecked) {
    return {
      borderColor: 'var(--armi-border-card)',
      glowColor: 'var(--armi-color-ink-09)',
    };
  }

  return {
    borderColor: 'var(--armi-border-card)',
    glowColor: 'var(--armi-color-ink-12)',
  };
}

export default function MemoCard({ memo, isSelected, onSelect }: Props) {
  const isChecked = memo.inquiryStatus === 'CHECKED';
  const isResolved = memo.inquiryStatus === 'RESOLVED';
  const isDone = isChecked || isResolved;
  const tone = cardTone(isResolved, isChecked);
  const selectedBorder = isResolved ? 'var(--armi-color-ink-34)' : 'var(--armi-color-ink-80)';
  const cardStyle = {
    '--armi-card-accent-border': isSelected ? selectedBorder : tone.borderColor,
    '--armi-card-accent-glow': tone.glowColor,
    borderColor: isSelected ? selectedBorder : tone.borderColor,
  } as CSSProperties;

  return (
    <article
      onClick={onSelect}
      className={`armi-glass-card armi-card-motion relative flex min-h-[252px] cursor-pointer flex-col overflow-hidden rounded-[var(--armi-radius-card)] ${
        isDone ? 'opacity-[0.72]' : ''
      } ${isSelected ? 'armi-card-selected' : ''}`}
      style={cardStyle}
    >
      <div className="flex flex-1 flex-col px-[var(--armi-card-padding)] pt-4 pb-3">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="mb-2 flex flex-wrap items-center gap-1.5">
              <span className="armi-chip armi-chip-sm border-[var(--armi-color-ink-16)] bg-[var(--armi-color-ink-07)] text-[13px] font-bold text-[var(--armi-text-primary)]">
                {memo.roomCode}호
              </span>
              {memo.bedNumber && (
                <span className="armi-chip armi-chip-sm border-[var(--armi-color-ink-09)] bg-transparent text-[11px] font-medium text-[var(--armi-text-tertiary)]">
                  {memo.bedNumber}침상
                </span>
              )}
            </div>
            <h3 className="armi-text-card-title truncate">{memo.patientName}</h3>
            {(memo.gender || memo.age || memo.admissionDay) && (
              <p className="armi-text-caption mt-1 truncate">
                {[
                  memo.gender,
                  memo.age != null ? `${memo.age}세` : null,
                  memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null,
                ].filter(Boolean).join(' · ')}
              </p>
            )}
          </div>
          <span className={`armi-badge armi-badge-sm flex-shrink-0 ${statusClass(isResolved, isChecked)}`}>
            {isResolved ? '처리 완료' : isChecked ? '확인됨' : '미확인'}
          </span>
        </div>

        <div className="mb-3 h-px bg-[var(--armi-border-subtle)]" />

        {memo.category && (
          <p className="armi-text-label mb-2">{CATEGORY_LABEL[memo.category] ?? memo.category}</p>
        )}

        <div className="min-h-[74px] rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-3.5 py-3">
          <p className="armi-text-body-strong line-clamp-3 text-[var(--armi-text-primary)]">{memo.content}</p>
        </div>

        {memo.question && (
          <p className="armi-text-caption mt-2 line-clamp-1 rounded-[var(--armi-radius-md)] border border-[var(--armi-status-in-progress-border)] bg-[var(--armi-status-in-progress-bg)] px-3 py-2 italic text-[var(--armi-status-in-progress-text)]">
            &ldquo;{memo.question}&rdquo;
          </p>
        )}

        <div className="mt-auto flex items-center justify-between gap-3 pt-3">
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
    </article>
  );
}
