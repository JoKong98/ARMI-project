import { useState } from 'react';
import type { RequestItem } from '../../types/request';
import PriorityBadge from '../../components/PriorityBadge';
import StatusBadge from '../../components/StatusBadge';

interface Props {
  item: RequestItem | null;
  onRespond: (id: string) => void;
  onComplete: (id: string, notes: string) => void;
  onEmergencyStopRobot: (robotId?: string) => void;
}

function formatTime(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function elapsed(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);
  if (m < 1)  return '방금';
  if (m < 60) return `${m}분 경과`;
  const h = Math.floor(m / 60);
  return `${h}시간 ${m % 60}분 경과`;
}

function InfoRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 py-3 border-b border-slate-100 last:border-b-0">
      <span className="w-24 flex-shrink-0 text-sm text-slate-400 pt-0.5">{label}</span>
      <span className="flex-1 text-base text-slate-700">{children}</span>
    </div>
  );
}

export default function RequestDetail({
  item,
  onRespond,
  onComplete,
  onEmergencyStopRobot,
}: Props) {
  const [noteInput, setNoteInput] = useState('');

  if (!item) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-slate-400 select-none">
        <div className="w-20 h-20 rounded-full bg-slate-100 flex items-center justify-center mb-4">
          <span className="text-3xl">📋</span>
        </div>
        <p className="text-base font-medium">요청을 선택하세요</p>
        <p className="text-sm mt-1">좌측 목록에서 요청을 클릭하면 상세 내용이 표시됩니다</p>
      </div>
    );
  }

  const handleComplete = () => {
    onComplete(item.id, noteInput);
    setNoteInput('');
  };

  const canStopRobot = Boolean(item.robotId) && item.status === 'IN_PROGRESS';

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-6 pt-5 pb-4 border-b border-slate-100">
        <div className="flex items-start justify-between gap-3 mb-3">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="text-2xl font-bold text-slate-800">{item.roomCode}호</span>
              {item.bedNumber && (
                <span className="text-base font-medium text-slate-500 bg-slate-100 px-2 py-0.5 rounded">{item.bedNumber}침상</span>
              )}
              <span className="text-xl text-slate-700">{item.patientName}</span>
            </div>
            {(item.gender || item.age || item.admissionDay) && (
              <p className="text-base text-slate-500">
                {[
                  item.gender,
                  item.age != null ? `${item.age}세` : null,
                  item.admissionDay != null ? `입원 ${item.admissionDay}일차` : null,
                ].filter(Boolean).join(' · ')}
              </p>
            )}
          </div>
          <div className="flex gap-2">
            <PriorityBadge priority={item.priority} size="md" />
            <StatusBadge status={item.status} size="md" />
          </div>
        </div>

        {/* Flags */}
        <div className="flex gap-2 flex-wrap">
          {item.fallRisk && (
            <span className="text-sm font-semibold px-2.5 py-1 rounded-full bg-orange-100 text-orange-700 border border-orange-200">
              ⚠ 낙상 주의
            </span>
          )}
          {item.assistanceRequired && (
            <span className="text-sm font-semibold px-2.5 py-1 rounded-full bg-blue-100 text-blue-700 border border-blue-200">
              보조 필요
            </span>
          )}
          {item.painScore !== undefined && (
            <span className="text-sm font-semibold px-2.5 py-1 rounded-full bg-red-50 text-red-600 border border-red-200">
              통증 점수 {item.painScore}/10
            </span>
          )}
        </div>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto scrollbar-thin px-6 py-4 space-y-5">
        {/* Emergency: no text — just a button signal */}
        {item.priority === 'EMERGENCY' ? (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">호출 유형</p>
            <div className="bg-red-50 rounded-xl px-4 py-5 border border-red-200 flex items-center gap-4">
              <span className="text-3xl">🚨</span>
              <div>
                <p className="text-base font-semibold text-red-700">긴급 호출 버튼 신호</p>
                <p className="text-sm text-red-500 mt-0.5">환자가 긴급 버튼을 눌렀습니다. 사유는 알 수 없으며 즉시 확인이 필요합니다.</p>
              </div>
            </div>
          </div>
        ) : (
          <>
            {item.requestedText && (
              <div>
                <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">환자 요청 원문</p>
                <div className="bg-slate-50 rounded-xl px-4 py-3 border border-slate-200">
                  <p className="text-base text-slate-700 leading-relaxed">&ldquo;{item.requestedText}&rdquo;</p>
                </div>
              </div>
            )}
            {item.reasonForStaff && (
              <div>
                <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">의료진 이관 사유</p>
                <div className="bg-amber-50 rounded-xl px-4 py-3 border border-amber-200">
                  <p className="text-base text-amber-800">{item.reasonForStaff}</p>
                </div>
              </div>
            )}
          </>
        )}

        {/* Timeline */}
        <div>
          <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">처리 현황</p>
          <div className="bg-white rounded-xl border border-slate-200 divide-y divide-slate-100">
            <InfoRow label="요청 시각">{formatTime(item.createdAt)} ({elapsed(item.createdAt)})</InfoRow>
            {item.assignedStaff && (
              <InfoRow label="담당자">{item.assignedStaff}</InfoRow>
            )}
            {item.responseStartedAt && (
              <InfoRow label="응답 시작">{formatTime(item.responseStartedAt)}</InfoRow>
            )}
            {item.resolvedAt && (
              <InfoRow label="완료 시각">{formatTime(item.resolvedAt)}</InfoRow>
            )}
            {item.notes && (
              <InfoRow label="처리 메모">{item.notes}</InfoRow>
            )}
          </div>
        </div>

        {/* Complete note input */}
        {item.status === 'IN_PROGRESS' && (
          <div>
            <p className="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-2">처리 메모 (선택)</p>
            <textarea
              value={noteInput}
              onChange={e => setNoteInput(e.target.value)}
              placeholder="처치 내용이나 특이사항을 입력하세요..."
              rows={3}
              className="w-full text-base border border-slate-200 rounded-xl px-4 py-3 resize-none focus:outline-none focus:ring-2 focus:ring-emerald-400 text-slate-700 placeholder:text-slate-300"
            />
          </div>
        )}
      </div>

      {/* Action buttons */}
      <div className="px-6 py-4 border-t border-slate-100">
        {item.status === 'PENDING' && (
          <button
            onClick={() => onRespond(item.id)}
            className="w-full py-3.5 rounded-xl bg-emerald-600 text-white font-semibold text-base hover:bg-emerald-700 active:bg-emerald-800 transition-colors"
          >
            응답하기
          </button>
        )}
        {item.status === 'IN_PROGRESS' && (
          <div className="flex gap-3">
            {canStopRobot && (
              <button
                onClick={() => onEmergencyStopRobot(item.robotId)}
                className="flex-1 py-3.5 rounded-xl bg-red-50 border border-red-200 text-red-600 font-semibold text-base hover:bg-red-100 active:bg-red-200 transition-colors"
              >
                긴급정지
              </button>
            )}
            <button
              onClick={handleComplete}
              className="flex-1 py-3.5 rounded-xl bg-slate-800 text-white font-semibold text-base hover:bg-slate-900 active:bg-black transition-colors"
            >
              도움 완료
            </button>
          </div>
        )}
        {item.status === 'RESOLVED' && (
          <div className="w-full py-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 font-semibold text-base text-center">
            처리가 완료된 요청입니다
          </div>
        )}
        {item.status === 'CANCELED' && (
          <div className="w-full py-3.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-500 font-semibold text-base text-center">
            취소된 요청입니다
          </div>
        )}
      </div>
    </div>
  );
}
