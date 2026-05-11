import { useState } from 'react';
import type { ReactNode } from 'react';
import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import StatusBadge from '../../components/StatusBadge';
import { hasVisibleRequestText } from './requestText';

interface RelatedMemo {
  id: string;
  content: string;
  createdAt: string;
  patientName: string;
  memoText?: string;
}

interface Props {
  item: RequestItem | null;
  relatedMemos: RelatedMemo[];
  onRespond: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
  onEmergencyStopRobot: (robotId?: string) => void;
  onCancelMission: (requestId: RequestItem['id']) => void | Promise<void>;
  isCancelingMission: boolean;
  isUpdatingStatus: boolean;
}

function formatTime(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function elapsed(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);

  if (m < 1) {
    return '방금';
  }

  if (m < 60) {
    return `${m}분 경과`;
  }

  const h = Math.floor(m / 60);
  return `${h}시간 ${m % 60}분 경과`;
}

function isCancelableMissionStatus(status?: string | null): boolean {
  const upper = status?.toUpperCase();

  return (
    upper === 'RECEIVED' ||
    upper === 'AI_PROCESSING' ||
    upper === 'READY' ||
    upper === 'IN_PROGRESS'
  );
}

function canCancelRequest(item: RequestItem): boolean {
  if (!item.missionId) {
    return false;
  }

  if (item.missionStatus) {
    return isCancelableMissionStatus(item.missionStatus);
  }

  return item.status === 'PENDING' || item.status === 'IN_PROGRESS';
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-4 border-b border-slate-100 py-3 last:border-b-0">
      <span className="w-24 flex-shrink-0 pl-2 pt-0.5 text-base font-medium text-slate-400">
        {label}
      </span>
      <span className="flex-1 text-base text-slate-700">{children}</span>
    </div>
  );
}

