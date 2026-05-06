import { useState } from 'react';

type LoginPageProps = {
  onLoginSuccess: (accessToken: string) => void;
};

export default function LoginPage({ onLoginSuccess }: LoginPageProps) {
  const [accessToken, setAccessToken] = useState('');

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmed = accessToken.trim();
    if (!trimmed) {
      return;
    }

    // TODO: Replace this temporary token-based login with the real staff login API.
    onLoginSuccess(trimmed);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="mb-6">
          <p className="text-sm font-semibold text-emerald-600">ARMI</p>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">
            ARMI 의료진 대시보드
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            의료진용 접근 토큰을 입력해 주세요.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="staff-access-token"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Access Token
            </label>
            <input
              id="staff-access-token"
              type="password"
              value={accessToken}
              onChange={event => setAccessToken(event.target.value)}
              placeholder="staff accessToken 입력"
              className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm text-slate-700 placeholder:text-slate-400 focus:border-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-100"
            />
          </div>

          <button
            type="submit"
            className="w-full rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-emerald-700"
          >
            로그인
          </button>
        </form>

        <p className="mt-4 text-xs text-slate-400">
          현재는 API 테스트용 임시 로그인입니다.
        </p>
      </div>
    </div>
  );
}
