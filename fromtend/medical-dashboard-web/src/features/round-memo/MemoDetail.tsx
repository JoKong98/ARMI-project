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
  const color = score >= 8 ? 'bg-red-500' : score >= 5 ? 'bg-amber-400' : 'bg-emerald-400';
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${score * 10}%` }} />
      </div>
      <span className="text-base font-bold text-slate-700 w-10 text-right tabular-nums">{score}/10</span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center h-full text-slate-400 select-none">
      <div className="w-20 h-20 rounded-full bg-slate-100 flex items-center justify-center mb-4">
        <span className="text-3xl">📋</span>
      </div>
      <p className="text-base font-medium">메모를 선택해 주세요</p>
      <p className="text-sm mt-1">왼쪽 목록에서 메모를 클릭하면 상세 내용이 표시됩니다.</p>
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
    <div className="flex flex-col h-full">
      <div className="px-6 pt-5 pb-4 border-b border-slate-100">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-2xl font-bold text-slate-800">{memo.roomCode}호</span>
              <span className="text-xl text-slate-700">{memo.patientName}</span>
            </div>
            <p className="text-base text-slate-500">
              {[memo.gender, memo.age != null ? `${memo.age}세` : null, memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
          <span
            className={`text-sm font-semibold px-3 py-1.5 rounded-full border ${
              isChecked
                ? 'bg-emerald-100 text-emerald-700 border-emerald-200'
                : 'bg-amber-100 text-amber-700 border-amber-200'
            }`}
          >
            {isChecked ? '확인됨' : '미확인'}
          </span>
        </div>
        <p className="text-sm text-slate-400 mt-2">{formatTime(memo.createdAt)}</p>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin px-6 py-4 space-y-5">
        <div>
          <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">증상</p>
          <div className="bg-slate-50 rounded-xl px-4 py-3 border border-slate-200">
            <p className="text-base text-slate-700 leading-relaxed">{memo.content}</p>
          </div>
        </div>

        {memo.painScore !== undefined && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">통증 점수</p>
            <div className="bg-white rounded-xl px-4 py-3 border border-slate-200">
              <PainBar score={memo.painScore} />
            </div>
          </div>
        )}

        {memo.duration && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">증상 지속 기간</p>
            <div className="bg-white rounded-xl px-4 py-3 border border-slate-200">
              <p className="text-base text-slate-700">{memo.duration}</p>
            </div>
          </div>
        )}

        {memo.question && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">환자 질문</p>
            <div className="bg-blue-50 rounded-xl px-4 py-3 border border-blue-200">
              <p className="text-base text-blue-800 italic leading-relaxed">&ldquo;{memo.question}&rdquo;</p>
            </div>
          </div>
        )}

        <div>
          <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">의료진 메모</p>
          <textarea
            value={noteInput}
            onChange={e => {
              setNoteInput(e.target.value);
              setSaved(false);
            }}
            placeholder="회진 시 참고할 내용을 입력해 주세요..."
            rows={4}
            className="w-full text-base border border-slate-200 rounded-xl px-4 py-3 resize-none focus:outline-none focus:ring-2 focus:ring-emerald-400 text-slate-700 placeholder:text-slate-300"
          />
        </div>
      </div>

      <div className="px-6 py-4 border-t border-slate-100 flex gap-3">
        <button
          onClick={handleSave}
          className={`flex-1 py-3 rounded-xl font-semibold text-base transition-colors border ${
            saved
              ? 'bg-emerald-50 text-emerald-600 border-emerald-200'
              : 'bg-white text-slate-700 border-slate-200 hover:border-slate-300 hover:bg-slate-50'
          }`}
        >
          {saved ? '저장됨' : '메모 저장'}
        </button>
        {!isChecked && (
          <button
            onClick={() => onCheck(memo.id)}
            className="flex-1 py-3 rounded-xl bg-emerald-600 text-white font-semibold text-base hover:bg-emerald-700 active:bg-emerald-800 transition-colors"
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
