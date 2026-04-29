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

  const filtered = memos.filter(m => {
    if (filter === 'all') return true;
    return m.inquiryStatus === filter;
  });

  const pendingCount  = memos.filter(m => m.inquiryStatus === 'PENDING').length;
  const checkedCount  = memos.filter(m => m.inquiryStatus === 'CHECKED').length;
  const resolvedCount = memos.filter(m => m.inquiryStatus === 'RESOLVED').length;

  return (
    <div className="flex flex-col h-full">
      {/* Filter tabs */}
      <div className="flex items-center gap-1 px-4 pt-4 pb-2 flex-wrap">
        {([
          { key: 'all',      label: '전체',     count: memos.length },
          { key: 'PENDING',  label: '미확인',   count: pendingCount },
          { key: 'CHECKED',  label: '확인됨',   count: checkedCount },
          { key: 'RESOLVED', label: '처리 완료', count: resolvedCount },
        ] as { key: MemoFilter; label: string; count: number }[]).map(({ key, label, count }) => (
          <button
            key={key}
            onClick={() => setFilter(key)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-full text-base font-medium transition-all ${
              filter === key
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100'
            }`}
          >
            {label}
            <span className={`text-sm font-bold tabular-nums ${filter === key ? 'text-emerald-100' : 'text-slate-400'}`}>
              {count}
            </span>
          </button>
        ))}
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin pt-1">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-40 text-slate-400">
            <span className="text-3xl mb-2">✓</span>
            <p className="text-base">해당하는 메모가 없습니다</p>
          </div>
        ) : (
          filtered.map(memo => (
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
