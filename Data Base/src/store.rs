use redis::{aio::ConnectionManager, AsyncCommands, RedisError};
use serde_json::Value;

use crate::model::{ErrorSummaryItem, EventRecord, NewEvent};

#[derive(Clone)]
pub struct RedisStore {
    conn: ConnectionManager,
    prefix: String,
}

#[derive(Debug, Clone, Default)]
pub struct ListFilter {
    pub source_id: Option<String>,
    pub app: Option<String>,
    pub level: Option<String>,
    pub ts_from: Option<String>,
    pub ts_to: Option<String>,
    pub limit: i64,
    pub offset: i64,
}

#[derive(Debug, Clone, Default)]
pub struct SummaryFilter {
    pub source_id: Option<String>,
    pub app: Option<String>,
    pub ts_from: Option<String>,
    pub ts_to: Option<String>,
}

impl RedisStore {
    pub async fn connect(redis_url: &str, prefix: &str) -> Result<Self, RedisError> {
        let client = redis::Client::open(redis_url)?;
        let conn = ConnectionManager::new(client).await?;
        Ok(Self {
            conn,
            prefix: prefix.trim_matches(':').to_string(),
        })
    }

    fn k(&self, suffix: &str) -> String {
        format!("{}:{suffix}", self.prefix)
    }

    pub async fn ping(&self) -> Result<(), RedisError> {
        let mut conn = self.conn.clone();
        let _: String = redis::cmd("PING").query_async(&mut conn).await?;
        Ok(())
    }

    pub async fn add_events(&self, events: Vec<NewEvent>) -> Result<usize, RedisError> {
        let mut conn = self.conn.clone();
        let mut inserted = 0usize;

        for new_event in events {
            // The DB service owns ids: assign the next one here, the
            // caller (Server) never sends one.
            let id: i64 = conn.incr(self.k("next_id"), 1).await?;
            let event = new_event.into_record(id);

            let score = ts_score(&event.event_ts);
            let member = event_member(&event.event_ts, id);
            let event_key = self.k(&format!("event:{id}"));
            let payload = serde_json::to_string(&event).map_err(|e| {
                RedisError::from((redis::ErrorKind::TypeError, "serialize event", e.to_string()))
            })?;

            // Main record + time index.
            let _: () = redis::pipe()
                .cmd("SET").arg(&event_key).arg(&payload).ignore()
                .cmd("ZADD").arg(self.k("events")).arg(score).arg(&member).ignore()
                .cmd("SADD").arg(self.k("index:all")).arg(id).ignore()
                .query_async(&mut conn)
                .await?;

            // Secondary indexes (best-effort; not required for correctness).
            let _: () = conn.sadd(self.k(&format!("index:source:{}", event.source_id)), id).await.unwrap_or(());
            let _: () = conn.sadd(self.k(&format!("index:app:{}", event.app)), id).await.unwrap_or(());
            let _: () = conn.sadd(self.k(&format!("index:level:{}", event.level)), id).await.unwrap_or(());

            if event.level == "ERROR" {
                let code = event.code.clone().unwrap_or_else(|| "UNKNOWN".to_string());
                let group = format!("{}\x1f{}", event.app, code);
                let group_key = self.k(&format!("error:{}", encode_key_part(&group)));

                let _: () = conn.sadd(self.k("errors"), &group).await.unwrap_or(());

                let existing_ts: Option<String> = conn.hget(&group_key, "last_seen").await.ok().flatten();
                let existing_id: i64 = conn.hget(&group_key, "last_id").await.unwrap_or(0);
                let should_update_sample = match existing_ts {
                    None => true,
                    Some(ts) => event.event_ts > ts || (event.event_ts == ts && id >= existing_id),
                };

                let _: () = redis::pipe()
                    .cmd("HINCRBY").arg(&group_key).arg("count").arg(1_i64).ignore()
                    .cmd("HSET").arg(&group_key).arg("app").arg(&event.app).ignore()
                    .cmd("HSET").arg(&group_key).arg("code").arg(&code).ignore()
                    .query_async(&mut conn)
                    .await?;

                if should_update_sample {
                    let _: () = redis::pipe()
                        .cmd("HSET").arg(&group_key).arg("last_seen").arg(&event.event_ts).ignore()
                        .cmd("HSET").arg(&group_key).arg("last_id").arg(id).ignore()
                        .cmd("HSET").arg(&group_key).arg("sample_message").arg(&event.message).ignore()
                        .query_async(&mut conn)
                        .await?;
                }
            }

            inserted += 1;
        }

        Ok(inserted)
    }

