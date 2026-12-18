//! The R.A.M.I. window's native side: it starts and stops the bot (rami-bot.exe, or
//! `python -m rami` from source), passes its output lines to the screens, shows the game's
//! latest picture, and reads and writes the files the bot keeps next to it (config/, logs/).
//!
//! Folders, as with the old window: the app folder (ROOT) holds config/, logs/, unknown/,
//! preview/ and the STOP file. The bot writes all of them; the window only reads, except for
//! STOP (to ask the bot to stop), a missing session footer when it had to end the bot, and the
//! session pictures in logs/.

use base64::Engine;
use regex::Regex;
use serde::Serialize;
use std::fs;
use std::io::{BufRead, BufReader, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, LazyLock, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime};
use tauri::{AppHandle, Emitter, Manager, Runtime, State, WindowEvent};
use tauri_plugin_opener::OpenerExt;

/// Seconds to wait for a clean stop before ending the bot.
const STOP_GRACE: Duration = Duration::from_secs(15);
const STAMP: &str = "%Y-%m-%d %H:%M:%S";

static NAME: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)(_dry)?\.log$").unwrap());
static START: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"=== session start (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · .*? · file (\S+) ===").unwrap());
static END: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"=== session end (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · duration (\S+) · runs (\d+) · Ore (\d+) · code (\S+) · exit: (.*) ===").unwrap()
});
static RUN: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"=== run (\d+) finished — Tatsumiya Ore final total: (\d+)").unwrap());
static TOTALS: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"runs completed: (\d+), Tatsumiya Ore earned: (\d+)").unwrap());

#[derive(Default)]
struct Bot {
    child: Option<Child>,
    /// Bumps at each Start: lines and exits of an earlier bot are told apart.
    gen: u64,
    started_at: Option<SystemTime>,
    log: Option<PathBuf>,
    start: Option<String>,
    runs: u64,
    ore: u64,
    stop_asked: bool,
    closing: bool,
}

struct Rami {
    root: PathBuf,
    bot: Arc<Mutex<Bot>>,
}

// ------------------------------------------------------------------ folders and the bot program
fn find_root() -> PathBuf {
    if let Some(r) = std::env::var_os("RAMI_ROOT") {
        return PathBuf::from(r);
    }
    let exe_dir = std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default();
    if exe_dir.join("rami-bot.exe").exists() || exe_dir.join("rami-bot").exists() {
        return exe_dir; // the release: the bot sits next to the window
    }
    // from source: the project folder, the one with rami/__main__.py
    let cwd = std::env::current_dir().unwrap_or_default();
    for dir in exe_dir.ancestors().chain(cwd.ancestors()) {
        if dir.join("rami").join("__main__.py").exists() {
            return dir.to_path_buf();
        }
    }
    exe_dir
}

fn bot_command(root: &Path, args: &[&str]) -> Command {
    let exe = root.join(if cfg!(windows) { "rami-bot.exe" } else { "rami-bot" });
    let mut cmd = if exe.exists() {
        Command::new(exe)
    } else {
        let venv = root.join(".venv");
        let python = [venv.join("bin").join("python"), venv.join("Scripts").join("python.exe")]
            .into_iter()
            .find(|p| p.exists())
            .unwrap_or_else(|| PathBuf::from(if cfg!(windows) { "python" } else { "python3" }));
        let mut c = Command::new(python);
        c.args(["-u", "-m", "rami"]);
        c
    };
    cmd.args(args).current_dir(root).env("PYTHONUNBUFFERED", "1").env("PYTHONIOENCODING", "utf-8");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // no console window
    }
    cmd
}

// ------------------------------------------------------------------ sessions
fn footer_line(start: Option<&str>, runs: u64, ore: u64, code: &str, reason: &str) -> String {
    let end = chrono::Local::now().naive_local();
    let secs = start
        .and_then(|s| chrono::NaiveDateTime::parse_from_str(s, STAMP).ok())
        .map(|s| (end - s).num_seconds().max(0))
        .unwrap_or(0);
    let reason = reason.split_whitespace().collect::<Vec<_>>().join(" ");
    format!(
        "{}  === session end {} · duration {}:{:02}:{:02} · runs {runs} · Ore {ore} · code {code} · exit: {reason} ===\n",
        end.format("%H:%M:%S"),
        end.format(STAMP),
        secs / 3600,
        secs % 3600 / 60,
        secs % 60
    )
}

