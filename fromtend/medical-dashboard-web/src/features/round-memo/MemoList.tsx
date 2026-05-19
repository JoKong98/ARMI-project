import { useState } from 'react';
import type { RoundMemo, InquiryStatus } from '../../types/roundMemo';
import MemoCard from './MemoCard';

interface Props {
  memos: RoundMemo[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

type MemoFilter = 'all' | InquiryStatus;

export default function MemoList({ memos, selectedId, onSelect }: Props) {
  const [filter, setFilter] = useState<MemoFilter>('all');

  const filtered = memos.filter((memo) => {
    if (filter === 'all') return true;
    return memo.inquiryStatus === filter;
  });

  const pendingCount = memos.filter((memo) => memo.inquiryStatus === 'PENDING').length;
  const checkedCount = memos.filter((memo) => memo.inquiryStatus === 'CHECKED').length;
  const resolvedCount = memos.filter((memo) => memo.inquiryStatus === 'RESOLVED').length;

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-1 px-4 pt-4 pb-2">
        {([
          { key: 'all', label: '전체', count: memos.length },
          { key: 'PENDING', label: '미확인', count: pendingCount },
          { key: 'CHECKED', label: '확인됨', count: checkedCount },
          { key: 'RESOLVED', label: '처리 완료', count: resolvedCount },
        ] as { key: MemoFilter; label: string; count: number }[]).map(({ key, label, count }) => (
          <button
            key={key}
            onClick={() => setFilter(key)}
            className={`armi-filter-chip flex items-center gap-1.5 rounded-[var(--armi-radius-pill)] px-4 py-2 font-medium transition-all ${
              filter === key
                ? 'bg-[var(--armi-filter-active-bg)] text-[var(--armi-text-primary)] shadow-[var(--armi-shadow-card)]'
                : 'text-[var(--armi-text-tertiary)] hover:bg-[var(--armi-filter-bg)] hover:text-[var(--armi-text-primary)]'
            }`}
            style={{ fontSize: 'var(--armi-text-body-size)' }}
          >
            {label}
            <span className="armi-font-num font-bold" style={{ fontSize: 'var(--armi-text-body-small-size)' }}>
              {count}
            </span>
          </button>
        ))}
      </div>

      <div className="scrollbar-thin flex-1 overflow-y-auto pt-1">
        {filtered.length === 0 ? (
          <div className="flex h-40 flex-col items-center justify-center text-[var(--armi-text-tertiary)]">
            <span className="armi-text-page-title mb-2">0</span>
            <p className="armi-text-body">해당하는 메모가 없습니다</p>
          </div>
        ) : (
          filtered.map((memo) => (
            <MemoCard
              key={memo.id}
              memo={memo}
              isSelected={selectedId === memo.id}
              onSelect={() => onSelect(memo.id)}
            />
          ))
        )}
        <div className="h-4" />
      </div>
    </div>
  );
}
