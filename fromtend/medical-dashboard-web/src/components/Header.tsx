import { useEffect, useState } from 'react';
import type { RequestItem } from '../types/request';
import { getStoredStaffUser } from '../api';

type ApiLoadState = 'idle' | 'loading' | 'success' | 'fallback';

interface Props {
  requests: RequestItem[];
  activeTab: 'queue' | 'memo';
  onTabChange: (tab: 'queue' | 'memo') => void;
  onLogout: () => void;
  onResetAuth: () => void;
  nurseCallsLoadState: ApiLoadState;
  inquiriesLoadState: ApiLoadState;
  requestLoadError: string | null;
  memoLoadError: string | null;
}

function pad(n: number) {
  return String(n).padStart(2, '0');
}

function formatTime(d: Date) {
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function formatDate(d: Date) {
  const days = ['일', '월', '화', '수', '목', '금', '토'];
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}(${days[d.getDay()]})`;
}

function buildApiStatusLabel(params: {
  nurseCallsLoadState: ApiLoadState;
  inquiriesLoadState: ApiLoadState;
  requestLoadError: string | null;
  memoLoadError: string | null;
}): { label: string; tone: string } {
  const {
    nurseCallsLoadState,
    inquiriesLoadState,
    requestLoadError,
    memoLoadError,
  } = params;

  if (nurseCallsLoadState === 'loading' || inquiriesLoadState === 'loading') {
    return {
      label: '호출 목록 API 로딩 중',
      tone: 'bg-amber-50 text-amber-700 border-amber-200',
    };
  }

  if (
    nurseCallsLoadState === 'fallback' ||
    inquiriesLoadState === 'fallback'
  ) {
    return {
      label:
        requestLoadError ?? memoLoadError ?? 'API 실패 · mock 데이터 표시 중',
      tone: 'bg-rose-50 text-rose-700 border-rose-200',
    };
  }

  if (
    nurseCallsLoadState === 'success' ||
    inquiriesLoadState === 'success'
  ) {
    return {
      label: 'API 연결됨',
      tone: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    };
  }

  return {
    label: '로그인 필요',
    tone: 'bg-slate-100 text-slate-600 border-slate-200',
  };
}

export default function Header({
  requests,
  activeTab,
  onTabChange,
  onLogout,
  onResetAuth,
  nurseCallsLoadState,
  inquiriesLoadState,
  requestLoadError,
  memoLoadError,
}: Props) {
  const [now, setNow] = useState(new Date());
  const [staffUser] = useState(() => getStoredStaffUser());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  const emergency = requests.filter(
    (request) =>
      request.priority === 'EMERGENCY' && request.status !== 'RESOLVED',
  ).length;
  const unconfirmed = requests.filter(
    (request) => request.status === 'PENDING',
  ).length;
  const responding = requests.filter(
    (request) => request.status === 'IN_PROGRESS',
  ).length;
  const completed = requests.filter(
    (request) => request.status === 'RESOLVED',
  ).length;

  const apiStatus = buildApiStatusLabel({
    nurseCallsLoadState,
    inquiriesLoadState,
    requestLoadError,
    memoLoadError,
  });

  return (
    <header className="border-b border-slate-200 bg-white px-6 py-4 select-none">
      <div className="flex items-start gap-5">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-sky-600 shadow-sm">
            <span className="text-lg font-bold leading-none text-white">A</span>
          </div>
          <div>
            <p className="mb-1 text-sm tracking-[0.18em] text-slate-400">ARMI</p>
            <p className="text-xl font-bold leading-none text-slate-800">
              의료진 대시보드
            </p>
            <p className="mt-1 text-sm text-slate-500">
              병동 요청과 회진 메모를 빠르게 확인하고 대응합니다.
            </p>
          </div>
        </div>

        <div className="flex-1 space-y-4">
          <div className="grid grid-cols-4 gap-3">
            <SummaryCard
              label="긴급 호출"
              value={emergency}
              icon="🚨"
              tone="border-red-200 bg-red-50 text-red-700"
            />
            <SummaryCard
              label="미응답"
              value={unconfirmed}
              icon="⏳"
              tone="border-amber-200 bg-amber-50 text-amber-700"
            />
            <SummaryCard
              label="응답 중"
              value={responding}
              icon="🩺"
              tone="border-blue-200 bg-blue-50 text-blue-700"
            />
            <SummaryCard
              label="완료"
              value={completed}
              icon="✅"
              tone="border-emerald-200 bg-emerald-50 text-emerald-700"
            />
          </div>

          <div className="flex items-center justify-between">
            <nav className="flex items-center gap-1 rounded-xl bg-slate-100 p-1">
              <button
                onClick={() => onTabChange('queue')}
                className={`rounded-lg px-5 py-2.5 text-base font-semibold transition-all ${
                  activeTab === 'queue'
                    ? 'bg-white text-slate-800 shadow-sm'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                요청 목록
              </button>
              <button
                onClick={() => onTabChange('memo')}
                className={`rounded-lg px-5 py-2.5 text-base font-semibold transition-all ${
                  activeTab === 'memo'
                    ? 'bg-white text-slate-800 shadow-sm'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                회진 메모
              </button>
            </nav>

            <div className="flex items-center gap-4">
              <div
                className={`inline-flex items-center rounded-xl border px-4 py-2 text-sm font-semibold ${apiStatus.tone}`}
              >
                {apiStatus.label}
              </div>

              {staffUser && (
                <div className="text-right">
                  <p className="text-base font-semibold text-slate-700">
                    {staffUser.name}
                    {staffUser.department ? ` · ${staffUser.department}` : ''}
                  </p>
                  <p className="text-sm text-slate-400">{staffUser.role}</p>
                </div>
              )}

              <div className="text-right">
                <p className="text-3xl font-bold leading-tight tabular-nums text-slate-800">
                  {formatTime(now)}
                </p>
                <p className="text-sm leading-tight text-slate-400">
                  {formatDate(now)}
                </p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={onResetAuth}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-500 hover:bg-slate-50"
                >
                  인증 초기화
                </button>
                <button
                  onClick={onLogout}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"
                >
                  로그아웃
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}

function SummaryCard({
  label,
  value,
  icon,
  tone,
}: {
  label: string;
  value: number;
  icon: string;
  tone: string;
}) {
  return (
    <div
      className={`flex min-h-[108px] items-center rounded-2xl border px-6 py-4 shadow-sm ${tone}`}
    >
      <div className="flex w-full items-center justify-between gap-4">
        <div className="flex min-h-[68px] flex-col justify-center">
          <span className="text-base font-semibold tracking-tight whitespace-nowrap">
            {label}
          </span>
          <p className="mt-3 text-5xl font-bold leading-none tabular-nums">
            {value}
          </p>
        </div>
        <span className="flex h-12 w-12 items-center justify-center text-2xl leading-none">
          {icon}
        </span>
      </div>
    </div>
  );
}
