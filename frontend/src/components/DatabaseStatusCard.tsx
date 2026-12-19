import type { DatabaseStatus, DatabaseStatusCode } from '../types/api';

const labels: Record<DatabaseStatusCode, string> = {
  connected: '연결됨',
  not_configured: '설정 필요',
  configuration_error: '설정 오류',
  not_initialized: '미초기화',
  unavailable: '연결 실패',
};

interface Props {
  number: string;
  title: string;
  description: string;
  result?: DatabaseStatus;
  loading: boolean;
  error: string;
}

export default function DatabaseStatusCard({
  number, title, description, result, loading, error,
}: Props) {
  const label = loading ? '확인 중' : error ? '확인 실패'
    : result ? labels[result.status] : '확인 전';
  const tone = loading ? 'checking' : error ? 'error'
    : result?.status === 'connected' ? 'connected'
    : result?.status === 'unavailable' || result?.status === 'configuration_error' ? 'error'
    : 'warning';
  const message = loading ? '연결 상태를 확인하고 있습니다.'
    : error || result?.message || '아직 확인하지 않았습니다.';

  return (
    <article className="card">
      <div className="card-heading">
        <span className="card-number">{number}</span>
        <span className={`status status-${tone}`}>{label}</span>
      </div>
      <h2>{title}</h2>
      <p>{description}</p>
      <p className="connection-message" role="status" aria-live="polite">{message}</p>
    </article>
  );
}