    pub async fn list_events(
        &self,
        filter: ListFilter,
    ) -> Result<(Vec<EventRecord>, bool), RedisError> {
        let mut conn = self.conn.clone();

        // Read newest-first. Scan enough members to satisfy offset+limit+1 after filtering.
        // For this project scale, scanning the full set is acceptable and keeps correctness simple.
        let members: Vec<String> = conn.zrevrange(self.k("events"), 0, -1).await?;

        let mut matched: Vec<EventRecord> = Vec::new();
        let mut seen: i64 = 0;
        let mut has_more = false;
        let target_end = filter.offset + filter.limit;

        for member in members {
            let Some(id) = parse_member_id(&member) else { continue; };
            let Some(event) = self.get_event_by_id(&mut conn, id).await? else { continue; };
            if !matches_filter(&event, &filter) {
                continue;
            }

            if seen >= filter.offset && seen < target_end {
                matched.push(event);
            }
            seen += 1;
            if seen > target_end {
                has_more = true;
                break;
            }
        }

        Ok((matched, has_more))
    }

    async fn get_event_by_id(
        &self,
        conn: &mut ConnectionManager,
        id: i64,
    ) -> Result<Option<EventRecord>, RedisError> {
        let key = self.k(&format!("event:{id}"));
        let raw: Option<String> = conn.get(&key).await?;
        let Some(raw) = raw else { return Ok(None); };
        let event: EventRecord = serde_json::from_str(&raw).map_err(|e| {
            RedisError::from((redis::ErrorKind::TypeError, "deserialize event", e.to_string()))
        })?;
        Ok(Some(event))
    }

    pub async fn error_summary(
        &self,
        filter: SummaryFilter,
    ) -> Result<Vec<ErrorSummaryItem>, RedisError> {
        let mut conn = self.conn.clone();
        let has_event_filters =
            filter.source_id.is_some() || filter.ts_from.is_some() || filter.ts_to.is_some();

        if !has_event_filters {
            let groups: Vec<String> = conn.smembers(self.k("errors")).await?;
            let mut items: Vec<ErrorSummaryItem> = Vec::new();
            for group in groups {
                let group_key = self.k(&format!("error:{}", encode_key_part(&group)));
                let app: Option<String> = conn.hget(&group_key, "app").await.ok().flatten();
                let code: Option<String> = conn.hget(&group_key, "code").await.ok().flatten();
                let count: i64 = conn.hget(&group_key, "count").await.unwrap_or(0);
                let last_seen: Option<String> = conn.hget(&group_key, "last_seen").await.ok().flatten();
                let sample_message: Option<String> =
                    conn.hget(&group_key, "sample_message").await.ok().flatten();

                let (Some(app), Some(code), Some(last_seen)) = (app, code, last_seen) else { continue; };
                if let Some(ref app_filter) = filter.app {
                    if &app != app_filter {
                        continue;
                    }
                }
                if count <= 0 {
                    continue;
                }
                items.push(ErrorSummaryItem {
                    app,
                    code,
                    count,
                    last_seen,
                    sample_message: sample_message.unwrap_or_default(),
                });
            }
            sort_summary(&mut items);
            return Ok(items);
        }

        // Filtered summary: scan events and aggregate for correctness.
        let members: Vec<String> = conn.zrevrange(self.k("events"), 0, -1).await?;
        let mut events: Vec<EventRecord> = Vec::new();
        for member in members {
            let Some(id) = parse_member_id(&member) else { continue; };
            if let Some(event) = self.get_event_by_id(&mut conn, id).await? {
                events.push(event);
            }
        }
        Ok(aggregate_error_summary(&events, &filter))
    }

    pub async fn stats(&self) -> Result<Value, RedisError> {
        let mut conn = self.conn.clone();
        let total: i64 = conn.zcard(self.k("events")).await.unwrap_or(0);
        let next_id: i64 = conn.get(self.k("next_id")).await.unwrap_or(0);
        let error_groups: i64 = conn.scard(self.k("errors")).await.unwrap_or(0);
        Ok(serde_json::json!({
            "events_total": total,
            "last_id": next_id,
            "error_groups": error_groups,
            "prefix": self.prefix,
        }))
    }
}

