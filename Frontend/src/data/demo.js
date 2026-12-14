const now = Date.now();
const ago = (minutes) => new Date(now - minutes * 60_000).toISOString();

export const demoEvents = [
  { id: 'evt-1048', source_id: 'agent-prod-01', app: 'payment-service', level: 'ERROR', code: 'PAYMENT_TIMEOUT', message: 'Payment provider did not respond within timeout', event_ts: ago(3), received_ts: ago(2) },
  { id: 'evt-1047', source_id: 'agent-prod-02', app: 'auth-service', level: 'WARN', code: 'TOKEN_EXPIRED', message: 'Access token expired during request validation', event_ts: ago(8), received_ts: ago(7) },
  { id: 'evt-1046', source_id: 'agent-prod-01', app: 'payment-service', level: 'ERROR', code: 'PAYMENT_TIMEOUT', message: 'Payment provider did not respond within timeout', event_ts: ago(12), received_ts: ago(11) },
  { id: 'evt-1045', source_id: 'agent-prod-03', app: 'worker', level: 'INFO', code: 'JOB_COMPLETED', message: 'Scheduled report generated successfully', event_ts: ago(18), received_ts: ago(18) },
  { id: 'evt-1044', source_id: 'agent-prod-02', app: 'auth-service', level: 'ERROR', code: 'DB_CONNECTION', message: 'Could not acquire database connection', event_ts: ago(27), received_ts: ago(26) },
  { id: 'evt-1043', source_id: 'agent-prod-01', app: 'gateway', level: 'INFO', code: 'REQUEST_OK', message: 'Request processed successfully', event_ts: ago(35), received_ts: ago(35) },
  { id: 'evt-1042', source_id: 'agent-prod-03', app: 'worker', level: 'WARN', code: 'RETRY_LIMIT', message: 'Task required multiple retry attempts', event_ts: ago(48), received_ts: ago(47) },
  { id: 'evt-1041', source_id: 'agent-prod-01', app: 'payment-service', level: 'ERROR', code: 'PAYMENT_TIMEOUT', message: 'Payment provider did not respond within timeout', event_ts: ago(61), received_ts: ago(60) },
  { id: 'evt-1040', source_id: 'agent-prod-02', app: 'auth-service', level: 'INFO', code: 'LOGIN_OK', message: 'User session created', event_ts: ago(76), received_ts: ago(76) },
  { id: 'evt-1039', source_id: 'agent-prod-03', app: 'worker', level: 'ERROR', code: 'FILE_NOT_FOUND', message: 'Input file was not found in configured directory', event_ts: ago(95), received_ts: ago(94) },
  { id: 'evt-1038', source_id: 'agent-prod-01', app: 'gateway', level: 'INFO', code: 'REQUEST_OK', message: 'Request processed successfully', event_ts: ago(118), received_ts: ago(118) },
  { id: 'evt-1037', source_id: 'agent-prod-02', app: 'auth-service', level: 'WARN', code: 'TOKEN_EXPIRED', message: 'Access token expired during request validation', event_ts: ago(145), received_ts: ago(144) }
];

export const demoErrors = [
  { app: 'payment-service', code: 'PAYMENT_TIMEOUT', count: 18, last_seen: ago(3), sample_message: 'Payment provider did not respond within timeout' },
  { app: 'auth-service', code: 'DB_CONNECTION', count: 7, last_seen: ago(27), sample_message: 'Could not acquire database connection' },
  { app: 'worker', code: 'FILE_NOT_FOUND', count: 4, last_seen: ago(95), sample_message: 'Input file was not found in configured directory' }
];
