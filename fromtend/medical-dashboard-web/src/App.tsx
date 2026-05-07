import { useEffect, useState } from 'react';
import type { FilterType, RequestItem } from './types/request';
import type { RoundMemo } from './types/roundMemo';
import { MOCK_REQUESTS } from './mock/requests';
import { MOCK_ROUND_MEMOS } from './mock/roundMemos';
import Header from './components/Header';
import RequestQueuePage from './features/request-queue/RequestQueuePage';
import RoundMemoPage from './features/round-memo/RoundMemoPage';
import LoginPage from './features/auth/LoginPage';
import {
  ApiError,
  cancelMission,
  clearStoredAccessToken,
  clearStoredRefreshToken,
  clearStoredStaffUser,
  emergencyStopRobot,
  getStaffInquiries,
  getStaffNurseCalls,
  getStoredAccessToken,
  mapStaffInquiryToRoundMemo,
  mapStaffNurseCallToRequest,
  setStoredAccessToken,
  setStoredRefreshToken,
  setStoredStaffUser,
  type NurseCallStatus,
  type StaffInfo,
  type StaffInquiryStatus,
  updateStaffInquiryStatus,
  updateStaffNurseCallStatus,
} from './api';

const MOCK_STAFF = '담당 간호사';

type ApiLoadState = 'idle' | 'loading' | 'success' | 'fallback';

function mapRequestStatusToNurseCallStatus(
  status: RequestItem['status'],
): NurseCallStatus {
  switch (status) {
    case 'IN_PROGRESS':
      return 'IN_PROGRESS';
    case 'RESOLVED':
      return 'RESOLVED';
    case 'CANCELED':
      return 'CANCELED';
    case 'PENDING':
    default:
      return 'PENDING';
  }
}

