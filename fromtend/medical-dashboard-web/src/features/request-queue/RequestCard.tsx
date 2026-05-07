import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import StatusBadge from '../../components/StatusBadge';

interface Props {
  item: RequestItem;
  isSelected: boolean;
  onSelect: () => void;
  onRespond: () => void;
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

const BORDER_COLOR: Record<string, string> = {
  EMERGENCY: 'border-l-red-500',
  NORMAL:    'border-l-slate-300',
};

export default function RequestCard({ item, isSelected, onSelect, onRespond }: Props) {
  const borderColor = BORDER_COLOR[item.priority] ?? 'border-l-slate-300';

  return (
    <div
      onClick={onSelect}
      className={`relative border-l-4 ${borderColor} bg-white rounded-r-xl rounded-bl-xl shadow-sm cursor-pointer transition-all mx-4 mb-2 overflow-hidden
        ${isSelected ? 'ring-2 ring-emerald-500 ring-offset-1' : 'hover:shadow-md'}`}
    >
      {/* Top row */}
      <div className="px-4 pt-3 pb-1 flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-base font-bold text-slate-800">{item.roomCode}호</span>
          {item.bedNumber && (
            <span className="text-sm font-medium text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded">{item.bedNumber}침상</span>
          )}
          <span className="text-base text-slate-700">{item.patientName}</span>
          {(item.gender || item.age || item.admissionDay) && (
            <span className="text-sm text-slate-400">
              {[
                item.gender,
                item.age != null ? `${item.age}세` : null,
                item.admissionDay != null ? `입원 ${item.admissionDay}일차` : null,
              ].filter(Boolean).join(' · ')}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <PriorityBadge priority={item.priority} />
          <StatusBadge status={item.status} />
        </div>
      </div>

      {/* Request text — 긴급 호출은 텍스트 없음 */}
      {item.priority === 'EMERGENCY' ? (
        <div className="px-4 py-1">
          <p className="text-base text-red-500 font-semibold">긴급 호출 버튼 신호</p>
          <p className="text-sm text-slate-400">사유 없음 — 즉시 확인 필요</p>
        </div>
      ) : (
        <>
          <p className="px-4 py-1 text-base text-slate-700 line-clamp-2">
            &ldquo;{item.requestedText}&rdquo;
          </p>
          {item.reasonForStaff && (
            <div className="px-4 pb-1">
              <p className="text-sm text-slate-500 bg-slate-50 rounded px-2 py-1">{item.reasonForStaff}</p>
            </div>
          )}
        </>
      )}

      {/* Flags */}
      {(item.fallRisk || item.assistanceRequired || item.painScore !== undefined) && (
        <div className="px-4 pb-1 flex gap-1.5 flex-wrap">
          {item.fallRisk && (
            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-orange-100 text-orange-700 border border-orange-200">
              낙상 주의
            </span>
          )}
          {item.assistanceRequired && (
            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-blue-100 text-blue-700 border border-blue-200">
              보조 필요
            </span>
          )}
          {item.painScore !== undefined && (
            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-red-50 text-red-600 border border-red-200">
              통증 {item.painScore}/10
            </span>
          )}
        </div>
      )}

      {/* Bottom row */}
      <div className="px-4 pb-3 pt-1 flex items-center justify-between">
        <span className="text-sm text-slate-400">{elapsed(item.createdAt)}</span>
        {item.status === 'PENDING' && (
          <button
            onClick={e => { e.stopPropagation(); onRespond(); }}
            className="text-sm font-semibold px-4 py-2 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 active:bg-emerald-800 transition-colors"
          >
            응답하기
          </button>
        )}
        {item.status === 'IN_PROGRESS' && (
          <span className="text-sm text-amber-600 font-medium">{item.assignedStaff}</span>
        )}
        {item.status === 'RESOLVED' && (
          <span className="text-sm text-emerald-600 font-medium">처리 완료</span>
        )}
        {item.status === 'CANCELED' && (
          <span className="text-sm text-slate-400 font-medium">취소됨</span>
        )}
      </div>
    </div>
  );
}