/// Aggregate ERROR events into (app, code) groups honoring the summary
/// filters. Pure (no Redis) so the grouping rules are unit-testable.
///
/// `sample_message`/`last_seen` come from the latest event of the group:
/// the maximum by (event_ts, id), independent of the order events are
/// passed in. Comparing ids on equal timestamps matters — a plain
/// `event_ts >= last_seen` update during a newest-first scan would let
/// an older event with the same timestamp overwrite the sample.
fn aggregate_error_summary(
    events: &[EventRecord],
    filter: &SummaryFilter,
) -> Vec<ErrorSummaryItem> {
    use std::collections::BTreeMap;
    // (app, code) -> (item, id of the event currently providing the sample)
    let mut map: BTreeMap<(String, String), (ErrorSummaryItem, i64)> = BTreeMap::new();

    for event in events {
        if event.level != "ERROR" {
            continue;
        }
        if let Some(ref source_id) = filter.source_id {
            if &event.source_id != source_id {
                continue;
            }
        }
        if let Some(ref app) = filter.app {
            if &event.app != app {
                continue;
            }
        }
        if let Some(ref from) = filter.ts_from {
            if event.event_ts < *from {
                continue;
            }
        }
        if let Some(ref to) = filter.ts_to {
            if event.event_ts >= *to {
                continue;
            }
        }

        let code = event.code.clone().unwrap_or_else(|| "UNKNOWN".to_string());
        let entry = map
            .entry((event.app.clone(), code))
            .or_insert_with(|| {
                (
                    ErrorSummaryItem {
                        app: event.app.clone(),
                        code: event.code.clone().unwrap_or_else(|| "UNKNOWN".to_string()),
                        count: 0,
                        last_seen: event.event_ts.clone(),
                        sample_message: event.message.clone(),
                    },
                    event.id,
                )
            });
        entry.0.count += 1;
        if (event.event_ts.as_str(), event.id) > (entry.0.last_seen.as_str(), entry.1) {
            entry.0.last_seen = event.event_ts.clone();
            entry.0.sample_message = event.message.clone();
            entry.1 = event.id;
        }
    }

    let mut items: Vec<ErrorSummaryItem> = map.into_values().map(|(item, _id)| item).collect();
    sort_summary(&mut items);
    items
}

fn sort_summary(items: &mut [ErrorSummaryItem]) {
    items.sort_by(|a, b| {
        b.count
            .cmp(&a.count)
            .then_with(|| b.last_seen.cmp(&a.last_seen))
            .then_with(|| a.app.cmp(&b.app))
            .then_with(|| a.code.cmp(&b.code))
    });
}

fn matches_filter(event: &EventRecord, filter: &ListFilter) -> bool {
    if let Some(ref v) = filter.source_id {
        if &event.source_id != v {
            return false;
        }
    }
    if let Some(ref v) = filter.app {
        if &event.app != v {
            return false;
        }
    }
    if let Some(ref v) = filter.level {
        if &event.level != v {
            return false;
        }
    }
    if let Some(ref v) = filter.ts_from {
        if event.event_ts < *v {
            return false;
        }
    }
    if let Some(ref v) = filter.ts_to {
        if event.event_ts >= *v {
            return false;
        }
    }
    true
}

fn ts_score(ts: &str) -> f64 {
    parse_rfc3339_millis(ts).unwrap_or(0) as f64
}

fn parse_rfc3339_millis(s: &str) -> Option<i64> {
    // Minimal parser for formats like 2026-11-06T12:00:00Z or +00:00
    if s.len() < 19 {
        return None;
    }
    let year: i64 = s.get(0..4)?.parse().ok()?;
    let month: i64 = s.get(5..7)?.parse().ok()?;
    let day: i64 = s.get(8..10)?.parse().ok()?;
    let hour: i64 = s.get(11..13)?.parse().ok()?;
    let min: i64 = s.get(14..16)?.parse().ok()?;
    let sec: i64 = s.get(17..19)?.parse().ok()?;

    let mut offset_seconds: i64 = 0;
    let rest = &s[19..];
    if !rest.is_empty() && rest != "Z" {
        let mut r = rest;
        if r.starts_with('.') {
            let mut i = 1;
            let bytes = r.as_bytes();
            while i < bytes.len() && bytes[i].is_ascii_digit() {
                i += 1;
            }
            r = &r[i..];
        }
        if r == "Z" || r.is_empty() {
            offset_seconds = 0;
        } else if r.len() >= 6 {
            let sign = if r.starts_with('-') { -1i64 } else { 1i64 };
            let oh: i64 = r.get(1..3)?.parse().ok()?;
            let om: i64 = r.get(4..6)?.parse().ok()?;
            offset_seconds = sign * (oh * 3600 + om * 60);
        }
    }

    let days = days_from_civil(year, month, day)?;
    let utc_seconds = days * 86400 + hour * 3600 + min * 60 + sec - offset_seconds;
    Some(utc_seconds * 1000)
}

