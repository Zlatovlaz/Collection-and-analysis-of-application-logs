
use serde::{Deserialize, Serialize};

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

#[derive(Debug, Clone, Deserialize)]
pub struct NewEvent {
    pub source_id: String,
    pub app: String,
    pub level: String,
    pub code: Option<String>,
    pub message: String,
    pub event_ts: String,
    pub received_ts: String,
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

