import { useEffect, useState } from 'react';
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

const STATUS_CONFIG = {
  PENDING:  { label: '미확인',    className: 'bg-amber-100 text-amber-700 border-amber-200' },
  CHECKED:  { label: '확인됨',    className: 'bg-emerald-100 text-emerald-700 border-emerald-200' },
  RESOLVED: { label: '처리 완료', className: 'bg-slate-100 text-slate-500 border-slate-200' },
} as const;

export default function MemoDetail({ memo, onCheck, onSaveNote }: Props) {
  const [noteInput, setNoteInput] = useState('');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    setNoteInput(memo?.memoText ?? '');
    setSaved(false);
  }, [memo?.id, memo?.memoText]);

  if (!memo) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-slate-400 select-none">
        <div className="w-20 h-20 rounded-full bg-slate-100 flex items-center justify-center mb-4">
          <span className="text-3xl">📝</span>
        </div>
        <p className="text-base font-medium">메모를 선택하세요</p>
        <p className="text-sm mt-1">좌측 목록에서 메모를 클릭하면 상세 내용이 표시됩니다</p>
      </div>
    );
  }

  const statusCfg = STATUS_CONFIG[memo.inquiryStatus];
  const canCheck = memo.inquiryStatus === 'PENDING';

  const handleSave = () => {
    onSaveNote(memo.id, noteInput);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const patientMeta = [
    memo.gender,
    memo.age !== undefined ? `${memo.age}세` : undefined,
    memo.admissionDay !== undefined ? `입원 ${memo.admissionDay}일차` : undefined,
  ].filter(Boolean).join(' · ');

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-6 pt-5 pb-4 border-b border-slate-100">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-2xl font-bold text-slate-800">{memo.roomCode}호</span>
              {memo.bedNumber && (
                <span className="text-base text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md">
                  침상 {memo.bedNumber}
                </span>
              )}
              <span className="text-xl text-slate-700">{memo.patientName}</span>
            </div>
            {patientMeta && (
              <p className="text-base text-slate-500">{patientMeta}</p>
            )}
          </div>
          <span
            className={`text-sm font-semibold px-3 py-1.5 rounded-full border ${statusCfg.className}`}
          >
            {statusCfg.label}
          </span>
        </div>
        <p className="text-sm text-slate-400 mt-2">{formatTime(memo.createdAt)}</p>
        {memo.resolvedAt && (
          <p className="text-sm text-slate-400 mt-0.5">처리 완료: {formatTime(memo.resolvedAt)}</p>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto scrollbar-thin px-6 py-4 space-y-5">
        {/* Content (was: symptom) */}
        <div>
          <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">내용</p>
          <div className="bg-slate-50 rounded-xl px-4 py-3 border border-slate-200">
            <p className="text-base text-slate-700 leading-relaxed">{memo.content}</p>
          </div>
        </div>

        {/* Pain score */}
        {memo.painScore !== undefined && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">통증 점수</p>
            <div className="bg-white rounded-xl px-4 py-3 border border-slate-200">
              <PainBar score={memo.painScore} />
            </div>
          </div>
        )}

        {/* Duration */}
        {memo.duration && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">증상 지속 기간</p>
            <div className="bg-white rounded-xl px-4 py-3 border border-slate-200">
              <p className="text-base text-slate-700">{memo.duration}</p>
            </div>
          </div>
        )}

        {/* Patient question */}
        {memo.question && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">환자 질문</p>
            <div className="bg-blue-50 rounded-xl px-4 py-3 border border-blue-200">
              <p className="text-base text-blue-800 italic leading-relaxed">&ldquo;{memo.question}&rdquo;</p>
            </div>
          </div>
        )}

        {/* Staff memo (was: staffMemo → memoText) */}
        <div>
          <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">의료진 메모</p>
          <textarea
            value={noteInput}
            onChange={e => { setNoteInput(e.target.value); setSaved(false); }}
            placeholder="회진 시 참고할 내용을 입력하세요..."
            rows={4}
            className="w-full text-base border border-slate-200 rounded-xl px-4 py-3 resize-none focus:outline-none focus:ring-2 focus:ring-emerald-400 text-slate-700 placeholder:text-slate-300"
          />
        </div>
      </div>

      {/* Action buttons */}
      <div className="px-6 py-4 border-t border-slate-100 flex gap-3">
        <button
          onClick={handleSave}
          className={`flex-1 py-3 rounded-xl font-semibold text-base transition-colors border ${
            saved
              ? 'bg-emerald-50 text-emerald-600 border-emerald-200'
              : 'bg-white text-slate-700 border-slate-200 hover:border-slate-300 hover:bg-slate-50'
          }`}
        >
          {saved ? '저장됨 ✓' : '메모 저장'}
        </button>
        {canCheck && (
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
