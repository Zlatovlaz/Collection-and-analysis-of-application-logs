mod model;
mod store;

use std::{env, net::SocketAddr, sync::Arc};

use axum::{
    extract::{Query, State},
    http::StatusCode,
    routing::{get, post},
    Json, Router,
};
use tokio::net::TcpListener;
use tower_http::cors::{Any, CorsLayer};
use tracing::{error, info};

use crate::model::{EventRecord, ListParams, PostEventsRequest, PostEventsResponse, SummaryParams};
use crate::store::RedisStore;

#[derive(Clone)]
struct AppState {
    store: Arc<RedisStore>,
}

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "log_db=info,tower_http=info".into()),
        )
        .init();

    let redis_url = env::var("REDIS_URL").unwrap_or_else(|_| "redis://127.0.0.1:6379/".to_string());
    let bind_addr = env::var("DB_BIND").unwrap_or_else(|_| "0.0.0.0:8081".to_string());
    let key_prefix = env::var("DB_KEY_PREFIX").unwrap_or_else(|_| "logdb".to_string());

    let store = match RedisStore::connect(&redis_url, &key_prefix).await {
        Ok(s) => Arc::new(s),
        Err(e) => {
            error!("failed to connect to redis at {redis_url}: {e}");
            std::process::exit(1);
        }
    };

    let state = AppState { store };

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    let app = Router::new()
        .route("/health", get(health))
        .route("/internal/events", post(post_events).get(get_events))
        .route("/internal/errors/summary", get(get_error_summary))
        .route("/internal/stats", get(get_stats))
        .with_state(state)
        .layer(cors);

    let addr: SocketAddr = bind_addr.parse().unwrap_or_else(|_| {
        error!("invalid DB_BIND address: {bind_addr}");
        std::process::exit(1);
    });

    info!("log-db listening on {addr}, redis={redis_url}, prefix={key_prefix}");
    let listener = TcpListener::bind(addr).await.expect("bind failed");
    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await
        .expect("server error");
}

async fn shutdown_signal() {
    let ctrl_c = async {
        let _ = tokio::signal::ctrl_c().await;
    };

    // Docker/Kubernetes stop the container with SIGTERM, not Ctrl-C;
    // handle both so in-flight requests drain instead of a hard kill.
    #[cfg(unix)]
    let terminate = async {
        match tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
            Ok(mut signal) => {
                signal.recv().await;
            }
            Err(e) => error!("failed to install SIGTERM handler: {e}"),
        }
    };
    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>;

    tokio::select! {
        _ = ctrl_c => {}
        _ = terminate => {}
    }
    info!("shutdown signal received");
}

async fn health(State(state): State<AppState>) -> (StatusCode, Json<serde_json::Value>) {
    match state.store.ping().await {
        Ok(()) => (StatusCode::OK, Json(serde_json::json!({"status": "ok", "redis": "ok"}))),
        Err(e) => (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(serde_json::json!({"status": "degraded", "redis": "error", "detail": e.to_string()})),
        ),
    }
}

async fn post_events(
    State(state): State<AppState>,
    Json(payload): Json<PostEventsRequest>,
) -> Result<Json<PostEventsResponse>, (StatusCode, Json<serde_json::Value>)> {
    if payload.events.is_empty() {
        return Err(bad_request("'events' must not be empty"));
    }

    let inserted = state
        .store
        .add_events(payload.events)
        .await
        .map_err(internal_error)?;

    Ok(Json(PostEventsResponse { inserted }))
}

async fn get_events(
    State(state): State<AppState>,
    Query(params): Query<ListParams>,
) -> Result<Json<serde_json::Value>, (StatusCode, Json<serde_json::Value>)> {
    let limit = params.limit.unwrap_or(50).clamp(1, 200);
    let offset = params.offset.unwrap_or(0).max(0);

    let (items, has_more) = state
        .store
        .list_events(store::ListFilter {
            source_id: params.source_id,
            app: params.app,
            level: params.level,
            ts_from: params.from,
            ts_to: params.to,
            limit,
            offset,
        })
        .await
        .map_err(internal_error)?;

    // Return items without internal score leakage; EventRecord is already the API shape.
    let items: Vec<EventRecord> = items;
    Ok(Json(serde_json::json!({
        "items": items,
        "limit": limit,
        "offset": offset,
        "has_more": has_more
    })))
}

async fn get_error_summary(
    State(state): State<AppState>,
    Query(params): Query<SummaryParams>,
) -> Result<Json<serde_json::Value>, (StatusCode, Json<serde_json::Value>)> {
    let items = state
        .store
        .error_summary(store::SummaryFilter {
            source_id: params.source_id,
            app: params.app,
            ts_from: params.from,
            ts_to: params.to,
        })
        .await
        .map_err(internal_error)?;

    Ok(Json(serde_json::json!({ "items": items })))
}

async fn get_stats(
    State(state): State<AppState>,
) -> Result<Json<serde_json::Value>, (StatusCode, Json<serde_json::Value>)> {
    let stats = state.store.stats().await.map_err(internal_error)?;
    Ok(Json(stats))
}

fn bad_request(msg: &str) -> (StatusCode, Json<serde_json::Value>) {
    (
        StatusCode::BAD_REQUEST,
        Json(serde_json::json!({"detail": msg})),
    )
}

fn internal_error(err: redis::RedisError) -> (StatusCode, Json<serde_json::Value>) {
    error!("storage error: {err}");
    (
        StatusCode::INTERNAL_SERVER_ERROR,
        Json(serde_json::json!({"detail": "storage error"})),
    )
}
