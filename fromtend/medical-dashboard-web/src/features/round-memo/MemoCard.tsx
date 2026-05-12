import type { RoundMemo } from '../../types/roundMemo';

interface Props {
  memo: RoundMemo;
  isSelected: boolean;
  onSelect: () => void;
}

function elapsed(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);
  if (m < 1)  return '방금';
  if (m < 60) return `${m}분 전`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}시간 전`;
  return `${Math.floor(h / 24)}일 전`;
}

const CATEGORY_LABEL: Record<string, string> = {
  SYMPTOM_REPORT: '증상 보고',
  CARE_REQUEST:   '케어 요청',
  QUESTION:       '질문',
  COMPLAINT:      '불편사항',
};

export default function MemoCard({ memo, isSelected, onSelect }: Props) {
  const isChecked = memo.inquiryStatus === 'CHECKED';
  const isResolved = memo.inquiryStatus === 'RESOLVED';
  const isDone = isChecked || isResolved;

  return (
    <div
      onClick={onSelect}
      className={`mx-4 mb-2 bg-white rounded-xl shadow-sm cursor-pointer transition-all overflow-hidden border
        ${isDone ? 'border-slate-200 opacity-70' : 'border-slate-200'}
        ${isSelected ? 'ring-2 ring-emerald-500 ring-offset-1' : 'hover:shadow-md'}
      `}
    >
      {/* Top bar: status indicator */}
      <div className={`h-1.5 w-full ${isResolved ? 'bg-slate-400' : isChecked ? 'bg-emerald-400' : 'bg-amber-400'}`} />

      <div className="px-4 py-3">
        {/* Row 1: room + name + status */}
        <div className="flex items-center justify-between mb-1.5">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-base font-bold text-slate-800">{memo.roomCode}호</span>
            {memo.bedNumber && (
              <span className="text-sm font-medium text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded">{memo.bedNumber}침상</span>
            )}
            <span className="text-base text-slate-700">{memo.patientName}</span>
            {(memo.gender || memo.age || memo.admissionDay) && (
              <span className="text-sm text-slate-400">
                {[
                  memo.gender,
                  memo.age != null ? `${memo.age}세` : null,
                  memo.admissionDay != null ? `입원 ${memo.admissionDay}일차` : null,
                ].filter(Boolean).join(' · ')}
              </span>
            )}
          </div>
          <span
            className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
              isResolved
                ? 'bg-slate-100 text-slate-500 border border-slate-200'
                : isChecked
                ? 'bg-emerald-100 text-emerald-700 border border-emerald-200'
                : 'bg-amber-100 text-amber-700 border border-amber-200'
            }`}
          >
            {isResolved ? '처리 완료' : isChecked ? '확인됨' : '미확인'}
          </span>
        </div>

        {/* Category */}
        {memo.category && (
          <p className="text-xs text-slate-400 mb-1">{CATEGORY_LABEL[memo.category] ?? memo.category}</p>
        )}

        {/* Content (symptom summary) */}
        <p className="text-base text-slate-700 line-clamp-1 mb-1">{memo.content}</p>

        {/* Question preview */}
        {memo.question && (
          <p className="text-sm text-slate-400 line-clamp-1 italic">&ldquo;{memo.question}&rdquo;</p>
        )}

        {/* Bottom: pain + time */}
        <div className="flex items-center justify-between mt-2">
          <div className="flex gap-1.5 flex-wrap">
            {memo.painScore !== undefined && (
              <span className="text-xs px-2 py-0.5 rounded bg-red-50 text-red-600 border border-red-200 font-medium">
                통증 {memo.painScore}/10
              </span>
            )}
            {memo.duration && (
              <span className="text-xs px-2 py-0.5 rounded bg-slate-50 text-slate-500 border border-slate-200">
                {memo.duration}
              </span>
            )}
          </div>
          <span className="text-sm text-slate-400">{elapsed(memo.createdAt)}</span>
        </div>
      </div>
    </div>
  );
}
