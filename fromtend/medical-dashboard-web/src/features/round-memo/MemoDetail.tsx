import { useState } from 'react';
import type { RoundMemo } from '../../types/roundMemo';

interface Props {
  memo: RoundMemo | null;
  onCheck: (id: string) => void;
  onSaveNote: (id: string, note: string) => void;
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
    <div className="flex h-full select-none flex-col items-center justify-center text-[var(--armi-text-tertiary)]">
      <div className="mb-4 flex h-20 w-20 items-center justify-center rounded-[var(--armi-radius-pill)] bg-[var(--armi-color-ink-07)]">
        <span className="armi-text-page-title">AR</span>
      </div>
      <p className="armi-text-body font-medium">메모를 선택해 주세요</p>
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
  onCheck: (id: string) => void;
  onSaveNote: (id: string, note: string) => void;
}) {
  const [noteInput, setNoteInput] = useState(memo.memoText ?? '');
  const [saved, setSaved] = useState(false);
  const isChecked = memo.inquiryStatus === 'CHECKED';

  const handleSave = () => {
    onSaveNote(memo.id, noteInput);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-[var(--armi-border-subtle)] px-[var(--armi-page-padding-x)] pt-5 pb-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="mb-1 flex items-center gap-2">
              <span className="armi-text-page-title">{memo.roomCode}호</span>
              <span className="armi-text-card-title">{memo.patientName}</span>
            </div>
            <p className="armi-text-body">
              {[
                memo.gender,
                memo.age != null ? `${memo.age}세` : null,
                memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null,
              ].filter(Boolean).join(' · ')}
            </p>
          </div>
          <span
            className={`armi-badge armi-badge-md ${
              isChecked
                ? 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]'
                : 'border-[var(--armi-status-pending-border)] bg-[var(--armi-status-pending-bg)] text-[var(--armi-status-pending-text)]'
            }`}
          >
            {isChecked ? '확인됨' : '미확인'}
          </span>
        </div>
        <p className="armi-text-caption mt-2">{formatTime(memo.createdAt)}</p>
      </div>

      <div className="scrollbar-thin flex-1 space-y-5 overflow-y-auto px-[var(--armi-page-padding-x)] py-4">
        <div>
          <p className="armi-text-label mb-2">증상</p>
          <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-04)] px-4 py-3">
            <p className="armi-text-body text-[var(--armi-text-primary)]">{memo.content}</p>
          </div>
        </div>

        {memo.painScore !== undefined && (
          <div>
            <p className="armi-text-label mb-2">통증 점수</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-3">
              <PainBar score={memo.painScore} />
            </div>
          </div>
        )}

        {memo.duration && (
          <div>
            <p className="armi-text-label mb-2">증상 지속 기간</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] px-4 py-3">
              <p className="armi-text-body text-[var(--armi-text-primary)]">{memo.duration}</p>
            </div>
          </div>
        )}

        {memo.question && (
          <div>
            <p className="armi-text-label mb-2">환자 질문</p>
            <div className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-status-in-progress-border)] bg-[var(--armi-status-in-progress-bg)] px-4 py-3">
              <p className="armi-text-body italic text-[var(--armi-status-in-progress-text)]">&ldquo;{memo.question}&rdquo;</p>
            </div>
          </div>
        )}

        <div>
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
        </div>
      </div>

      <div className="flex gap-3 border-t border-[var(--armi-border-subtle)] px-[var(--armi-page-padding-x)] py-4">
        <button
          onClick={handleSave}
          className={`armi-button armi-button-md flex-1 ${
            saved
              ? 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]'
              : 'armi-button-muted text-[var(--armi-text-secondary)]'
          }`}
        >
          {saved ? '저장됨' : '메모 저장'}
        </button>
        {!isChecked && (
          <button
            onClick={() => onCheck(memo.id)}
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
