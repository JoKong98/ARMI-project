import type { CSSProperties } from 'react';
import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import { hasVisibleRequestText } from './requestText';

interface Props {
  item: RequestItem;
  isSelected: boolean;
  onSelect: () => void;
  onComplete: () => void;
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

function isResolved(item: RequestItem) {
  return item.status === 'RESOLVED';
}

function isInactive(item: RequestItem) {
  return item.status === 'RESOLVED' || item.status === 'CANCELED';
}

function cardTone(item: RequestItem): {
  borderColor: string;
  glowColor: string;
  accentWidth: string;
} {
  if (item.status === 'RESOLVED') {
    return {
      borderColor: 'var(--armi-color-ink-10)',
      glowColor: 'var(--armi-color-ink-05)',
      accentWidth: '1px',
    };
  }

  if (item.status === 'CANCELED') {
    return {
      borderColor: 'var(--armi-color-ink-48)',
      glowColor: 'var(--armi-color-ink-09)',
      accentWidth: '1px',
    };
  }

  if (item.priority === 'EMERGENCY') {
    return {
      borderColor: 'var(--armi-emergency-border)',
      glowColor: 'var(--armi-color-emergency-28)',
      accentWidth: '1.5px',
    };
  }

  if (item.priority === 'HIGH') {
    return {
      borderColor: 'var(--armi-color-ink-48)',
      glowColor: 'var(--armi-color-warning-bg)',
      accentWidth: '1.5px',
    };
  }

  return {
    borderColor: 'var(--armi-color-ink-48)',
    glowColor: 'rgba(255, 255, 255, 0.72)',
    accentWidth: '1px',
  };
}

function selectedBorderColor(item: RequestItem, baseBorderColor: string): string {
  if (item.priority === 'EMERGENCY' && item.status !== 'RESOLVED') {
    return baseBorderColor;
  }

  if (item.status === 'RESOLVED') {
    return 'var(--armi-color-ink-34)';
  }

  if (item.status === 'CANCELED') {
    return 'var(--armi-color-ink-80)';
  }

  return 'var(--armi-color-ink-80)';
}

export default function RequestCard({
  item,
  isSelected,
  onSelect,
  onComplete,
}: Props) {
  const resolved = isResolved(item);
  const inactive = isInactive(item);
  const showRequestText = hasVisibleRequestText(item.requestedText);
  const tone = cardTone(item);
  const accentBorderColor = isSelected
    ? selectedBorderColor(item, tone.borderColor)
    : tone.borderColor;
  const cardStyle = {
    '--armi-card-accent-border': accentBorderColor,
    '--armi-card-accent-glow': tone.glowColor,
    '--armi-card-accent-width': tone.accentWidth,
    borderColor: accentBorderColor,
    opacity: inactive ? 0.58 : 1,
  } as CSSProperties;

  return (
    <article
      onClick={onSelect}
      className={`armi-glass-card armi-card-motion relative flex min-h-[268px] cursor-pointer flex-col overflow-hidden rounded-[var(--armi-radius-card)] ${
        isSelected ? 'armi-card-selected' : ''
      }`}
      style={cardStyle}
    >
      <div className="flex items-start justify-between gap-3 p-[var(--armi-card-padding)] pb-0">
        <div className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center gap-1.5">
            <span className="armi-chip armi-chip-sm border-[var(--armi-color-ink-16)] bg-[var(--armi-color-ink-07)] text-[13px] font-bold text-[var(--armi-text-primary)]">
              {item.roomCode}
            </span>
            {item.bedNumber && (
              <span className="armi-chip armi-chip-sm border-[var(--armi-color-ink-09)] bg-transparent text-[11px] font-medium text-[var(--armi-text-tertiary)]">
                {item.bedNumber}
              </span>
            )}
          </div>
          <h3 className="armi-text-card-title truncate text-[26px] leading-[1.12]">
            {item.patientName}
          </h3>
        </div>

        <div className="flex flex-shrink-0 items-start">
          <PriorityBadge priority={item.priority} resolved={resolved} />
        </div>
      </div>

      <div className="mx-4 mt-3 h-px bg-[var(--armi-border-subtle)]" />

      <div className="flex flex-1 flex-col gap-3 px-[var(--armi-card-padding)] pt-3 pb-16">
        {showRequestText && (
          <p className="armi-text-body-strong line-clamp-4 text-[15px] leading-[1.65] text-[var(--armi-text-primary)]">
            {item.requestedText}
          </p>
        )}

        {!showRequestText && (
          <p className="armi-text-body-strong text-[15px] leading-[1.65] text-[var(--armi-text-secondary)]">
            요청 내용이 없습니다. 병실 정보를 확인해 주세요.
          </p>
        )}
      </div>

      <div className="absolute right-0 bottom-0 left-0 flex items-center justify-between gap-3 border-t border-[var(--armi-border-subtle)] bg-[var(--armi-surface-card)] px-[var(--armi-card-padding)] py-3 backdrop-blur-md">
        <span className="armi-font-num armi-text-caption text-[var(--armi-text-muted)]">
          {elapsed(item.createdAt)}
        </span>

        {item.status === 'PENDING' ? (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              onComplete();
            }}
            className="armi-button armi-button-sm"
          >
            응답 완료
          </button>
        ) : (
          <span className="armi-text-micro">선택하면 상세 내용을 확인합니다</span>
        )}
      </div>
    </article>
  );
}
