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
    <div className="flex items-center gap-2 rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-04)] px-3 py-2">
      <div className="min-w-0">
        <p className="armi-text-caption font-semibold">DEV TOKEN</p>
        <p className="armi-text-caption truncate text-[var(--armi-text-muted)]">{statusLabel}</p>
      </div>
      <input
        type="password"
        value={tokenInput}
        onChange={(event) => setTokenInput(event.target.value)}
        placeholder="staff accessToken 입력"
        className="armi-input w-44 px-2 py-1.5"
      />
      <button onClick={handleSave} className="armi-button armi-button-primary armi-button-sm">
        토큰 저장
      </button>
      <button onClick={handleClear} className="armi-button armi-button-muted armi-button-sm">
        제거
      </button>
      <span className="armi-text-caption whitespace-nowrap">저장 후 새로고침</span>
    </div>
  );
}