// Howard Hinnant days_from_civil algorithm (public domain).
fn days_from_civil(y: i64, m: i64, d: i64) -> Option<i64> {
    if !(1..=12).contains(&m) || !(1..=31).contains(&d) {
        return None;
    }
    let y = y - if m <= 2 { 1 } else { 0 };
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = y - era * 400;
    let mp = m + if m > 2 { -3 } else { 9 };
    let doy = (153 * mp + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    Some(era * 146097 + doe - 719468)
}

fn event_member(event_ts: &str, id: i64) -> String {
    format!("{event_ts}|{id:020}")
}

fn parse_member_id(member: &str) -> Option<i64> {
    let (_, id_str) = member.rsplit_once('|')?;
    id_str.parse().ok()
}

fn encode_key_part(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '%' => out.push_str("%25"),
            '\x1f' => out.push_str("%1F"),
            '\n' => out.push_str("%0A"),
            '\r' => out.push_str("%0D"),
            ' ' => out.push_str("%20"),
            _ => out.push(ch),
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn member_round_trips_id() {
        let member = event_member("2026-11-06T12:00:00Z", 7);
        assert_eq!(parse_member_id(&member), Some(7));
        assert_eq!(parse_member_id("no-separator"), None);
    }

    #[test]
    fn ts_score_orders_by_time_and_offset() {
        // Same instant in different offsets must score equally; later
        // instant must score higher (ZADD ordering relies on this).
        assert_eq!(
            ts_score("2026-11-06T12:00:00Z"),
            ts_score("2026-11-06T14:00:00+02:00")
        );
        assert!(ts_score("2026-11-06T12:00:01Z") > ts_score("2026-11-06T12:00:00Z"));
        assert_eq!(ts_score("not-a-date"), 0.0);
    }

    fn ev(id: i64, ts: &str, message: &str) -> EventRecord {
        EventRecord {
            id,
            source_id: "vm-01".to_string(),
            app: "demo-worker".to_string(),
            level: "ERROR".to_string(),
            code: Some("TASK_FAILED".to_string()),
            message: message.to_string(),
            event_ts: ts.to_string(),
            received_ts: "2026-11-06T12:00:03Z".to_string(),
        }
    }

    #[test]
    fn summary_sample_message_comes_from_latest_event_on_ts_tie() {
        // Same timestamp: the event with the higher id is the latest one,
        // regardless of the order events are aggregated in.
        let older = ev(1, "2026-11-06T12:00:00Z", "Task 42 failed");
        let newer = ev(2, "2026-11-06T12:00:00Z", "Task 43 failed");
        for events in [vec![older.clone(), newer.clone()], vec![newer, older]] {
            let summary = aggregate_error_summary(&events, &SummaryFilter::default());
            assert_eq!(summary.len(), 1);
            assert_eq!(summary[0].count, 2);
            assert_eq!(summary[0].sample_message, "Task 43 failed");
            assert_eq!(summary[0].last_seen, "2026-11-06T12:00:00Z");
        }
    }

    #[test]
    fn summary_latest_wins_by_timestamp_then_filters() {
        let mut a = ev(1, "2026-11-06T12:00:00Z", "old");
        let b = ev(2, "2026-11-06T12:05:00Z", "new");
        let mut info = ev(3, "2026-11-06T12:10:00Z", "not an error");
        info.level = "INFO".to_string();
        info.code = None;
        a.source_id = "vm-02".to_string();

        let events = vec![a.clone(), b, info];
        let all = aggregate_error_summary(&events, &SummaryFilter::default());
        assert_eq!(all.len(), 1);
        assert_eq!(all[0].sample_message, "new");
        assert_eq!(all[0].count, 2);

        let only_vm02 = aggregate_error_summary(
            &events,
            &SummaryFilter {
                source_id: Some("vm-02".to_string()),
                ..Default::default()
            },
        );
        assert_eq!(only_vm02.len(), 1);
        assert_eq!(only_vm02[0].count, 1);
        assert_eq!(only_vm02[0].sample_message, "old");

        // from inclusive / to exclusive by event_ts string (Server normalizes to UTC Z).
        let window = aggregate_error_summary(
            &events,
            &SummaryFilter {
                ts_from: Some("2026-11-06T12:05:00Z".to_string()),
                ts_to: Some("2026-11-06T12:06:00Z".to_string()),
                ..Default::default()
            },
        );
        assert_eq!(window.len(), 1);
        assert_eq!(window[0].sample_message, "new");
    }

    #[test]
    fn summary_groups_by_app_and_code_with_unknown_fallback() {
        let mut no_code = ev(1, "2026-11-06T12:00:00Z", "boom");
        no_code.code = None;
        let mut other_app = ev(2, "2026-11-06T12:01:00Z", "boom2");
        other_app.app = "api-gateway".to_string();
        let summary = aggregate_error_summary(&[no_code, other_app], &SummaryFilter::default());
        assert_eq!(summary.len(), 2);
        let unknown = summary.iter().find(|i| i.code == "UNKNOWN").unwrap();
        assert_eq!(unknown.app, "demo-worker");
        assert_eq!(unknown.count, 1);
    }

    #[test]
    fn encode_key_part_escapes_separators() {
        assert_eq!(encode_key_part("a b%c"), "a%20b%25c");
        assert_eq!(encode_key_part("plain"), "plain");
    }
}
