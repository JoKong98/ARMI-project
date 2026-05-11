import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import StatusBadge from '../../components/StatusBadge';
import { hasVisibleRequestText } from './requestText';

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

function isPending(item: RequestItem) {
  return item.status === 'PENDING';
}

function isInProgress(item: RequestItem) {
  return item.status === 'IN_PROGRESS';
}

function cardTone(item: RequestItem) {
  if (isResolved(item)) {
    return 'border-l-emerald-500 bg-emerald-50/60';
  }

  if (item.status === 'CANCELED') {
    return 'border-l-slate-300 bg-slate-50';
  }

  if (item.priority === 'EMERGENCY') {
    return 'border-l-red-500 bg-red-50/70';
  }

  if (isPending(item)) {
    return 'border-l-amber-400 bg-amber-50/70';
  }

  if (isInProgress(item)) {
    return 'border-l-blue-500 bg-blue-50/60';
  }

  return 'border-l-slate-300 bg-white';
}

export default function RequestCard({
  item,
  isSelected,
  onSelect,
  onRespond,
}: Props) {
  const resolved = isResolved(item);
  const hasMemo = Boolean(item.reasonForStaff || item.notes);
  const showRequestText = hasVisibleRequestText(item.requestedText);

  return (
    <div
      onClick={onSelect}
      className={`relative mx-4 mb-3 overflow-hidden rounded-2xl border border-slate-200 border-l-4 shadow-sm transition-all cursor-pointer ${cardTone(item)}
        ${isSelected ? 'ring-2 ring-sky-500 ring-offset-1 shadow-md' : 'hover:-translate-y-0.5 hover:shadow-md'}`}
    >
      <div className="space-y-3 px-5 pt-4 pb-4">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xl font-bold text-slate-800">{item.roomCode}호</span>
              {item.bedNumber && (
                <span className="rounded-md bg-white/80 px-2.5 py-1 text-base font-semibold text-slate-500">
                  {item.bedNumber}침상
                </span>
              )}
              <span className="text-xl font-semibold text-slate-700">
                {item.patientName}
              </span>
            </div>
            {(item.gender || item.age || item.admissionDay) && (
              <p className="text-sm text-slate-500">
                {[
                  item.gender,
                  item.age != null ? `${item.age}세` : null,
                  item.admissionDay != null ? `입원 ${item.admissionDay}일차` : null,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            )}
          </div>

          <div className="flex flex-shrink-0 items-center gap-2">
            <PriorityBadge priority={item.priority} resolved={resolved} />
            <StatusBadge status={item.status} />
          </div>
        </div>

        {item.priority === 'EMERGENCY' && !resolved ? (
          <div className="rounded-xl border border-red-200 bg-white/70 px-4 py-3">
            <p className="text-lg font-semibold text-red-600">긴급 호출 버튼 신호</p>
            <p className="mt-1 text-base leading-relaxed text-red-500">
              즉시 확인이 필요한 요청입니다.
            </p>
          </div>
        ) : showRequestText ? (
          <div className="rounded-xl border border-slate-200 bg-white/80 px-4 py-3">
            <p className="text-lg leading-relaxed text-slate-800">
              &ldquo;{item.requestedText}&rdquo;
            </p>
          </div>
        ) : null}

        <div className="flex flex-wrap gap-2">
          {item.reasonForStaff && (
            <span className="rounded-full border border-slate-200 bg-white px-3 py-1 text-sm font-medium text-slate-600">
              의료진 메모 있음
            </span>
          )}
          {hasMemo && (
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-sm font-medium text-emerald-700">
              회진 메모 연계 가능
            </span>
          )}
          {item.fallRisk && (
            <span className="rounded-full border border-orange-200 bg-orange-100 px-3 py-1 text-sm font-semibold text-orange-700">
              낙상 주의
            </span>
          )}
          {item.assistanceRequired && (
            <span className="rounded-full border border-blue-200 bg-blue-100 px-3 py-1 text-sm font-semibold text-blue-700">
              보조 필요
            </span>
          )}
          {item.painScore !== undefined && (
            <span className="rounded-full border border-red-200 bg-red-50 px-3 py-1 text-sm font-semibold text-red-600">
              통증 {item.painScore}/10
            </span>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 pt-3">
          <div className="space-y-1">
            <p className="text-sm font-medium text-slate-500">요청 시각</p>
            <p className="text-base font-semibold text-slate-700">
              {elapsed(item.createdAt)}
            </p>
          </div>

          <div className="space-y-1 text-right">
            <p className="text-sm font-medium text-slate-500">처리 상태</p>
            {item.status === 'PENDING' && (
              <button
                onClick={(event) => {
                  event.stopPropagation();
                  onRespond();
                }}
                className="rounded-xl bg-emerald-600 px-4 py-2 text-base font-semibold text-white transition-colors hover:bg-emerald-700 active:bg-emerald-800"
              >
                처리 시작
              </button>
            )}
            {item.status === 'IN_PROGRESS' && (
              <p className="text-base font-semibold text-blue-700">
                {item.assignedStaff || '응답 중'}
              </p>
            )}
            {item.status === 'RESOLVED' && (
              <p className="text-base font-semibold text-emerald-700">처리 완료</p>
            )}
            {item.status === 'CANCELED' && (
              <p className="text-base font-semibold text-slate-500">취소됨</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