function mapRoundMemoStatusToStaffInquiryStatus(
  status: RoundMemo['inquiryStatus'],
): StaffInquiryStatus | null {
  if (status === 'CHECKED') {
    return 'CHECKED';
  }

  return null;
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

function canCancelRequest(request: RequestItem): boolean {
  if (!request.missionId) {
    return false;
  }

  if (request.missionStatus) {
    return isCancelableMissionStatus(request.missionStatus);
  }

  return request.status === 'PENDING' || request.status === 'IN_PROGRESS';
}

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(() =>
    Boolean(getStoredAccessToken()),
  );
  const [requests, setRequests] = useState<RequestItem[]>(MOCK_REQUESTS);
  const [selectedRequestId, setSelectedRequestId] = useState<string | null>(null);
  const [activeFilter, setActiveFilter] = useState<FilterType>('all');
  const [requestLoadError, setRequestLoadError] = useState<string | null>(null);
  const [nurseCallsLoadState, setNurseCallsLoadState] =
    useState<ApiLoadState>('idle');

  const [memos, setMemos] = useState<RoundMemo[]>(MOCK_ROUND_MEMOS);
  const [selectedMemoId, setSelectedMemoId] = useState<string | null>(null);
  const [memoLoadError, setMemoLoadError] = useState<string | null>(null);
  const [inquiriesLoadState, setInquiriesLoadState] =
    useState<ApiLoadState>('idle');

  const [activeTab, setActiveTab] = useState<'queue' | 'memo'>('queue');
  const [cancelingRequestIds, setCancelingRequestIds] = useState<Set<string>>(
    () => new Set(),
  );

  useEffect(() => {
    if (!isAuthenticated) {
      return;
    }

    const controller = new AbortController();
    let ignore = false;

    async function loadNurseCalls() {
      console.info('[STAFF API] loading nurse-calls');
      setNurseCallsLoadState('loading');
      setRequestLoadError(null);

      try {
        const nurseCalls = await getStaffNurseCalls({
          signal: controller.signal,
        });

        if (ignore) {
          return;
        }

        console.info('[STAFF API] nurse-calls loaded', nurseCalls.length);
        setRequests(nurseCalls.map(mapStaffNurseCallToRequest));
        setNurseCallsLoadState('success');
      } catch (error) {
        if (ignore) {
          return;
        }

        console.warn(
          '[STAFF API] nurse-calls failed, using mock fallback',
          error,
        );
        setRequests(MOCK_REQUESTS);
        setNurseCallsLoadState('fallback');

        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          setRequestLoadError('인증 오류로 mock 데이터를 표시 중입니다.');
        } else {
          setRequestLoadError('호출 목록 API 실패로 mock 데이터를 표시 중입니다.');
        }
      }
    }

    void loadNurseCalls();

    return () => {
      ignore = true;
      controller.abort();
    };
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated) {
      return;
    }

    const controller = new AbortController();
    let ignore = false;

    async function loadInquiries() {
      console.info('[STAFF API] loading inquiries');
      setInquiriesLoadState('loading');
      setMemoLoadError(null);

      try {
        const inquiries = await getStaffInquiries({
          signal: controller.signal,
        });

        if (ignore) {
          return;
        }

        console.info('[STAFF API] inquiries loaded', inquiries.length);
        setMemos(inquiries.map(mapStaffInquiryToRoundMemo));
        setInquiriesLoadState('success');
      } catch (error) {
        if (ignore) {
          return;
        }

        console.warn(
          '[STAFF API] inquiries failed, using mock fallback',
          error,
        );
        setMemos(MOCK_ROUND_MEMOS);
        setInquiriesLoadState('fallback');

        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          setMemoLoadError('인증 오류로 문의 mock 데이터를 표시 중입니다.');
        } else {
          setMemoLoadError('문의 목록 API 실패로 mock 데이터를 표시 중입니다.');
        }
      }
    }

    void loadInquiries();

    return () => {
      ignore = true;
      controller.abort();
    };
  }, [isAuthenticated]);

  const resetDashboardState = () => {
    setRequests(MOCK_REQUESTS);
    setMemos(MOCK_ROUND_MEMOS);
    setSelectedRequestId(null);
    setSelectedMemoId(null);
    setRequestLoadError(null);
    setMemoLoadError(null);
    setNurseCallsLoadState('idle');
    setInquiriesLoadState('idle');
    setCancelingRequestIds(new Set());
    setActiveFilter('all');
    setActiveTab('queue');
  };

  const handleLoginSuccess = (params: {
    accessToken: string;
    refreshToken?: string | null;
    staff?: StaffInfo | null;
  }) => {
    setStoredAccessToken(params.accessToken);

    if (params.refreshToken) {
      setStoredRefreshToken(params.refreshToken);
    } else {
      clearStoredRefreshToken();
    }

    if (params.staff) {
      setStoredStaffUser(params.staff);
    } else {
      clearStoredStaffUser();
    }

    setIsAuthenticated(true);
  };

  const handleLogout = () => {
    clearStoredAccessToken();
    clearStoredRefreshToken();
    clearStoredStaffUser();
    resetDashboardState();
    setIsAuthenticated(false);
  };

  const handleUpdateRequestStatus = async (
    id: string,
    nextStatus: RequestItem['status'],
    notes?: string,
  ) => {
    const nurseCallId = Number(id);

    if (!Number.isFinite(nurseCallId)) {
      console.warn('[ARMI Medical Web] Invalid nurseCallId.', id);
      return;
    }

    try {
      await updateStaffNurseCallStatus(
        nurseCallId,
        mapRequestStatusToNurseCallStatus(nextStatus),
      );

      setRequests((prev) =>
        prev.map((request) =>
          request.id === id
            ? {
                ...request,
                status: nextStatus,
                assignedStaff:
                  nextStatus === 'IN_PROGRESS'
                    ? MOCK_STAFF
                    : request.assignedStaff,
                responseStartedAt:
                  nextStatus === 'IN_PROGRESS'
                    ? new Date().toISOString()
                    : request.responseStartedAt,
                resolvedAt:
                  nextStatus === 'RESOLVED'
                    ? new Date().toISOString()
                    : request.resolvedAt,
                notes:
                  nextStatus === 'RESOLVED'
                    ? notes || request.notes
                    : request.notes,
              }
            : request,
        ),
      );
      setSelectedRequestId(id);
    } catch (error) {
      console.warn('[ARMI Medical Web] Failed to update nurse call status.', error);
    }
  };

  const handleRespond = async (id: string) => {
    await handleUpdateRequestStatus(id, 'IN_PROGRESS');
  };

  const handleComplete = async (id: string, notes: string) => {
    await handleUpdateRequestStatus(id, 'RESOLVED', notes);
  };

  const handleEmergencyStopRobot = async (robotId?: string) => {
    if (!robotId) {
      console.warn('[ARMI Medical Web] Cannot stop robot: robotId is missing.');
      return;
    }

    try {
      await emergencyStopRobot(robotId);
      console.info('[ARMI Medical Web] Robot emergency stop requested.', robotId);
    } catch (error) {
      console.warn('[ARMI Medical Web] Failed to stop robot.', error);
    }
  };

  const handleCancelMission = async (requestId: RequestItem['id']) => {
    if (cancelingRequestIds.has(requestId)) {
      return;
    }

    const target = requests.find((request) => request.id === requestId);

    if (!target?.missionId) {
      console.warn('[MISSION CANCEL] missionId is missing');
      return;
    }

    if (!canCancelRequest(target)) {
      console.warn('[MISSION CANCEL] request is not cancelable', target);
      return;
    }

    setCancelingRequestIds((prev) => {
      const next = new Set(prev);
      next.add(requestId);
      return next;
    });

    try {
      const response = await cancelMission(
        target.missionId,
        '의료진이 요청을 취소함',
      );

      setRequests((prev) =>
        prev.map((request) =>
          request.id === requestId
            ? {
                ...request,
                status: 'CANCELED',
                missionStatus: response?.missionStatus ?? 'CANCELED',
                resolvedAt: response?.canceledAt ?? new Date().toISOString(),
              }
            : request,
        ),
      );
    } catch (error) {
      console.warn('[MISSION CANCEL] failed', error);
    } finally {
      setCancelingRequestIds((prev) => {
        const next = new Set(prev);
        next.delete(requestId);
        return next;
      });
    }
  };

  const handleMemoCheck = async (id: string) => {
    const patientInquiryId = Number(id);

    if (!Number.isFinite(patientInquiryId)) {
      console.warn('[ARMI Medical Web] Invalid patientInquiryId.', id);
      return;
    }

    const nextStatus = mapRoundMemoStatusToStaffInquiryStatus('CHECKED');
    if (nextStatus == null) {
      console.warn(
        '[ARMI Medical Web] Unsupported inquiry status update.',
        'CHECKED',
      );
      return;
    }

    try {
      await updateStaffInquiryStatus(patientInquiryId, nextStatus);

      setMemos((prev) =>
        prev.map((memo) =>
          memo.id === id
            ? {
                ...memo,
                inquiryStatus: 'CHECKED',
                resolvedAt: memo.resolvedAt ?? new Date().toISOString(),
              }
            : memo,
        ),
      );
    } catch (error) {
      console.warn('[ARMI Medical Web] Failed to update inquiry status.', error);
    }
  };

  const handleMemoSaveNote = (id: string, note: string) => {
    setMemos((prev) =>
      prev.map((memo) => (memo.id === id ? { ...memo, memoText: note } : memo)),
    );
  };

  if (!isAuthenticated) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />;
  }

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-slate-50">
      <Header
        requests={requests}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onLogout={handleLogout}
        onResetAuth={handleLogout}
        nurseCallsLoadState={nurseCallsLoadState}
        inquiriesLoadState={inquiriesLoadState}
        requestLoadError={requestLoadError}
        memoLoadError={memoLoadError}
      />

      <main className="flex flex-1 min-h-0">
        {activeTab === 'queue' ? (
          <RequestQueuePage
            requests={requests}
            activeFilter={activeFilter}
            selectedId={selectedRequestId}
            onFilterChange={setActiveFilter}
            onSelect={setSelectedRequestId}
            onRespond={handleRespond}
            onComplete={handleComplete}
            onEmergencyStopRobot={handleEmergencyStopRobot}
            onCancelMission={handleCancelMission}
            cancelingRequestIds={cancelingRequestIds}
          />
        ) : (
          <RoundMemoPage
            memos={memos}
            selectedId={selectedMemoId}
            onSelect={setSelectedMemoId}
            onCheck={handleMemoCheck}
            onSaveNote={handleMemoSaveNote}
          />
        )}
      </main>
    </div>
  );
}
