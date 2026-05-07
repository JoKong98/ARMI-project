import { useMemo, useState } from 'react';
import {
  clearStoredAccessToken,
  getStoredAccessToken,
  setStoredAccessToken,
} from '../api';

function maskToken(token: string | null): string {
  if (!token) {
    return '토큰 없음';
  }

  return `토큰 저장됨: ${token.slice(0, 8)}...`;
}

export default function DevTokenPanel() {
  const [tokenInput, setTokenInput] = useState('');
  const [storedToken, setStoredToken] = useState<string | null>(() =>
    getStoredAccessToken(),
  );

  const statusLabel = useMemo(() => maskToken(storedToken), [storedToken]);

  const handleSave = () => {
    const trimmed = tokenInput.trim();
    if (!trimmed) {
      return;
    }

    setStoredAccessToken(trimmed);
    setStoredToken(trimmed);
    setTokenInput('');
  };

  const handleClear = () => {
    clearStoredAccessToken();
    setStoredToken(null);
    setTokenInput('');
  };

  return (
    <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
      <div className="min-w-0">
        <p className="text-[11px] font-semibold text-slate-500">DEV TOKEN</p>
        <p className="text-[11px] text-slate-400 truncate">{statusLabel}</p>
      </div>
      <input
        type="password"
        value={tokenInput}
        onChange={e => setTokenInput(e.target.value)}
        placeholder="staff accessToken 입력"
        className="w-44 rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs text-slate-700 placeholder:text-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-300"
      />
      <button
        onClick={handleSave}
        className="rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
      >
        토큰 저장
      </button>
      <button
        onClick={handleClear}
        className="rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100"
      >
        삭제
      </button>
      <span className="text-[11px] text-slate-400 whitespace-nowrap">
        저장 후 새로고침
      </span>
    </div>
  );
}
