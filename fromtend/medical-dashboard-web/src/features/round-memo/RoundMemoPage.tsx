import type { RoundMemo } from '../../types/roundMemo';
import MemoList from './MemoList';
import MemoDetail from './MemoDetail';

interface Props {
  memos: RoundMemo[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onCheck: (id: string, note?: string) => void | Promise<void>;
  onSaveNote: (id: string, note: string) => void | Promise<void>;
}

export default function RoundMemoPage({ memos, selectedId, onSelect, onCheck, onSaveNote }: Props) {
  const selectedMemo = memos.find((memo) => memo.id === selectedId) ?? null;

  return (
    <div className="flex min-h-0 flex-1 gap-4 px-[var(--armi-page-padding-x)] py-4">
      <section className="armi-glass-panel flex min-h-0 w-[56%] flex-col overflow-hidden rounded-[var(--armi-radius-panel)]">
        <MemoList
          memos={memos}
          selectedId={selectedId}
          onSelect={onSelect}
        />
      </section>

      <section className="armi-glass-panel flex min-h-0 w-[44%] flex-col overflow-hidden rounded-[var(--armi-radius-panel)]">
        <MemoDetail
          memo={selectedMemo}
          onCheck={onCheck}
          onSaveNote={onSaveNote}
        />
      </section>
    </div>
  );
}
