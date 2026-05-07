import type { RoundMemo } from '../../types/roundMemo';
import MemoList from './MemoList';
import MemoDetail from './MemoDetail';

interface Props {
  memos: RoundMemo[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onCheck: (id: string) => void;
  onSaveNote: (id: string, note: string) => void;
}

export default function RoundMemoPage({ memos, selectedId, onSelect, onCheck, onSaveNote }: Props) {
  const selectedMemo = memos.find(m => m.id === selectedId) ?? null;

  return (
    <div className="flex flex-1 min-h-0">
      {/* Left: memo list */}
      <div className="w-[56%] flex flex-col border-r border-slate-200 min-h-0">
        <MemoList
          memos={memos}
          selectedId={selectedId}
          onSelect={onSelect}
        />
      </div>

      {/* Right: memo detail */}
      <div className="w-[44%] flex flex-col min-h-0 overflow-hidden">
        <MemoDetail
          memo={selectedMemo}
          onCheck={onCheck}
          onSaveNote={onSaveNote}
        />
      </div>
    </div>
  );
}
