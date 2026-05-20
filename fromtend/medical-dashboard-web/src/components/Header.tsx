import { useEffect, useState } from 'react';
import { getStoredStaffUser } from '../api';

type ApiLoadState = 'idle' | 'loading' | 'success' | 'fallback';

interface Props {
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
  return d.toLocaleDateString('ko-KR', {
    month: 'long',
    day: 'numeric',
    weekday: 'short',
  });
}

function buildApiStatusLabel(params: {
  nurseCallsLoadState: ApiLoadState;
  inquiriesLoadState: ApiLoadState;
  requestLoadError: string | null;
  memoLoadError: string | null;
}): { label: string; className: string } {
  const {
    nurseCallsLoadState,
    inquiriesLoadState,
    requestLoadError,
    memoLoadError,
  } = params;

  if (nurseCallsLoadState === 'loading' || inquiriesLoadState === 'loading') {
    return {
      label: 'API 로딩 중',
      className: 'border-[var(--armi-status-pending-border)] bg-[var(--armi-status-pending-bg)] text-[var(--armi-status-pending-text)]',
    };
  }

  if (
    nurseCallsLoadState === 'fallback' ||
    inquiriesLoadState === 'fallback'
  ) {
    return {
      label: requestLoadError ?? memoLoadError ?? 'API 실패 · mock 표시 중',
      className: 'border-[var(--armi-color-emergency-28)] bg-[var(--armi-emergency-bg)] text-[var(--armi-emergency)]',
    };
  }

  if (
    nurseCallsLoadState === 'success' ||
    inquiriesLoadState === 'success'
  ) {
    return {
      label: 'API 연결됨',
      className: 'border-[var(--armi-status-resolved-border)] bg-[var(--armi-status-resolved-bg)] text-[var(--armi-status-resolved-text)]',
    };
  }

  return {
    label: '로그인 필요',
    className: 'border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-05)] text-[var(--armi-text-tertiary)]',
  };
}

export default function Header({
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

  const apiStatus = buildApiStatusLabel({
    nurseCallsLoadState,
    inquiriesLoadState,
    requestLoadError,
    memoLoadError,
  });

  return (
    <header className="select-none border-b border-[var(--armi-color-ink-09)] bg-[var(--armi-surface-header)] px-[var(--armi-page-padding-x)] backdrop-blur-md">
      <div className="flex h-[52px] items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="armi-chip armi-chip-sm h-7 w-7 justify-center border-[var(--armi-color-ink-16)] bg-[var(--armi-color-ink-09)] p-0">
            A
          </div>
          <div>
            <p className="armi-text-section-title">ARMI</p>
            <p className="armi-text-kicker mt-0.5">의료진 대시보드</p>
          </div>
        </div>

        <nav className="flex items-center gap-1 rounded-[var(--armi-radius-pill)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-04)] p-1">
          {(['queue', 'memo'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => onTabChange(tab)}
              className={`rounded-[var(--armi-radius-pill)] px-4 py-1.5 font-semibold transition-all ${
                activeTab === tab
                  ? 'bg-[var(--armi-color-white)] text-[var(--armi-text-primary)] shadow-[var(--armi-shadow-card)]'
                  : 'text-[var(--armi-text-tertiary)] hover:text-[var(--armi-text-primary)]'
              }`}
              style={{ fontSize: 'var(--armi-text-body-small-size)' }}
            >
              {tab === 'queue' ? '요청 목록' : '회진 메모'}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-4">
          <div className={`max-w-[220px] truncate rounded-[var(--armi-radius-md)] border px-2.5 py-1 font-semibold ${apiStatus.className}`} style={{ fontSize: 'var(--armi-text-caption-size)' }}>
            {apiStatus.label}
          </div>

          {staffUser && (
            <div className="rounded-[var(--armi-radius-md)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-05)] px-2.5 py-1 text-right">
              <p className="armi-text-caption font-semibold text-[var(--armi-text-primary)]">
                {staffUser.name}
                {staffUser.department ? ` · ${staffUser.department}` : ''}
              </p>
              <p className="armi-text-kicker mt-0.5">{staffUser.role}</p>
            </div>
          )}

          <div className="text-right">
            <p className="armi-font-num font-semibold leading-none tracking-[var(--armi-letter-wide)] text-[var(--armi-text-primary)]" style={{ fontSize: 'var(--armi-text-body-size)' }}>
              {formatTime(now)}
            </p>
            <p className="armi-text-micro mt-0.5">{formatDate(now)}</p>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onResetAuth}
              className="armi-button armi-button-muted armi-button-sm"
            >
              인증 초기화
            </button>
            <button
              type="button"
              onClick={onLogout}
              className="armi-button armi-button-muted armi-button-sm text-[var(--armi-text-secondary)]"
            >
              로그아웃
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
