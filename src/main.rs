mod headless;
mod mcp;
use axum::{
    extract::{DefaultBodyLimit, Path, State},
    http::StatusCode,
    response::{
        sse::{Event, KeepAlive, Sse},
        IntoResponse,
    },
    routing::{get, post},
    Json, Router,
};
use fluxlab::{model::*, optimizer::*, solver::*};
use serde::Serialize;
use serde_json::{json, Value};
use std::{
    collections::HashMap,
    convert::Infallible,
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};
use tokio::sync::{watch, Semaphore};
use tower_http::services::ServeDir;
#[derive(Clone)]
struct Job {
    tx: watch::Sender<Arc<Value>>,
    cancel: Arc<AtomicBool>,
    created: Instant,
}
#[derive(Clone)]
struct App {
    jobs: Arc<Mutex<HashMap<u64, Job>>>,
    next: Arc<AtomicU64>,
    cpu: Arc<Semaphore>,
}
type ApiError = (StatusCode, Json<Value>);
fn problem(code: StatusCode, e: impl ToString) -> ApiError {
    (code, Json(json!({"error":e.to_string()})))
}
fn invalid(e: impl ToString) -> ApiError {
    problem(StatusCode::UNPROCESSABLE_ENTITY, e)
}
async fn calculate<T: Send + 'static + Serialize>(
    app: App,
    f: impl FnOnce() -> Result<T, String> + Send + 'static,
) -> Result<Json<T>, ApiError> {
    let slot = app
        .cpu
        .try_acquire_owned()
        .map_err(|_| problem(StatusCode::TOO_MANY_REQUESTS, "Solver busy, retry shortly"))?;
    let output = tokio::task::spawn_blocking(move || {
        let _slot = slot;
        f()
    })
    .await
    .map_err(invalid)?
    .map_err(invalid)?;
    Ok(Json(output))
}
async fn eval(State(a): State<App>, Json(c): Json<Config>) -> impl IntoResponse {
    calculate(a, move || verified_evaluation(&c)).await
}
async fn freeform(Json(c): Json<Config>) -> Result<Json<Config>, ApiError> {
    to_freeform(&c).map(Json).map_err(invalid)
}
async fn map(State(a): State<App>, Json(c): Json<Config>) -> impl IntoResponse {
    calculate(a, move || field_map(&c, 57)).await
}
async fn start(State(a): State<App>, Json(s): Json<Search>) -> Result<Json<Value>, ApiError> {
    if s.budget > 10000 {
        return Err(invalid("Web job budget exceeds 10000"));
    }
    let engine = Engine::new(s.clone()).map_err(invalid)?;
    let permit = a
        .cpu
        .clone()
        .try_acquire_owned()
        .map_err(|_| problem(StatusCode::TOO_MANY_REQUESTS, "Solver busy, retry shortly"))?;
    let id = a.next.fetch_add(1, Ordering::SeqCst);
    let cancel = Arc::new(AtomicBool::new(false));
    let flag = cancel.clone();
    let (tx, _) = watch::channel(Arc::new(
        json!({"type":"progress","data":engine.progress()}),
    ));
    {
        let mut jobs = a.jobs.lock().unwrap();
        jobs.retain(|_, j| {
            j.created.elapsed() < Duration::from_secs(3600) || j.tx.borrow()["type"] == "progress"
        });
        if jobs.len() >= 32 {
            if let Some(key) = jobs
                .iter()
                .filter(|(_, j)| j.tx.borrow()["type"] != "progress")
                .min_by_key(|(_, j)| j.created)
                .map(|(k, _)| *k)
            {
                jobs.remove(&key);
            }
        }
        jobs.insert(
            id,
            Job {
                tx: tx.clone(),
                cancel,
                created: Instant::now(),
            },
        );
    }
    tokio::task::spawn_blocking(move || {
        let _permit = permit;
        let result = run_search(
            &s,
            |p| {
                tx.send_replace(Arc::new(json!({"type":"progress","data":p})));
            },
            || flag.load(Ordering::Relaxed),
        );
        tx.send_replace(Arc::new(match result {
            Ok(r) => json!({"type":"done","data":r}),
            Err(e) => json!({"type":"error","error":e}),
        }));
    });
    Ok(Json(json!({"id":id})))
}
async fn events(State(a): State<App>, Path(id): Path<u64>) -> Result<impl IntoResponse, ApiError> {
    let mut rx = a
        .jobs
        .lock()
        .unwrap()
        .get(&id)
        .ok_or_else(|| problem(StatusCode::NOT_FOUND, "Study not found"))?
        .tx
        .subscribe();
    let stream = async_stream::stream! {loop{
        let v=rx.borrow_and_update().clone();let final_event=v["type"]!="progress";
        yield Ok::<_,Infallible>(Event::default().data(v.to_string()));
        if final_event||rx.changed().await.is_err(){break}
    }};
    Ok(Sse::new(stream).keep_alive(KeepAlive::new().interval(Duration::from_secs(10))))
}
async fn cancel(State(a): State<App>, Path(id): Path<u64>) -> Result<Json<Value>, ApiError> {
    let jobs = a.jobs.lock().unwrap();
    let job = jobs
        .get(&id)
        .ok_or_else(|| problem(StatusCode::NOT_FOUND, "Study not found"))?;
    job.cancel.store(true, Ordering::Relaxed);
    Ok(Json(json!({"cancel_requested":true})))
}
fn example() -> Result<(), Box<dyn std::error::Error>> {
    std::fs::create_dir_all("public")?;
    std::fs::create_dir_all("examples")?;
    std::fs::write(
        "examples/helical.json",
        serde_json::to_vec_pretty(&fluxlab::reference::helical_fixture(6))?,
    )?;
    let s = default_search();
    let mut contour = s.clone();
    contour.config = fluxlab::reference::contour_fixture(true);
    contour.algorithm = "cmaes".into();
    contour.budget = 64;
    contour.bounds = vec![
        Bound {
            key: "contour.a.1".into(),
            min: 0.02,
            max: 0.09,
            steps: 5,
        },
        Bound {
            key: "contour.c.1".into(),
            min: 0.02,
            max: 0.1,
            steps: 5,
        },
        Bound {
            key: "current".into(),
            min: 20.,
            max: 100.,
            steps: 5,
        },
    ];
    std::fs::write(
        "examples/contour-study.json",
        serde_json::to_vec_pretty(&contour)?,
    )?;
    let baseline = verified_evaluation(&s.config)?;
    let map = field_map(&s.config, 57)?;
    let report = run_search(&s, |_| {}, || false)?;
    let mut parity = vec![];
    for algorithm in ["ga", "map_elites", "nsga2"] {
        let mut study = s.clone();
        let mut base = s.config.clone();
        base.current = 90.;
        study.config = fluxlab::model::to_freeform(&base)?;
        study.bounds = vec![
            fluxlab::optimizer::Bound {
                key: "current".into(),
                min: 70.,
                max: 115.,
                steps: 4,
            },
            fluxlab::optimizer::Bound {
                key: "pose.0.band".into(),
                min: 0.010,
                max: 0.014,
                steps: 4,
            },
        ];
        study.algorithm = algorithm.into();
        study.population = 4;
        study.budget = 32;
        study.topology.auto_size = true;
        if algorithm == "map_elites" {
            std::fs::write(
                "examples/freeform-study.json",
                serde_json::to_vec_pretty(&study)?,
            )?;
        }
        let rr = run_search(&study, |_| {}, || false)?;
        parity.push(json!({"study":study,"feasible":rr.feasible,"ranked":rr.candidates.iter().map(|a|a.id).collect::<Vec<_>>(),"cells":rr.archive.iter().map(|e|json!([e.x,e.y,e.candidate.id,e.candidate.result.wh_kg,e.candidate.result.crushing_ratio])).collect::<Vec<_>>()}));
    }
    std::fs::write(
        "examples/evolution-validation.json",
        serde_json::to_vec_pretty(&parity)?,
    )?;
    let benchmarks = fluxlab::reference::benchmarks();
    if benchmarks.iter().any(|b| !b.passed) {
        return Err("Numerical reference fixture failed".into());
    }
    std::fs::write(
        "public/validation.json",
        serde_json::to_vec_pretty(&benchmarks)?,
    )?;
    std::fs::write("examples/study.json", serde_json::to_vec_pretty(&s)?)?;
    std::fs::write("examples/results.json", serde_json::to_vec_pretty(&report)?)?;
    std::fs::write(
        "public/example.json",
        serde_json::to_vec(&json!({"baseline":baseline,"map":map,"report":report}))?,
    )?;
    println!(
        "Verified {} / {} designs; baseline {:.4} Wh/kg, {:.3} T, {:.3}% energy residual; {:?}",
        report.feasible,
        report.evaluated,
        baseline.wh_kg,
        baseline.peak_t,
        100. * baseline.field_residual.unwrap(),
        baseline.violations
    );
    Ok(())
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("mcp") => return mcp::serve(),
        Some("evolve") => return headless::evolve(&args[2..]),
        Some("batch") => {
            return headless::batch(std::path::Path::new(
                args.get(2).ok_or("Supply a configs JSONL file")?,
            ))
        }
        Some("diagnose") => {
            let config: Config = headless::load(std::path::Path::new(
                args.get(2).ok_or("Supply a configuration JSON file")?,
            ))?;
            let r = verified_evaluation(&config)?;
            println!(
                "{}",
                serde_json::to_string_pretty(
                    &json!({"model":r.model,"coupling":r.coupling,"feasible":r.feasible,"wh_kg":r.wh_kg,"diagnostics":r.diagnostics,"violations":r.violations})
                )?
            );
            return Ok(());
        }
        Some("example") => return example(),
        Some("search") => {
            let s: Search = serde_json::from_slice(&std::fs::read(
                args.get(2).ok_or("Supply a study JSON file")?,
            )?)?;
            println!(
                "{}",
                serde_json::to_string_pretty(&run_search(&s, |_| {}, || false)?)?
            );
            return Ok(());
        }
        Some("evaluate") => {
            let c: Config = serde_json::from_slice(&std::fs::read(
                args.get(2).ok_or("Supply a configuration JSON file")?,
            )?)?;
            println!(
                "{}",
                serde_json::to_string_pretty(&verified_evaluation(&c)?)?
            );
            return Ok(());
        }
        Some(cmd) => return Err(format!("Unknown command {cmd}").into()),
        None => (),
    }
    tokio::runtime::Runtime::new()?.block_on(serve())
}
async fn serve() -> Result<(), Box<dyn std::error::Error>> {
    let router = application();
    let addr = std::env::var("FLUXLAB_ADDR").unwrap_or_else(|_| "127.0.0.1:3000".into());
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    println!("Fluxlab listening on {addr}");
    axum::serve(listener, router).await?;
    Ok(())
}

