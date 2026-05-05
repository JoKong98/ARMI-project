import { useState } from 'react';
import type { FilterType, RequestItem } from './types/request';
import type { RoundMemo } from './types/roundMemo';
import { MOCK_REQUESTS } from './mock/requests';
import { MOCK_ROUND_MEMOS } from './mock/roundMemos';
import Header from './components/Header';
import RequestQueuePage from './features/request-queue/RequestQueuePage';
import RoundMemoPage from './features/round-memo/RoundMemoPage';

const MOCK_STAFF = '담당 간호사';

export default function App() {
  const [requests, setRequests] = useState<RequestItem[]>(MOCK_REQUESTS);
  const [selectedRequestId, setSelectedRequestId] = useState<string | null>(null);
  const [activeFilter, setActiveFilter] = useState<FilterType>('all');

  const [memos, setMemos] = useState<RoundMemo[]>(MOCK_ROUND_MEMOS);
  const [selectedMemoId, setSelectedMemoId] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<'queue' | 'memo'>('queue');

  const handleRespond = (id: string) => {
    setRequests(prev =>
      prev.map(r =>
        r.id === id
          ? {
              ...r,
              status: 'IN_PROGRESS',
              assignedStaff: MOCK_STAFF,
              responseStartedAt: new Date().toISOString(),
            }
          : r,
      ),
    );
    setSelectedRequestId(id);
  };

  const handleComplete = (id: string, notes: string) => {
    setRequests(prev =>
      prev.map(r =>
        r.id === id
          ? {
              ...r,
              status: 'RESOLVED',
              resolvedAt: new Date().toISOString(),
              notes: notes || r.notes,
            }
          : r,
      ),
    );
  };

  const handleMemoCheck = (id: string) => {
    setMemos(prev =>
      prev.map(m => (m.id === id ? { ...m, inquiryStatus: 'CHECKED' } : m)),
    );
  };

  const handleMemoSaveNote = (id: string, note: string) => {
    setMemos(prev =>
      prev.map(m => (m.id === id ? { ...m, memoText: note } : m)),
    );
  };

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-slate-50">
      <Header
        requests={requests}
        activeTab={activeTab}
        onTabChange={setActiveTab}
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
