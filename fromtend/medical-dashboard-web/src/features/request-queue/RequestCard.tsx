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

  if (m < 1) return '방금';
  if (m < 60) return `${m}분 전`;

  const h = Math.floor(m / 60);

  if (h < 24) return `${h}시간 전`;
  return `${Math.floor(h / 24)}일 전`;
}

function isResolved(item: RequestItem) {
  return item.status === 'RESOLVED';
}

function borderColor(item: RequestItem): string {
  if (isResolved(item)) {
    return 'border-l-emerald-500';
  }

  if (item.priority === 'EMERGENCY') {
    return 'border-l-red-500';
  }

  return 'border-l-slate-300';
}

export default function RequestCard({
  item,
  isSelected,
  onSelect,
  onRespond,
}: Props) {
  const resolved = isResolved(item);

  return (
    <div
      onClick={onSelect}
      className={`relative mx-4 mb-2 overflow-hidden rounded-r-xl rounded-bl-xl border-l-4 bg-white shadow-sm transition-all cursor-pointer ${borderColor(item)}
        ${isSelected ? 'ring-2 ring-emerald-500 ring-offset-1' : 'hover:shadow-md'}
        ${resolved ? 'bg-emerald-50/40' : ''}`}
    >
      <div className="flex items-start justify-between gap-2 px-4 pt-3 pb-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-lg font-bold text-slate-800">{item.roomCode}호</span>
          {item.bedNumber && (
            <span className="rounded bg-slate-100 px-2 py-0.5 text-base font-medium text-slate-500">
              {item.bedNumber}침상
            </span>
          )}
          <span className="text-lg text-slate-700">{item.patientName}</span>
          {(item.gender || item.age || item.admissionDay) && (
            <span className="text-base text-slate-400">
              {[
                item.gender,
                item.age != null ? `${item.age}세` : null,
                item.admissionDay != null ? `입원 ${item.admissionDay}일차` : null,
              ]
                .filter(Boolean)
                .join(' · ')}
            </span>
          )}
        </div>
        <div className="flex flex-shrink-0 items-center gap-1.5">
          <PriorityBadge priority={item.priority} resolved={resolved} />
          <StatusBadge status={item.status} />
        </div>
      </div>

      {item.priority === 'EMERGENCY' && !resolved ? (
        <div className="px-4 py-1">
          <p className="text-lg font-semibold text-red-500">긴급 호출 버튼 신호</p>
          <p className="text-base text-slate-400">즉시 확인이 필요한 요청입니다.</p>
        </div>
      ) : (
        <>
          <p className="line-clamp-2 px-4 py-1 text-base text-slate-700">
            &ldquo;{item.requestedText}&rdquo;
          </p>
          {item.reasonForStaff && (
            <div className="px-4 pb-1">
              <p className="rounded bg-slate-50 px-2 py-1 text-base text-slate-500">
                {item.reasonForStaff}
              </p>
            </div>
          )}
        </>
      )}

      {(item.fallRisk || item.assistanceRequired || item.painScore !== undefined) && (
        <div className="flex flex-wrap gap-1.5 px-4 pb-1">
          {item.fallRisk && (
            <span className="rounded border border-orange-200 bg-orange-100 px-2 py-0.5 text-sm font-semibold text-orange-700">
              낙상 주의
            </span>
          )}
          {item.assistanceRequired && (
            <span className="rounded border border-blue-200 bg-blue-100 px-2 py-0.5 text-sm font-semibold text-blue-700">
              보조 필요
            </span>
          )}
          {item.painScore !== undefined && (
            <span className="rounded border border-red-200 bg-red-50 px-2 py-0.5 text-sm font-semibold text-red-600">
              통증 {item.painScore}/10
            </span>
          )}
        </div>
      )}

      <div className="flex items-center justify-between px-4 pt-1 pb-3">
        <span className="text-sm text-slate-400">{elapsed(item.createdAt)}</span>
        {item.status === 'PENDING' && (
          <button
            onClick={(event) => {
              event.stopPropagation();
              onRespond();
            }}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-base font-semibold text-white transition-colors hover:bg-emerald-700 active:bg-emerald-800"
          >
            처리 시작
          </button>
        )}
        {item.status === 'IN_PROGRESS' && (
          <span className="text-base font-medium text-amber-600">
            {item.assignedStaff}
          </span>
        )}
        {item.status === 'RESOLVED' && (
          <span className="text-base font-medium text-emerald-600">처리 완료</span>
        )}
        {item.status === 'CANCELED' && (
          <span className="text-base font-medium text-slate-400">취소됨</span>
        )}
      </div>
    </div>
  );
}
