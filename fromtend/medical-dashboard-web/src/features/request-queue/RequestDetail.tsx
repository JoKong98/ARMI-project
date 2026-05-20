import type { ReactNode } from 'react';
import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import StatusBadge from '../../components/StatusBadge';
import { hasVisibleRequestText } from './requestText';

interface Props {
  item: RequestItem | null;
  onComplete: (id: string, notes: string) => void;
  isUpdatingStatus: boolean;
}

function formatTime(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function elapsed(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);

  if (m < 1) return '방금';
  if (m < 60) return `${m}분 경과`;

  const h = Math.floor(m / 60);
  return `${h}시간 ${m % 60}분 경과`;
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-4 border-b border-[var(--armi-border-subtle)] py-3 last:border-b-0">
      <span className="armi-text-label w-24 flex-shrink-0">{label}</span>
      <span className="armi-text-body flex-1">{children}</span>
    </div>
  );
}

export default function RequestDetail({
  item,
  onComplete,
  isUpdatingStatus,
}: Props) {
  if (!item) {
    return (
      <div className="flex h-full select-none flex-col items-center justify-center bg-[var(--armi-surface-overlay)] text-center text-[var(--armi-text-tertiary)]">
        <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-[var(--armi-radius-pill)] border border-[var(--armi-border-card)] bg-[var(--armi-color-ink-07)] font-bold text-[var(--armi-text-primary)]">
          AR
        </div>
        <p className="armi-text-body font-semibold">요청을 선택해 주세요</p>
        <p className="armi-text-caption mt-1 max-w-xs">
          왼쪽 요청 카드에서 항목을 선택하면 환자 요청 내용과 처리 액션이 표시됩니다.
        </p>
      </div>
    );
  }

  const resolved = item.status === 'RESOLVED';
  const showRequestText = hasVisibleRequestText(item.requestedText);

  const handleComplete = () => {
    onComplete(item.id, '');
  };
  const canComplete = item.status === 'PENDING' || item.status === 'IN_PROGRESS';

  return (
    <div className="flex h-full flex-col bg-[var(--armi-surface-overlay)]">
      <div className="armi-glass-panel border-b px-[var(--armi-page-padding-x)] pt-5 pb-4">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="armi-chip armi-chip-md text-[var(--armi-text-primary)]" style={{ fontSize: 'var(--armi-text-display-size)', lineHeight: 'var(--armi-text-display-line)' }}>
                {item.roomCode}호
              </span>
              {item.bedNumber && (
                <span className="armi-chip armi-chip-md bg-[var(--armi-color-ink-05)] text-[var(--armi-text-tertiary)]">
                  {item.bedNumber}침상
                </span>
              )}
            </div>
            <h2 className="armi-text-page-title mt-3 truncate">{item.patientName}</h2>
          </div>

          <div className="flex flex-shrink-0 flex-col items-end gap-2">
            <PriorityBadge priority={item.priority} size="md" resolved={resolved} />
            <StatusBadge status={item.status} size="md" />
          </div>
        </div>

        {item.priority === 'EMERGENCY' && !resolved && (
          <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-color-emergency-28)] bg-[var(--armi-emergency-bg)] px-4 py-3 text-[var(--armi-emergency)]">
            <p className="armi-text-body font-bold text-[var(--armi-emergency)]">긴급 대응 필요</p>
            <p className="armi-text-body-small mt-1 text-[var(--armi-emergency)]">
              긴급 호출 신호가 포함된 요청입니다. 로봇 상태와 환자 위치를 먼저 확인하세요.
            </p>
          </div>
        )}
      </div>

      <div className="scrollbar-thin flex-1 space-y-[var(--armi-section-gap)] overflow-y-auto px-[var(--armi-page-padding-x)] py-5">
        <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-5">
          <p className="armi-text-label mb-3">요청 내용</p>
          {showRequestText ? (
            <p className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-4 font-bold leading-relaxed tracking-[var(--armi-letter-body-tight)] text-[var(--armi-text-primary)]" style={{ fontSize: 'var(--armi-text-page-title-size)' }}>
              {item.requestedText}
            </p>
          ) : (
            <p className="armi-text-body rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-4 font-semibold">
              요청 본문이 제공되지 않았습니다.
            </p>
          )}
          {item.reasonForStaff && (
            <div className="mt-3 rounded-[var(--armi-radius-lg)] border border-[var(--armi-status-pending-border)] bg-[var(--armi-status-pending-bg)] px-4 py-3">
              <p className="armi-text-caption mb-1 font-bold text-[var(--armi-status-pending-text)]">
                의료진 전달 사유
              </p>
              <p className="armi-text-body text-[var(--armi-status-pending-text)]">
                {item.reasonForStaff}
              </p>
            </div>
          )}
        </section>

        <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
          <p className="armi-text-label mb-2">현재 처리 상태</p>
          <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-subtle)] bg-[var(--armi-surface-overlay-strong)] px-4">
            <InfoRow label="요청 시각">
              <span className="armi-font-num">{formatTime(item.createdAt)}</span>
              <span className="ml-2 text-[var(--armi-text-muted)]">
                ({elapsed(item.createdAt)})
              </span>
            </InfoRow>
            {item.missionStatus && (
              <InfoRow label="미션 상태">{item.missionStatus}</InfoRow>
            )}
            {item.robotId && <InfoRow label="로봇">{item.robotId}</InfoRow>}
          </div>
        </section>
      </div>

      <div className="border-t border-[var(--armi-border-subtle)] bg-[var(--armi-surface-header)] px-[var(--armi-page-padding-x)] py-4 backdrop-blur-md">
        {canComplete && (
          <button
            type="button"
            onClick={handleComplete}
            disabled={isUpdatingStatus}
            className="armi-button armi-button-primary armi-button-md w-full disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isUpdatingStatus ? '처리 중...' : '요청 완료'}
          </button>
        )}

        {item.status === 'RESOLVED' && (
          <div className="w-full rounded-[var(--armi-radius-lg)] border border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] py-3 text-center font-semibold text-[var(--armi-status-resolved-text)]" style={{ fontSize: 'var(--armi-text-body-size)' }}>
            처리가 완료된 요청입니다.
          </div>
        )}

        {item.status === 'CANCELED' && (
          <div className="w-full rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-04)] py-3 text-center font-semibold text-[var(--armi-text-tertiary)]" style={{ fontSize: 'var(--armi-text-body-size)' }}>
            취소된 요청입니다.
          </div>
        )}
      </div>
    </div>
  );
}
