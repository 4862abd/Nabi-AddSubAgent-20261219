import { useEffect, useState } from 'react';

import { ChatPanel } from './components/ChatPanel';
import DatabaseStatusCard from './components/DatabaseStatusCard';
import { getDatabaseStatus, getHealth } from './services/api';
import type { DatabaseCheckResponse } from './types/api';

type ConnectionState = 'idle' | 'checking' | 'connected' | 'error';

export default function App() {
  const [connection, setConnection] = useState<ConnectionState>('idle');
  const [message, setMessage] = useState('서버 상태 확인 버튼을 눌러 연결을 확인하세요.');
  const [databases, setDatabases] = useState<DatabaseCheckResponse>();
  const [checkingDatabases, setCheckingDatabases] = useState(true);
  const [databaseError, setDatabaseError] = useState('');

  useEffect(() => {
    let active = true;
    getDatabaseStatus().then((result) => {
      if (active) { setDatabases(result); setDatabaseError(''); }
    }).catch((error: unknown) => {
      if (active) {
        setDatabaseError(error instanceof Error ? error.message : 'DB 상태 API 연결에 실패했습니다.');
      }
    }).finally(() => { if (active) setCheckingDatabases(false); });
    return () => { active = false; };
  }, []);

  async function refreshDatabases() {
    setCheckingDatabases(true);
    setDatabaseError('');
    try {
      setDatabases(await getDatabaseStatus());
    } catch (error) {
      setDatabaseError(error instanceof Error ? error.message : 'DB 상태 API 연결에 실패했습니다.');
    } finally {
      setCheckingDatabases(false);
    }
  }

  async function checkServer() {
    setConnection('checking');
    setMessage('백엔드 응답을 기다리고 있습니다.');

    try {
      const health = await getHealth();
      setConnection('connected');
      setMessage(`${health.service} 서버가 정상 응답했습니다.`);
    } catch (error) {
      setConnection('error');
      setMessage(error instanceof Error
        ? error.message
        : '백엔드 연결에 실패했습니다. 서버 터미널을 확인하세요.');
    }
  }

  const labels: Record<ConnectionState, string> = {
    idle: '확인 전', checking: '확인 중', connected: '연결됨', error: '연결 실패',
  };

  return (
    <main className="workspace">
      <header className="topbar">
        <a className="brand" href="/" aria-label="나비 홈">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span>나비<span className="brand-caption">업무를 잇는 도우미</span></span>
        </a>
        <a className="stage-tag" href="#connections">연결 상태</a>
      </header>
      <ChatPanel />
      <details id="connections" className="connections">
        <summary>{['PostgreSQL', 'ChromaDB'].map((name, index) => {
          const result = index === 0 ? databases?.postgresql : databases?.chromadb;
          return <span key={name}>{name} · {checkingDatabases ? '확인 중' : result?.status === 'connected' ? '연결됨' : '확인 필요'}</span>;
        })}</summary>
      <div className="environment-toolbar">
        <p>데이터베이스 상태는 화면을 열 때 자동으로 확인합니다.</p>
        <button className="refresh-button" type="button" onClick={refreshDatabases} disabled={checkingDatabases}>
          {checkingDatabases ? 'DB 확인 중…' : 'DB 상태 새로고침'}
        </button>
      </div>
      <section className="environment-grid" aria-label="개발 환경 상태">
        <article className="card server-card">
          <div className="card-heading">
            <span className="card-number">01</span>
            <span className={`status status-${connection}`}>{labels[connection]}</span>
          </div>
          <h2>웹 서버</h2>
          <p>React 화면에서 FastAPI 서버의 응답을 확인합니다.</p>
          <p className="connection-message" role="status" aria-live="polite">{message}</p>
          <button type="button" onClick={checkServer} disabled={connection === 'checking'}>
            {connection === 'checking' ? '확인 중…' : '서버 상태 확인'}
          </button>
          <small>서버 응답 확인은 AI·Gmail 연결 확인과 별개입니다.</small>
        </article>
        <DatabaseStatusCard number="02" title="PostgreSQL" description="설정한 서버의 연결과 기본 응답을 확인합니다."
          result={databases?.postgresql} loading={checkingDatabases} error={databaseError} />
        <DatabaseStatusCard number="03" title="ChromaDB" description="설정한 로컬 저장소에 접근할 수 있는지 확인합니다."
          result={databases?.chromadb} loading={checkingDatabases} error={databaseError} />
      </section>
      </details>
    </main>
  );
}