fn tail(path: &Path, size: u64) -> String {
    let Ok(mut f) = fs::File::open(path) else { return String::new() };
    let len = f.metadata().map(|m| m.len()).unwrap_or(0);
    let _ = f.seek(SeekFrom::Start(len.saturating_sub(size)));
    let mut buf = Vec::new();
    let _ = f.read_to_end(&mut buf);
    String::from_utf8_lossy(&buf).into_owned()
}

/// The bot was ended, so it couldn't write its footer: write it (once).
fn finish_session(bot: &Bot, code: &str, reason: &str) {
    let Some(path) = &bot.log else { return };
    if !path.exists() || END.is_match(&tail(path, 4096)) {
        return;
    }
    if let Ok(mut f) = fs::OpenOptions::new().append(true).open(path) {
        let _ = f.write_all(footer_line(bot.start.as_deref(), bot.runs, bot.ore, code, reason).as_bytes());
    }
}

fn picture_of(log: &Path) -> PathBuf {
    log.with_extension("jpg")
}

fn newest_preview(root: &Path, since: SystemTime, only: Option<&str>) -> Option<(SystemTime, PathBuf)> {
    fs::read_dir(root.join("preview"))
        .ok()?
        .flatten()
        .filter(|e| e.path().extension().is_some_and(|x| x == "jpg"))
        .filter(|e| only.is_none_or(|s| e.path().file_stem().is_some_and(|n| n == s)))
        .filter_map(|e| Some((e.metadata().ok()?.modified().ok()?, e.path())))
        .filter(|(t, _)| *t >= since)
        .max_by_key(|(t, _)| *t)
}

/// History shows one picture per session: the run results when there are any, else the last
/// thing the bot saw.
fn keep_picture(root: &Path, bot: &Bot, results_only: bool) {
    let (Some(log), Some(since)) = (&bot.log, bot.started_at) else { return };
    let dest = picture_of(log);
    if !results_only && dest.exists() {
        return;
    }
    if let Some((_, src)) = newest_preview(root, since, if results_only { Some("search_results") } else { None }) {
        let _ = fs::copy(src, dest);
    }
}

#[derive(Serialize)]
struct SessionInfo {
    name: String,
    start: String,
    dry: bool,
    complete: bool,
    end: Option<String>,
    duration: Option<String>,
    runs: Option<u64>,
    ore: Option<u64>,
    code: Option<String>,
    reason: Option<String>,
    picture: bool,
}

fn checked_log(root: &Path, name: &str) -> Result<PathBuf, String> {
    if !NAME.is_match(name) {
        return Err(format!("not a session log: {name}"));
    }
    Ok(root.join("logs").join(name))
}

// ------------------------------------------------------------------ commands
#[derive(Serialize)]
struct AppInfo {
    version: String,
    root: String,
    platform: String,
}

#[tauri::command]
fn app_info(st: State<Rami>) -> AppInfo {
    AppInfo {
        version: version().to_string(),
        root: st.root.display().to_string(),
        platform: std::env::consts::OS.to_string(),
    }
}

#[tauri::command]
fn bot_running(st: State<Rami>) -> bool {
    st.bot.lock().unwrap().child.is_some()
}

/// Pass each line of the bot's output to the screens, noting the session's file, runs and Ore
/// (for a footer, should the bot have to be ended) and keeping the results picture.
fn pump<R: Runtime>(stream: impl Read, app: &AppHandle<R>, state: &Arc<Mutex<Bot>>, root: &Path, gen: u64) {
    for line in BufReader::new(stream).split(b'\n').map_while(Result::ok) {
        let line = String::from_utf8_lossy(&line).trim_end_matches('\r').to_string();
        {
            let mut b = state.lock().unwrap();
            if b.gen != gen {
                return;
            }
            if let Some(c) = START.captures(&line) {
                b.start = Some(c[1].to_string());
                b.log = Some(root.join("logs").join(&c[2]));
            }
            if let Some(c) = RUN.captures(&line) {
                b.runs = c[1].parse().unwrap_or(0);
                b.ore += c[2].parse::<u64>().unwrap_or(0);
                let (root, state) = (root.to_path_buf(), state.clone());
                thread::spawn(move || {
                    thread::sleep(Duration::from_secs(3)); // the results picture is saved by then
                    let b = state.lock().unwrap();
                    if b.gen == gen {
                        keep_picture(&root, &b, true);
                    }
                });
            }
            if let Some(c) = TOTALS.captures(&line) {
                b.runs = c[1].parse().unwrap_or(b.runs);
                b.ore = c[2].parse().unwrap_or(b.ore);
            }
        }
        if !line.is_empty() {
            let _ = app.emit("bot-line", line);
        }
    }
}

