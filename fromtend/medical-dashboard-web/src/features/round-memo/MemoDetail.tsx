import { useState } from 'react';
import type { RoundMemo } from '../../types/roundMemo';

interface Props {
  memo: RoundMemo | null;
  onCheck: (id: string, note?: string) => void | Promise<void>;
  onSaveNote: (id: string, note: string) => void | Promise<void>;
}

function formatTime(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function PainBar({ score }: { score: number }) {
  const color =
    score >= 8
      ? 'var(--armi-emergency)'
      : score >= 5
        ? 'var(--armi-status-pending-dot)'
        : 'var(--armi-status-resolved-dot)';

  return (
    <div className="flex items-center gap-2">
      <div className="h-2.5 flex-1 overflow-hidden rounded-[var(--armi-radius-pill)] bg-[var(--armi-color-ink-07)]">
        <div
          className="h-full rounded-[var(--armi-radius-pill)] transition-all"
          style={{ width: `${score * 10}%`, background: color }}
        />
      </div>
      <span className="armi-font-num w-10 text-right font-bold text-[var(--armi-text-secondary)]">
        {score}/10
      </span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex h-full select-none flex-col items-center justify-center bg-[var(--armi-surface-overlay)] px-8 text-center text-[var(--armi-text-tertiary)]">
      <div className="mb-4 flex h-20 w-20 items-center justify-center rounded-[var(--armi-radius-pill)] border border-[var(--armi-border-card)] bg-[var(--armi-color-ink-07)] font-bold text-[var(--armi-text-primary)]">
        <span className="armi-text-page-title">AR</span>
      </div>
      <p className="armi-text-body font-semibold">메모를 선택해 주세요</p>
      <p className="armi-text-caption mt-1">왼쪽 목록에서 메모를 클릭하면 상세 내용이 표시됩니다.</p>
    </div>
  );
}

function MemoDetailContent({
  memo,
  onCheck,
  onSaveNote,
}: {
  memo: RoundMemo;
  onCheck: (id: string, note?: string) => void | Promise<void>;
  onSaveNote: (id: string, note: string) => void | Promise<void>;
}) {
  const [noteInput, setNoteInput] = useState(memo.memoText ?? '');
  const [saved, setSaved] = useState(false);
  const isChecked = memo.inquiryStatus === 'CHECKED';
  const isResolved = memo.inquiryStatus === 'RESOLVED';

  const handleSave = async () => {
    try {
      await onSaveNote(memo.id, noteInput);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {
      setSaved(false);
    }
  };

  const handleCheck = async () => {
    try {
      await onCheck(memo.id, noteInput);
    } catch {
      setSaved(false);
    }
  };

  return (
    <div className="flex h-full flex-col bg-[var(--armi-surface-overlay)]">
      <div className="armi-glass-panel border-b px-[var(--armi-page-padding-x)] pt-5 pb-4">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="armi-chip armi-chip-md bg-transparent text-[var(--armi-text-primary)]" style={{ fontSize: 'var(--armi-text-page-title-size)', lineHeight: 'var(--armi-text-page-title-line)' }}>
                {memo.roomCode}호
              </span>
              {memo.bedNumber && (
                <span className="armi-chip armi-chip-md bg-transparent text-[var(--armi-text-tertiary)]">
                  {memo.bedNumber}침상
                </span>
              )}
            </div>
            <span className="armi-text-card-title" style={{ fontSize: 'var(--armi-text-display-size)'}} >{memo.patientName}</span>
            <p className="armi-text-body mt-2">
              {[
                memo.gender,
                memo.age != null ? `${memo.age}세` : null,
                memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null,
              ].filter(Boolean).join(' · ')}
            </p>
          </div>
          <span
            className={`armi-badge armi-badge-md flex-shrink-0 ${
              isResolved
                ? 'border-[var(--armi-status-canceled-border)] bg-[var(--armi-status-canceled-bg)] text-[var(--armi-status-canceled-text)]'
                : isChecked
                  ? 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]'
                  : 'border-[var(--armi-status-pending-border)] bg-[var(--armi-status-pending-bg)] text-[var(--armi-status-pending-text)]'
            }`}
          >
            {isResolved ? '처리 완료' : isChecked ? '확인됨' : '미확인'}
          </span>
        </div>
        <p className="armi-text-caption mt-2">{formatTime(memo.createdAt)}</p>
      </div>

      <div className="scrollbar-thin flex-1 space-y-5 overflow-y-auto px-[var(--armi-page-padding-x)] py-4">
        <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
          <p className="armi-text-label mb-2">증상</p>
          <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-4">
            <p className="armi-text-body-strong text-[var(--armi-text-primary)]"  style={{ fontSize: 'var(--armi-text-section-title-size)'}}>{memo.content}</p>
          </div>
        </section>

        {memo.painScore !== undefined && (
          <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
            <p className="armi-text-label mb-2">통증 점수</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-3">
              <PainBar score={memo.painScore} />
            </div>
          </section>
        )}

        {memo.duration && (
          <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
            <p className="armi-text-label mb-2">증상 지속 기간</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-3">
              <p className="armi-text-body text-[var(--armi-text-primary)]">{memo.duration}</p>
            </div>
          </section>
        )}

        {memo.question && (
          <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
            <p className="armi-text-label mb-2">환자 질문</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-status-in-progress-border)] bg-[var(--armi-status-in-progress-bg)] px-4 py-3">
              <p className="armi-text-body italic text-[var(--armi-status-in-progress-text)]">&ldquo;{memo.question}&rdquo;</p>
            </div>
          </section>
        )}

        <section className="armi-glass-card rounded-[var(--armi-radius-panel)] px-[var(--armi-panel-padding)] py-4">
          <p className="armi-text-label mb-2">의료진 메모</p>
          <textarea
            value={noteInput}
            onChange={(event) => {
              setNoteInput(event.target.value);
              setSaved(false);
            }}
            placeholder="의료진 참고 내용을 입력해 주세요."
            rows={4}
            className="armi-input resize-none"
          />
        </section>
      </div>

      <div className="flex gap-3 border-t border-[var(--armi-border-subtle)] bg-[var(--armi-surface-header)] px-[var(--armi-page-padding-x)] py-4 backdrop-blur-md">
        <button
          type="button"
          onClick={handleSave}
          className={`armi-button armi-button-md flex-1 ${
            saved
              ? 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]'
              : 'armi-button-muted text-[var(--armi-text-secondary)]'
          }`}
        >
          {saved ? '저장됨' : '메모 저장'}
        </button>
        {!isResolved && (
          <button
            type="button"
            onClick={handleCheck}
            className="armi-button armi-button-primary armi-button-md flex-1"
          >
            확인 완료
          </button>
        )}
      </div>
    </div>
  );
}

export default function MemoDetail({ memo, onCheck, onSaveNote }: Props) {
  if (!memo) {
    return <EmptyState />;
  }

  return (
    <MemoDetailContent
      key={memo.id}
      memo={memo}
      onCheck={onCheck}
      onSaveNote={onSaveNote}
    />
  );
}
