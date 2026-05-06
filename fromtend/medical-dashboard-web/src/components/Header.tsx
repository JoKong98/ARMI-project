import { useEffect, useState } from 'react';
import type { RequestItem } from '../types/request';
import { getStoredStaffUser } from '../api';

interface Props {
  requests: RequestItem[];
  activeTab: 'queue' | 'memo';
  onTabChange: (tab: 'queue' | 'memo') => void;
  onLogout: () => void;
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

export default function Header({
  requests,
  activeTab,
  onTabChange,
  onLogout,
}: Props) {
  const [now, setNow] = useState(new Date());
  const [staffUser] = useState(() => getStoredStaffUser());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  const emergency = requests.filter(
    r => r.priority === 'EMERGENCY' && r.status !== 'RESOLVED',
  ).length;
  const unconfirmed = requests.filter(r => r.status === 'PENDING').length;
  const responding = requests.filter(r => r.status === 'IN_PROGRESS').length;
  const completed = requests.filter(r => r.status === 'RESOLVED').length;

  return (
    <header className="bg-white border-b border-slate-200 px-6 py-3 flex items-center gap-6 select-none">
      <div className="flex items-center gap-2 mr-2">
        <div className="w-10 h-10 rounded-lg bg-emerald-600 flex items-center justify-center">
          <span className="text-white text-base font-bold leading-none">A</span>
        </div>
        <div>
          <p className="text-xs text-slate-400 leading-none mb-0.5">ARMI</p>
          <p className="text-base font-bold text-slate-800 leading-none">의료진 대시보드</p>
        </div>
      </div>

      <nav className="flex items-center gap-1 bg-slate-100 rounded-lg p-1">
        <button
          onClick={() => onTabChange('queue')}
          className={`px-4 py-2 rounded-md text-base font-medium transition-all ${
            activeTab === 'queue'
              ? 'bg-white text-slate-800 shadow-sm'
              : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          요청 큐
        </button>
        <button
          onClick={() => onTabChange('memo')}
          className={`px-4 py-2 rounded-md text-base font-medium transition-all ${
            activeTab === 'memo'
              ? 'bg-white text-slate-800 shadow-sm'
              : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          회진 메모
        </button>
      </nav>

      <div className="flex items-center gap-3 ml-2">
        <Counter label="긴급 호출" value={emergency} color="text-red-600" dot="bg-red-500" />
        <Counter label="미응답" value={unconfirmed} color="text-slate-700" dot="bg-slate-400" />
        <Counter label="응답 중" value={responding} color="text-amber-600" dot="bg-amber-400" />
        <Counter label="완료" value={completed} color="text-emerald-600" dot="bg-emerald-500" />
      </div>

      <div className="flex-1" />

      {staffUser && (
        <div className="text-right mr-2">
          <p className="text-sm font-semibold text-slate-700">
            {staffUser.name}
            {staffUser.department ? ` · ${staffUser.department}` : ''}
          </p>
          <p className="text-xs text-slate-400">{staffUser.role}</p>
        </div>
      )}

      <button
        onClick={onLogout}
        className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50"
      >
        로그아웃
      </button>

      <div className="text-right">
        <p className="text-2xl font-bold text-slate-800 leading-tight tabular-nums">{formatTime(now)}</p>
        <p className="text-sm text-slate-400 leading-tight">{formatDate(now)}</p>
      </div>
    </header>
  );
}

function Counter({
  label,
  value,
  color,
  dot,
}: {
  label: string;
  value: number;
  color: string;
  dot: string;
}) {
  return (
    <div className="flex items-center gap-1.5 px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg">
      <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${dot}`} />
      <span className="text-sm text-slate-500">{label}</span>
      <span className={`text-lg font-bold tabular-nums leading-none ${color}`}>{value}</span>
    </div>
  );
}