#[tauri::command]
fn start_bot<R: Runtime>(app: AppHandle<R>, st: State<Rami>, mode: Option<String>) -> Result<(), String> {
    let root = st.root.clone();
    let mut bot = st.bot.lock().unwrap();
    if bot.child.is_some() || bot.closing {
        return Ok(());
    }
    let _ = fs::remove_file(root.join("STOP"));
    // "story": the Main Quest; "sim": Battle Simulation; anything else: Maze Dive
    let args: &[&str] = match mode.as_deref() {
        Some("story") => &["--story"],
        Some("sim") => &["--simulation"],
        _ => &[],
    };
    let mut child = bot_command(&root, args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("couldn't start the bot ({e})"))?;
    let stdout = child.stdout.take().unwrap();
    let stderr = child.stderr.take().unwrap();
    bot.gen += 1;
    let gen = bot.gen;
    *bot = Bot { child: Some(child), gen, started_at: Some(SystemTime::now()), ..Default::default() };
    drop(bot);

    // The bot's log goes to stderr (Python logging), anything else to stdout: both are read
    // the same way, and the exit is reported once both have ended.
    let err_reader = {
        let (app, state, root) = (app.clone(), st.bot.clone(), root.clone());
        thread::spawn(move || pump(stderr, &app, &state, &root, gen))
    };
    let state = st.bot.clone();
    thread::spawn(move || {
        pump(stdout, &app, &state, &root, gen);
        let _ = err_reader.join();
        // the output ended: the bot has exited (or is about to)
        let child = {
            let mut b = state.lock().unwrap();
            if b.gen != gen {
                return;
            }
            b.child.take()
        };
        let code = child.and_then(|mut c| c.wait().ok()).and_then(|s| s.code());
        {
            let b = state.lock().unwrap();
            keep_picture(&root, &b, false);
            if code.is_some_and(|c| c != 0) || code.is_none() {
                finish_session(&b, &code.map_or("killed".into(), |c| c.to_string()), "the bot ended unexpectedly");
            }
        }
        let _ = app.emit("bot-exit", code);
    });
    Ok(())
}

/// Ask the bot to stop after its current step (the STOP file, as stop.sh does); end it if it
/// hasn't stopped after STOP_GRACE.
fn request_stop<R: Runtime>(app: &AppHandle<R>, root: &Path, state: &Arc<Mutex<Bot>>, why: &str) {
    let gen = {
        let mut b = state.lock().unwrap();
        if b.child.is_none() || b.stop_asked {
            return;
        }
        b.stop_asked = true;
        b.gen
    };
    let _ = fs::write(root.join("STOP"), why);
    let _ = app.emit("bot-line", "--- stop requested ---");
    let (app, state, why) = (app.clone(), state.clone(), why.to_string());
    thread::spawn(move || {
        let deadline = Instant::now() + STOP_GRACE;
        while Instant::now() < deadline {
            thread::sleep(Duration::from_millis(250));
            let b = state.lock().unwrap();
            if b.gen != gen || b.child.is_none() {
                return;
            }
        }
        let mut b = state.lock().unwrap();
        if b.gen != gen {
            return;
        }
        if let Some(child) = b.child.as_mut() {
            let _ = app.emit("bot-line", format!("--- no clean stop after {}s: ending the bot ---", STOP_GRACE.as_secs()));
            let _ = child.kill();
            let reason = format!(
                "{} (the bot didn't stop within {} s and was ended)",
                if why.is_empty() { "stop requested" } else { why.as_str() },
                STOP_GRACE.as_secs()
            );
            finish_session(&b, "killed", &reason);
        }
    });
}