export default function RequestDetail({
  item,
  relatedMemos,
  onRespond,
  onComplete,
  onEmergencyStopRobot,
  onCancelMission,
  isCancelingMission,
  isUpdatingStatus,
}: Props) {
  const [noteInput, setNoteInput] = useState('');
  const resolved = item?.status === 'RESOLVED';

  if (!item) {
    return (
      <div className="flex h-full select-none flex-col items-center justify-center text-slate-400">
        <div className="mb-4 flex h-20 w-20 items-center justify-center rounded-full bg-slate-100">
          <span className="text-3xl">📥</span>
        </div>
        <p className="text-lg font-medium">요청을 선택해 주세요</p>
        <p className="mt-1 text-base">
          좌측 목록에서 요청을 선택하면 상세 대응 화면이 열립니다.
        </p>
      </div>
    );
  }

  const handleComplete = () => {
    onComplete(item.id, noteInput);
    setNoteInput('');
  };

  const canStopRobot = Boolean(item.robotId) && item.status === 'IN_PROGRESS';
  const canCancelMission = canCancelRequest(item);
  const showRequestText = hasVisibleRequestText(item.requestedText);

  const handleCancelMission = () => {
    const confirmed = window.confirm('이 요청을 취소하시겠습니까?');

    if (!confirmed) {
      return;
    }

    void onCancelMission(item.id);
  };

  return (
    <div className="flex h-full flex-col bg-slate-50/60">
      <div className="border-b border-slate-200 bg-white px-6 pt-5 pb-4">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-3xl font-bold text-slate-800">
                {item.roomCode}호
              </span>
              {item.bedNumber && (
                <span className="rounded-lg bg-slate-100 px-3 py-1 text-base font-semibold text-slate-500">
                  {item.bedNumber}침상
                </span>
              )}
              <span className="text-2xl font-semibold text-slate-700">
                {item.patientName}
              </span>
            </div>
            {(item.gender || item.age || item.admissionDay) && (
              <p className="text-base text-slate-500">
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

          <div className="flex items-center gap-2">
            <PriorityBadge priority={item.priority} size="md" resolved={resolved} />
            <StatusBadge status={item.status} size="md" />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {item.priority === 'EMERGENCY' && !resolved && (
            <span className="rounded-full border border-red-200 bg-red-50 px-3 py-1 text-sm font-semibold text-red-700">
              긴급 대응 필요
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
              통증 점수 {item.painScore}/10
            </span>
          )}
        </div>
      </div>

      <div className="scrollbar-thin flex-1 space-y-4 overflow-y-auto px-6 py-5">
        {(showRequestText || item.reasonForStaff) && (
          <section className="rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">
              요청 내용
            </p>
            {showRequestText && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-4">
                <p className="text-lg leading-relaxed text-slate-800">
                  &ldquo;{item.requestedText}&rdquo;
                </p>
              </div>
            )}
            {item.reasonForStaff && (
              <div className={`${showRequestText ? 'mt-3' : ''} rounded-xl border border-amber-200 bg-amber-50 px-4 py-3`}>
                <p className="mb-1 text-sm font-semibold text-amber-700">
                  의료진 전달 사유
                </p>
                <p className="text-base text-amber-800">{item.reasonForStaff}</p>
              </div>
            )}
          </section>
        )}

        <section className="rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
          <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">
            처리 현황
          </p>
          <div className="divide-y divide-slate-100 rounded-xl border border-slate-100 bg-slate-50">
            <InfoRow label="요청 시각">
              {formatTime(item.createdAt)} ({elapsed(item.createdAt)})
            </InfoRow>
            {item.assignedStaff && (
              <InfoRow label="담당 간호사">{item.assignedStaff}</InfoRow>
            )}
            {item.responseStartedAt && (
              <InfoRow label="응답 시작">
                {formatTime(item.responseStartedAt)}
              </InfoRow>
            )}
            {item.missionStatus && (
              <InfoRow label="미션 상태">{item.missionStatus}</InfoRow>
            )}
            {item.resolvedAt && (
              <InfoRow label="완료 시각">{formatTime(item.resolvedAt)}</InfoRow>
            )}
            {item.notes && <InfoRow label="처리 메모">{item.notes}</InfoRow>}
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-400">
              회진 메모
            </p>
            <span className="text-sm text-slate-400">{relatedMemos.length}건</span>
          </div>

          {relatedMemos.length === 0 ? (
            <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-4">
              <span className="text-2xl">📝</span>
              <p className="text-base text-slate-500">
                등록된 회진 메모가 없습니다.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {relatedMemos.slice(0, 3).map((memo) => (
                <div
                  key={memo.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3"
                >
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <p className="text-base font-semibold text-slate-700">
                      {memo.patientName}
                    </p>
                    <span className="text-sm text-slate-400">
                      {formatTime(memo.createdAt)}
                    </span>
                  </div>
                  <p className="text-base leading-relaxed text-slate-700">
                    {memo.content}
                  </p>
                  {memo.memoText && (
                    <p className="mt-2 text-sm text-slate-500">
                      메모: {memo.memoText}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {item.status === 'IN_PROGRESS' && (
          <section className="rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">
              처리 메모 작성
            </p>
            <textarea
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="처치 내용이나 특이사항을 입력해 주세요."
              rows={3}
              className="w-full resize-none rounded-xl border border-slate-200 px-4 py-3 text-base text-slate-700 placeholder:text-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-400"
            />
          </section>
        )}
      </div>

      <div className="border-t border-slate-200 bg-white px-6 py-4">
        {item.status === 'PENDING' && (
          <div className="flex gap-3">
            <button
              onClick={() => onRespond(item.id)}
              disabled={isUpdatingStatus}
              className="flex-1 rounded-xl bg-emerald-600 py-3.5 text-base font-semibold text-white transition-colors hover:bg-emerald-700 active:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isUpdatingStatus ? '처리 중...' : '응답 시작'}
            </button>
            {canCancelMission && (
              <button
                onClick={handleCancelMission}
                disabled={isCancelingMission}
                className="flex-1 rounded-xl border border-rose-200 bg-rose-50 py-3.5 text-base font-semibold text-rose-600 transition-colors hover:bg-rose-100 active:bg-rose-200 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isCancelingMission ? '취소 중...' : '요청 취소'}
              </button>
            )}
          </div>
        )}

        {item.status === 'IN_PROGRESS' && (
          <div className="flex gap-3">
            {canCancelMission && (
              <button
                onClick={handleCancelMission}
                disabled={isCancelingMission}
                className="flex-1 rounded-xl border border-rose-200 bg-rose-50 py-3.5 text-base font-semibold text-rose-600 transition-colors hover:bg-rose-100 active:bg-rose-200 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isCancelingMission ? '취소 중...' : '요청 취소'}
              </button>
            )}
            {canStopRobot && (
              <button
                onClick={() => onEmergencyStopRobot(item.robotId)}
                className="flex-1 rounded-xl border border-red-200 bg-red-50 py-3.5 text-base font-semibold text-red-600 transition-colors hover:bg-red-100 active:bg-red-200"
              >
                긴급정지
              </button>
            )}
            <button
              onClick={handleComplete}
              disabled={isUpdatingStatus}
              className="flex-1 rounded-xl bg-slate-800 py-3.5 text-base font-semibold text-white transition-colors hover:bg-slate-900 active:bg-black disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isUpdatingStatus ? '처리 중...' : '완료 처리'}
            </button>
          </div>
        )}

        {item.status === 'RESOLVED' && (
          <div className="w-full rounded-xl border border-emerald-200 bg-emerald-50 py-3.5 text-center text-base font-semibold text-emerald-700">
            처리가 완료된 요청입니다.
          </div>
        )}

        {item.status === 'CANCELED' && (
          <div className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3.5 text-center text-base font-semibold text-slate-500">
            취소된 요청입니다.
          </div>
        )}
      </div>
    </div>
  );
}
