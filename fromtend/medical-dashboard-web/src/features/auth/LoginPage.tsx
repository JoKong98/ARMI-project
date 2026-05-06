import { useState } from 'react';
import { ApiError, loginStaff, type StaffInfo } from '../../api';

type LoginPageProps = {
  onLoginSuccess: (params: {
    accessToken: string;
    refreshToken?: string | null;
    staff?: StaffInfo | null;
  }) => void;
};

export default function LoginPage({ onLoginSuccess }: LoginPageProps) {
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmedLoginId = loginId.trim();
    const trimmedPassword = password.trim();

    if (!trimmedLoginId || !trimmedPassword) {
      setErrorMessage('아이디와 비밀번호를 입력해 주세요.');
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const response = await loginStaff({
        loginId: trimmedLoginId,
        password: trimmedPassword,
      });

      if (!response.accessToken) {
        setErrorMessage('로그인 응답에 access token이 없습니다.');
        return;
      }

      onLoginSuccess({
        accessToken: response.accessToken,
        refreshToken: response.refreshToken,
        staff: response.staff,
      });
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
        setErrorMessage('아이디 또는 비밀번호를 확인해 주세요.');
      } else {
        setErrorMessage('서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="mb-6">
          <p className="text-sm font-semibold text-sky-600">ARMI</p>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">
            ARMI 의료진 대시보드
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            의료진 계정으로 로그인해 주세요.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="staff-login-id"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              아이디
            </label>
            <input
              id="staff-login-id"
              type="text"
              value={loginId}
              onChange={(event) => setLoginId(event.target.value)}
              placeholder="아이디"
              autoComplete="username"
              className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm text-slate-700 placeholder:text-slate-400 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-100"
            />
          </div>

          <div>
            <label
              htmlFor="staff-password"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              비밀번호
            </label>
            <input
              id="staff-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="비밀번호"
              autoComplete="current-password"
              className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm text-slate-700 placeholder:text-slate-400 focus:border-sky-400 focus:outline-none focus:ring-2 focus:ring-sky-100"
            />
          </div>

          {errorMessage && (
            <p className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-600">
              {errorMessage}
            </p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-xl bg-sky-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? '로그인 중...' : '로그인'}
          </button>
        </form>

        <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-500">
          <p className="font-semibold text-slate-600">테스트 계정</p>
          <p className="mt-1">nurse01 / password</p>
          <p>admin01 / password</p>
        </div>
      </div>
    </div>
  );
}