#[tauri::command]
fn stop_bot<R: Runtime>(app: AppHandle<R>, st: State<Rami>, why: String) {
    request_stop(&app, &st.root, &st.bot, &why);
}

#[tauri::command(async)]
fn config_get(st: State<Rami>) -> Result<serde_json::Value, String> {
    let out = bot_command(&st.root, &["config", "get"]).stdin(Stdio::null()).output().map_err(|e| e.to_string())?;
    let value: serde_json::Value = serde_json::from_slice(&out.stdout)
        .map_err(|_| format!("the bot program didn't answer ({})", String::from_utf8_lossy(&out.stderr).trim()))?;
    match value.get("error") {
        Some(err) => Err(err.as_str().unwrap_or("error").to_string()),
        None => Ok(value),
    }
}

#[tauri::command(async)]
fn config_set(st: State<Rami>, values: serde_json::Value) -> Result<(), String> {
    let mut child = bot_command(&st.root, &["config", "set"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| e.to_string())?;
    child.stdin.take().unwrap().write_all(values.to_string().as_bytes()).map_err(|e| e.to_string())?;
    let out = child.wait_with_output().map_err(|e| e.to_string())?;
    let value: serde_json::Value = serde_json::from_slice(&out.stdout)
        .map_err(|_| format!("the bot program didn't answer ({})", String::from_utf8_lossy(&out.stderr).trim()))?;
    match value.get("error") {
        Some(err) => Err(err.as_str().unwrap_or("error").to_string()),
        None => Ok(()),
    }
}

// ------------------------------------------------------------------ updates (Windows release only)
fn version() -> &'static str {
    option_env!("RAMI_VERSION").unwrap_or("dev")
}

/// The newer release, if there is one ({"tag", ...}). Only release builds look: a "dev" build
/// would otherwise "update" to the latest release, whatever it is.
#[tauri::command(async)]
fn update_check(st: State<Rami>) -> Result<serde_json::Value, String> {
    if !cfg!(windows) || version() == "dev" {
        return Ok(serde_json::Value::Null);
    }
    let out = bot_command(&st.root, &["update", "check"]).stdin(Stdio::null()).output().map_err(|e| e.to_string())?;
    let value: serde_json::Value = serde_json::from_slice(&out.stdout)
        .map_err(|_| format!("the bot program didn't answer ({})", String::from_utf8_lossy(&out.stderr).trim()))?;
    match value.get("error") {
        Some(err) => Err(err.as_str().unwrap_or("error").to_string()),
        None => Ok(value),
    }
}

/// Download and unpack the update (passing "update-progress" events on), start the script
/// that swaps the files, and close: the script waits for this window and reopens it.
#[tauri::command(async)]
fn update_install<R: Runtime>(app: AppHandle<R>, st: State<Rami>) -> Result<(), String> {
    if st.bot.lock().unwrap().child.is_some() {
        return Err("Stop the bot first".into());
    }
    let mut child = bot_command(&st.root, &["update", "install"])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| e.to_string())?;
    let mut result: Result<(), String> = Err("the update stopped before it was ready".into());
    for line in BufReader::new(child.stdout.take().unwrap()).lines().map_while(Result::ok) {
        let Ok(v) = serde_json::from_str::<serde_json::Value>(&line) else { continue };
        if let Some(err) = v.get("error") {
            result = Err(err.as_str().unwrap_or("error").to_string());
        } else if v.get("ok").is_some() {
            result = Ok(());
        } else {
            let _ = app.emit("update-progress", v);
        }
    }
    let _ = child.wait();
    if result.is_ok() {
        app.exit(0);
    }
    result
}