fn application() -> Router {
    let app = App {
        jobs: Default::default(),
        next: Arc::new(AtomicU64::new(1)),
        cpu: Arc::new(Semaphore::new(4)),
    };
    Router::new().route("/api/health",get(||async{Json(json!({"engine":"fluxlab","transport":"axum-sse","version":env!("CARGO_PKG_VERSION")}))}))
      .route("/api/workspace",get(||async{headless::load::<Config>(&headless::workspace()).map(Json).map_err(|e|problem(StatusCode::NOT_FOUND,e))}))
      .route("/api/import",post(|Json(v):Json<Value>|async{import_design(v,10000).map(Json).map_err(invalid)}))
      .route("/api/defaults",get(||async{Json(default_search())})).route("/api/evaluate",post(eval)).route("/api/map",post(map)).route("/api/freeform",post(freeform))
      .route("/api/jobs",post(start)).route("/api/jobs/{id}/events",get(events)).route("/api/jobs/{id}/cancel",post(cancel))
      .layer(DefaultBodyLimit::max(2_000_000)).with_state(app).fallback_service(ServeDir::new("dist").append_index_html_on_directories(true))
}

#[cfg(test)]
mod api_tests {
    use super::*;
    use axum::{
        body::{to_bytes, Body},
        http::{Method, Request},
    };
    use tower::ServiceExt;
    async fn request(app: Router, path: &str, data: Option<Value>) -> (StatusCode, String) {
        let builder = Request::builder().uri(path);
        let req = match data {
            Some(v) => builder
                .method(Method::POST)
                .header("content-type", "application/json")
                .body(Body::from(v.to_string()))
                .unwrap(),
            None => builder.body(Body::empty()).unwrap(),
        };
        let res = app.oneshot(req).await.unwrap();
        let status = res.status();
        let bytes = to_bytes(res.into_body(), 4_000_000).await.unwrap();
        (status, String::from_utf8(bytes.to_vec()).unwrap())
    }
    #[tokio::test]
    async fn public_api_solves_and_streams_final_archive() {
        let app = application();
        let (status, health) = request(app.clone(), "/api/health", None).await;
        assert!(status.is_success() && health.contains("axum-sse"));
        let mut s = default_search();
        s.budget = 8;
        let (status, result) = request(app.clone(), "/api/evaluate", Some(json!(s.config))).await;
        assert!(status.is_success());
        let r: ResultSet = serde_json::from_str(&result).unwrap();
        assert!(r.feasible && r.field_energy_j.is_some());
        let (status, result) = request(app.clone(), "/api/map", Some(json!(s.config))).await;
        assert!(status.is_success() && result.contains("magnitude"));
        let (status, job) = request(app.clone(), "/api/jobs", Some(json!(s))).await;
        assert!(status.is_success());
        let id = serde_json::from_str::<Value>(&job).unwrap()["id"]
            .as_u64()
            .unwrap();
        let (_, events) = request(app, &format!("/api/jobs/{id}/events"), None).await;
        let last = events
            .lines()
            .filter_map(|l| l.strip_prefix("data: "))
            .last()
            .unwrap();
        let message: Value = serde_json::from_str(last).unwrap();
        assert_eq!(message["type"], "done");
        assert_eq!(message["data"]["evaluated"], 8);
        assert!(message["data"]["candidates"].as_array().unwrap().len() > 0);
    }
    #[tokio::test]
    async fn freeform_http_conversion() {
        let c = default_config();
        let app = application();
        let (status, v) = request(app.clone(), "/api/freeform", Some(json!(c))).await;
        assert!(status.is_success());
        let f: Config = serde_json::from_str(&v).unwrap();
        assert_eq!(f, to_freeform(&c).unwrap());
        let mut tor = c;
        tor.family = "toroidal".into();
        assert_eq!(
            request(app, "/api/freeform", Some(json!(tor))).await.0,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }
    #[tokio::test]
    async fn public_api_rejects_invalid_studies_and_cancels_jobs() {
        let app = application();
        let mut s = default_search();
        s.budget = 10001;
        assert_eq!(
            request(app.clone(), "/api/jobs", Some(json!(s))).await.0,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        s.budget = 2048;
        let (_, job) = request(app.clone(), "/api/jobs", Some(json!(s))).await;
        let id = serde_json::from_str::<Value>(&job).unwrap()["id"]
            .as_u64()
            .unwrap();
        assert!(request(
            app.clone(),
            &format!("/api/jobs/{id}/cancel"),
            Some(json!({}))
        )
        .await
        .0
        .is_success());
        let (_, events) = request(app.clone(), &format!("/api/jobs/{id}/events"), None).await;
        assert!(events.contains("\"cancelled\":true"));
        assert_eq!(
            request(app, "/api/jobs/99999/events", None).await.0,
            StatusCode::NOT_FOUND
        );
    }
}
