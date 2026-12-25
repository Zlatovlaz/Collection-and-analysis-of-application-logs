use serde::{Deserialize, Serialize};

/// Stored/output event. `id` is always assigned by this service (INCR in
/// `store::RedisStore::add_events`), never by the caller, so it stays a
/// required field here: every persisted record deserializes from Redis
/// with a real, unique id.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EventRecord {
    pub id: i64,
    pub source_id: String,
    pub app: String,
    pub level: String,
    pub code: Option<String>,
    pub message: String,
    pub event_ts: String,
    pub received_ts: String,
}

/// Incoming event as sent by the Server (`Server/storage.py` +
/// `Server/validation.py`). The Server assigns no `id` — the DB service
/// owns ids — so the input shape deliberately has no `id` field. Unknown
/// extra fields are ignored by serde by default.
#[derive(Debug, Clone, Deserialize)]
pub struct NewEvent {
    pub source_id: String,
    pub app: String,
    pub level: String,
    #[serde(default)]
    pub code: Option<String>,
    pub message: String,
    pub event_ts: String,
    #[serde(default)]
    pub received_ts: String,
}

impl NewEvent {
    /// Turn an incoming event into a stored record with the id assigned
    /// by the DB service.
    pub fn into_record(self, id: i64) -> EventRecord {
        EventRecord {
            id,
            source_id: self.source_id,
            app: self.app,
            level: self.level,
            code: self.code,
            message: self.message,
            event_ts: self.event_ts,
            received_ts: self.received_ts,
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct PostEventsRequest {
    pub events: Vec<NewEvent>,
}

#[derive(Debug, Clone, Serialize)]
pub struct PostEventsResponse {
    pub inserted: usize,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ListParams {
    pub source_id: Option<String>,
    pub app: Option<String>,
    pub level: Option<String>,
    pub from: Option<String>,
    pub to: Option<String>,
    pub limit: Option<i64>,
    pub offset: Option<i64>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct SummaryParams {
    pub source_id: Option<String>,
    pub app: Option<String>,
    pub from: Option<String>,
    pub to: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ErrorSummaryItem {
    pub app: String,
    pub code: String,
    pub count: i64,
    pub last_seen: String,
    pub sample_message: String,
}

#[cfg(test)]
mod tests {
    use super::*;

    // Exact shape `Server/main.py` + `Server/validation.py` send to
    // POST /internal/events: no `id`, `code` may be null.
    const SERVER_PAYLOAD: &str = r#"{"events":[{
        "source_id":"vm-01","app":"demo-worker","level":"ERROR",
        "code":"TASK_FAILED","message":"Task 42 failed",
        "event_ts":"2026-11-06T12:00:00Z","received_ts":"2026-11-06T12:00:03Z"
    },{
        "source_id":"vm-01","app":"demo-worker","level":"INFO",
        "code":null,"message":"started",
        "event_ts":"2026-11-06T12:01:00Z","received_ts":"2026-11-06T12:01:03Z"
    }]}"#;

    #[test]
    fn server_payload_without_id_deserializes() {
        let req: PostEventsRequest = serde_json::from_str(SERVER_PAYLOAD).expect("deserialize");
        assert_eq!(req.events.len(), 2);
        assert_eq!(req.events[0].code.as_deref(), Some("TASK_FAILED"));
        assert_eq!(req.events[1].code, None);
    }

    #[test]
    fn missing_code_and_received_ts_default() {
        let json = r#"{"events":[{"source_id":"vm-01","app":"a","level":"INFO",
            "message":"m","event_ts":"2026-11-06T12:00:00Z"}]}"#;
        let req: PostEventsRequest = serde_json::from_str(json).expect("deserialize");
        assert_eq!(req.events[0].code, None);
        assert_eq!(req.events[0].received_ts, "");
    }

    #[test]
    fn into_record_assigns_db_id() {
        let req: PostEventsRequest = serde_json::from_str(SERVER_PAYLOAD).expect("deserialize");
        let record = req.events.into_iter().next().unwrap().into_record(42);
        assert_eq!(record.id, 42);
        assert_eq!(record.event_ts, "2026-11-06T12:00:00Z");
        // Stored record must round-trip through serde with its id intact.
        let raw = serde_json::to_string(&record).unwrap();
        let back: EventRecord = serde_json::from_str(&raw).unwrap();
        assert_eq!(back.id, 42);
    }

    #[test]
    fn post_events_request_rejects_event_without_required_fields() {
        // Missing `message` must still be a hard error, not silently defaulted.
        let json = r#"{"events":[{"source_id":"vm-01","app":"a","level":"INFO",
            "event_ts":"2026-11-06T12:00:00Z"}]}"#;
        assert!(serde_json::from_str::<PostEventsRequest>(json).is_err());
    }
}