/// After the bridge update from MLGG (v1.0.9 and older), the old updater starts MLGG.exe: a
/// copy of this window. As MLGG.exe, start RAMI.exe instead and return true (the caller
/// quits). As RAMI.exe, delete the old names once they've closed.
#[cfg(windows)]
fn finish_legacy() -> bool {
    const LEGACY: [&str; 2] = ["MLGG.exe", "mlgg-bot.exe"];
    let Ok(me) = std::env::current_exe() else { return false };
    let Some(dir) = me.parent().map(Path::to_path_buf) else { return false };
    let name = me.file_name().map(|n| n.to_string_lossy().to_lowercase()).unwrap_or_default();
    if name == "mlgg.exe" && dir.join("RAMI.exe").exists() {
        return Command::new(dir.join("RAMI.exe")).current_dir(&dir).spawn().is_ok();
    }
    if name == "rami.exe" {
        let old: Vec<PathBuf> = LEGACY.iter().map(|n| dir.join(n)).filter(|p| p.exists()).collect();
        if !old.is_empty() {
            thread::spawn(move || {
                for _ in 0..30 {
                    // the MLGG.exe that started this one may still be closing
                    for f in &old {
                        let _ = fs::remove_file(f);
                    }
                    if old.iter().all(|f| !f.exists()) {
                        return;
                    }
                    thread::sleep(Duration::from_secs(1));
                }
            });
        }
    }
    false
}

#[tauri::command(async)]
fn list_sessions(st: State<Rami>) -> Vec<SessionInfo> {
    let mut out: Vec<SessionInfo> = fs::read_dir(st.root.join("logs"))
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|e| {
            let name = e.file_name().to_string_lossy().into_owned();
            let c = NAME.captures(&name)?;
            let start = chrono::NaiveDateTime::parse_from_str(&c[1], "%Y-%m-%d_%H-%M-%S").ok()?.format(STAMP).to_string();
            let mut info = SessionInfo {
                dry: c.get(2).is_some(),
                start,
                complete: false,
                end: None,
                duration: None,
                runs: None,
                ore: None,
                code: None,
                reason: None,
                picture: picture_of(&e.path()).exists(),
                name,
            };
            let text = tail(&e.path(), 4096);
            if let Some(m) = END.captures_iter(&text).last() {
                info.complete = true;
                info.end = Some(m[1].to_string());
                info.duration = Some(m[2].to_string());
                info.runs = m[3].parse().ok();
                info.ore = m[4].parse().ok();
                info.code = Some(m[5].to_string());
                info.reason = Some(m[6].to_string());
            }
            Some(info)
        })
        .collect();
    out.sort_by(|a, b| b.name.cmp(&a.name));
    out
}

#[tauri::command(async)]
fn read_session(st: State<Rami>, name: String) -> Result<String, String> {
    let path = checked_log(&st.root, &name)?;
    fs::read(&path).map(|b| String::from_utf8_lossy(&b).into_owned()).map_err(|e| e.to_string())
}

fn data_url(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    Some(format!("data:image/jpeg;base64,{}", base64::engine::general_purpose::STANDARD.encode(bytes)))
}

#[tauri::command(async)]
fn session_picture(st: State<Rami>, name: String) -> Result<Option<String>, String> {
    Ok(data_url(&picture_of(&checked_log(&st.root, &name)?)))
}

