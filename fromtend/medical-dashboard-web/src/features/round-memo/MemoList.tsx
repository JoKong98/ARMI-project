import { useMemo, useState } from 'react';
import type { RoundMemo, InquiryStatus } from '../../types/roundMemo';
import MemoCard from './MemoCard';

interface Props {
  memos: RoundMemo[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

type MemoFilter = 'all' | InquiryStatus;

const FILTER_OPTIONS: { key: MemoFilter; label: string }[] = [
  { key: 'all', label: '전체' },
  { key: 'PENDING', label: '미확인' },
  { key: 'CHECKED', label: '확인됨' },
  { key: 'RESOLVED', label: '처리 완료' },
];

const STATUS_SORT_RANK: Record<InquiryStatus, number> = {
  PENDING: 0,
  CHECKED: 1,
  RESOLVED: 2,
};

function sortMemosForDisplay(memos: RoundMemo[]): RoundMemo[] {
  return [...memos].sort((a, b) => {
    const statusDiff =
      STATUS_SORT_RANK[a.inquiryStatus] - STATUS_SORT_RANK[b.inquiryStatus];

    if (statusDiff !== 0) {
      return statusDiff;
    }

    return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime();
  });
}

export default function MemoList({ memos, selectedId, onSelect }: Props) {
  const [filter, setFilter] = useState<MemoFilter>('all');
  const sortedMemos = useMemo(() => sortMemosForDisplay(memos), [memos]);

  const filtered = sortedMemos.filter((memo) => {
    if (filter === 'all') return true;
    return memo.inquiryStatus === filter;
  });

  const pendingCount = memos.filter((memo) => memo.inquiryStatus === 'PENDING').length;
  const checkedCount = memos.filter((memo) => memo.inquiryStatus === 'CHECKED').length;
  const resolvedCount = memos.filter((memo) => memo.inquiryStatus === 'RESOLVED').length;
  const countByFilter: Record<MemoFilter, number> = {
    all: memos.length,
    PENDING: pendingCount,
    CHECKED: checkedCount,
    RESOLVED: resolvedCount,
  };

  return (
    <div className="flex h-full flex-col bg-transparent">
      <div className="border-b border-[var(--armi-border-subtle)] px-[var(--armi-page-padding-x)] pt-4 pb-3">
        <div className="mb-3 flex items-center justify-between gap-4">
          <div>
            <p className="armi-text-section-title">회진 메모</p>
            <p className="armi-text-caption mt-1">환자 문의와 의료진 메모를 확인합니다.</p>
          </div>
          <div className="armi-chip armi-chip-md text-[var(--armi-text-secondary)]">
            전체 {memos.length}건
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {FILTER_OPTIONS.map(({ key, label }) => {
            const active = filter === key;
            const count = countByFilter[key];

            return (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={`armi-filter-chip inline-flex items-center gap-1.5 rounded-[var(--armi-radius-pill)] border px-3 py-1.5 font-semibold ${
                  active
                    ? 'border-[var(--armi-color-ink-28)] bg-[var(--armi-color-ink-05)] text-[var(--armi-text-primary)] shadow-[var(--armi-shadow-card)]'
                    : 'border-[var(--armi-color-ink-28)] bg-[var(--armi-color-white)] text-[var(--armi-text-secondary)] hover:text-[var(--armi-text-primary)]'
                }`}
                style={{ fontSize: 'var(--armi-text-body-small-size)' }}
              >
                {label}
                <span className="armi-font-num inline-flex h-4 min-w-4 items-center justify-center rounded-[var(--armi-radius-pill)] bg-[var(--armi-color-ink-07)] px-1 font-bold" style={{ fontSize: 'var(--armi-text-micro-size)' }}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="scrollbar-thin flex-1 overflow-y-auto px-2 pt-3">
        {filtered.length === 0 ? (
          <div className="mx-4 mt-3 flex h-44 flex-col items-center justify-center rounded-[var(--armi-radius-xl)] border border-dashed border-[var(--armi-border-soft)] bg-[var(--armi-surface-control)] text-[var(--armi-text-tertiary)]">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-[var(--armi-radius-pill)] border border-[var(--armi-border-card)] bg-[var(--armi-color-ink-07)] font-bold text-[var(--armi-text-primary)]">
              0
            </div>
            <p className="armi-text-body font-semibold">해당하는 메모가 없습니다</p>
            <p className="armi-text-caption mt-1">필터를 변경하거나 신규 문의를 기다려 주세요.</p>
          </div>
        ) : (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-[var(--armi-list-gap)] px-2 pb-4">
            {filtered.map((memo) => (
              <MemoCard
                key={memo.id}
                memo={memo}
                isSelected={selectedId === memo.id}
                onSelect={() => onSelect(memo.id)}
              />
            ))}
          </div>
        )}
        <div className="h-4" />
      </div>
    </div>
  );
}
