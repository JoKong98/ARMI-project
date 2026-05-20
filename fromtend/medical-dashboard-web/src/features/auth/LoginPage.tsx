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
    <div className="armi-shell flex min-h-screen items-center justify-center px-6">
      <div className="armi-glass-card w-full max-w-md rounded-[var(--armi-radius-xl)] p-8">
        <div className="mb-6">
          <p className="armi-text-section-title text-[var(--armi-emergency)]">ARMI</p>
          <h1 className="armi-text-page-title mt-2">ARMI 의료진 대시보드</h1>
          <p className="armi-text-body mt-2">의료진 계정으로 로그인해 주세요.</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="staff-login-id" className="armi-text-body mb-2 block font-semibold">
              아이디
            </label>
            <input
              id="staff-login-id"
              type="text"
              value={loginId}
              onChange={(event) => setLoginId(event.target.value)}
              placeholder="아이디"
              autoComplete="username"
              className="armi-input"
            />
          </div>

          <div>
            <label htmlFor="staff-password" className="armi-text-body mb-2 block font-semibold">
              비밀번호
            </label>
            <input
              id="staff-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="비밀번호"
              autoComplete="current-password"
              className="armi-input"
            />
          </div>

          {errorMessage && (
            <p className="rounded-[var(--armi-radius-lg)] border border-[var(--armi-color-emergency-28)] bg-[var(--armi-emergency-bg)] px-4 py-3 text-[var(--armi-emergency)]" style={{ fontSize: 'var(--armi-text-body-size)' }}>
              {errorMessage}
            </p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="armi-button armi-button-primary armi-button-md w-full disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? '로그인 중...' : '로그인'}
          </button>
        </form>

        <div className="mt-4 rounded-[var(--armi-radius-lg)] border border-[var(--armi-border-soft)] bg-[var(--armi-color-ink-04)] px-4 py-3">
          <p className="armi-text-caption font-semibold text-[var(--armi-text-secondary)]">테스트 계정</p>
          <p className="armi-text-caption mt-1">nurse01 / password</p>
          <p className="armi-text-caption">admin01 / password</p>
        </div>
      </div>
    </div>
  );
}