#[tauri::command]
fn open_folder(app: AppHandle, st: State<Rami>, which: String) -> Result<(), String> {
    let dir = match which.as_str() {
        "logs" => st.root.join("logs"),
        "unknown" => st.root.join("unknown"),
        _ => return Err(format!("unknown folder {which}")),
    };
    let _ = fs::create_dir_all(&dir);
    app.opener().open_path(dir.display().to_string(), None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
fn open_log(app: AppHandle, st: State<Rami>, name: String) -> Result<(), String> {
    let path = checked_log(&st.root, &name)?;
    app.opener().open_path(path.display().to_string(), None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command(async)]
fn save_log_as(st: State<Rami>, name: String, dest: String) -> Result<(), String> {
    fs::copy(checked_log(&st.root, &name)?, dest).map(|_| ()).map_err(|e| e.to_string())
}

// ------------------------------------------------------------------ the game's picture
/// While the bot runs, show the newest picture it saved in preview/ (it writes one when a
/// screen appears, then now and then while it stays).
fn watch_frames<R: Runtime>(app: AppHandle<R>, root: PathBuf, state: Arc<Mutex<Bot>>) {
    thread::spawn(move || {
        let mut last: Option<SystemTime> = None;
        loop {
            thread::sleep(Duration::from_millis(500));
            let since = {
                let b = state.lock().unwrap();
                match (b.child.is_some(), b.started_at) {
                    (true, Some(t)) => t,
                    _ => continue,
                }
            };
            let Some((time, path)) = newest_preview(&root, since, None) else { continue };
            if last.is_some_and(|l| time <= l) {
                continue;
            }
            last = Some(time);
            if let Some(url) = data_url(&path) {
                let screen = path.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
                let _ = app.emit("frame", serde_json::json!({ "screen": screen, "url": url }));
            }
        }
    });
}

pub fn run() {
    #[cfg(windows)]
    if finish_legacy() {
        return;
    }
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            let rami = Rami { root: find_root(), bot: Arc::new(Mutex::new(Bot::default())) };
            watch_frames(app.handle().clone(), rami.root.clone(), rami.bot.clone());
            app.manage(rami);
            Ok(())
        })
        .on_window_event(|window, event| {
            // Closing while the bot runs: ask it to stop, wait for it (ending it after
            // STOP_GRACE), then close.
            if let WindowEvent::CloseRequested { api, .. } = event {
                let app = window.app_handle().clone();
                let st = app.state::<Rami>();
                let running = {
                    let mut b = st.bot.lock().unwrap();
                    let running = b.child.is_some();
                    if running {
                        b.closing = true;
                    }
                    running
                };
                if !running {
                    return;
                }
                api.prevent_close();
                let (root, state) = (st.root.clone(), st.bot.clone());
                request_stop(&app, &root, &state, "app closed");
                thread::spawn(move || {
                    let deadline = Instant::now() + STOP_GRACE + Duration::from_secs(2);
                    while Instant::now() < deadline && state.lock().unwrap().child.is_some() {
                        thread::sleep(Duration::from_millis(200));
                    }
                    app.exit(0);
                });
            }
        })
        .invoke_handler(tauri::generate_handler![
            app_info,
            bot_running,
            start_bot,
            stop_bot,
            config_get,
            config_set,
            list_sessions,
            read_session,
            session_picture,
            open_folder,
            open_log,
            save_log_as,
            update_check,
            update_install
        ])
        .run(tauri::generate_context!())
        .expect("error while running R.A.M.I.");
}

#[cfg(test)]
mod tests {
    //! The native side against a fake bot (a shell script standing in for rami-bot) in a
    //! throwaway folder: lines from both streams, stop, ending a bot that won't stop, the
    //! session footer and picture, frames, settings. `cargo test` (Linux).
    use super::*;
    use tauri::Listener;

    const FAKE_BOT: &str = r#"#!/bin/sh
if [ "$1" = config ]; then
  if [ "$2" = get ]; then echo '{"relics": ["Omega Mineral"], "stop_key": "End"}'
  else cat > got.json; if grep -q bad got.json; then echo '{"error": "area_step must be a whole number"}'; exit 1; fi; echo '{"ok": true}'; fi
  exit 0
fi
mkdir -p logs preview
f=logs/2026-01-01_10-00-00.log
log() { line="10:00:00  $1"; echo "$line" >&2; echo "$line" >> "$f"; }
log "=== session start 2026-01-01 10:00:00 · R.A.M.I. dev · dry run off · file 2026-01-01_10-00-00.log ==="
echo "a line on stdout"
log "screen: search_results"
cp pic.jpg preview/search_results.jpg.tmp && mv preview/search_results.jpg.tmp preview/search_results.jpg
log "=== run 1 finished — Tatsumiya Ore final total: 1394 ==="
if [ -f stubborn ]; then trap '' TERM INT; while true; do sleep 1; done; fi
while [ ! -f STOP ]; do sleep 0.2; done
rm -f STOP
log "STOPPED: stop requested (Stop button or stop.sh)"
log "=== session end 2026-01-01 10:00:09 · duration 0:00:09 · runs 1 · Ore 1394 · code 0 · exit: stop requested ==="
"#;

    fn setup(dir: &str) -> (tauri::App<tauri::test::MockRuntime>, PathBuf, Arc<Mutex<Vec<String>>>) {
        let root = std::env::temp_dir().join(dir);
        let _ = fs::remove_dir_all(&root);
        fs::create_dir_all(&root).unwrap();
        let bot = root.join("rami-bot");
        fs::write(&bot, FAKE_BOT).unwrap();
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&bot, fs::Permissions::from_mode(0o755)).unwrap();
        fs::write(root.join("pic.jpg"), b"\xff\xd8\xff\xe0 not really a jpeg").unwrap();
        let app = tauri::test::mock_builder().build(tauri::test::mock_context(tauri::test::noop_assets())).unwrap();
        let rami = Rami { root: root.clone(), bot: Arc::new(Mutex::new(Bot::default())) };
        watch_frames(app.handle().clone(), rami.root.clone(), rami.bot.clone());
        app.manage(rami);
        let seen = Arc::new(Mutex::new(Vec::new()));
        for event in ["bot-line", "bot-exit", "frame"] {
            let seen = seen.clone();
            app.listen_any(event, move |e| seen.lock().unwrap().push(format!("{event} {}", e.payload())));
        }
        (app, root, seen)
    }

    fn wait_for(seen: &Arc<Mutex<Vec<String>>>, what: &str, secs: u64) -> bool {
        let deadline = Instant::now() + Duration::from_secs(secs);
        while Instant::now() < deadline {
            if seen.lock().unwrap().iter().any(|l| l.contains(what)) {
                return true;
            }
            thread::sleep(Duration::from_millis(100));
        }
        false
    }

    #[test]
    fn a_session_start_to_clean_stop() {
        let (app, root, seen) = setup("rami-test-clean");
        let h = app.handle().clone();
        start_bot(h.clone(), app.state(), None).unwrap();
        assert!(wait_for(&seen, "session start", 5), "{:?}", seen.lock().unwrap());
        assert!(wait_for(&seen, "a line on stdout", 5));
        assert!(wait_for(&seen, "frame", 5), "the results picture is shown");
        assert!(bot_running(app.state()));
        thread::sleep(Duration::from_secs(4)); // the window keeps the results picture
        assert!(root.join("logs/2026-01-01_10-00-00.jpg").exists());
        stop_bot(h.clone(), app.state(), String::new());
        assert!(wait_for(&seen, "bot-exit 0", 8), "{:?}", seen.lock().unwrap());
        assert!(!bot_running(app.state()));
        let log = fs::read_to_string(root.join("logs/2026-01-01_10-00-00.log")).unwrap();
        assert_eq!(log.matches("session end").count(), 1, "the bot's own footer, no second one");
        let sessions = list_sessions(app.state());
        assert_eq!(sessions.len(), 1);
        assert!(sessions[0].complete && sessions[0].picture);
        assert_eq!(sessions[0].ore, Some(1394));
        assert!(read_session(app.state(), "../secret.log".into()).is_err());
        assert!(session_picture(app.state(), sessions[0].name.clone()).unwrap().unwrap().starts_with("data:image/jpeg;base64,"));
    }

    #[test]
    fn a_bot_that_wont_stop_is_ended_and_its_footer_written() {
        let (app, root, seen) = setup("rami-test-stubborn");
        fs::write(root.join("stubborn"), "").unwrap();
        start_bot(app.handle().clone(), app.state(), None).unwrap();
        assert!(wait_for(&seen, "run 1 finished", 5));
        stop_bot(app.handle().clone(), app.state(), String::new());
        assert!(wait_for(&seen, "no clean stop", 20), "{:?}", seen.lock().unwrap());
        assert!(wait_for(&seen, "bot-exit", 5));
        let log = fs::read_to_string(root.join("logs/2026-01-01_10-00-00.log")).unwrap();
        let end = log.lines().last().unwrap();
        assert!(end.contains("session end") && end.contains("runs 1 · Ore 1394 · code killed"), "{end}");
        assert!(end.contains("didn't stop within 15 s"), "{end}");
    }

    #[test]
    fn settings_go_through_the_bot_program() {
        let (app, root, _) = setup("rami-test-config");
        let got = config_get(app.state()).unwrap();
        assert_eq!(got["relics"][0], "Omega Mineral");
        config_set(app.state(), serde_json::json!({"area_step": 30})).unwrap();
        assert!(fs::read_to_string(root.join("got.json")).unwrap().contains("30"));
        let err = config_set(app.state(), serde_json::json!({"area_step": "bad"})).unwrap_err();
        assert!(err.contains("whole number"), "{err}");
    }
}
